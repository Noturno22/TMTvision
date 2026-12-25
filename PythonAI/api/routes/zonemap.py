"""POST /api/zonemap/* — upload de imagem de grafico -> zonemap + overlay.

Fluxo do PEDIDO/PENDENTE de dica.txt:287 (CEO 2026-12-19, implementado
2026-12-25; progresso real adicionado 2026-12-25): o Dashboard recebe
uma imagem de grafico e gera o zonemap automaticamente, com duas vias:

- `extract`: analisa a PROPRIA imagem com `zone_extractor`
  (line_quality, detect_diagonals, gate Gann ±20%, calibracao D16) e
  devolve zonemap JSON + overlay PNG;
- `auto`: gera o zonemap a partir de pivots do CSV M15 com
  `auto_zonemap.build_auto_zonemap` (causal, sem lookahead) e usa a
  imagem enviada como FUNDO do overlay (`--bg-image`); sem imagem, fundo
  branco sintetico.

Upload e base64 em JSON (o venv nao tem python-multipart; decisao para
nao adicionar dependencia nova — §4.2). Tudo roda em `asyncio.to_thread`
para nunca bloquear o event loop (status/ws seguem a 1 Hz).

Progresso REAL: `extract_zones` e `build_auto_zonemap` aceitam um callback
`progress(pct, stage)` chamado nas etapas reais do calculo (inclusive o
loop interno de `detect_diagonals`); a API publica esses avancos em
`GET /api/zonemap/jobs/{jobId}` para a barra do Dashboard.

Artefatos de cada run ficam em `VisionMap/output/upload/<stem>_<ts>/`
(imagem, zonemap.json, overlay.png).
"""

from __future__ import annotations

import asyncio
import base64
import json
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from VisionMap.python.auto_zonemap import _render_overlay_png, build_auto_zonemap
from VisionMap.python.market_data import load_mt5_csv
from VisionMap.python.zone_extractor import (
    extract_zones,
    imread_u,
    load_map_calibration,
    write_overlay,
)

router = APIRouter(prefix="/api/zonemap", tags=["zonemap"])

UPLOAD_ROOT = ROOT / "VisionMap" / "output" / "upload"
DEFAULT_M15 = ROOT / "dataset" / "XAUUSD_M15.csv"
# cap do upload (bytes decodificados); screenshots de grafico passam longe disso
MAX_IMAGE_BYTES = 24 * 1024 * 1024
_JOB_MAX = 32
_JOBS: dict[str, dict[str, Any]] = {}
_JOBS_LOCK = threading.Lock()


class ExtractRequest(BaseModel):
    image: str = Field(description="base64 da imagem (dataURL ou puro)")
    name: str | None = Field(default=None, description="nome original do arquivo")


class AutoRequest(BaseModel):
    image: str | None = Field(default=None, description="base64 da imagem de fundo do overlay")
    name: str | None = Field(default=None, description="nome original do arquivo")
    m15: str | None = Field(default=None, description="CSV M15 (default: dataset/XAUUSD_M15.csv)")
    start: str | None = Field(default=None, description="inicio da janela YYYY-MM-DD")
    end: str | None = Field(default=None, description="fim da janela YYYY-MM-DD (causal)")


def _decode_image(b64: str, name: str | None) -> tuple[bytes, str]:
    """Decodifica dataURL/puro base64 -> (bytes, stem seguro). Erros = 400."""
    raw = b64.strip()
    if raw.startswith("data:") and "," in raw:
        raw = raw.split(",", 1)[1]
    # checagem de tamanho antes do decode (base64 ~= 4/3 do binario)
    if len(raw) > (MAX_IMAGE_BYTES * 4) // 3 + 4:
        raise HTTPException(status_code=413, detail="imagem excede 24 MB")
    try:
        data = base64.b64decode(raw)
    except Exception as exc:  # noqa: BLE001 - binascii.Error e derivados
        raise HTTPException(status_code=400, detail=f"base64 invalido: {exc}") from exc
    if not data:
        raise HTTPException(status_code=400, detail="imagem vazia")
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="imagem excede 24 MB")
    return data, _safe_stem(name)


# Limite do stem: o path completo e UPLOAD_ROOT(~121) + "<stem>_<16>" + 1 +
# "<stem>.png" = 143 + 2*len(stem); com 40 ficamos em ~223, folgados abaixo
# do MAX_PATH (260) do Windows. Sem isso o smoke real do estudo 23-24/12
# (nome longo com acento) dava FileNotFoundError -> 500 no _save_image.
_MAX_STEM = 40


