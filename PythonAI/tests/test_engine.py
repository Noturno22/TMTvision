import pandas as pd

from strategies.aurum.engine import run_aurum


def _h1_uptrend(bars=100, start="2024-01-01 00:00", base=90.0, step=0.1, rng=0.3):
    index = pd.date_range(start, periods=bars, freq="1h")
    closes = [base + k * step for k in range(bars)]
    opens = [base] + list(closes[:-1])
    return pd.DataFrame(
        {"open": opens, "high": [c + rng for c in closes], "low": [c - rng for c in closes], "close": closes, "volume": 100.0},
        index=index,
    )


def _m15_with_fvg():
    index = pd.date_range("2024-01-04 09:00", periods=64, freq="15min")
    rows = []
    for k in range(64):
        c = 99.0 + k * 0.03
        rows.append([c - 0.1, c + 0.25, c - 0.25, c, 100.0])
    rows[59] = [100.70, 100.90, 100.60, 100.75, 100.0]
    rows[60] = [100.75, 101.20, 100.90, 101.10, 100.0]
    rows[61] = [101.10, 101.80, 101.00, 101.50, 100.0]
    rows[62] = [101.50, 101.90, 101.40, 101.80, 100.0]
    rows[63] = [101.80, 102.30, 101.70, 101.90, 100.0]
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=index)


def _m5_fixture():
    index = pd.date_range("2024-01-04 23:55", periods=7, freq="5min")
    rows = [
        [100.55, 100.75, 100.45, 100.65, 100.0],
        [100.65, 100.90, 100.60, 100.80, 100.0],
        [100.80, 101.05, 100.75, 100.95, 100.0],
        [100.95, 101.15, 100.85, 101.00, 100.0],
        [101.00, 101.15, 100.80, 100.90, 100.0],
        [100.90, 101.00, 100.55, 100.70, 100.0],
        [100.70, 101.05, 100.30, 100.95, 100.0],
    ]
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=index)


MARKS = [(0, 30)]


def test_run_aurum_happy_path():
    h1 = _h1_uptrend()
    m15 = _m15_with_fvg()
    m5 = _m5_fixture()
    trades = run_aurum(h1, m15, m5, MARKS)
    assert len(trades) == 1
    t = trades[0]
    assert t.direction == "long"
    assert t.entry_time == pd.Timestamp("2024-01-05 00:30")
    assert t.entry_price == 100.95
    assert t.sl < t.entry_price < t.tp
    assert t.rr >= 1.5


def test_run_aurum_requires_clock_beat():
    h1 = _h1_uptrend()
    m15 = _m15_with_fvg()
    m5 = _m5_fixture()
    trades = run_aurum(h1, m15, m5, [])
    assert trades == []


def test_run_aurum_no_confirmation_no_trade():
    h1 = _h1_uptrend()
    m15 = _m15_with_fvg()
    m5 = _m5_fixture()
    m5.loc[m5.index[-1]] = [100.70, 101.10, 100.55, 101.05, 100.0]
    trades = run_aurum(h1, m15, m5, MARKS)
    assert trades == []