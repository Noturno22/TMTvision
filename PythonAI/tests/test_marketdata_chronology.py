from datetime import datetime, timezone, timedelta

import pytest

from marketdata.bar import MarketBar
from marketdata.validator import validate_chronology


def _bar(ts, **kw):
    base = dict(timestamp=ts, open=100.0, high=110.0, low=90.0, close=105.0, volume=1.0)
    base.update(kw)
    return MarketBar(**base)


def test_valid_chronology_passes():
    bars = [
        _bar(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)),
        _bar(datetime(2026, 1, 1, 0, 5, tzinfo=timezone.utc)),
        _bar(datetime(2026, 1, 1, 0, 10, tzinfo=timezone.utc)),
    ]
    res = validate_chronology(bars, timeframe="M5")
    assert res.ok is True
    assert res.reason == "ok"


def test_non_monotonic_detected_with_index_ts():
    bars = [
        _bar(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)),
        _bar(datetime(2026, 1, 1, 0, 10, tzinfo=timezone.utc)),
        _bar(datetime(2026, 1, 1, 0, 5, tzinfo=timezone.utc)),  # goes back
    ]
    res = validate_chronology(bars)
    assert res.ok is False
    assert res.reason == "non_monotonic_timestamp"
    assert res.index == 2
    assert res.timestamp == "2026-01-01T00:05:00+00:00"


def test_duplicate_detected_with_index_ts():
    ts = datetime(2026, 1, 1, 0, 5, tzinfo=timezone.utc)
    bars = [
        _bar(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)),
        _bar(ts),
        _bar(ts),
    ]
    res = validate_chronology(bars)
    assert res.ok is False
    assert res.reason == "duplicate_timestamp"
    assert res.index == 2
    assert res.timestamp == ts.isoformat()


def test_gap_detected_with_index_ts_m5():
    bars = [
        _bar(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)),
        _bar(datetime(2026, 1, 1, 0, 5, tzinfo=timezone.utc)),
        _bar(datetime(2026, 1, 1, 0, 20, tzinfo=timezone.utc)),  # 15 min gap for M5
    ]
    res = validate_chronology(bars, timeframe="M5")
    assert res.ok is False
    assert res.reason == "timestamp_gap"
    assert res.index == 2
    assert res.timestamp == "2026-01-01T00:20:00+00:00"


def test_no_gap_when_exact_timeframe_step():
    bars = [
        _bar(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)),
        _bar(datetime(2026, 1, 1, 0, 15, tzinfo=timezone.utc)),
    ]
    res = validate_chronology(bars, timeframe="M15")
    assert res.ok is True


def test_gap_check_uses_expected_delta():
    bars = [
        _bar(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)),
        _bar(datetime(2026, 1, 1, 0, 10, tzinfo=timezone.utc)),
    ]
    res = validate_chronology(bars, expected_delta=timedelta(minutes=5))
    assert res.ok is False
    assert res.reason == "timestamp_gap"
    assert res.index == 1


def test_invalid_timestamp_type_detected():
    bars = [
        _bar(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)),
        {"timestamp": "2026-01-01 00:05:00", "open": 1, "high": 2, "low": 0.5, "close": 1.5},
    ]
    res = validate_chronology(bars, timeframe="M5")
    assert res.ok is False
    assert res.reason == "invalid_timestamp"
    assert res.index == 1
    assert "2026-01-01" in (res.timestamp or "")


def test_missing_timestamp_detected():
    bars = [
        _bar(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)),
        {"open": 1, "high": 2, "low": 0.5, "close": 1.5},
    ]
    res = validate_chronology(bars)
    assert res.ok is False
    assert res.reason == "missing_timestamp"
    assert res.index == 1
    assert res.timestamp is None


def test_empty_sequence_is_valid():
    assert validate_chronology([]).ok is True


def test_single_bar_is_valid():
    res = validate_chronology([_bar(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc))], timeframe="H1")
    assert res.ok is True


def test_unsupported_timeframe_raises():
    bars = [_bar(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc))]
    with pytest.raises(ValueError):
        validate_chronology(bars, timeframe="M7")


def test_deterministic():
    bars = [
        _bar(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)),
        _bar(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)),
    ]
    results = [validate_chronology(bars) for _ in range(5)]
    assert all(r.reason == "duplicate_timestamp" and r.index == 1 for r in results)
