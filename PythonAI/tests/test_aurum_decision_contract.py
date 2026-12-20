from datetime import datetime, timezone

from api.ai_contract import AurumDecisionRequest, make_decision


def _req(**kw):
    base = dict(
        symbol="XAUUSD",
        timeframe="M5",
        bar_time=datetime(2026, 1, 2, 12, 0, tzinfo=timezone.utc),
        h1_bias="bull",
        clock_ok=True,
        in_session=True,
        direction="long",
        entry_price=2000.0,
        zone_top=2001.0,
        zone_bottom=1995.0,
        sl_level=1994.0,
        atr5=2.0,
        target_swings=[2005.0, 2010.0],
        min_rr=1.5,
        ttl_sec=300,
        model_version="aurum-decision-v1",
    )
    base.update(kw)
    return AurumDecisionRequest(**base)


def test_buy_when_confluence_ok():
    r = make_decision(_req())
    assert r.action == "BUY"
    assert r.confidence > 0.5
    assert r.entry_price == 2000.0
    assert r.sl is not None and r.tp is not None
    assert r.rr >= 1.5
    assert r.ttl_sec == 300
    assert r.risk_veto_allowed is True
    assert len(r.idempotency_key) == 24


def test_hold_when_clock_not_aligned():
    r = make_decision(_req(clock_ok=False))
    assert r.action == "HOLD"
    assert r.reason == "clock_not_aligned"
    assert r.entry_price is None


def test_hold_when_h1_neutral():
    r = make_decision(_req(h1_bias="neutral"))
    assert r.action == "HOLD"
    assert r.reason == "h1_neutral"


def test_hold_when_direction_conflicts_h1():
    r = make_decision(_req(h1_bias="bear", direction="long"))
    assert r.action == "HOLD"
    assert r.reason == "direction_conflicts_h1"


def test_hold_when_exit_rejected():
    # sl_level above zone bottom makes long exit invalid
    r = make_decision(_req(sl_level=1996.0))
    assert r.action == "HOLD"
    assert r.reason == "exit_model_rejected"


def test_sell_on_bear_confluence():
    r = make_decision(_req(h1_bias="bear", direction="short", entry_price=2000.0,
                           zone_top=2005.0, zone_bottom=1999.0, sl_level=2006.0,
                           target_swings=[1990.0, 1985.0]))
    assert r.action == "SELL"
    assert r.sl > r.entry_price
    assert r.tp < r.entry_price


def test_idempotency_stable_for_same_bar():
    a = make_decision(_req())
    b = make_decision(_req())
    assert a.idempotency_key == b.idempotency_key
    assert a.action == b.action
