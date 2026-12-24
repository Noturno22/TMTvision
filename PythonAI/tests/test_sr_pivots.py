import pandas as pd
import pytest

from strategies.sr.contracts import StructureKind, StructureStatus
from strategies.sr.pivots import detect_confirmed_pivots, pivots_as_of


def _df(rows):
    idx = pd.date_range("2024-01-01 00:00", periods=len(rows), freq="15min")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx)


def test_swing_high_confirmed_only_after_right_bars():
    # peak at index 3 (value 105), left=2 right=2 => confirmed at index 5
    rows = [
        (100, 100, 99, 100),
        (100, 101, 99, 100),
        (100, 103, 99, 100),
        (100, 105, 99, 100),  # origin candidate
        (100, 104, 99, 100),
        (100, 103, 99, 100),  # confirmation bar
        (100, 102, 99, 100),
    ]
    df = _df(rows)
    pivots = detect_confirmed_pivots(df, left=2, right=2, symbol="XAUUSD", timeframe="M15")
    highs = [p for p in pivots if p.kind == StructureKind.SWING_HIGH]
    assert len(highs) == 1
    p = highs[0]
    assert p.origin_index == 3
    assert p.confirmed_index == 5
    assert p.origin_time == df.index[3].to_pydatetime()
    assert p.confirmed_time == df.index[5].to_pydatetime()
    assert p.status == StructureStatus.CONFIRMED
    assert p.usable_from_index == 5
    assert p.price == 105.0


def test_swing_low_confirmed():
    rows = [
        (100, 101, 100, 100),
        (100, 101, 99, 100),
        (100, 101, 98, 100),
        (100, 101, 95, 100),  # origin
        (100, 101, 96, 100),
        (100, 101, 97, 100),  # confirmation
    ]
    df = _df(rows)
    lows = [p for p in detect_confirmed_pivots(df, left=2, right=2) if p.kind == StructureKind.SWING_LOW]
    assert len(lows) == 1
    assert lows[0].origin_index == 3
    assert lows[0].confirmed_index == 5
    assert lows[0].price == 95.0


def test_pivot_not_confirmed_when_right_bars_missing():
    rows = [
        (100, 100, 99, 100),
        (100, 101, 99, 100),
        (100, 103, 99, 100),
        (100, 105, 99, 100),  # would be origin
        (100, 104, 99, 100),  # only +1 bar available, right=2 needs +2
    ]
    df = _df(rows)
    assert detect_confirmed_pivots(df, left=2, right=2) == []


def test_tie_rejected_explicitly():
    # equal high in window -> not a strict pivot
    rows = [
        (100, 100, 99, 100),
        (100, 101, 99, 100),
        (100, 105, 99, 100),
        (100, 105, 99, 100),  # tie with left
        (100, 104, 99, 100),
        (100, 103, 99, 100),
    ]
    df = _df(rows)
    highs = [p for p in detect_confirmed_pivots(df, left=2, right=2) if p.kind == StructureKind.SWING_HIGH]
    assert highs == []


def test_insufficient_data():
    df = _df([(100, 101, 99, 100)] * 4)
    assert detect_confirmed_pivots(df, left=2, right=2) == []


def test_pivots_as_of_respects_confirmation_bar():
    rows = [
        (100, 100, 99, 100),
        (100, 101, 99, 100),
        (100, 103, 99, 100),
        (100, 105, 99, 100),
        (100, 104, 99, 100),
        (100, 103, 99, 100),
        (100, 102, 99, 100),
    ]
    df = _df(rows)
    assert pivots_as_of(df, as_of_index=4, left=2, right=2) == []  # confirmation is 5
    visible = pivots_as_of(df, as_of_index=5, left=2, right=2)
    assert len([p for p in visible if p.kind == StructureKind.SWING_HIGH]) == 1


def test_incremental_processing_matches_full_history():
    rows = [
        (100, 100, 99, 100),
        (100, 101, 99, 100),
        (100, 103, 99, 100),
        (100, 105, 99, 100),
        (100, 104, 99, 100),
        (100, 103, 99, 100),
        (100, 102, 99, 100),
        (100, 106, 99, 100),
        (100, 104, 99, 100),
        (100, 103, 99, 100),
    ]
    df = _df(rows)
    full = detect_confirmed_pivots(df, left=2, right=2, symbol="XAUUSD", timeframe="M15")
    # simulate bar-by-bar arrival
    incremental = []
    for end in range(1, len(df) + 1):
        partial = detect_confirmed_pivots(df.iloc[:end], left=2, right=2, symbol="XAUUSD", timeframe="M15")
        # collect newly visible confirmed pivots (same as full filtered by confirmed_index)
        incremental = partial
        assert partial == [p for p in full if p.confirmed_index < end]
    assert incremental == full


def test_no_lookahead_future_mutation_does_not_change_past_confirmed():
    rows = [
        (100, 100, 99, 100),
        (100, 101, 99, 100),
        (100, 103, 99, 100),
        (100, 105, 99, 100),  # origin
        (100, 104, 99, 100),
        (100, 103, 99, 100),  # confirmation
        (100, 102, 99, 100),
        (100, 101, 99, 100),
    ]
    df = _df(rows)
    base = detect_confirmed_pivots(df, left=2, right=2, symbol="XAUUSD", timeframe="M15")

    mutated = df.copy().astype({"open": float, "high": float, "low": float, "close": float})
    # mutate bars strictly after confirmation (index >= 6)
    mutated.iloc[6:, mutated.columns.get_loc("high")] = 999.0
    mutated.iloc[6:, mutated.columns.get_loc("low")] = 0.01
    after = detect_confirmed_pivots(mutated, left=2, right=2, symbol="XAUUSD", timeframe="M15")

    # the pivot confirmed at 5 must remain identical
    base_5 = [p for p in base if p.confirmed_index <= 5]
    after_5 = [p for p in after if p.confirmed_index <= 5]
    assert base_5 == after_5
    assert len(base_5) == 1


def test_future_bar_needed_for_confirmation_does_not_leak():
    # candidate origin at 3 would need index 5; without 5 it must not appear
    rows = [
        (100, 100, 99, 100),
        (100, 101, 99, 100),
        (100, 103, 99, 100),
        (100, 105, 99, 100),
        (100, 104, 99, 100),
    ]
    df_without = _df(rows)
    assert detect_confirmed_pivots(df_without, left=2, right=2) == []

    rows_with = rows + [(100, 103, 99, 100)]
    df_with = _df(rows_with)
    got = detect_confirmed_pivots(df_with, left=2, right=2)
    assert len([p for p in got if p.kind == StructureKind.SWING_HIGH]) == 1
    # confirms only when confirmation bar exists
    assert got[0].confirmed_index == 5


def test_invalid_config():
    df = _df([(100, 101, 99, 100)] * 10)
    with pytest.raises(ValueError):
        detect_confirmed_pivots(df, left=0, right=2)
    with pytest.raises(ValueError):
        detect_confirmed_pivots(df, left=2, right=-1)
