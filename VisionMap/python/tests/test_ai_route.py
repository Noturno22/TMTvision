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


def test_score_routes_tester_decisions_to_separate_csv(monkeypatch,
                                                       tmp_path: Path):
    monkeypatch.setattr(ai, "ARTIFACTS", tmp_path)
    monkeypatch.setattr(ai, "DEFAULT_DECISIONS", tmp_path / "zone_decisions.csv")
    monkeypatch.setattr(ai, "_load_model", lambda requested: (
        _Booster(), {"version": "2", "task": "binary_reject_vs_none"},
        "zone_model_v2",
    ))
    request = ScoreRequest(
        symbol="XAUUSD", price=2040.0, atr14=3.2,
        zones=[{"id": "z1", "price": 2041.5}], source="tester",
    )
    response = ai.score(request)
    assert response.approve is True
    assert not (tmp_path / "zone_decisions.csv").exists()
    tester_log = (tmp_path / "zone_decisions_tester.csv").read_text(
        encoding="utf-8"
    )
    assert "tester" in tester_log
    assert "features_json" in tester_log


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


def test_score_normalizes_xauusdc_before_fetch_and_log(monkeypatch,
                                                       tmp_path: Path):
    """XAUUSDc nunca mais (§8.14): symbol canônico na ENTRADA do score."""
    monkeypatch.setattr(ai, "ARTIFACTS", tmp_path)
    monkeypatch.setattr(ai, "DEFAULT_DECISIONS", tmp_path / "zone_decisions.csv")
    monkeypatch.setattr(ai, "_load_model",
                        lambda requested: (_Booster(), {"version": "2"}, "zone_model_v2"))
    stub = _StubLive([_live_row()])
    monkeypatch.setattr(ai, "_live", stub)

    response = ai.score(ScoreRequest(symbol="XAUUSDc", price=2041.0,
                                     atr14=5.0,
                                     bar_time="2026.12.17 20:40:00"))

    assert stub.calls, "serviço vivo não foi chamado"
    assert stub.calls[0]["symbol"] == "XAUUSDm"
    assert response.model_version == "2"
    decision_log = (tmp_path / "zone_decisions.csv").read_text(encoding="utf-8")
    assert "XAUUSDc" not in decision_log
    logged = list(csv.DictReader(io.StringIO(decision_log)))
    assert logged and logged[-1]["symbol"] == "XAUUSDm"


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
    assert stub.signal_calls[0]["min_risk_usd"] == 6.0
    assert response.signal is not None
    assert response.signal.side == "buy"
    assert response.signal.zone_id == "H0"
    assert response.signal.tp > response.signal.entry > response.signal.sl
    # D35: gate decide pela zona do sinal (H0 = decisions[0] aqui)
    assert response.approve is True


def test_score_promoted_min_risk_only_for_xauusd(monkeypatch, tmp_path: Path):
    """D51: piso causal 6 USD no vivo so para XAUUSD; EURUSD segue off."""
    monkeypatch.setattr(ai, "ARTIFACTS", tmp_path)
    monkeypatch.setattr(ai, "DEFAULT_DECISIONS", tmp_path / "zone_decisions.csv")
    monkeypatch.setattr(ai, "_load_model",
                        lambda requested: (_Booster(), {"version": "2"}, "zone_model_v2"))
    stub = _SignalLive([_live_row()], dict(_R1_PAYLOAD))
    monkeypatch.setattr(ai, "_live", stub)

    ai.score(ScoreRequest(symbol="EURUSDm", price=1.08, atr14=0.002,
                          bar_time="2026.12.17 20:40:00"))
    assert stub.signal_calls[0]["min_risk_usd"] == 0.0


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


# --------------------------------------------------- D35 (gate = zona R1)

class _SeqBooster:
    """predict devolve os scores na ordem das chamadas (1 por zona)."""

    def __init__(self, scores):
        self._scores = list(scores)

    def predict(self, frame):
        return [self._scores.pop(0) if self._scores else 0.0]


def _gate_env(monkeypatch, tmp_path, rows, payload, scores):
    monkeypatch.setattr(ai, "ARTIFACTS", tmp_path)
    monkeypatch.setattr(ai, "DEFAULT_DECISIONS", tmp_path / "zone_decisions.csv")
    monkeypatch.setattr(ai, "_load_model",
                        lambda requested: (_SeqBooster(scores),
                                           {"version": "2"}, "zone_model_v2"))
    stub = _SignalLive(rows, payload)
    monkeypatch.setattr(ai, "_live", stub)
    return stub


