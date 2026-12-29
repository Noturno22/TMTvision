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

`POST /touches` (HANDOFF-TOUCHES-REACOES §3.1/§8.3): recebe o zonemap de
uma run anterior (`zonemapPath` ou reuso via `jobId`), roda o motor
`touch_audit` (`iter_touches` + `fit_x_by_bar` + `render_touch_overlay`)
e devolve o catalogo de toques/reacoes (REJECT/BREAK/NONE + direcao) com
contagens, fit, overlay dataURL e artefatos no DIR DA RUN (reuso de path
curto p/ MAX_PATH). `kinds` escolhe diagonal/horizontal (default
`["diagonal"]`; invalido/vazio = 422) e a resposta ecoa `kinds` + contagens
`diagonal`/`horizontal` em `counts`. Janela sem barras no CSV = 200 com 0
toques + warning (nunca erro); zonemap reprovado = warning + 0 toques; sem
fit = warning de fallback de relogio.

Fix B+C (HANDOFF §12.7, 27/12 — «nenhum toque visível»): (B) quando o
`m15` e o default (`req.m15 is None`) e o CSV nao cobre `time_range.end`,
a rota busca M15 fresco do terminal via `_fetch_touches_m15`
(`Mt5BarsProvider.m15_range`, symbol XAUUSDm) e mergeia com o CSV;
fetch falha -> mantem CSV + warning `terminal indisponível`. (C) cut
default (`since=None`) = t0 D2-corrigido do `build_source(...).t0`
(anchors+roi) em vez de `time_range.start` cru; `since` explicito =
inalterado. Resposta ganha `m15Source` (`csv`|`terminal`).

Progresso REAL: `extract_zones` e `build_auto_zonemap` aceitam um callback
`progress(pct, stage)` chamado nas etapas reais do calculo (inclusive o
loop interno de `detect_diagonals`); a API publica esses avancos em
`GET /api/zonemap/jobs/{jobId}` para a barra do Dashboard.

Artefatos de cada run ficam em `VisionMap/output/upload/<stem>_<ts>/`
(imagem, zonemap.json, overlay.png, meta.json).

