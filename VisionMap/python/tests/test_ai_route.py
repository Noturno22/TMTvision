from pathlib import Path

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from api.routes import ai
from VisionMap.python.schemas import ScoreRequest


class _Booster:
    def predict(self, frame):
        return [0.8]


def test_score_request_validates(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(ai, "ARTIFACTS", tmp_path)
    monkeypatch.setattr(ai, "DEFAULT_DECISIONS", tmp_path / "zone_decisions.csv")
    monkeypatch.setattr(ai, "_load_model", lambda requested: (_Booster(), {"version": "2", "task": "binary_reject_vs_none"}, "zone_model_v2"))
    request = ScoreRequest(
        symbol="XAUUSD",
        price=2040.0,
        atr14=3.2,
        zones=[{"id": "z1", "price": 2041.5}],
    )
    response = ai.score(request)
    assert response.model_version == "2"
    assert response.approve is True
    assert response.p_reject == pytest.approx(0.8, abs=1e-6)
    assert response.decisions[0].features_hash
    decision_log = (tmp_path / "zone_decisions.csv").read_text(encoding="utf-8")
    assert "features_json" in decision_log
    assert "bars_since_touch" in decision_log
    assert "approve" in decision_log
    assert "latency_ms" in decision_log


def test_score_request_rejects_invalid_min_score():
    with pytest.raises(ValidationError):
        ScoreRequest(min_score=1.5)


def test_score_returns_503_when_model_missing(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(ai, "ARTIFACTS", tmp_path)
    monkeypatch.setattr(ai, "_MODEL_CACHE", {})
    with pytest.raises(HTTPException) as exc:
        ai.score(ScoreRequest(zones=[{"id": "z1", "price": 1.0}]))
    assert exc.value.status_code == 503
    assert exc.value.detail == "model_not_loaded"