def _safe_stem(name: str | None) -> str:
    """Stem ASCII seguro p/ Windows (acento/byte invalido) e com tamanho limitado."""
    stem = Path(name or "mapa").stem
    safe = "".join(c if (c.isascii() and (c.isalnum() or c in "._-")) else "_" for c in stem)
    safe = safe[:_MAX_STEM].rstrip("._-")
    return safe or "mapa"


def _new_run_dir(stem: str) -> Path:
    run_dir = UPLOAD_ROOT / f"{stem}_{time.strftime('%Y%m%d-%H%M%S')}"
    run_dir.mkdir(parents=True, exist_ok=True)
    return run_dir


def _save_image(data: bytes, run_dir: Path, stem: str) -> Path:
    path = run_dir / f"{stem}.png"
    path.write_bytes(data)
    return path


def _summary(zm: dict[str, Any]) -> dict[str, Any]:
    v = zm.get("validation") or {}
    return {
        "horizontals": len(zm.get("horizontals") or []),
        "verticals": len(zm.get("verticals") or []),
        "diagonals": len(zm.get("diagonals") or []),
        "zones": len(zm.get("zones") or []),
        "nodes": len(zm.get("nodes") or []),
        "refMatched": v.get("ref_levels_matched"),
        "refTotal": v.get("ref_levels_total"),
        "passed": v.get("passed"),
        "pivots": (zm.get("meta") or {}).get("pivot_count"),
        "timeRange": zm.get("time_range"),
    }


def _payload(mode: str, zm: dict[str, Any], overlay_path: Path,
             run_dir: Path, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    b64 = base64.b64encode(overlay_path.read_bytes()).decode("ascii")
    files = {
        "dir": str(run_dir),
        "zonemap": str(run_dir / "zonemap.json"),
        "overlay": str(overlay_path),
    }
    return {
        "ok": True,
        "mode": mode,
        "summary": _summary(zm),
        "zonemap": zm,
        "overlay": f"data:image/png;base64,{b64}",
        "files": files,
        **(extra or {}),
    }


def _resolve_m15(m15: str | None) -> Path:
    p = Path(m15) if m15 else DEFAULT_M15
    if not p.is_absolute():
        p = ROOT / p
    if p.suffix.lower() != ".csv":
        raise HTTPException(status_code=400, detail=f"m15 precisa ser .csv: {p}")
    if not p.is_file():
        raise HTTPException(status_code=404, detail=f"CSV M15 nao encontrado: {p}")
    return p


# ----------------------------------------------------------------------
# Jobs de progresso real (pct + stage + historico de etapas)
# ----------------------------------------------------------------------
def _job_snapshot(job: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in job.items() if not k.startswith("_")}


def _new_job(mode: str) -> tuple[str, Callable[[float, str], None]]:
    job_id = uuid.uuid4().hex[:12]
    t0 = time.monotonic()
    with _JOBS_LOCK:
        _JOBS[job_id] = {
            "jobId": job_id,
            "mode": mode,
            "status": "queued",
            "pct": 0.0,
            "stage": "Na fila",
            "steps": [],
            "elapsedSec": 0.0,
            "createdAt": time.time(),
            "result": None,
            "error": None,
            "_t0": t0,
        }
        while len(_JOBS) > _JOB_MAX:
            del _JOBS[next(iter(_JOBS))]

    def report(pct: float, stage: str) -> None:
        with _JOBS_LOCK:
            job = _JOBS.get(job_id)
            if job is None:
                return
            # progresso monotono, nunca passa de 99 (100 = concluido pela API)
            p = max(job["pct"], min(99.0, float(pct)))
            job["pct"] = round(p, 1)
            job["stage"] = str(stage)
            job["elapsedSec"] = round(time.monotonic() - t0, 2)
            if not job["steps"] or job["steps"][-1]["stage"] != stage:
                job["steps"].append({
                    "pct": round(p, 1), "stage": str(stage),
                    "elapsedSec": job["elapsedSec"],
                })

    return job_id, report


def _execute(job_id: str, fn: Callable, report: Callable,
             *args: Any) -> dict[str, Any]:
    """Roda o extrator e publica progresso/fim/erro no job (thread própria)."""
    with _JOBS_LOCK:
        _JOBS[job_id]["status"] = "running"
    report(1, "Iniciando")
    try:
        result = fn(*args, report)
    except Exception as exc:  # noqa: BLE001 - estado do job e a fonte da verdade
        with _JOBS_LOCK:
            job = _JOBS.get(job_id)
            if job is not None:
                job["status"] = "error"
                job["error"] = str(exc)
                job["elapsedSec"] = round(time.monotonic() - job["_t0"], 2)
    else:
        with _JOBS_LOCK:
            job = _JOBS[job_id]
            job["status"] = "done"
            job["pct"] = 100.0
            job["stage"] = "Concluído"
            job["result"] = result
            job["elapsedSec"] = round(time.monotonic() - job["_t0"], 2)
            job["steps"].append({
                "pct": 100.0, "stage": "Concluído",
                "elapsedSec": job["elapsedSec"],
            })
    return _job_snapshot(_JOBS[job_id])


def _spawn(job_id: str, fn: Callable, report: Callable, *args: Any) -> None:
    # thread daemon: progresso independe do event loop (uvicorn ou TestClient)
    threading.Thread(target=_execute, args=(job_id, fn, report, *args),
                     daemon=True).start()


@router.get("/jobs")
def list_jobs() -> dict[str, Any]:
    with _JOBS_LOCK:
        jobs = [_job_snapshot(j) for j in reversed(list(_JOBS.values()))]
    return {"jobs": jobs}


@router.get("/jobs/{job_id}")
def get_job(job_id: str) -> dict[str, Any]:
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail=f"job nao encontrado: {job_id}")
        return _job_snapshot(job)


