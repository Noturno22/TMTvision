import pandas as pd
import pytest

from strategies.aurum.indicators import atr, ema, vwap_session


def _make_df(rows):
    index = pd.date_range("2024-01-01", periods=len(rows), freq="5min")
    cols = ["open", "high", "low", "close", "volume"]
    return pd.DataFrame(rows, columns=cols, index=index)


def test_ema_span2_last_numeric():
    closes = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0]
    s = pd.Series(closes)
    e = ema(s, 2)
    assert abs(e.iloc[-1] - 7.5002) < 1e-3  # ewm span=2 adjust=False


def test_atr_wilder_period3():
    rows = [
        (125.5, 128.5, 124.0, 127.0, 100),
        (127.0, 130.0, 123.0, 129.5, 100),
        (129.5, 132.5, 127.5, 131.5, 100),
        (131.5, 134.5, 130.0, 133.0, 100),
        (133.0, 136.0, 131.5, 134.5, 100),
    ]
    df = _make_df(rows)
    values = atr(df, 3)
    assert values.iloc[0] != values.iloc[0]  # NaN before warmup
    assert abs(values.iloc[-1] - 4.8210) < 1e-3  # Wilder ATR alpha=1/period


def test_vwap_session_resets_per_day():
    rows = [
        (100.0, 100.0, 100.0, 100.0, 1),
        (101.0, 101.0, 101.0, 101.0, 1),
        (102.0, 102.0, 102.0, 102.0, 1),
        (200.0, 200.0, 200.0, 200.0, 1),
    ]
    index = pd.to_datetime(
        ["2024-01-01 23:55", "2024-01-02 00:00", "2024-01-02 00:05", "2024-01-02 23:55"]
    )
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=index)
    v = vwap_session(df)
    assert v.iloc[0] == pytest.approx(100.0)
    assert v.iloc[1] == pytest.approx(101.0)
    assert v.iloc[2] == pytest.approx(101.5)
    assert v.iloc[3] == pytest.approx((101.0 + 102.0 + 200.0) / 3.0)