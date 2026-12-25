"""Testes do fluxo upload -> zone_extractor/auto_zonemap -> overlay (API).

Cobre o PEDIDO/PENDENTE de dica.txt:287 (CEO 2026-12-19): Dashboard
recebe imagem de grafico e gera zonemap + overlay.

Roda com TestClient SEM context manager (lifespan nao inicia — nenhum
bridge/loop e necessario para estas rotas).
"""

from __future__ import annotations

import base64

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


def _synthetic_chart_b64() -> str:
    """Grafico sintetico: fundo branco + 4 horizontais + 3 verticais."""
    img = np.full((600, 900, 3), 255, np.uint8)
    for y in (100, 250, 400, 520):
        cv2.line(img, (30, y), (870, y), (0, 160, 0), 1)
    for x in (150, 400, 700):
        cv2.line(img, (x, 20), (x, 580), (0, 140, 255), 1)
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