# ----------------------------------------------------------------------
# POST /api/zonemap/extract — zona-traca a propria imagem (zone_extractor)
# ----------------------------------------------------------------------
def _run_extract(image_path: Path, run_dir: Path, report: Callable) -> dict[str, Any]:
    ref_levels, time_anchors = load_map_calibration(image_path)
    zm = extract_zones(
        str(image_path),
        ref_levels=ref_levels,
        time_anchors=time_anchors,
        progress=report,
    )
    report(99, "Renderizando overlay")
    overlay_path = write_overlay(zm, imread_u(str(image_path)),
                                run_dir / "overlay.png")
    (run_dir / "zonemap.json").write_text(
        json.dumps(zm, ensure_ascii=False, indent=2), encoding="utf-8")
    return _payload("extract", zm, overlay_path, run_dir)


@router.post("/extract")
async def post_extract(req: ExtractRequest,
                       wait: bool = Query(True, description="false = 202 + jobId para progresso")):
    data, stem = _decode_image(req.image, req.name)
    run_dir = _new_run_dir(stem)
    image_path = _save_image(data, run_dir, stem)
    job_id, report = _new_job("extract")
    if not wait:
        _spawn(job_id, _run_extract, report, image_path, run_dir)
        return JSONResponse(status_code=202,
                            content={"jobId": job_id, "mode": "extract", "status": "queued"})
    job = await asyncio.to_thread(_execute, job_id, _run_extract, report,
                                  image_path, run_dir)
    if job["status"] == "error":
        raise HTTPException(status_code=500, detail=f"extract falhou: {job['error']}")
    return job["result"]


# ----------------------------------------------------------------------
# POST /api/zonemap/auto — zonemap de pivots do CSV M15 + overlay na imagem
# ----------------------------------------------------------------------
def _run_auto(csv_path: Path, run_dir: Path, image_path: Path | None,
              start: str | None, end: str | None, report: Callable) -> dict[str, Any]:
    report(3, "Carregando CSV M15")
    df = load_mt5_csv(csv_path)
    zm = build_auto_zonemap(
        df,
        start=start,
        end=end,
        source_name=f"<auto:{csv_path.stem}>",
        progress=report,
    )
    report(97, "Renderizando overlay")
    (run_dir / "zonemap.json").write_text(
        json.dumps(zm, ensure_ascii=False, indent=2), encoding="utf-8")
    overlay_path = _render_overlay_png(
        zm, run_dir / "overlay.png", bg_path=image_path)
    return _payload("auto", zm, overlay_path, run_dir,
                    extra={"m15": str(csv_path)})


@router.post("/auto")
async def post_auto(req: AutoRequest,
                    wait: bool = Query(True, description="false = 202 + jobId para progresso")):
    csv_path = _resolve_m15(req.m15)
    image_path = None
    run_dir = _new_run_dir(_safe_stem(req.name))
    if req.image:
        data, stem = _decode_image(req.image, req.name)
        image_path = _save_image(data, run_dir, stem)
    job_id, report = _new_job("auto")
    if not wait:
        _spawn(job_id, _run_auto, report, csv_path, run_dir, image_path,
               req.start, req.end)
        return JSONResponse(status_code=202,
                            content={"jobId": job_id, "mode": "auto", "status": "queued"})
    job = await asyncio.to_thread(_execute, job_id, _run_auto, report, csv_path,
                                  run_dir, image_path, req.start, req.end)
    if job["status"] == "error":
        raise HTTPException(status_code=500, detail=f"auto_zonemap falhou: {job['error']}")
    return job["result"]
