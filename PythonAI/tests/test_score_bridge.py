"""Testes da ponte de score por arquivos (PythonAI/api/score_bridge.py).

O Strategy Tester não executa WebRequest; o EA deixa o request em
quan5_score_req.json e o poller da API responde em quan5_score_res.json.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi import HTTPException

from api.score_bridge import REQ_NAME, RES_NAME, ScoreBridge
from VisionMap.python.schemas import ScoreResponse

MINIMAL_BODY = {
    "$schema": "visionmap.score_request.v1",
    "symbol": "XAUUSDm",
    "timeframe": "M15",
    "bar_time": "2026-12-18T12:00:00",
    "price": 2650.5,
    "atr14": 1.25,
    "model": "latest",
    "model_pin": "",
    "min_score": 0.5,
    "zones": [],
}


def _write_req(path: Path, request_id: str, body: object = MINIMAL_BODY) -> None:
    payload = {"requestId": request_id, "body": body}
    path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")


def _read_res(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _fake_ok(request) -> ScoreResponse:
    return ScoreResponse(
        symbol=request.symbol,
        timeframe=request.timeframe,
        bar_time=request.bar_time,
        model_version="zone_model_test",
        approve=True,
        pred="REJECT",
        p_reject=0.72,
        p_none=0.28,
        score_setup=0.72,
        best_score=0.72,
    )


# ----------------------------------------------------------------------
# poll_once — caminho feliz
# ----------------------------------------------------------------------
def test_poll_answers_pending_request(tmp_path: Path) -> None:
    _write_req(tmp_path / REQ_NAME, "t-1")
    bridge = ScoreBridge(files_dir=tmp_path, score_fn=_fake_ok)

    assert bridge.poll_once() is True

    res = _read_res(tmp_path / RES_NAME)
    assert res["requestId"] == "t-1"
    assert res["httpStatus"] == 200
    payload = res["payload"]
    assert payload["approve"] is True
    assert payload["p_reject"] == pytest.approx(0.72)
    assert payload["model_version"] == "zone_model_test"


def test_poll_injects_tester_provenance(tmp_path: Path) -> None:
    seen = []

    def counting(request) -> ScoreResponse:
        seen.append(request.source)
        return _fake_ok(request)

    _write_req(tmp_path / REQ_NAME, "t-src-tester")
    bridge = ScoreBridge(files_dir=tmp_path, score_fn=counting)
    assert bridge.poll_once(source="tester") is True
    assert seen == ["tester"]


def test_poll_maps_terminal_to_live_provenance(tmp_path: Path) -> None:
    seen = []

    def counting(request) -> ScoreResponse:
        seen.append(request.source)
        return _fake_ok(request)

    _write_req(tmp_path / REQ_NAME, "t-src-terminal")
    bridge = ScoreBridge(files_dir=tmp_path, score_fn=counting)
    assert bridge.poll_once(source="terminal") is True
    assert seen == ["live"]


def test_poll_without_request_returns_false(tmp_path: Path) -> None:
    bridge = ScoreBridge(files_dir=tmp_path, score_fn=_fake_ok)

    assert bridge.poll_once() is False
    assert not (tmp_path / RES_NAME).exists()


def test_poll_is_idempotent_by_request_id(tmp_path: Path) -> None:
    calls: list[object] = []

    def counting(request) -> ScoreResponse:
        calls.append(request)
        return _fake_ok(request)

    _write_req(tmp_path / REQ_NAME, "t-2")
    bridge = ScoreBridge(files_dir=tmp_path, score_fn=counting)

    assert bridge.poll_once() is True
    assert bridge.poll_once() is False  # mesma requestId não reprocessa
    assert len(calls) == 1


def test_poll_processes_new_request_id(tmp_path: Path) -> None:
    _write_req(tmp_path / REQ_NAME, "t-3")
    bridge = ScoreBridge(files_dir=tmp_path, score_fn=_fake_ok)
    assert bridge.poll_once() is True

    _write_req(tmp_path / REQ_NAME, "t-4")
    assert bridge.poll_once() is True

    res = _read_res(tmp_path / RES_NAME)
    assert res["requestId"] == "t-4"


# ----------------------------------------------------------------------
# poll_once — erros (nunca devem matar o poller)
# ----------------------------------------------------------------------
def test_poll_maps_http_exception_to_status_and_detail(tmp_path: Path) -> None:
    def raising(request) -> ScoreResponse:
        raise HTTPException(status_code=503, detail="model_not_loaded")

    _write_req(tmp_path / REQ_NAME, "t-5")
    bridge = ScoreBridge(files_dir=tmp_path, score_fn=raising)

    assert bridge.poll_once() is True

    res = _read_res(tmp_path / RES_NAME)
    assert res["requestId"] == "t-5"
    assert res["httpStatus"] == 503
    assert res["detail"] == "model_not_loaded"


def test_poll_maps_unexpected_exception_to_500(tmp_path: Path) -> None:
    def boom(request) -> ScoreResponse:
        raise RuntimeError("lightgbm sumiu")

    _write_req(tmp_path / REQ_NAME, "t-6")
    bridge = ScoreBridge(files_dir=tmp_path, score_fn=boom)

    assert bridge.poll_once() is True

    res = _read_res(tmp_path / RES_NAME)
    assert res["httpStatus"] == 500
    assert "lightgbm sumiu" in res["detail"]


def test_poll_rejects_invalid_body_with_400(tmp_path: Path) -> None:
    # extra="forbid" no ScoreRequest: campo desconhecido é rejeitado
    _write_req(tmp_path / REQ_NAME, "t-7", body={"symbol": 123, "nope": 1})
    bridge = ScoreBridge(files_dir=tmp_path, score_fn=_fake_ok)

    assert bridge.poll_once() is True

    res = _read_res(tmp_path / RES_NAME)
    assert res["requestId"] == "t-7"
    assert res["httpStatus"] == 400
    assert "bad_request" in res["detail"]


def test_poll_rejects_missing_body_with_400(tmp_path: Path) -> None:
    (tmp_path / REQ_NAME).write_text(
        json.dumps({"requestId": "t-8"}), encoding="utf-8"
    )
    bridge = ScoreBridge(files_dir=tmp_path, score_fn=_fake_ok)

    assert bridge.poll_once() is True

    res = _read_res(tmp_path / RES_NAME)
    assert res["httpStatus"] == 400


def test_poll_tolerates_malformed_request_json(tmp_path: Path) -> None:
    (tmp_path / REQ_NAME).write_text('{"requestId": "t-9", "body":', encoding="utf-8")
    bridge = ScoreBridge(files_dir=tmp_path, score_fn=_fake_ok)

    assert bridge.poll_once() is False  # EA no meio da escrita: tenta de novo
    assert not (tmp_path / RES_NAME).exists()


def test_poll_tolerates_empty_request_file(tmp_path: Path) -> None:
    (tmp_path / REQ_NAME).write_text("", encoding="utf-8")
    bridge = ScoreBridge(files_dir=tmp_path, score_fn=_fake_ok)

    assert bridge.poll_once() is False


def test_poll_ignores_request_without_id(tmp_path: Path) -> None:
    (tmp_path / REQ_NAME).write_text(
        json.dumps({"body": MINIMAL_BODY}), encoding="utf-8"
    )
    bridge = ScoreBridge(files_dir=tmp_path, score_fn=_fake_ok)

    assert bridge.poll_once() is False
    assert not (tmp_path / RES_NAME).exists()


# ----------------------------------------------------------------------
# integração leve: resposta real da rota /ai/score (modelo fake)
# ----------------------------------------------------------------------
def test_poll_uses_real_route_when_no_score_fn(tmp_path: Path,
                                               monkeypatch) -> None:
    import api.routes.ai as ai

    class _Booster:
        def predict(self, frame):
            return [0.8]

    # mesmo padrão de VisionMap/python/tests/test_ai_route.py: modelo e
    # log de decisões apontados p/ tmp — nada escreve nos artifacts reais
    monkeypatch.setattr(ai, "ARTIFACTS", tmp_path)
    monkeypatch.setattr(ai, "DEFAULT_DECISIONS", tmp_path / "zone_decisions.csv")
    monkeypatch.setattr(
        ai, "_load_model",
        lambda requested: (
            _Booster(),
            {"version": "v-test", "task": "binary_reject_vs_none"},
            "v-test",
        ),
    )
    monkeypatch.setattr(ai, "_live", None)  # força o fallback legado

    _write_req(tmp_path / REQ_NAME, "t-10")
    bridge = ScoreBridge(files_dir=tmp_path)  # score_fn=None → rota real

    assert bridge.poll_once() is True

    res = _read_res(tmp_path / RES_NAME)
    assert res["httpStatus"] == 200
    assert res["payload"]["model_version"] == "v-test"
    assert res["payload"]["approve"] is True
    assert res["payload"]["p_reject"] == pytest.approx(0.8, abs=1e-6)