def test_d35_gate_uses_signal_zone_not_first_map_zone(monkeypatch,
                                                      tmp_path: Path):
    """Sinal na H1 (2ª zona): approve sai da H1, não de decisions[0]=H0."""
    rows = [_live_row("H0"), _live_row("H1")]
    payload = dict(_R1_PAYLOAD, zone_id="H1")
    _gate_env(monkeypatch, tmp_path, rows, payload, scores=[0.2, 0.9])

    response = ai.score(ScoreRequest(symbol="XAUUSDm", price=2041.0,
                                     atr14=5.0,
                                     bar_time="2026.12.17 20:40:00"))
    assert [d.zone_id for d in response.decisions] == ["H0", "H1"]
    assert response.decisions[0].approve is False   # H0 reprovada
    assert response.approve is True                 # H1 (zona do sinal) passa
    assert response.p_reject == pytest.approx(0.9, abs=1e-6)  # score da H1


def test_d35_gate_rejects_when_signal_zone_fails(monkeypatch,
                                                 tmp_path: Path):
    """Sinal na H1 reprovada => approve False mesmo com H0 aprovada."""
    rows = [_live_row("H0"), _live_row("H1")]
    payload = dict(_R1_PAYLOAD, zone_id="H1")
    _gate_env(monkeypatch, tmp_path, rows, payload, scores=[0.9, 0.2])

    response = ai.score(ScoreRequest(symbol="XAUUSDm", price=2041.0,
                                     atr14=5.0,
                                     bar_time="2026.12.17 20:40:00"))
    assert response.decisions[0].approve is True    # H0 passaria...
    assert response.approve is False                # ...mas o gate é a H1
    assert response.global_approve is True          # audit: alguma passou


def test_d35_no_signal_falls_back_to_global_approve(monkeypatch,
                                                    tmp_path: Path):
    """Sem sinal: approve = global_approve (qualquer zona), não decisions[0]."""
    rows = [_live_row("H0"), _live_row("H1")]
    _gate_env(monkeypatch, tmp_path, rows, None, scores=[0.2, 0.9])

    response = ai.score(ScoreRequest(symbol="XAUUSDm", price=2041.0,
                                     atr14=5.0,
                                     bar_time="2026.12.17 20:40:00"))
    assert response.signal is None
    assert response.decisions[0].approve is False   # H0 reprovada
    assert response.approve is True                 # H1 passou -> global
    assert response.global_approve is True


def test_d35_signal_zone_missing_falls_back_to_global(monkeypatch,
                                                      tmp_path: Path):
    """Sinal numa zona fora das decisões => fallback global_approve."""
    rows = [_live_row("H0")]
    payload = dict(_R1_PAYLOAD, zone_id="H9")
    _gate_env(monkeypatch, tmp_path, rows, payload, scores=[0.2])

    response = ai.score(ScoreRequest(symbol="XAUUSDm", price=2041.0,
                                     atr14=5.0,
                                     bar_time="2026.12.17 20:40:00"))
    assert response.signal is not None
    assert response.signal.zone_id == "H9"
    assert response.approve is False                # só H0, reprovada
    assert response.global_approve is False


# ---------------------------------------------------------------- guard (A6)

def _guard_rows(path: Path, rows: list[dict]) -> Path:
    from VisionMap.python.scoreboard import DECISION_FIELDS
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(DECISION_FIELDS))
        writer.writeheader()
        for base in rows:
            row = {field: "" for field in DECISION_FIELDS}
            row.update({
                "timestamp": "2026-12-19T00:00:00+00:00",
                "symbol": "XAUUSD", "timeframe": "M15", "zone_id": "H1",
                "zone_kind": "horizontal", "zone_price": "100.0",
                "model_version": "2", "features_hash": "h",
                "features_json": "{}", "pred_reject": "0.7",
                "pred_none": "0.3", "score_setup": "0.7", "approve": "True",
                "action": "REJECT",
            })
            row.update(base)
            writer.writerow(row)
    return path


def _guard_meta(accuracy: float = 0.73) -> dict:
    from datetime import datetime, timezone
    return {
        "version": "2",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "metrics": {"accuracy": accuracy},
    }


@pytest.fixture(autouse=True)
def _no_pin(monkeypatch):
    monkeypatch.setattr(ai, "_active_model", lambda: "")


def test_guard_no_outcomes_only_when_overdue(tmp_path: Path, monkeypatch):
    path = _guard_rows(tmp_path / "zone_decisions.csv", [
        {"bar_time": "2026-01-01T00:00:00+00:00"} for _ in range(20)
    ])
    status = ai.guard_status(_guard_meta(), "zone_model_v2",
                             decisions_path=path)
    assert "no_outcomes" in status["reasons"]
    assert status["eligible"] == 20 and status["overdue"] == 20

    # linhas antigas SEM bar_time nunca disparam no_outcomes (inelegíveis)
    path2 = _guard_rows(tmp_path / "old.csv", [
        {"bar_time": ""} for _ in range(20)
    ])
    status2 = ai.guard_status(_guard_meta(), "zone_model_v2",
                              decisions_path=path2)
    assert "no_outcomes" not in status2["reasons"]
    assert status2["eligible"] == 0

    # com resolved existente, no_outcomes some
    path3 = _guard_rows(tmp_path / "one.csv", [
        {"bar_time": "2026-01-01T00:00:00+00:00", "outcome": "REJECT",
         "correct": "True"} for _ in range(20)
    ])
    status3 = ai.guard_status(_guard_meta(), "zone_model_v2",
                              decisions_path=path3)
    assert "no_outcomes" not in status3["reasons"]
    assert status3["resolved"] == 20


