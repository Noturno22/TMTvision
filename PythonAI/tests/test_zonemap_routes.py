"""Testes do fluxo upload -> zone_extractor/auto_zonemap -> overlay (API).

Cobre o PEDIDO/PENDENTE de dica.txt:287 (CEO 2026-12-19): Dashboard
recebe imagem de grafico e gera zonemap + overlay.

Roda com TestClient SEM context manager (lifespan nao inicia — nenhum
bridge/loop e necessario para estas rotas).
"""

from __future__ import annotations

import base64
import re

import cv2
import numpy as np
import pytest

try:
    import httpx  # noqa: F401
    HAS_HTTPX = True
except Exception:  # pragma: no cover
    HAS_HTTPX = False

pytestmark = pytest.mark.skipif(not HAS_HTTPX, reason="httpx not installed in venv")


def _client():
    from fastapi.testclient import TestClient
    from api.app import app

    return TestClient(app)


def _synthetic_chart_b64(width: int = 900, height: int = 600) -> str:
    """Grafico sintetico: fundo branco + 4 horizontais + 3 verticais.

    `width`/`height` permitem simular a imagem real do estudo (1319x703)
    quando o teste precisa do ROI override sem clamp.
    """
    img = np.full((height, width, 3), 255, np.uint8)
    for y in (100, 250, 400, 520):
        yy = min(int(y * height / 600), height - 1)
        cv2.line(img, (30, yy), (width - 30, yy), (0, 160, 0), 1)
    for x in (150, 400, 700):
        xx = min(int(x * width / 900), width - 1)
        cv2.line(img, (xx, 20), (xx, height - 20), (0, 140, 255), 1)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return "data:image/png;base64," + base64.b64encode(buf.tobytes()).decode()


