import pandas as pd

from strategies.aurum.confirmation import confirm_signal
from strategies.aurum.structure import Zone

ZONE = Zone("bull", 100, 101, 99, pd.Timestamp("2024-01-05 00:30"))


def _make_df(rows):
    index = pd.date_range("2024-01-04 23:55", periods=len(rows), freq="5min")
    cols = ["open", "high", "low", "close"]
    return pd.DataFrame(rows, columns=cols, index=index)


def test_confirm_signal_pin_in_zone():
    rows = [
        (100.55, 100.75, 100.45, 100.65),
        (100.65, 100.90, 100.60, 100.80),
        (100.80, 101.05, 100.75, 100.95),
        (100.95, 101.15, 100.85, 101.00),
        (101.00, 101.15, 100.80, 100.90),
        (100.90, 101.00, 100.55, 100.70),
        (100.70, 101.05, 100.30, 100.95),
    ]
    df = _make_df(rows)
    cand = confirm_signal(df, ZONE)
    assert cand is not None
    assert cand.direction == "long"
    assert cand.entry_price == 100.95


def test_confirm_signal_none_outside_zone():
    rows = [
        (98.0, 98.2, 97.9, 98.1),
        (98.1, 98.3, 98.0, 98.2),
        (98.2, 98.4, 98.1, 98.3),
        (98.3, 98.5, 98.2, 98.4),
        (98.4, 98.6, 98.3, 98.5),
        (98.5, 98.7, 98.4, 98.6),
        (98.6, 98.8, 98.5, 98.7),
    ]
    df = _make_df(rows)
    assert confirm_signal(df, ZONE) is None


def test_confirm_signal_requires_absorption():
    rows = [
        (99.0, 99.4, 98.9, 99.3),
        (99.3, 99.7, 99.2, 99.6),
        (99.6, 100.0, 99.5, 99.9),
        (99.9, 100.3, 99.8, 100.2),
        (100.2, 100.6, 100.1, 100.5),
        (100.5, 100.9, 100.4, 100.8),
        (100.8, 101.2, 100.7, 101.1),
    ]
    df = _make_df(rows)
    assert confirm_signal(df, ZONE) is None


def test_confirm_signal_engulfing():
    rows = [
        (99.8, 100.0, 99.7, 99.9),
        (99.9, 100.4, 99.8, 100.3),
        (100.3, 100.8, 100.2, 100.7),
        (100.7, 101.0, 100.5, 100.9),
        (100.9, 101.0, 100.3, 100.6),  # first two of last three touch zone
        (100.6, 100.9, 100.0, 100.5),
        (100.5, 101.3, 100.4, 101.2),  # bullish engulfing of preceding bar
    ]
    df = _make_df(rows)
    cand = confirm_signal(df, ZONE)
    assert cand is not None
    assert cand.direction == "long"