CATEGORIZACAO (pedido do usuario 2026-12-25, opcao "inferir do nome do
arquivo"): o nome enviado e tokenizado e um timeframe da lista branca
(M1..MN1, case-insensitive) define a subpasta
`upload/<SYMBOL>/<TIMEFRAME>/<stem>_<ts>/` — symbol = token anterior com
>=3 chars e >=2 letras (ex.: `XAUUSD_M15_aula.png` -> `XAUUSD/M15/`),
timeframe sem symbol usa `Geral/`, sem match mantem o layout plano de
antes. No modo `auto`, sem match no nome da imagem a categoria vem do
proprio CSV (`XAUUSD_M15.csv`) e o timeframe default e `M15` (contrato do
modo). Toda run grava `meta.json` (mode, source, symbol, timeframe,
created, summary, timeRange, files) e a resposta inclui `category`.
"""

from __future__ import annotations

import asyncio
import base64
import json
import math
import re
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
from VisionMap.python.ref_levels import map_calibration
from VisionMap.python.touch_audit import (
    fit_x_by_bar,
    iter_touches,
    render_touch_overlay,
    write_catalog,
)
from VisionMap.python.zone_extractor import (
    extract_zones,
    imread_u,
    load_map_calibration,
    write_overlay,
)
from VisionMap.python.zone_sources import build_source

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


class TouchesRequest(BaseModel):
    zonemapPath: str | None = Field(
        default=None, description="caminho do zonemap.json de run anterior")
    jobId: str | None = Field(
        default=None, description="reusa files.zonemap do job (extract/auto)")
    m15: str | None = Field(default=None, description="CSV M15 (default: dataset/XAUUSD_M15.csv)")
    since: str | None = Field(
        default=None,
        description="recorte YYYY-MM-DD (default: time_range.start do zonemap)")
    warmup: int = Field(default=0, description="descarta toques com ancora antes desta barra")
    nLabel: int = Field(default=40, description="janela do label REJECT/BREAK/NONE (N_LABEL_BARS)")
    kinds: list[str] | None = Field(
        default=None,
        description="tipos de linha a auditar: diagonal e/ou horizontal "
                    "(default: [diagonal, horizontal])")


#: kinds aceitos em `TouchesRequest.kinds` (espelho de touch_audit.TOUCH_KINDS;
#: None -> default ["diagonal", "horizontal"]; vazio/invalido = 422).
_TOUCH_KINDS = ("diagonal", "horizontal")


def _resolve_kinds(kinds: list[str] | None) -> list[str]:
    """Normaliza `kinds` da rota: None -> ["diagonal", "horizontal"]; vazio/invalido = 422."""
    out = list(kinds) if kinds is not None else ["diagonal", "horizontal"]
    if not out:
        raise HTTPException(
            status_code=422, detail="kinds precisa ter ao menos um tipo")
    for k in out:
        if k not in _TOUCH_KINDS:
            raise HTTPException(
                status_code=422,
                detail=f"kinds invalido: {k!r} (aceitos: {list(_TOUCH_KINDS)})")
    return out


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


# Limite do stem: o path completo e UPLOAD_ROOT(~121) + categorizacao
# "<symbol>/<tf>/" (~13) + "<stem>_<16>" + 1 + "<stem>.png" = 156 + 2*len(stem);
# com 40 ficamos em ~236, folgados abaixo do MAX_PATH (260) do Windows.
# Sem o limite o smoke real do estudo 23-24/12 (nome longo com acento)
# dava FileNotFoundError -> 500 no _save_image.
_MAX_STEM = 40


def _safe_stem(name: str | None) -> str:
    """Stem ASCII seguro p/ Windows (acento/byte invalido) e com tamanho limitado."""
    stem = Path(name or "mapa").stem
    safe = "".join(c if (c.isascii() and (c.isalnum() or c in "._-")) else "_" for c in stem)
    safe = safe[:_MAX_STEM].rstrip("._-")
    return safe or "mapa"


# Categorizacao por nome do arquivo (pedido do usuario 2026-12-25, opcao 2).
_TF_TOKENS = frozenset({
    "M1", "M2", "M3", "M4", "M5", "M10", "M15", "M20", "M30", "M45",
    "H1", "H2", "H3", "H4", "H6", "H8", "D1", "D2", "W1", "W2", "MN1",
})


def _infer_category(name: str | None) -> tuple[str | None, str | None]:
    """`(symbol, timeframe)` inferidos do nome do arquivo (stem tokenizado).

    Timeframe = 1o token da lista branca (case-insensitive); symbol = token
    anterior com >=3 chars e >=2 letras. Sem timeframe = (None, None) e a
    run fica no layout plano (sem categorizacao).
    """
    if not name:
        return None, None
    tokens = [t for t in re.split(r"[^A-Za-z0-9]+", Path(name).stem) if t]
    for i, tok in enumerate(tokens):
        tf = tok.upper()
        if tf not in _TF_TOKENS:
            continue
        for prev in reversed(tokens[:i]):
            if len(prev) >= 3 and sum(c.isalpha() for c in prev) >= 2:
                return prev, tf
        return None, tf
    return None, None


def _new_run_dir(stem: str, symbol: str | None = None,
                 timeframe: str | None = None) -> Path:
    base = UPLOAD_ROOT
    if timeframe:
        # symbol/timeframe vêm de re.split = tokens alnum (path-safe)
        base = base / (symbol or "Geral") / timeframe
    run_dir = base / f"{stem}_{time.strftime('%Y%m%d-%H%M%S')}"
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
             run_dir: Path, extra: dict[str, Any] | None = None,
             *, source_name: str | None = None,
             category: dict[str, Any] | None = None) -> dict[str, Any]:
    b64 = base64.b64encode(overlay_path.read_bytes()).decode("ascii")
    files = {
        "dir": str(run_dir),
        "zonemap": str(run_dir / "zonemap.json"),
        "overlay": str(overlay_path),
        "meta": str(run_dir / "meta.json"),
    }
    summary = _summary(zm)
    category = category or {"symbol": None, "timeframe": None, "inferred": False}
    # "todas as informacoes" da run num unico arquivo de indice
    (run_dir / "meta.json").write_text(json.dumps({
        "mode": mode,
        "source": source_name,
        "symbol": category["symbol"],
        "timeframe": category["timeframe"],
        "inferred": category["inferred"],
        "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "summary": summary,
        "timeRange": summary.get("timeRange"),
        "files": files,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "ok": True,
        "mode": mode,
        "category": category,
        "summary": summary,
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


def _naive_ts(value) -> "pd.Timestamp":
    """Timestamp do JSON (Z/offset) -> naive, casando com o index das barras."""
    import pandas as pd

    ts = pd.Timestamp(value)
    return ts.tz_localize(None) if ts.tzinfo is not None else ts


def _fetch_touches_m15(date_from, date_to):
    """M15 do terminal MT5 na janela `[date_from, date_to]` (HANDOFF §12.7 B).

    Helper isolado para monkeypatch nos testes — testes NUNCA chamam
    `mt5.initialize` (fixtures usam mapas cobertos pelo CSV e nao disparam
    este caminho). Symbol XAUUSDm (precedente `fetch_m15_window`/D53);
    sem CSV fallback no provider -> falha vira warning na rota.
    """
    from VisionMap.python.live_features import Mt5BarsProvider

    return Mt5BarsProvider().m15_range("XAUUSDm", date_from, date_to)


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
def _run_extract(image_path: Path, run_dir: Path, source_name: str | None,
                 category: dict[str, Any] | None, report: Callable) -> dict[str, Any]:
    # Dispatch da calibração/ROI pelo nome ORIGINAL (req.name): o path salvo
    # passa por _safe_stem (ASCII + truncado em 40) e perde a needle do
    # mapa ("resistencia e suporte" cai depois do corte -> default 26 refs).
    ref_levels, time_anchors = load_map_calibration(source_name or image_path)
    zm = extract_zones(
        str(image_path),
        ref_levels=ref_levels,
        time_anchors=time_anchors,
        progress=report,
        map_name=source_name,
    )
    report(99, "Renderizando overlay")
    overlay_path = write_overlay(zm, imread_u(str(image_path)),
                                run_dir / "overlay.png")
    (run_dir / "zonemap.json").write_text(
        json.dumps(zm, ensure_ascii=False, indent=2), encoding="utf-8")
    return _payload("extract", zm, overlay_path, run_dir,
                    source_name=source_name, category=category)


@router.post("/extract")
async def post_extract(req: ExtractRequest,
                       wait: bool = Query(True, description="false = 202 + jobId para progresso")):
    data, stem = _decode_image(req.image, req.name)
    symbol, tf = _infer_category(req.name)
    category = {"symbol": symbol, "timeframe": tf, "inferred": tf is not None}
    run_dir = _new_run_dir(stem, symbol, tf)
    image_path = _save_image(data, run_dir, stem)
    job_id, report = _new_job("extract")
    if not wait:
        _spawn(job_id, _run_extract, report, image_path, run_dir, req.name, category)
        return JSONResponse(status_code=202,
                            content={"jobId": job_id, "mode": "extract", "status": "queued"})
    job = await asyncio.to_thread(_execute, job_id, _run_extract, report,
                                  image_path, run_dir, req.name, category)
    if job["status"] == "error":
        raise HTTPException(status_code=500, detail=f"extract falhou: {job['error']}")
    return job["result"]


# ----------------------------------------------------------------------
# POST /api/zonemap/auto — zonemap de pivots do CSV M15 + overlay na imagem
# ----------------------------------------------------------------------
def _run_auto(csv_path: Path, run_dir: Path, image_path: Path | None,
              start: str | None, end: str | None, source_name: str | None,
              category: dict[str, Any] | None, report: Callable) -> dict[str, Any]:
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
                    extra={"m15": str(csv_path)},
                    source_name=source_name, category=category)


@router.post("/auto")
async def post_auto(req: AutoRequest,
                    wait: bool = Query(True, description="false = 202 + jobId para progresso")):
    csv_path = _resolve_m15(req.m15)
    # categoria: nome da imagem; sem match, o proprio CSV (XAUUSD_M15.csv)
    symbol, tf = _infer_category(req.name)
    inferred = tf is not None
    if symbol is None:
        symbol, _ = _infer_category(csv_path.name)
    tf = tf or "M15"  # contrato do modo auto = pivots M15
    category = {"symbol": symbol, "timeframe": tf, "inferred": inferred}
    image_path = None
    run_dir = _new_run_dir(_safe_stem(req.name), symbol, tf)
    if req.image:
        data, stem = _decode_image(req.image, req.name)
        image_path = _save_image(data, run_dir, stem)
    source_name = req.name or csv_path.name
    job_id, report = _new_job("auto")
    if not wait:
        _spawn(job_id, _run_auto, report, csv_path, run_dir, image_path,
               req.start, req.end, source_name, category)
        return JSONResponse(status_code=202,
                            content={"jobId": job_id, "mode": "auto", "status": "queued"})
    job = await asyncio.to_thread(_execute, job_id, _run_auto, report, csv_path,
                                  run_dir, image_path, req.start, req.end,
                                  source_name, category)
    if job["status"] == "error":
        raise HTTPException(status_code=500, detail=f"auto_zonemap falhou: {job['error']}")
    return job["result"]


# ----------------------------------------------------------------------
# POST /api/zonemap/touches — catalogo de toques/reacoes nas linhas do mapa
# (diagonais e/ou horizontais via `kinds`; HANDOFF-TOUCHES-REACOES §3.1/§8.3
# — motor touch_audit, sem job: toques e barato ~1200 barras, resposta unica
# em asyncio.to_thread)
# ----------------------------------------------------------------------
def _resolve_touch_zonemap(req: TouchesRequest) -> Path:
    """zomemapPath direto ou reuso do `files.zonemap` de um job (400/404)."""
    if req.zonemapPath:
        p = Path(req.zonemapPath)
        if not p.is_absolute():
            p = ROOT / p
        if not p.is_file():
            raise HTTPException(status_code=404, detail=f"zonemap nao encontrado: {p}")
        return p
    if req.jobId:
        with _JOBS_LOCK:
            job = _JOBS.get(req.jobId)
        if job is None:
            raise HTTPException(status_code=404, detail=f"job nao encontrado: {req.jobId}")
        zpath = ((job.get("result") or {}).get("files") or {}).get("zonemap")
        if not zpath:
            raise HTTPException(
                status_code=400,
                detail=f"job {req.jobId} sem zonemap no result "
                       f"(status={job.get('status')})")
        p = Path(zpath)
        if not p.is_file():
            raise HTTPException(status_code=404, detail=f"zonemap do job nao encontrado: {p}")
        return p
    raise HTTPException(status_code=400, detail="informe zonemapPath ou jobId")


def _jsonable_rows(rows: list[dict]) -> list[dict]:
    """NaN (ex.: reaction_atr sem janela) -> null; JSON cru `NaN` quebra o browser."""
    out = []
    for r in rows:
        nr = {}
        for k, v in r.items():
            if isinstance(v, float) and not math.isfinite(v):
                nr[k] = None
            else:
                nr[k] = v
        out.append(nr)
    return out


def _touch_background(zm: dict, run_dir: Path):
    """Fundo do overlay de toques (ordem do handoff §8.3): source do zonemap
    se for file -> `<run_dir>/overlay.png` da run -> canvas branco image_size."""
    import numpy as np

    src = zm.get("source")
    if src:
        p = Path(src)
        if not p.is_absolute():
            p = ROOT / p
        if p.is_file():
            return imread_u(str(p))
    ov = run_dir / "overlay.png"
    if ov.is_file():
        return imread_u(str(ov))
    isz = zm.get("image_size") or {}
    w, h = int(isz.get("w", 900)), int(isz.get("h", 600))
    return np.full((h, w, 3), 255, np.uint8)


def _run_touches(zonemap_path: Path, csv_path: Path, since: str | None,
                 warmup: int, n_label: int, kinds: list[str],
                 default_csv: bool = False) -> dict[str, Any]:
    """Varre toques nas linhas de `kinds` do zonemap -> catalogo + overlay (sync).

    `default_csv=True` (req.m15 None) arma o fix B do §12.7: se o CSV nao
    cobre `time_range.end`, busca M15 fresco do terminal antes do recorte.
    """
    import cv2
    import pandas as pd

    zm = json.loads(zonemap_path.read_text(encoding="utf-8"))
    warnings: list[str] = []

    # touch_xy (fit) usa price_scale; fallback touch_xy_time usa as duas
    if not (zm.get("price_scale") and zm.get("time_scale")):
        raise HTTPException(
            status_code=422,
            detail="zonemap sem price_scale/time_scale (mapeamento x/y dos toques)")

    # ZoneMapSource.active() exige validation.passed=true -> reprovado = 0 zonas
    if (zm.get("validation") or {}).get("passed") is False:
        warnings.append(
            "zonemap reprovado (validation.passed=false) — 0 zonas ativas, 0 toques")

    tr = zm.get("time_range") or {}
    m15 = load_mt5_csv(csv_path)
    m15_source = "csv"

    # (B) CSV default nao cobre o fim do mapa -> M15 fresco do terminal
    # (§12.7): canonico acaba 20/12 e mapas 17->25/12 ficavam sem fit/toques.
    # Fetch falha/vazio -> mantem CSV + warning (comportamento antigo).
    if default_csv and tr.get("end"):
        end_ts = _naive_ts(tr["end"])
        if len(m15) == 0 or m15.index[-1] < end_ts:
            try:
                if tr.get("start"):
                    start_ts = _naive_ts(tr["start"])
                elif len(m15):
                    start_ts = m15.index[0]
                else:
                    start_ts = pd.Timestamp.now() - pd.Timedelta(days=7)
                fetched = _fetch_touches_m15(
                    start_ts - pd.Timedelta(days=2),
                    pd.Timestamp.now() + pd.Timedelta(days=1))
                if fetched is None or len(fetched) == 0:
                    raise ConnectionError("fetch M15 do terminal vazio")
                m15 = pd.concat([m15, fetched])
                m15 = m15[~m15.index.duplicated(keep="last")].sort_index()
                m15_source = "terminal"
            except Exception:  # noqa: BLE001 - qualquer falha = CSV + warning
                warnings.append(
                    "terminal indisponível - toques podem faltar")

    # (C) cut: `since` explicito = inalterado; default = t0 D2-corrigido via
    # probe build_source (anchors+roi, zone_sources:137); sem anchors cai no
    # time_range.start (comportamento antigo). Probe no frame INTEIRO (o fit
    # precisa de todas as ancoras) — 2o build so no path default (ms).
    if since:
        try:
            cut = pd.Timestamp(since)
        except (ValueError, TypeError) as exc:
            raise HTTPException(status_code=422,
                                detail=f"since invalido: {since}") from exc
        if cut.tzinfo is not None:
            cut = cut.tz_localize(None)  # convencao do repo: index naive
    else:
        cut = build_source(str(zonemap_path), m15).t0
    if cut is not None:
        m15 = m15[m15.index >= cut]
    if len(m15) == 0:
        warnings.append("janela sem barras no CSV — 0 toques")

    run_dir = zonemap_path.parent  # artefatos na run (path curto, MAX_PATH §4)
    source = build_source(str(zonemap_path), m15)
    # x do overlay por indice de barra (mesmo ancoragem do CLI main).
    # Offset indice (S3.4): JSON novo traz `time_anchors_bar_shift`; antigo
    # cai no dispatch do ref_levels (mesmo fit do CLI e do zone_sources).
    from VisionMap.python.ref_levels import map_bar_shift

    anchors = zm.get("time_anchors") or map_calibration(zm.get("source", ""))[1]
    if zm.get("time_anchors_bar_shift") is None:
        bar_shift = map_bar_shift(zm.get("source", ""))
    else:
        bar_shift = int(zm["time_anchors_bar_shift"] or 0)
    fit = fit_x_by_bar(anchors, m15.index, bar_shift=bar_shift)
    if fit is None:
        warnings.append(
            "fit indisponível → fallback de relógio (marcador pode cair fora da vela)")

    rows = iter_touches(m15, source, n_label=n_label, warmup=warmup,
                        kinds=kinds)
    catalog_path = write_catalog(rows, run_dir)

    out = render_touch_overlay(zm, _touch_background(zm, run_dir), rows, fit)
    ok, buf = cv2.imencode(".png", out)
    if not ok:
        raise HTTPException(status_code=500,
                            detail="nao foi possivel codificar o touch_overlay")
    overlay_path = run_dir / "touch_overlay.png"
    try:
        buf.tofile(str(overlay_path))
    except OSError:
        # arquivo aberto em outro programa (mesmo fallback do CLI)
        overlay_path = run_dir / "touch_overlay_NOVO.png"
        buf.tofile(str(overlay_path))

    counts = {"reject": 0, "break": 0, "none": 0, "buy": 0, "sell": 0,
              "diagonal": 0, "horizontal": 0, "total": len(rows)}
    for r in rows:
        lab = r.get("label")
        if lab in ("REJECT", "BREAK", "NONE"):
            counts[lab.lower()] += 1
        direcao = r.get("direcao")
        if direcao in ("buy", "sell"):
            counts[direcao] += 1
        zone_kind = r.get("zone_kind")
        if zone_kind in ("diagonal", "horizontal"):
            counts[zone_kind] += 1

    b64 = base64.b64encode(overlay_path.read_bytes()).decode("ascii")
    return {
        "ok": True,
        "rows": _jsonable_rows(rows),
        "counts": counts,
        "kinds": list(kinds),
        "fit": (None if fit is None else {
            "slope": fit.slope, "intercept": fit.intercept,
            "maxResid": fit.max_resid, "nAnchors": fit.n_anchors,
        }),
        "overlay": f"data:image/png;base64,{b64}",
        "warning": "; ".join(warnings) if warnings else None,
        "m15Source": m15_source,
        "files": {"zonemap": str(zonemap_path), "catalog": str(catalog_path),
                  "overlay": str(overlay_path)},
    }


@router.post("/touches")
async def post_touches(req: TouchesRequest):
    if req.nLabel < 1:
        raise HTTPException(status_code=422, detail="nLabel precisa ser >= 1")
    if req.warmup < 0:
        raise HTTPException(status_code=422, detail="warmup precisa ser >= 0")
    kinds = _resolve_kinds(req.kinds)
    zonemap_path = _resolve_touch_zonemap(req)
    csv_path = _resolve_m15(req.m15)
    # fix B (§12.7): so o CSV default dispara o fetch do terminal
    default_csv = req.m15 is None
    return await asyncio.to_thread(_run_touches, zonemap_path, csv_path,
                                   req.since, req.warmup, req.nLabel, kinds,
                                   default_csv)
