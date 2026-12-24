from datetime import datetime, timezone

import pytest

from strategies.sr.contracts import StructureKind, StructurePoint, StructureStatus


def _p(**kw):
    base = dict(
        id="XAUUSD|M15|swing_high|10|100.5",
        kind=StructureKind.SWING_HIGH,
        symbol="XAUUSD",
        timeframe="M15",
        origin_index=10,
        origin_time=datetime(2024, 1, 1, 0, 0),
        price=100.5,
        confirmed_index=12,
        confirmed_time=datetime(2024, 1, 1, 0, 30),
        status=StructureStatus.CONFIRMED,
        source="price_pivot",
        metadata={"left": 2, "right": 2},
    )
    base.update(kw)
    return StructurePoint(**base)


def test_contract_roundtrip_and_stable_id():
    p = _p()
    d = p.to_dict()
    p2 = StructurePoint.from_dict(d)
    assert p2 == p
    assert p2.id == p.id
    assert d["kind"] == "swing_high"
    assert d["status"] == "confirmed"


def test_contract_usable_defaults_to_confirmation():
    p = _p(usable_from_index=None, usable_from_time=None)
    assert p.usable_from_index == p.confirmed_index
    assert p.usable_from_time == p.confirmed_time


def test_contract_rejects_confirmation_before_origin():
    with pytest.raises(ValueError, match="confirmation_before_origin"):
        _p(confirmed_index=9)
    with pytest.raises(ValueError, match="confirmation_time_before_origin_time"):
        _p(confirmed_time=datetime(2023, 12, 31))


def test_contract_rejects_usable_before_confirmation():
    with pytest.raises(ValueError, match="usable_before_confirmation"):
        _p(usable_from_index=11)
    with pytest.raises(ValueError, match="usable_time_before_confirmation_time"):
        _p(usable_from_time=datetime(2024, 1, 1, 0, 15))


def test_contract_rejects_invalid_kind_status():
    with pytest.raises(ValueError):
        _p(kind="bad")
    with pytest.raises(ValueError):
        _p(status="bad")


def test_contract_requires_origin_and_confirmation_fields():
    with pytest.raises(ValueError):
        _p(origin_index=-1)
    with pytest.raises(ValueError):
        _p(confirmed_index="x")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        _p(price=float("nan"))


def test_contract_preserves_aware_timestamps():
    p = _p(
        origin_time=datetime(2024, 1, 1, 0, 0, tzinfo=timezone.utc),
        confirmed_time=datetime(2024, 1, 1, 0, 30, tzinfo=timezone.utc),
        usable_from_time=datetime(2024, 1, 1, 0, 30, tzinfo=timezone.utc),
    )
    d = p.to_dict()
    p2 = StructurePoint.from_dict(d)
    assert p2.origin_time.tzinfo is not None
    assert p2.confirmed_time.utcoffset().total_seconds() == 0
