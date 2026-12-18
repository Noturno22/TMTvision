import numpy as np
import pandas as pd

import strategies.boom.engine as eng
from strategies.boom.engine import run_boom
from strategies.boom.clock import tuple_marks


def _frame(freq, rows):
    idx = pd.date_range("2024-01-05 00:00", periods=len(rows), freq=freq)
    return pd.DataFrame(rows, index=idx)


def _happy_path_frames():
    """60 M5 bars 00:00-04:55 monotonic climb; H1 also climbs so the
    analysis-TF bias is bull (side comes from the H1 bias now, not M5)."""
    m5 = _frame("5min", [
        {"high": c + 0.6, "low": c - 0.4, "close": c, "volume": 5}
        for k in range(60) for c in [100.0 + 0.02 * k]
    ])
    h1 = _frame("1h", [
        {"high": c + 0.6, "low": c - 0.4, "close": c, "volume": 100}
        for c in [100.0 + 1.2 * k for k in range(3)]
    ])
    m15 = _frame("15min", [
        {"high": c + 0.6, "low": c - 0.4, "close": c, "volume": 100}
        for c in [100.0 + 0.3 * k for k in range(12)]
    ])
    return h1, m15, m5


def _constant_frames():
    """60 M5 bars, constant price: no pivot/sweep, POC == close (no side),
    flat vol -> no signals."""
    c = 100.0
    m5 = _frame("5min", [{"high": c, "low": c, "close": c, "volume": 5}] * 60)
    h1 = _frame("1h", [{"high": c, "low": c, "close": c, "volume": 100}] * 3)
    m15 = _frame("15min", [{"high": c, "low": c, "close": c, "volume": 100}] * 3)
    return h1, m15, m5


def test_confluence_gate_trades_on_valid_signal(monkeypatch):
    h1, m15, m5 = _happy_path_frames()
    # 3-Bar H1 fixture is too short for the SMA21/210 bias -> force bull side.
    monkeypatch.setattr(eng, "compute_bias_series",
                        lambda h1, **u: pd.DataFrame({"direction": ["bull"] * len(h1)},
                                                     index=h1.index))
    monkeypatch.setattr(eng, "_h1_state_at_m5",
                        lambda bias, idx: np.array(["bull"] * len(idx)))
    # strict-confirmation gates are a separate layer: isolate the confluence
    # gate here (their own unit tests cover the helpers).
    trades = run_boom(h1, m15, m5, marks=tuple_marks(((0, 0),)), wait_min=5, confluence=True,
                      ob_mitigated=False, ma_touch=False, ma_cross=False, m1_hh=False)
    assert len(trades) >= 1
    # side comes from the analysis-TF (H1) bias, which is bull
    assert all(t.direction == "long" for t in trades)


def test_confluence_gate_silent_when_no_signal():
    h1, m15, m5 = _constant_frames()
    trades = run_boom(h1, m15, m5, marks=tuple_marks(((0, 0),)), wait_min=5, confluence=True)
    assert trades == []