def test_guard_ai_drift_below_floor(tmp_path: Path, monkeypatch):
    # 25 resolved: 18 acertos -> 0.72 < floor 0.73 -> ai_drift
    rows = [
        {"bar_time": "2026-01-01T00:00:00+00:00", "outcome": "REJECT",
         "correct": "True" if n < 18 else "False",
         "pred_reject": "0.7" if n < 18 else "0.3"}
        for n in range(25)
    ]
    path = _guard_rows(tmp_path / "drift.csv", rows)
    status = ai.guard_status(_guard_meta(accuracy=0.73), "zone_model_v2",
                             decisions_path=path)
    assert "ai_drift" in status["reasons"]
    assert status["hit_rate"] == pytest.approx(18 / 25)

    # acima do floor -> sem drift
    path2 = _guard_rows(tmp_path / "ok.csv", [
        {"bar_time": "2026-01-01T00:00:00+00:00", "outcome": "REJECT",
         "correct": "True"} for _ in range(25)
    ])
    status2 = ai.guard_status(_guard_meta(accuracy=0.73), "zone_model_v2",
                              decisions_path=path2)
    assert "ai_drift" not in status2["reasons"]
    assert status2["hit_rate"] == 1.0


def test_guard_uses_raw_prediction_not_post_gate_action(tmp_path: Path):
    """min_score=0 => action=REJECT em tudo; isso não é drift (§12)."""
    rows = [
        {"bar_time": "2026-01-01T00:00:00+00:00", "outcome": "NONE",
         "pred_reject": "0.3", "pred_none": "0.7", "approve": "True",
         "action": "REJECT", "correct": "False"}
        for _ in range(25)
    ]
    path = _guard_rows(tmp_path / "gate0.csv", rows)
    status = ai.guard_status(_guard_meta(accuracy=0.73), "zone_model_v2",
                             decisions_path=path)
    assert status["hit_rate"] == pytest.approx(1.0)
    assert "ai_drift" not in status["reasons"]


def test_guard_excludes_tester_rows(tmp_path: Path):
    bad = [
        {"bar_time": "2026-01-01T00:00:00+00:00", "outcome": "REJECT",
         "pred_reject": "0.3", "source": "tester"}
        for _ in range(25)
    ]
    good = [
        {"bar_time": "2026-01-01T00:00:00+00:00", "outcome": "REJECT",
         "pred_reject": "0.7", "source": "live"}
        for _ in range(25)
    ]
    path = _guard_rows(tmp_path / "sources.csv", bad + good)
    status = ai.guard_status(_guard_meta(accuracy=0.73), "zone_model_v2",
                             decisions_path=path)
    assert status["tester_rows"] == 25
    assert status["hit_rate"] == pytest.approx(1.0)
    assert "ai_drift" not in status["reasons"]


def test_refresh_guard_acts_once_on_drift(tmp_path: Path, monkeypatch):
    rows = [
        {"bar_time": "2026-01-01T00:00:00+00:00", "outcome": "REJECT",
         "correct": "True" if n < 18 else "False",
         "pred_reject": "0.7" if n < 18 else "0.3"}
        for n in range(25)
    ]
    path = _guard_rows(tmp_path / "zone_decisions.csv", rows)
    monkeypatch.setattr(ai, "DEFAULT_DECISIONS", path)
    monkeypatch.setattr(ai, "ARTIFACTS", tmp_path)
    monkeypatch.setattr(ai, "_load_model",
                        lambda requested: (_Booster(), _guard_meta(0.73),
                                           "zone_model_v2"))
    monkeypatch.setattr(ai, "_GUARD_DRIFT_ACTED", False)
    monkeypatch.setattr(ai, "_GUARD_CACHE", None)

    status = ai.refresh_guard(act=True)
    assert "ai_drift" in status["reasons"]
    request = tmp_path / "retrain_request.json"
    assert request.is_file()
    assert json.loads(request.read_text(encoding="utf-8"))["reason"] == "ai_drift"

    # 2a chamada no mesmo episodio nao reescreve (dedupe)
    request.write_text("MARCADOR", encoding="utf-8")
    ai.refresh_guard(act=True)
    assert request.read_text(encoding="utf-8") == "MARCADOR"


def test_get_guard_is_read_only(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(ai, "DEFAULT_DECISIONS", tmp_path / "missing.csv")
    monkeypatch.setattr(ai, "_load_model",
                        lambda requested: (_Booster(), _guard_meta(),
                                           "zone_model_v2"))
    monkeypatch.setattr(ai, "_GUARD_DRIFT_ACTED", False)
    monkeypatch.setattr(ai, "_GUARD_CACHE", None)
    status = ai.get_guard()
    assert status["blocked"] is False
    assert not (tmp_path / "retrain_request.json").exists()
