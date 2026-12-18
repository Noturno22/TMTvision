from pathlib import Path
import csv
import io
import json

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from api.routes import ai
from VisionMap.python.feature_builder import FEATURE_COLUMNS
from VisionMap.python.schemas import ScoreRequest


class _Booster:
    def predict(self, frame):
        return [0.8]


@pytest.fixture(autouse=True)
def _no_live(monkeypatch):
    monkeypatch.setattr(ai, "_live", None)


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


def test_bar_time_accepts_mql_timesToString():
    req = ScoreRequest(bar_time="2026.12.17 20:40:00")
    assert req.bar_time is not None
    assert req.bar_time.year == 2026
    assert req.bar_time.hour == 20
    req2 = ScoreRequest(bar_time="2026-12-17T20:40:00")
    assert req2.bar_time == req.bar_time


class _StubLive:
    """Serviço vivo fake: uma zona do mapa com features reais não-zero."""

    def __init__(self, rows):
        self._rows = rows
        self.calls = []

    def score_rows(self, **kwargs):
        self.calls.append(kwargs)
        return self._rows

    def prewarm(self, symbol="XAUUSDm"):
        return True


def _live_row(zone_id="H0", bars_since=7):
    feats = {c: 0.0 for c in FEATURE_COLUMNS}
    feats.update({
        "bars_since_touch": float(bars_since),
        "touch_count_200": 3.0,
        "touch_count_50": 1.0,
        "confluence_count": 2.0,
        "diagonal_nearby": 1.0,
        "dist_atr": 0.4,
        "session": "london",
        "hour": 10.0,
        "atr14": 5.0,
    })
    return {
        "zone_id": zone_id,
        "zone_kind": "horizontal",
        "zone_price": 2040.0,
        "bar_index": 100,
        "features": feats,
    }


