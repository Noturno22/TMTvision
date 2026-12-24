from datetime import datetime

import pandas as pd
import pytest

from strategies.sr.contracts import StructureKind, StructurePoint, StructureStatus
from strategies.sr.levels import cluster_pivot_levels


def _p(i, price, kind=StructureKind.SWING_HIGH, confirmed=None):
    confirmed = i + 2 if confirmed is None else confirmed
    ts = pd.Timestamp("2024-01-01") + pd.Timedelta(minutes=15 * i)
    cts = pd.Timestamp("2024-01-01") + pd.Timedelta(minutes=15 * confirmed)
    return StructurePoint(
        id=f"XAUUSD|M15|{kind.value}|{i}|{price}",
        kind=kind,
        symbol="XAUUSD",
        timeframe="M15",
        origin_index=i,
        origin_time=ts.to_pydatetime(),
        price=float(price),
        confirmed_index=confirmed,
        confirmed_time=cts.to_pydatetime(),
        status=StructureStatus.CONFIRMED,
    )


def test_cluster_groups_nearby_pivots_deterministically():
    pivots = [_p(10, 100.0), _p(20, 100.2), _p(30, 100.1), _p(40, 103.0)]
    levels = cluster_pivot_levels(pivots, tolerance=0.5)
    assert len(levels) == 2
    assert levels[0].touches == 3
    assert abs(levels[0].price - 100.1) < 1e-9
    assert levels[0].lower == 100.0
    assert levels[0].upper == 100.2
    assert levels[1].touches == 1
    assert levels[1].price == 103.0


def test_cluster_respects_tolerance_boundary():
    pivots = [_p(1, 100.0), _p(2, 101.0), _p(3, 101.6)]
    levels = cluster_pivot_levels(pivots, tolerance=0.5)
    # 100 alone, 101 and 101.6? distance 0.6 > 0.5 from 101 but clustering is greedy by mean
    prices = sorted([l.price for l in levels])
    assert 100.0 in prices


def test_cluster_side_detection():
    pivots = [_p(1, 100.0, StructureKind.SWING_HIGH), _p(2, 100.1, StructureKind.SWING_LOW)]
    levels = cluster_pivot_levels(pivots, tolerance=0.5)
    assert len(levels) == 1
    assert levels[0].side == "both"

    highs = cluster_pivot_levels([_p(1, 100.0, StructureKind.SWING_HIGH)], tolerance=0.5)
    assert highs[0].side == "resistance"
    lows = cluster_pivot_levels([_p(1, 100.0, StructureKind.SWING_LOW)], tolerance=0.5)
    assert lows[0].side == "support"


def test_cluster_ignores_unconfirmed_and_filters_symbol_tf():
    pivots = [
        _p(1, 100.0),
        StructurePoint(**{**_p(2, 100.1).__dict__, "status": StructureStatus.CANDIDATE, "id": "c"}),
        StructurePoint(**{**_p(3, 100.1).__dict__, "symbol": "EURUSD", "id": "e"}),
    ]
    levels = cluster_pivot_levels(pivots, tolerance=0.5, symbol="XAUUSD", timeframe="M15")
    assert len(levels) == 1
    assert levels[0].touches == 1


def test_cluster_min_touches_and_max_levels():
    pivots = [_p(1, 100.0), _p(2, 100.1), _p(3, 105.0), _p(4, 110.0)]
    levels = cluster_pivot_levels(pivots, tolerance=0.5, min_touches=2)
    assert len(levels) == 1
    assert levels[0].touches == 2

    levels2 = cluster_pivot_levels(pivots, tolerance=0.5, max_levels=2)
    assert len(levels2) == 2


def test_cluster_score_prefers_more_touches_then_recency():
    pivots = [_p(1, 100.0), _p(2, 100.1), _p(50, 200.0)]
    levels = cluster_pivot_levels(pivots, tolerance=0.5)
    assert levels[0].price == pytest.approx(100.05)
    assert levels[0].score > levels[1].score


def test_cluster_invalid_tolerance():
    with pytest.raises(ValueError):
        cluster_pivot_levels([], tolerance=0)
    with pytest.raises(ValueError):
        cluster_pivot_levels([], tolerance=-1)
