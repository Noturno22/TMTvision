import pandas as pd

from strategies.aurum.structure import bos_breaks, choose_zone, find_fvgs, find_sweeps, Zone


def _make_df(rows):
    index = pd.date_range("2024-01-01", periods=len(rows), freq="15min")
    cols = ["open", "high", "low", "close"]
    return pd.DataFrame(rows, columns=cols, index=index)


def test_find_sweeps_detects_high_sweep():
    rows = [
        (100, 100, 100, 100),
        (100, 102, 99, 101),
        (101, 103, 100, 102),
        (103, 105, 102, 104),
        (104, 104, 101, 103),
        (103, 104, 102, 103),
        (103, 106, 102, 98),
    ]
    df = _make_df(rows)
    sweeps = find_sweeps(df, lookback=5)
    assert any(s.side == "high" and s.level == 105 for s in sweeps)


def test_bos_breaks_bull():
    rows = [
        (100, 100, 100, 100),
        (100, 104, 99, 103),
        (102, 105, 101, 104),
        (104, 104, 102, 103),
        (103, 103, 100, 101),
        (102, 102, 100, 101),
        (101, 106, 103, 107),
    ]
    df = _make_df(rows)
    result = bos_breaks(df, "bull", lookback=6)
    assert len(result) >= 1
    assert result[0][1] == 105


def test_find_fvgs_bull_gap():
    rows = [
        (99, 100, 98, 99),
        (99.5, 102, 99.5, 101),
        (101, 102, 101, 101.5),
        (101.5, 103, 100, 102),
        (100, 101, 99.5, 100.5),
    ]
    df = _make_df(rows)
    zones = find_fvgs(df)
    assert any(z.direction == "bull" and z.top == 101 and z.bottom == 100 for z in zones)


def test_choose_zone_nearest_and_direction():
    z1 = Zone("bull", 100, 101, 99, pd.Timestamp("2024-01-01 00:30"))
    z2 = Zone("bull", 102, 102.5, 101, pd.Timestamp("2024-01-01 00:45"))
    zones = [z1, z2]
    now = pd.Timestamp("2024-01-01 00:50")
    chosen = choose_zone(zones, "bull", 101.9, now=now, max_age_bars=48)
    assert chosen is not None
    assert chosen.bottom == 102


def test_choose_zone_filters_stale():
    z1 = Zone("bull", 100, 101, 99, pd.Timestamp("2024-01-01 00:30"))
    now = pd.Timestamp("2024-01-01 01:00")
    assert choose_zone([z1], "bull", 100.5, now=now, max_age_bars=0) is None


def test_choose_zone_no_direction_match():
    z1 = Zone("bull", 100, 101, 99, pd.Timestamp("2024-01-01 00:30"))
    now = pd.Timestamp("2024-01-01 00:50")
    assert choose_zone([z1], "bear", 100.5, now=now) is None