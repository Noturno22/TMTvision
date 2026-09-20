import pandas as pd

from strategies.boom.confluence import sweep_recent


def _df(rows):
    idx = pd.date_range("2024-01-05 00:00", periods=len(rows), freq="5min")
    return pd.DataFrame(rows, index=idx)


def _sweep_df():
    """12 M5 bars 00:00-00:55; pivot low @00:10, sweep @00:25, now @00:55."""
    return _df([
        {"high": 101.5, "low": 101.0, "close": 101.2, "volume": 1},  # 00:00
        {"high": 101.4, "low": 101.0, "close": 101.1, "volume": 1},  # 00:05
        {"high": 101.0, "low": 100.0, "close": 100.6, "volume": 1},  # 00:10 pivot low
        {"high": 101.2, "low": 100.8, "close": 101.0, "volume": 1},  # 00:15
        {"high": 101.1, "low": 100.8, "close": 100.9, "volume": 1},  # 00:20
        {"high": 100.6, "low": 99.5, "close": 100.4, "volume": 1},   # 00:25 SWEEP
        {"high": 101.3, "low": 100.9, "close": 101.1, "volume": 1},  # 00:30
        {"high": 101.4, "low": 101.1, "close": 101.3, "volume": 1},  # 00:35
        {"high": 101.5, "low": 101.2, "close": 101.4, "volume": 1},  # 00:40
        {"high": 101.6, "low": 101.3, "close": 101.5, "volume": 1},  # 00:45
        {"high": 101.7, "low": 101.4, "close": 101.6, "volume": 1},  # 00:50
        {"high": 101.8, "low": 101.5, "close": 101.7, "volume": 1},  # 00:55 (now)
    ])


def test_sweep_low_within_window_is_true():
    df = _sweep_df()
    assert sweep_recent(df, pd.to_datetime("2024-01-05 00:55"), lookback_minutes=30) is True


def test_sweep_high_within_window_is_true():
    df = _df([
        {"high": 100.3, "low": 99.9, "close": 100.1, "volume": 1},
        {"high": 100.2, "low": 99.8, "close": 100.0, "volume": 1},
        {"high": 100.4, "low": 99.7, "close": 99.9, "volume": 1},   # pivot high @00:10
        {"high": 100.2, "low": 99.8, "close": 99.9, "volume": 1},
        {"high": 100.1, "low": 99.7, "close": 99.8, "volume": 1},
        {"high": 100.9, "low": 99.6, "close": 99.5, "volume": 1},   # 00:25 SWEEP (pierce + close below)
        {"high": 100.7, "low": 99.5, "close": 99.6, "volume": 1},
    ])
    assert sweep_recent(df, df.index[-1], lookback_minutes=30) is True


def test_sweep_outside_window_is_false():
    # sweep @00:25, now @00:55 -> 30 min ago; 5-min window must hide it
    assert sweep_recent(_sweep_df(), pd.to_datetime("2024-01-05 00:55"), lookback_minutes=5) is False


def test_sweep_noise_window_is_false():
    df = _df([{"high": h, "low": l, "close": c, "volume": 1} for h, l, c in [
        (100.3, 100.0, 100.2), (100.4, 100.1, 100.3), (100.5, 100.2, 100.4),
        (100.4, 100.1, 100.3), (100.3, 100.0, 100.2), (100.4, 100.1, 100.3),
        (100.5, 100.2, 100.4), (100.6, 100.3, 100.5),
    ]])
    assert sweep_recent(df, df.index[-1], lookback_minutes=30) is False