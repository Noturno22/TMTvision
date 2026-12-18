import numpy as np
import pandas as pd

import strategies.boom.engine as eng
from strategies.boom.clock import tuple_marks


def _frame(freq, rows):
    idx = pd.date_range("2024-01-05 00:00", periods=len(rows), freq=freq)
    return pd.DataFrame(rows, index=idx)


def _climb(freq, bars):
    return _frame(freq, [
        {"high": c + 0.6, "low": c - 0.4, "close": c, "volume": 5}
        for k in range(bars) for c in [100.0 + 0.02 * k]
    ])


def test_min_confluence_requires_n_signals(monkeypatch):
    # analysis/entry default to legacy m15/m5; only the signal count changes.
    h1 = _frame("1h", [{"high": 102.0, "low": 100.0, "close": 101.0, "volume": 100}] * 3)
    m15 = _frame("15min", [{"high": 102.0, "low": 100.0, "close": 101.0, "volume": 100}] * 3)
    m5 = _climb("5min", 60)
    monkeypatch.setattr(eng, "_confluence_signals",
                        lambda analysis, close_t, analysis_minutes=15: ["poc"])
    monkeypatch.setattr(eng, "compute_bias_series",
                        lambda h1, **u: pd.DataFrame({"direction": ["bull"] * len(h1)},
                                                     index=h1.index))
    monkeypatch.setattr(eng, "_h1_state_at_m5",
                        lambda bias, idx: np.array(["bull"] * len(idx)))
    marks = tuple_marks(((0, 0),))

    # isolate min_confluence: strict-confirmation gates are a separate layer.
    strict_off = dict(ob_mitigated=False, ma_touch=False, ma_cross=False, m1_hh=False)
    one = eng.run_boom(h1, m15, m5, marks, wait_min=5, confluence=True, **strict_off)
    two = eng.run_boom(h1, m15, m5, marks, wait_min=5, confluence=True, min_confluence=2,
                       **strict_off)

    assert len(one) >= 1
    assert two == []


def test_min_sl_atr_mult_widens_stop(monkeypatch):
    idx = pd.date_range("2024-01-05 00:00", periods=14, freq="5min")
    m5 = pd.DataFrame({"open": 101.0, "high": 103.0, "low": 100.6, "close": 101.0,
                       "volume": 1.0}, index=idx)
    h1 = pd.DataFrame({"close": 101.0}, index=idx[:6])
    m15 = pd.DataFrame({"high": 102.0, "low": 99.0}, index=idx[:12])
    monkeypatch.setattr(eng, "compute_bias_series",
                        lambda h1, **u: pd.DataFrame({"direction": ["bull"] * len(h1)},
                                                     index=h1.index))
    monkeypatch.setattr(eng, "_h1_state_at_m5",
                        lambda bias, idx2: np.array(["bull"] * len(idx2)))
    monkeypatch.setattr(eng, "_sma_cross", lambda s, d: d == "up")
    monkeypatch.setattr(eng, "_sma", lambda s, p: 100.3 if p == 9 else 100.2)
    monkeypatch.setattr(eng, "atr", lambda df, period: pd.Series(1.0, index=df.index))
    marks = tuple_marks([(0, 30), (1, 15)])

    raw = eng.run_boom(h1, m15, m5, marks, wait_min=5, ema_cross=True)
    capped = eng.run_boom(h1, m15, m5, marks, wait_min=5, ema_cross=True,
                          min_sl_atr_mult=1.0)

    assert raw and capped
    assert raw[0].sl == 100.35          # extreme 100.6 - 0.25*ATR
    assert capped[0].sl == 100.0        # entry 101.0 - 1.0*ATR minimum
    assert capped[0].sl < raw[0].sl


def test_analysis_frame_feeds_zones(monkeypatch):
    h1 = _climb("1h", 4)
    m15 = _climb("15min", 8)
    m1 = _climb("1min", 60)
    seen = {}

    def fake_find(frame):
        seen["frame"] = frame
        return []

    monkeypatch.setattr(eng, "find_fvgs", fake_find)
    monkeypatch.setattr(eng, "compute_bias_series",
                        lambda h1, **u: pd.DataFrame({"direction": ["bull"] * len(h1)},
                                                     index=h1.index))
    monkeypatch.setattr(eng, "_h1_state_at_m5",
                        lambda bias, idx: np.array(["bull"] * len(idx)))
    marks = tuple_marks(((0, 0),))

    eng.run_boom(h1, m15, m1, marks, analysis=h1, entry=m1, entry_minutes=1)
    assert seen["frame"] is h1           # new mode: analysis TF supplies zones

    eng.run_boom(h1, m15, m1, marks)     # legacy: m15 supplies zones
    assert seen["frame"] is m15


def test_entry_minutes_drives_clock_resolution(monkeypatch):
    h1 = _climb("1h", 4)
    m1 = _climb("1min", 60)
    monkeypatch.setattr(eng, "_confluence_signals",
                        lambda analysis, close_t, analysis_minutes=15: ["poc"])
    monkeypatch.setattr(eng, "compute_bias_series",
                        lambda h1, **u: pd.DataFrame({"direction": ["bull"] * len(h1)},
                                                     index=h1.index))
    monkeypatch.setattr(eng, "_h1_state_at_m5",
                        lambda bias, idx: np.array(["bull"] * len(idx)))
    marks = tuple_marks(((0, 0),))

    trades = eng.run_boom(h1, marks=marks, analysis=h1, entry=m1, entry_minutes=1,
                          wait_min=5, confluence=True,
                          ob_mitigated=False, ma_touch=False, ma_cross=False, m1_hh=False)

    assert trades
    # 1-minute closes qualify: some entry is off the 5-minute grid
    assert any(t.entry_time.minute % 5 != 0 for t in trades)