def test_extract_synthetic_image():
    r = _client().post(
        "/api/zonemap/extract",
        json={"image": _synthetic_chart_b64(), "name": "sintetico.png"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ok"] is True
    assert body["mode"] == "extract"
    assert body["overlay"].startswith("data:image/png;base64,")
    s = body["summary"]
    # o detector achou as linhas desenhadas (positivo do fluxo)
    assert s["horizontals"] >= 3
    assert s["verticals"] >= 2
    assert "validation" in body["zonemap"] or "horizontals" in body["zonemap"]
    # artefatos gravados no disco
    from pathlib import Path

    assert Path(body["files"]["overlay"]).is_file()
    assert Path(body["files"]["zonemap"]).is_file()


def test_extract_invalid_base64_is_400():
    r = _client().post("/api/zonemap/extract", json={"image": "@@nao-e-base64@@"})
    assert r.status_code == 400
    assert "base64" in r.json()["detail"].lower()


def test_extract_empty_image_is_400():
    r = _client().post("/api/zonemap/extract", json={"image": ""})
    assert r.status_code == 400


def test_extract_long_accented_name_does_not_500():
    """Nome longo com acento: stem truncado p/ o path caber no MAX_PATH do Windows.

    Regressao do smoke real do estudo 23-24/12: sem o limite, o dir/file em
    VisionMap/output/upload/<stem>_<ts>/ passava de 260 chars e o _save_image
    morria com FileNotFoundError -> 500.
    """
    from pathlib import Path

    r = _client().post(
        "/api/zonemap/extract",
        json={
            "image": _synthetic_chart_b64(),
            "name": "estudo de rea\u00e7\u00e3o em diagonais (vermelho) "
                    "e resistencia e suporte.png",
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ok"] is True
    run_dir = Path(body["files"]["dir"])
    assert run_dir.is_dir()
    assert re.fullmatch(r".{1,40}_\d{8}-\d{6}", run_dir.name), run_dir.name
    assert Path(body["files"]["overlay"]).is_file()


def test_auto_zonemap_from_default_csv():
    """CSV M15 default (dataset/XAUUSD_M15.csv) + janela curta + bg = overlay."""
    r = _client().post(
        "/api/zonemap/auto",
        json={
            "image": _synthetic_chart_b64(),
            "name": "fundo.png",
            "start": "2026-12-01",
            "end": "2026-12-10",
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["mode"] == "auto"
    assert body["overlay"].startswith("data:image/png;base64,")
    s = body["summary"]
    assert s["horizontals"] >= 1
    assert s["diagonals"] >= 1
    assert s["pivots"] and s["pivots"] > 0
    # janela causal respeitada
    assert s["timeRange"]["start"].startswith("2026-12-01")
    assert s["timeRange"]["end"].startswith("2026-12-10")
    assert body["m15"].endswith("XAUUSD_M15.csv")


def test_auto_without_image_still_renders():
    r = _client().post(
        "/api/zonemap/auto",
        json={"start": "2026-12-01", "end": "2026-12-03"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["overlay"].startswith("data:image/png;base64,")


def test_auto_missing_csv_is_404():
    r = _client().post(
        "/api/zonemap/auto", json={"m15": "dataset/nao-existe.csv"}
    )
    assert r.status_code == 404


def test_auto_non_csv_is_400():
    r = _client().post("/api/zonemap/auto", json={"m15": "README.md"})
    assert r.status_code == 400


def _wait_job(client, job_id: str, max_polls: int = 300) -> dict:
    import time

    for _ in range(max_polls):
        r = client.get(f"/api/zonemap/jobs/{job_id}")
        assert r.status_code == 200, r.text
        job = r.json()
        if job["status"] in ("done", "error"):
            return job
        time.sleep(0.05)
    raise AssertionError(f"job {job_id} nao concluiu")


def test_extract_async_reports_real_progress():
    """wait=false -> 202 + jobId; fases reais do extrator no /jobs/{id}."""
    client = _client()
    r = client.post(
        "/api/zonemap/extract?wait=false",
        json={"image": _synthetic_chart_b64(), "name": "prog_extract.png"},
    )
    assert r.status_code == 202, r.text
    job_id = r.json()["jobId"]
    assert r.json()["mode"] == "extract"
    job = _wait_job(client, job_id)
    assert job["status"] == "done", job
    assert job["pct"] == 100
    assert job["elapsedSec"] >= 0
    stages = [s["stage"] for s in job["steps"]]
    assert "Carregando imagem" in stages
    assert "Linhas horizontais" in stages
    assert any("Detectando diagonais" in s for s in stages)
    assert "Renderizando overlay" in stages
    assert "Concluído" in stages
    pcts = [s["pct"] for s in job["steps"]]
    assert pcts == sorted(pcts)
    assert job["result"]["overlay"].startswith("data:image/png;base64,")


def test_auto_async_reports_real_progress():
    client = _client()
    r = client.post(
        "/api/zonemap/auto?wait=false",
        json={"start": "2026-12-01", "end": "2026-12-10", "name": "prog_auto.png"},
    )
    assert r.status_code == 202, r.text
    job_id = r.json()["jobId"]
    job = _wait_job(client, job_id)
    assert job["status"] == "done", job
    stages = [s["stage"] for s in job["steps"]]
    assert "Carregando CSV M15" in stages
    assert any("ATR14 e pivots" in s for s in stages)
    assert any("Horizontais" in s for s in stages)
    assert any("Diagonais" in s for s in stages)
    assert "Renderizando overlay" in stages
    assert job["result"]["summary"]["diagonals"] >= 1
    assert job["result"]["overlay"].startswith("data:image/png;base64,")


def test_job_unknown_is_404():
    assert _client().get("/api/zonemap/jobs/inexistente").status_code == 404


def test_list_jobs_includes_finished():
    client = _client()
    r = client.post(
        "/api/zonemap/extract?wait=false",
        json={"image": _synthetic_chart_b64(), "name": "lista.png"},
    )
    assert r.status_code == 202
    job = _wait_job(client, r.json()["jobId"])
    jobs = client.get("/api/zonemap/jobs").json()["jobs"]
    assert any(j["jobId"] == job["jobId"] and j["status"] == "done" for j in jobs)


# ----------------------------------------------------------------------
# Categorizacao por nome do arquivo (pedido do usuario 2026-12-25)
# ----------------------------------------------------------------------
def _infer(name):
    from api.routes.zonemap import _infer_category

    return _infer_category(name)


def test_infer_category_from_filename():
    assert _infer("XAUUSD_M15_aula.png") == ("XAUUSD", "M15")
    assert _infer("1. XUUSD h1 - O melhor exemplo.png") == ("XUUSD", "H1")
    assert _infer("eurusd_m5_mapa.png") == ("eurusd", "M5")
    # timeframe sem symbol anterior (TF no inicio) -> pasta Geral
    assert _infer("h4_aula.png") == (None, "H4")
    # qualquer palavra antes do TF vira o "symbol" da pasta (regra simples)
    assert _infer("aula_h4.png") == ("aula", "H4")
    # sem timeframe -> sem categorizacao (layout plano de antes)
    assert _infer("fundo.png") == (None, None)
    assert _infer("estudo de reação em diagonais (vermelho).png") == (None, None)
    assert _infer(None) == (None, None)


def test_extract_categorized_by_filename():
    """`XAUUSD_M15_aula.png` -> upload/XAUUSD/M15/<run>/ + meta.json."""
    from pathlib import Path

    r = _client().post(
        "/api/zonemap/extract",
        json={"image": _synthetic_chart_b64(), "name": "XAUUSD_M15_aula.png"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["category"] == {
        "symbol": "XAUUSD", "timeframe": "M15", "inferred": True,
    }
    run_dir = Path(body["files"]["dir"])
    assert run_dir.is_dir()
    assert run_dir.parent.name == "M15"
    assert run_dir.parent.parent.name == "XAUUSD"
    # meta.json = todas as informacoes da run
    import json

    meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    assert meta["mode"] == "extract"
    assert meta["source"] == "XAUUSD_M15_aula.png"
    assert meta["symbol"] == "XAUUSD" and meta["timeframe"] == "M15"
    assert meta["summary"]["horizontals"] >= 3
    assert meta["timeRange"] == meta["summary"]["timeRange"]
    assert meta["files"]["overlay"] == body["files"]["overlay"]
    assert Path(body["files"]["meta"]).is_file()


def test_extract_without_timeframe_stays_flat():
    """Sem timeframe no nome: layout plano antigo + meta.json igualmente."""
    from pathlib import Path

    from api.routes.zonemap import UPLOAD_ROOT

    r = _client().post(
        "/api/zonemap/extract",
        json={"image": _synthetic_chart_b64(), "name": "fundo.png"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["category"] == {
        "symbol": None, "timeframe": None, "inferred": False,
    }
    run_dir = Path(body["files"]["dir"])
    assert run_dir.parent == UPLOAD_ROOT
    assert Path(body["files"]["meta"]).is_file()


def test_extract_dispatch_calibration_by_original_name():
    """Calibração/ROI despachados pelo nome ORIGINAL da upload.

    Regressão Parte 2 (2026-12-25): `_run_extract` usava o path salvo
    (`_safe_stem` ASCII + truncado em 40 chars) e perdia a needle
    "resistencia e suporte" (cai depois do corte) -> default 26 refs e
    sem ROI override (detect cortava o eixo em x1=1073). O nome original
    tem a needle inteira; o ROI override (0,0,1264,675) viaja em
    `extract_zones(map_name=...)`.
    """
    r = _client().post(
        "/api/zonemap/extract",
        json={
            # dimensoes reais do estudo (1319x703): ROI override
            # (0,0,1264,675) cabe sem clamp e a assertiva o distingue
            # do detect_chart_roi do array inteiro
            "image": _synthetic_chart_b64(width=1319, height=703),
            "name": "estudo de rea\u00e7\u00e3o em diagonais (vermelho) "
                    "e resistencia e suporte.png",
        },
    )
    assert r.status_code == 200, r.text
    z = r.json()["zonemap"]
    assert z["validation"]["ref_levels_total"] == 11
    assert (z["roi"]["x0"], z["roi"]["y0"], z["roi"]["x1"], z["roi"]["y1"]) == (0, 0, 1264, 675)


def test_auto_category_defaults_to_csv_name():
    """auto sem TF no nome da imagem: symbol+M15 do proprio CSV (XAUUSD_M15.csv)."""
    from pathlib import Path

    r = _client().post(
        "/api/zonemap/auto",
        json={"start": "2026-12-01", "end": "2026-12-03", "name": "fundo.png"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["category"] == {
        "symbol": "XAUUSD", "timeframe": "M15", "inferred": False,
    }
    run_dir = Path(body["files"]["dir"])
    assert run_dir.parent.name == "M15"
    assert run_dir.parent.parent.name == "XAUUSD"


# ----------------------------------------------------------------------
# POST /api/zonemap/touches — toques/reacoes nas diagonais
# (HANDOFF-TOUCHES-REACOES §8.4)
# ----------------------------------------------------------------------
def _auto_zonemap_path(client, start="2026-12-01", end="2026-12-10") -> str:
    """Roda um extract/auto de fixture e devolve o zonemapPath da run."""
    r = client.post(
        "/api/zonemap/auto",
        json={"start": start, "end": end, "name": "fundo.png"},
    )
    assert r.status_code == 200, r.text
    return r.json()["files"]["zonemap"]


def test_touches_from_auto_zonemap():
    """positivo: zonemapPath de run auto -> 200 + overlay + contagens coerentes."""
    from pathlib import Path

    client = _client()
    zpath = _auto_zonemap_path(client)
    t = client.post("/api/zonemap/touches", json={"zonemapPath": zpath})
    assert t.status_code == 200, t.text
    body = t.json()
    assert body["ok"] is True
    assert body["overlay"].startswith("data:image/png;base64,")
    c = body["counts"]
    # labels somam o total; direcao buy+sell nunca passa do total
    assert c["total"] == len(body["rows"])
    assert c["reject"] + c["break"] + c["none"] == c["total"]
    assert c["buy"] + c["sell"] <= c["total"]
    # default = diagonal + horizontal (Dashboard mostra ambos)
    assert body["kinds"] == ["diagonal", "horizontal"]
    assert c["diagonal"] + c["horizontal"] == c["total"]
    assert body["warning"] is None or isinstance(body["warning"], str)
    assert body["fit"] is None or set(body["fit"]) == {
        "slope", "intercept", "maxResid", "nAnchors"}
    assert body["files"]["zonemap"] == zpath
    assert Path(body["files"]["catalog"]).is_file()
    assert Path(body["files"]["overlay"]).is_file()
    # rows serializaveis: NaN do reaction_atr vira null, nunca "NaN" cru
    # (virgula/espaco/colon nao existem no alfabeto base64 -> s�� pode ser JSON)
    assert ": NaN" not in t.text


def test_touches_reuses_job_result():
    """jobId de run auto (wait=false) -> files.zonemap reusado, 200."""
    client = _client()
    r = client.post(
        "/api/zonemap/auto?wait=false",
        json={"start": "2026-12-01", "end": "2026-12-05", "name": "fundo.png"},
    )
    assert r.status_code == 202, r.text
    job = _wait_job(client, r.json()["jobId"])
    assert job["status"] == "done", job
    t = client.post("/api/zonemap/touches", json={"jobId": job["jobId"]})
    assert t.status_code == 200, t.text
    assert t.json()["ok"] is True


def test_touches_window_outside_csv_is_200_with_warning():
    """negativo: since alem do fim do CSV -> 200 + rows=[] + warning (nao erro)."""
    client = _client()
    zpath = _auto_zonemap_path(client, start="2026-12-01", end="2026-12-03")
    t = client.post(
        "/api/zonemap/touches",
        json={"zonemapPath": zpath, "since": "2030-01-01"},
    )
    assert t.status_code == 200, t.text
    body = t.json()
    assert body["rows"] == []
    assert body["counts"] == {"reject": 0, "break": 0, "none": 0,
                              "buy": 0, "sell": 0, "diagonal": 0,
                              "horizontal": 0, "total": 0}
    assert body["warning"] and "sem barras" in body["warning"]


def test_touches_kinds_ambos_ecoa_e_soma_counts():
    """POSITIVO: kinds=[diagonal, horizontal] -> ecoado + counts por kind somam."""
    client = _client()
    zpath = _auto_zonemap_path(client)
    t = client.post(
        "/api/zonemap/touches",
        json={"zonemapPath": zpath, "kinds": ["diagonal", "horizontal"]},
    )
    assert t.status_code == 200, t.text
    body = t.json()
    assert body["kinds"] == ["diagonal", "horizontal"]
    c = body["counts"]
    assert c["diagonal"] + c["horizontal"] == c["total"] == len(body["rows"])
    # cada row pertence a um kind pedido e o count bate com as rows
    assert all(r["zone_kind"] in ("diagonal", "horizontal") for r in body["rows"])
    assert c["diagonal"] == sum(1 for r in body["rows"]
                                if r["zone_kind"] == "diagonal")
    assert c["horizontal"] == sum(1 for r in body["rows"]
                                  if r["zone_kind"] == "horizontal")
    assert c["horizontal"] >= 1  # mapa auto tem horizontais na janela


def test_touches_kinds_invalido_e_422():
    client = _client()
    zpath = _auto_zonemap_path(client)
    t = client.post(
        "/api/zonemap/touches",
        json={"zonemapPath": zpath, "kinds": ["foo"]},
    )
    assert t.status_code == 422
    assert "kinds" in t.json()["detail"]


def test_touches_kinds_vazio_e_422():
    client = _client()
    zpath = _auto_zonemap_path(client)
    t = client.post(
        "/api/zonemap/touches",
        json={"zonemapPath": zpath, "kinds": []},
    )
    assert t.status_code == 422


def test_touches_missing_zonemap_is_404():
    t = _client().post(
        "/api/zonemap/touches",
        json={"zonemapPath": "VisionMap/output/upload/nao-existe/zonemap.json"},
    )
    assert t.status_code == 404


def test_touches_unknown_job_is_404():
    t = _client().post("/api/zonemap/touches", json={"jobId": "nao-existe"})
    assert t.status_code == 404


def test_touches_without_source_is_400():
    t = _client().post("/api/zonemap/touches", json={})
    assert t.status_code == 400
    assert "zonemapPath" in t.json()["detail"]


# ----------------------------------------------------------------------
# Fix B+C do §12.7 (27/12 — «nenhum toque visível» no Dashboard):
# (B) CSV default nao cobre time_range.end -> fetch do terminal;
# (C) cut default = t0 D2-corrigido (anchors+roi), nao start cru.
# ----------------------------------------------------------------------
def _push_map_end_beyond_csv(zpath: str, end: str = "2026-12-25T00:00:00Z") -> None:
    """Empurra `time_range.end` alem do CSV canonico (acaba 20/12 23:00)."""
    import json
    from pathlib import Path

    p = Path(zpath)
    zm = json.loads(p.read_text(encoding="utf-8"))
    zm["time_range"]["end"] = end
    p.write_text(json.dumps(zm), encoding="utf-8")


def test_touches_default_csv_gap_fetches_terminal(monkeypatch):
    """B positivo: gap do CSV -> `_fetch_touches_m15` chamado + toques."""
    from pathlib import Path

    from api.routes import zonemap as zmod

    client = _client()
    zpath = _auto_zonemap_path(client, start="2026-12-18", end="2026-12-25")
    _push_map_end_beyond_csv(zpath)

    calls = []

    def fake_fetch(date_from, date_to):
        calls.append((date_from, date_to))
        from VisionMap.python.market_data import load_mt5_csv

        df = load_mt5_csv(zmod.DEFAULT_M15)
        return df[(df.index >= "2026-12-17") & (df.index <= "2026-12-25")]

    monkeypatch.setattr(zmod, "_fetch_touches_m15", fake_fetch)
    t = client.post(
        "/api/zonemap/touches",
        json={"zonemapPath": zpath, "kinds": ["diagonal", "horizontal"]},
    )
    assert t.status_code == 200, t.text
    body = t.json()
    assert len(calls) == 1, f"fetch deveria ser chamado 1x, chamou {len(calls)}"
    assert body["m15Source"] == "terminal"
    assert body["counts"]["total"] > 0
    assert "terminal indispon" not in (body["warning"] or "")
    assert Path(body["files"]["catalog"]).is_file()


def test_touches_fetch_fails_falls_back_to_csv_with_warning(monkeypatch):
    """B negativo: fetch falha -> CSV + warning de cobertura (antigo intacto)."""
    from api.routes import zonemap as zmod

    client = _client()
    zpath = _auto_zonemap_path(client, start="2026-12-18", end="2026-12-25")
    _push_map_end_beyond_csv(zpath)

    def boom(date_from, date_to):
        raise ConnectionError("MT5 init falhou")

    monkeypatch.setattr(zmod, "_fetch_touches_m15", boom)
    t = client.post("/api/zonemap/touches", json={"zonemapPath": zpath})
    assert t.status_code == 200, t.text
    body = t.json()
    assert body["m15Source"] == "csv"
    assert body["warning"] and "terminal indispon" in body["warning"]
    # comportamento antigo preservado: resposta estrutural valida
    assert body["counts"]["total"] == len(body["rows"])


def test_touches_default_cut_uses_d2_corrected_t0():
    """C: since=None -> cut = t0 dos anchors+roi; since explicito inalterado."""
    from pathlib import Path

    from VisionMap.python.market_data import load_mt5_csv
    from api.routes.zonemap import DEFAULT_M15

    client = _client()
    zpath = _auto_zonemap_path(client, start="2026-12-01", end="2026-12-10")
    p = Path(zpath)
    import json

    zm = json.loads(p.read_text(encoding="utf-8"))
    # start "errado" (bem depois do conteudo) = cut antigo daria 0 barras
    zm["time_range"]["start"] = "2030-01-01T00:00:00Z"
    # anchors: x=1 -> 1a barra da janela, x=1245 -> ultima (roi.x0=1)
    m15 = load_mt5_csv(DEFAULT_M15)
    win = m15[(m15.index >= "2026-12-01") & (m15.index < "2026-12-10")]
    assert len(win) >= 2
    zm["time_anchors"] = [
        [1, win.index[0].isoformat()],
        [1245, win.index[-1].isoformat()],
    ]
    zm["time_anchors_bar_shift"] = 0
    p.write_text(json.dumps(zm), encoding="utf-8")

    t = client.post(
        "/api/zonemap/touches",
        json={"zonemapPath": zpath, "kinds": ["diagonal", "horizontal"]},
    )
    assert t.status_code == 200, t.text
    body = t.json()
    # cut corrigido: NAO caiu no 2030 (daria "sem barras" + rows=[])
    assert not (body["warning"] and "sem barras" in body["warning"])
    assert body["counts"]["total"] > 0

    # since explicito continua mandando (inalterado pelo fix C)
    t2 = client.post(
        "/api/zonemap/touches",
        json={"zonemapPath": zpath, "since": "2030-01-01",
              "kinds": ["diagonal", "horizontal"]},
    )
    assert t2.status_code == 200, t2.text
    b2 = t2.json()
    assert b2["rows"] == []
    assert b2["warning"] and "sem barras" in b2["warning"]


def test_touches_explicit_m15_never_fetches(monkeypatch):
    """m15 explicito = default_csv False -> fetch do terminal nunca dispara."""
    from api.routes import zonemap as zmod

    def boom(date_from, date_to):
        raise AssertionError("fetch nao deve ser chamado com m15 explicito")

    monkeypatch.setattr(zmod, "_fetch_touches_m15", boom)
    client = _client()
    zpath = _auto_zonemap_path(client, start="2026-12-18", end="2026-12-25")
    _push_map_end_beyond_csv(zpath)  # gap existiria, mas m15 explicito
    t = client.post(
        "/api/zonemap/touches",
        json={"zonemapPath": zpath, "m15": "dataset/XAUUSD_M15.csv"},
    )
    assert t.status_code == 200, t.text
    assert t.json()["m15Source"] == "csv"
