from datetime import datetime

import pandas as pd

from strategies.sr.contracts import StructureKind, StructurePoint, StructureStatus
from strategies.sr.levels import SRLevel
from strategies.sr.lifecycle import ZoneState, ZoneStatus, evaluate_zone_lifecycle


def _lvl(price=100.0, lower=99.5, upper=100.5, side="both", last_confirmed_index=10):
    return SRLevel(
        id="x", symbol="XAUUSD", timeframe="M15", price=price, lower=lower, upper=upper,
        side=side, touches=1, score=1.0, last_confirmed_index=last_confirmed_index,
        source="pivot_cluster", status="active", metadata={},
    )


def _bar(i, high, low, close):
    t = (pd.Timestamp("2024-01-01") + pd.Timedelta(minutes=15 * i)).to_pydatetime()
    return dict(bar_index=i, bar_time=t, high=high, low=low, close=close)


def test_zone_touch_mitigates():
    st = ZoneState(level=_lvl())
    # touches band but closes inside band (no invalidation)
    st = evaluate_zone_lifecycle(st, **_bar(11, 100.4, 99.8, 100.2))
    assert st.status == ZoneStatus.MITIGATED
    assert st.touches == 1
    assert st.mitigations == 1
    assert st.last_touch_index == 11


def test_zone_invalidated_on_close_through_resistance():
    st = ZoneState(level=_lvl(side="resistance"))
    st = evaluate_zone_lifecycle(st, **_bar(11, 101.0, 100.8, 100.7))
    assert st.status == ZoneStatus.INVALIDATED
    assert st.invalidated_index == 11


def test_zone_invalidated_on_close_through_support():
    st = ZoneState(level=_lvl(side="support"))
    st = evaluate_zone_lifecycle(st, **_bar(11, 99.4, 99.0, 99.2))
    assert st.status == ZoneStatus.INVALIDATED


def test_zone_both_side_invalidates_any_close_through():
    st = ZoneState(level=_lvl(side="both"))
    st = evaluate_zone_lifecycle(st, **_bar(11, 99.4, 99.0, 99.2))
    assert st.status == ZoneStatus.INVALIDATED


def test_zone_expires_by_age():
    st = ZoneState(level=_lvl(last_confirmed_index=10))
    st = evaluate_zone_lifecycle(st, **_bar(25, 105.0, 104.0, 104.5), max_age_bars=10)
    assert st.status == ZoneStatus.EXPIRED
    assert st.expired_index == 25


def test_zone_expires_after_touches():
    st = ZoneState(level=_lvl())
    st = evaluate_zone_lifecycle(st, **_bar(11, 101.0, 100.0, 100.8), expire_after_touches=1)
    assert st.status == ZoneStatus.EXPIRED
    assert st.mitigations == 1


def test_zone_terminal_states_not_changed():
    st = ZoneState(level=_lvl(), status=ZoneStatus.INVALIDATED)
    st2 = evaluate_zone_lifecycle(st, **_bar(99, 200, 0, 50))
    assert st2.status == ZoneStatus.INVALIDATED
    assert st2.touches == 0
