import pandas as pd

from strategies.aurum.bias import compute_bias, compute_bias_series


def _trend(closes):
    n = len(closes)
    index = pd.date_range("2024-01-01", periods=n, freq="1h")
    opens = [100.0] + list(closes[:-1])
    lows = [c - 0.3 for c in closes]
    highs = [c + 0.3 for c in closes]
    return pd.DataFrame(
        {"open": opens, "high": highs, "low": lows, "close": closes, "volume": 100.0},
        index=index,
    )


def test_bias_bull():
    closes = [100.0 + 0.5 * k for k in range(120)]
    b = compute_bias(_trend(closes))
    assert b.direction == "bull"
    assert b.regime == "normal"


def test_bias_bear():
    closes = [100.0 - 0.5 * k for k in range(120)]
    b = compute_bias(_trend(closes))
    assert b.direction == "bear"


def test_bias_flat_neutral_dead():
    closes = [100.0] * 60
    b = compute_bias(_trend(closes))
    assert b.direction == "neutral"
    assert b.regime == "dead"


def test_bias_bull_sma_mode():
    closes = [100.0 + 0.5 * k for k in range(260)]
    b = compute_bias_series(_trend(closes), ma="sma", fast=21, slow=210).iloc[-1]
    assert b["direction"] == "bull"


def test_bias_bear_sma_mode():
    closes = [100.0 - 0.5 * k for k in range(260)]
    b = compute_bias_series(_trend(closes), ma="sma", fast=21, slow=210).iloc[-1]
    assert b["direction"] == "bear"