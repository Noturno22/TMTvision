from datetime import datetime, timezone

import pytest

from marketdata.bar import MarketBar
from marketdata.validator import validate_ohlc


def _bar(**kw):
    base = dict(
        timestamp=datetime(2026, 1, 2, 12, 0, tzinfo=timezone.utc),
        open=100.0,
        high=110.0,
        low=90.0,
        close=105.0,
        volume=123.0,
    )
    base.update(kw)
    return MarketBar(**base)


def test_valid_candle_passes():
    res = validate_ohlc(_bar())
    assert res.ok is True
    assert res.is_valid is True
    assert res.reason == "ok"


def test_valid_candle_from_mapping_passes():
    res = validate_ohlc({
        "timestamp": datetime(2026, 1, 2, 12, 0, tzinfo=timezone.utc),
        "open": 100.0, "high": 110.0, "low": 90.0, "close": 105.0, "volume": 1.0,
    })
    assert res.ok is True


def test_high_below_open_rejected():
    res = validate_ohlc(_bar(open=100.0, high=99.0, low=90.0, close=95.0))
    assert res.ok is False
    assert res.reason == "high_below_open"


def test_high_below_close_rejected():
    res = validate_ohlc(_bar(open=100.0, high=104.0, low=90.0, close=105.0))
    assert res.ok is False
    assert res.reason == "high_below_close"


def test_low_above_open_rejected():
    res = validate_ohlc(_bar(open=100.0, high=110.0, low=101.0, close=105.0))
    assert res.ok is False
    assert res.reason == "low_above_open"


def test_low_above_close_rejected():
    # open is above low so only low>close triggers
    res = validate_ohlc(_bar(open=107.0, high=110.0, low=106.0, close=105.0))
    assert res.ok is False
    assert res.reason == "low_above_close"


def test_high_below_low_rejected():
    # set open/close inside impossible range so first failing rule is high_below_low
    res = validate_ohlc(_bar(open=100.0, high=99.0, low=101.0, close=100.0))
    assert res.ok is False
    assert res.reason == "high_below_low"


@pytest.mark.parametrize("field,value", [
    ("open", 0.0), ("high", 0.0), ("low", 0.0), ("close", 0.0),
    ("open", -1.0), ("high", -1.0), ("low", -1.0), ("close", -1.0),
])
def test_zero_or_negative_prices_rejected(field, value):
    res = validate_ohlc(_bar(**{field: value}))
    assert res.ok is False
    assert res.reason == f"non_positive:{field}"


@pytest.mark.parametrize("field", ["open", "high", "low", "close"])
def test_nan_rejected(field):
    res = validate_ohlc(_bar(**{field: float("nan")}))
    assert res.ok is False
    assert res.reason == f"non_finite:{field}"


@pytest.mark.parametrize("field,value", [
    ("open", float("inf")), ("high", float("inf")), ("low", float("inf")), ("close", float("inf")),
    ("open", float("-inf")), ("high", float("-inf")), ("low", float("-inf")), ("close", float("-inf")),
])
def test_infinite_rejected(field, value):
    res = validate_ohlc(_bar(**{field: value}))
    assert res.ok is False
    assert res.reason == f"non_finite:{field}"


@pytest.mark.parametrize("field", ["timestamp", "open", "high", "low", "close"])
def test_missing_required_field_rejected(field):
    data = {
        "timestamp": datetime(2026, 1, 2, 12, 0, tzinfo=timezone.utc),
        "open": 100.0, "high": 110.0, "low": 90.0, "close": 105.0,
    }
    data.pop(field)
    res = validate_ohlc(data)
    assert res.ok is False
    assert res.reason == f"missing_field:{field}"


@pytest.mark.parametrize("field,bad", [
    ("timestamp", "2026-01-02"), ("timestamp", 123),
    ("open", "100"), ("high", None), ("low", [90.0]), ("close", {"v": 1}),
])
def test_invalid_types_rejected(field, bad):
    res = validate_ohlc(_bar(**{field: bad}) if field != "timestamp" else {
        "timestamp": bad, "open": 100.0, "high": 110.0, "low": 90.0, "close": 105.0,
    })
    assert res.ok is False
    assert res.reason == f"invalid_type:{field}"


def test_bool_rejected_as_numeric():
    # bool is subclass of int in Python; must not be accepted as price
    res = validate_ohlc(_bar(open=True))
    assert res.ok is False
    assert res.reason == "invalid_type:open"


def test_negative_volume_rejected():
    res = validate_ohlc(_bar(volume=-1.0))
    assert res.ok is False
    assert res.reason == "negative_volume:volume"


def test_nan_volume_rejected():
    res = validate_ohlc(_bar(volume=float("nan")))
    assert res.ok is False
    assert res.reason == "non_finite:volume"


def test_missing_volume_allowed():
    data = {
        "timestamp": datetime(2026, 1, 2, 12, 0, tzinfo=timezone.utc),
        "open": 100.0, "high": 110.0, "low": 90.0, "close": 105.0,
    }
    res = validate_ohlc(data)
    assert res.ok is True


def test_reason_is_auditable_string():
    # unambiguous: only high<open fails
    res = validate_ohlc(_bar(open=100.0, high=99.0, low=90.0, close=95.0))
    assert res.ok is False
    assert isinstance(res.reason, str)
    assert res.reason != ""
    # reason identifies category and is machine-readable
    assert res.reason == "high_below_open"


def test_deterministic():
    bar = _bar()
    results = [validate_ohlc(bar) for _ in range(5)]
    assert all(r.ok for r in results)
    assert len({r.reason for r in results}) == 1
