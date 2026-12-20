import pytest

try:
    import httpx  # noqa: F401
    HAS_HTTPX = True
except Exception:
    HAS_HTTPX = False

from api.ai_contract import AurumDecisionRequest, make_decision


def _payload(**kw):
    base = {
        "schema_version": "aurum.decision_request.v1",
        "symbol": "XAUUSD",
        "timeframe": "M5",
        "bar_time": "2026-01-02T12:00:00Z",
        "h1_bias": "bull",
        "clock_ok": True,
        "in_session": True,
        "direction": "long",
        "entry_price": 2000.0,
        "zone_top": 2001.0,
        "zone_bottom": 1995.0,
        "sl_level": 1994.0,
        "atr5": 2.0,
        "target_swings": [2005.0, 2010.0],
        "min_rr": 1.5,
        "ttl_sec": 300,
        "model_version": "aurum-decision-v1",
    }
    base.update(kw)
    return base


def test_decision_contract_buy_shape():
    req = AurumDecisionRequest(**_payload())
    body = make_decision(req).model_dump()
    assert body["action"] == "BUY"
    assert body["schema_version"] == "aurum.decision_response.v1"
    assert body["risk_veto_allowed"] is True
    assert body["idempotency_key"]


def test_decision_contract_hold_fail_safe():
    req = AurumDecisionRequest(**_payload(clock_ok=False))
    body = make_decision(req).model_dump()
    assert body["action"] == "HOLD"
    assert body["reason"] == "clock_not_aligned"


@pytest.mark.skipif(not HAS_HTTPX, reason="httpx not installed in venv")
def test_decision_endpoint_buy():
    from fastapi.testclient import TestClient
    from api.app import app
    client = TestClient(app)
    r = client.post("/ai/decision", json=_payload())
    assert r.status_code == 200
    body = r.json()
    assert body["action"] == "BUY"