def test_score_uses_live_features_when_available(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(ai, "ARTIFACTS", tmp_path)
    monkeypatch.setattr(ai, "DEFAULT_DECISIONS", tmp_path / "zone_decisions.csv")
    monkeypatch.setattr(ai, "_load_model",
                        lambda requested: (_Booster(), {"version": "2"}, "zone_model_v2"))
    stub = _StubLive([_live_row()])
    monkeypatch.setattr(ai, "_live", stub)

    # EA novo: zones vazio + price snapshot
    request = ScoreRequest(symbol="XAUUSDm", price=2041.0, atr14=5.0,
                           bar_time="2026.12.17 20:40:00")
    response = ai.score(request)

    assert stub.calls, "serviço vivo não foi chamado"
    assert stub.calls[0]["symbol"] == "XAUUSDm"
    assert response.decisions[0].zone_id == "H0"
    decision_log = (tmp_path / "zone_decisions.csv").read_text(encoding="utf-8")
    # features do mapa, não defaults zerados (JSON embarcado no CSV → parse)
    logged = list(csv.DictReader(io.StringIO(decision_log)))
    assert logged, "decision log vazio"
    feats = json.loads(logged[-1]["features_json"])
    assert feats["bars_since_touch"] == 7.0
    assert feats["touch_count_200"] == 3.0
    assert feats["confluence_count"] == 2.0


def test_score_empty_live_map_returns_no_approve(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(ai, "ARTIFACTS", tmp_path)
    monkeypatch.setattr(ai, "DEFAULT_DECISIONS", tmp_path / "zone_decisions.csv")
    monkeypatch.setattr(ai, "_load_model",
                        lambda requested: (_Booster(), {"version": "2"}, "zone_model_v2"))
    monkeypatch.setattr(ai, "_live", _StubLive([]))

    response = ai.score(ScoreRequest(price=2040.0, atr14=5.0))
    assert response.decisions == []
    assert response.approve is False
    assert response.best_score == 0.0
    assert response.global_approve is False


def test_score_falls_back_when_live_unavailable(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(ai, "ARTIFACTS", tmp_path)
    monkeypatch.setattr(ai, "DEFAULT_DECISIONS", tmp_path / "zone_decisions.csv")
    monkeypatch.setattr(ai, "_load_model",
                        lambda requested: (_Booster(), {"version": "2"}, "zone_model_v2"))

    class _NoneLive:
        def score_rows(self, **kw):
            return None

        def prewarm(self, symbol=""):
            return False

    monkeypatch.setattr(ai, "_live", _NoneLive())
    response = ai.score(ScoreRequest(
        price=2040.0, atr14=3.0, zones=[{"id": "z1", "price": 2041.0}],
    ))
    assert response.decisions
    assert response.decisions[0].zone_id == "z1"
    assert response.approve is True


_R1_PAYLOAD = {
    "side": "buy", "direction": 1, "entry": 2041.0, "sl": 2038.5,
    "tp": 2046.0, "rr": 2.0, "level": 2040.0, "zone_id": "H0",
    "source": "zonemap", "entry_bar": 42,
}


class _SignalLive(_StubLive):
    """Servico vivo que tambem expoe o gerador R1 (Fase 3)."""

    def __init__(self, rows, payload):
        super().__init__(rows)
        self._payload = payload
        self.signal_calls = []

    def r1_signal(self, **kwargs):
        self.signal_calls.append(kwargs)
        return self._payload


def test_score_includes_signal_from_live_service(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(ai, "ARTIFACTS", tmp_path)
    monkeypatch.setattr(ai, "DEFAULT_DECISIONS", tmp_path / "zone_decisions.csv")
    monkeypatch.setattr(ai, "_load_model",
                        lambda requested: (_Booster(), {"version": "2"}, "zone_model_v2"))
    stub = _SignalLive([_live_row()], dict(_R1_PAYLOAD))
    monkeypatch.setattr(ai, "_live", stub)

    response = ai.score(ScoreRequest(symbol="XAUUSDm", price=2041.0,
                                     atr14=5.0,
                                     bar_time="2026.12.17 20:40:00"))

    assert stub.signal_calls, "gerador R1 não foi chamado"
    assert stub.signal_calls[0]["symbol"] == "XAUUSDm"
    assert response.signal is not None
    assert response.signal.side == "buy"
    assert response.signal.zone_id == "H0"
    assert response.signal.tp > response.signal.entry > response.signal.sl
    # gate continua independente do gerador
    assert response.approve is True


def test_score_signal_none_when_no_setup(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(ai, "ARTIFACTS", tmp_path)
    monkeypatch.setattr(ai, "DEFAULT_DECISIONS", tmp_path / "zone_decisions.csv")
    monkeypatch.setattr(ai, "_load_model",
                        lambda requested: (_Booster(), {"version": "2"}, "zone_model_v2"))
    monkeypatch.setattr(ai, "_live", _SignalLive([_live_row()], None))

    response = ai.score(ScoreRequest(price=2041.0, atr14=5.0))
    assert response.signal is None
    assert response.approve is True


def test_score_signal_none_when_live_has_no_r1_method(monkeypatch,
                                                      tmp_path: Path):
    monkeypatch.setattr(ai, "ARTIFACTS", tmp_path)
    monkeypatch.setattr(ai, "DEFAULT_DECISIONS", tmp_path / "zone_decisions.csv")
    monkeypatch.setattr(ai, "_load_model",
                        lambda requested: (_Booster(), {"version": "2"}, "zone_model_v2"))
    monkeypatch.setattr(ai, "_live", _StubLive([_live_row()]))

    response = ai.score(ScoreRequest(price=2041.0, atr14=5.0))
    assert response.signal is None


def test_score_signal_survives_live_failure(monkeypatch, tmp_path: Path):
    """Exceção no serviço vivo vira signal=None (gate segue funcionando)."""
    monkeypatch.setattr(ai, "ARTIFACTS", tmp_path)
    monkeypatch.setattr(ai, "DEFAULT_DECISIONS", tmp_path / "zone_decisions.csv")
    monkeypatch.setattr(ai, "_load_model",
                        lambda requested: (_Booster(), {"version": "2"}, "zone_model_v2"))

    class _BoomLive(_StubLive):
        def r1_signal(self, **kw):
            raise RuntimeError("mapa corrompido")

    monkeypatch.setattr(ai, "_live", _BoomLive([_live_row()]))
    response = ai.score(ScoreRequest(price=2041.0, atr14=5.0))
    assert response.signal is None
    assert response.approve is True
