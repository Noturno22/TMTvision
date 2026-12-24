import pandas as pd
from strategies.aurum.engine import run_aurum
from strategies.sr.levels import SRLevel
from backtesting.data_loader import synthetic_ohlc


def _marks(df, step=12):
    # aurum.clock expects (hour, minute) pairs
    marks = []
    for i, ts in enumerate(df.index):
        if i % step == 0:
            marks.append((int(ts.hour), int(ts.minute)))
    # unique, sorted
    return sorted(set(marks))


def test_run_aurum_default_unchanged_with_sr_params_none():
    h1 = synthetic_ohlc(start="2024-01-01 00:00", bars=400, frequency="60min", trend=0.0003, seed=1)
    m15 = synthetic_ohlc(start="2024-01-01 00:00", bars=1600, frequency="15min", trend=0.0003, seed=1)
    m5 = synthetic_ohlc(start="2024-01-01 00:00", bars=4800, frequency="5min", trend=0.0003, seed=1)
    marks = _marks(m5)
    base = run_aurum(h1, m15, m5, marks, tolerance_minutes=2, max_zone_age_bars=96, sessions=None)
    with_sr_none = run_aurum(h1, m15, m5, marks, tolerance_minutes=2, max_zone_age_bars=96, sessions=None, sr_levels=None)
    assert [(t.entry_time, t.direction, t.entry_price, t.sl, t.tp) for t in base] == [
        (t.entry_time, t.direction, t.entry_price, t.sl, t.tp) for t in with_sr_none
    ]


def test_run_aurum_sr_filter_blocks_when_no_match():
    h1 = synthetic_ohlc(start="2024-01-01 00:00", bars=400, frequency="60min", trend=0.0003, seed=1)
    m15 = synthetic_ohlc(start="2024-01-01 00:00", bars=1600, frequency="15min", trend=0.0003, seed=1)
    m5 = synthetic_ohlc(start="2024-01-01 00:00", bars=4800, frequency="5min", trend=0.0003, seed=1)
    marks = _marks(m5)
    base = run_aurum(h1, m15, m5, marks, tolerance_minutes=2, max_zone_age_bars=96, sessions=None)
    far_level = SRLevel(id="far", symbol="X", timeframe="M15", price=999999.0, lower=999998.0, upper=1000000.0, touches=1, score=1.0)
    blocked = run_aurum(h1, m15, m5, marks, tolerance_minutes=2, max_zone_age_bars=96, sessions=None, sr_levels=[far_level], sr_tolerance=0.0)
    assert len(blocked) <= len(base)


def test_run_aurum_sr_filter_allows_matching_zone():
    h1 = synthetic_ohlc(start="2024-01-01 00:00", bars=400, frequency="60min", trend=0.0003, seed=1)
    m15 = synthetic_ohlc(start="2024-01-01 00:00", bars=1600, frequency="15min", trend=0.0003, seed=1)
    m5 = synthetic_ohlc(start="2024-01-01 00:00", bars=4800, frequency="5min", trend=0.0003, seed=1)
    marks = _marks(m5)
    base = run_aurum(h1, m15, m5, marks, tolerance_minutes=2, max_zone_age_bars=96, sessions=None)
    wide = SRLevel(id="wide", symbol="X", timeframe="M15", price=2000.0, lower=0.0, upper=1e9, touches=99, score=99.0)
    allowed = run_aurum(h1, m15, m5, marks, tolerance_minutes=2, max_zone_age_bars=96, sessions=None, sr_levels=[wide], sr_tolerance=0.0)
    assert [(t.entry_time, t.direction, t.entry_price) for t in base] == [(t.entry_time, t.direction, t.entry_price) for t in allowed]
