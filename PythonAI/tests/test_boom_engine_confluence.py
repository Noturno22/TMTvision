import pandas as pd

from strategies.boom.engine import run_boom
from strategies.boom.clock import tuple_marks


def _frame(freq, rows):
    idx = pd.date_range("2024-01-05 00:00", periods=len(rows), freq=freq)
    return pd.DataFrame(rows, index=idx)


def _happy_path_frames():
    """60 M5 bars 00:00-04:55 monotonic climb. POC signal fires once close
    exceeds session POC (~100.5); SMA9/21 goes long ~bar 20. Verified in probe."""
    m5 = _frame("5min", [
        {"high": c + 0.6, "low": c - 0.4, "close": c, "volume": 5}
        for k in range(60) for c in [100.0 + 0.02 * k]
    ])
    # H1/M15 minimal; confluence ignores them for side/gate
    h1 = _frame("1h", [{"high": 102.0, "low": 100.0, "close": 101.0, "volume": 100}] * 3)
    m15 = _frame("15min", [{"high": 102.0, "low": 100.0, "close": 101.0, "volume": 100}] * 3)
    return h1, m15, m5


def _constant_frames():
    """60 M5 bars, constant price: no pivot/sweep, POC == close (no side),
    flat vol -> no signals."""
    c = 100.0
    m5 = _frame("5min", [{"high": c, "low": c, "close": c, "volume": 5}] * 60)
    h1 = _frame("1h", [{"high": c, "low": c, "close": c, "volume": 100}] * 3)
    m15 = _frame("15min", [{"high": c, "low": c, "close": c, "volume": 100}] * 3)
    return h1, m15, m5


def test_confluence_gate_trades_on_valid_signal():
    h1, m15, m5 = _happy_path_frames()
    trades = run_boom(h1, m15, m5, marks=tuple_marks(((0, 0),)), wait_min=5, confluence=True)
    assert len(trades) >= 1
    # side comes from SMA9/21 (monotonic climb -> long), not from the signal level
    assert all(t.direction == "long" for t in trades)


def test_confluence_gate_silent_when_no_signal():
    h1, m15, m5 = _constant_frames()
    trades = run_boom(h1, m15, m5, marks=tuple_marks(((0, 0),)), wait_min=5, confluence=True)
    assert trades == []