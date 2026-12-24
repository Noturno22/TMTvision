"""SR (support/resistance) typed contracts.

Foundation only (SR-P1): represents pivots and future SR structures with
explicit origin vs confirmation timestamps/indices. No clustering, zones,
diagonals, or trading decisions.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Mapping


class StructureKind(str, Enum):
    SWING_HIGH = "swing_high"
    SWING_LOW = "swing_low"
    # Extensible for future SR structures (levels/zones/diagonals) without
    # changing pivot semantics.
    LEVEL = "level"
    ZONE = "zone"
    DIAGONAL = "diagonal"


class StructureStatus(str, Enum):
    CANDIDATE = "candidate"      # detected but not yet confirmable/usable
    CONFIRMED = "confirmed"      # confirmation bar observed
    INVALIDATED = "invalidated"  # explicitly invalidated by later evidence
    EXPIRED = "expired"          # aged out by policy (future)


def _require_str(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"invalid_{field}")
    return value


def _require_dt(value: Any, field: str) -> datetime:
    if not isinstance(value, datetime):
        raise ValueError(f"invalid_{field}")
    return value


def _require_int(value: Any, field: str, *, min_value: int = 0) -> int:
    # bool is subclass of int
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"invalid_{field}")
    if value < min_value:
        raise ValueError(f"invalid_{field}")
    return value


def _require_float(value: Any, field: str) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ValueError(f"invalid_{field}")
    v = float(value)
    if not (v == v and abs(v) != float("inf")):
        raise ValueError(f"invalid_{field}")
    return v


@dataclass(frozen=True)
class StructurePoint:
    """A confirmed (or candidate) structural point.

    `origin_*` = where the price event occurred.
    `confirmed_*` = when the algorithm had enough bars to confirm it.
    `usable_from_*` = when a strategy may consume it (defaults to confirmation).
    """

    id: str
    kind: StructureKind
    symbol: str
    timeframe: str
    origin_index: int
    origin_time: datetime
    price: float
    confirmed_index: int
    confirmed_time: datetime
    status: StructureStatus = StructureStatus.CONFIRMED
    usable_from_index: int | None = None
    usable_from_time: datetime | None = None
    source: str = "price_pivot"
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_str(self.id, "id")
        if not isinstance(self.kind, StructureKind):
            raise ValueError("invalid_kind")
        _require_str(self.symbol, "symbol")
        _require_str(self.timeframe, "timeframe")
        oi = _require_int(self.origin_index, "origin_index", min_value=0)
        ot = _require_dt(self.origin_time, "origin_time")
        _require_float(self.price, "price")
        ci = _require_int(self.confirmed_index, "confirmed_index", min_value=0)
        ct = _require_dt(self.confirmed_time, "confirmed_time")
        if not isinstance(self.status, StructureStatus):
            raise ValueError("invalid_status")
        _require_str(self.source, "source")
        if not isinstance(self.metadata, dict):
            raise ValueError("invalid_metadata")

        # No-lookahead contract: confirmation cannot precede origin.
        if ci < oi:
            raise ValueError("confirmation_before_origin")
        if ct < ot:
            raise ValueError("confirmation_time_before_origin_time")

        ufi = self.usable_from_index
        uft = self.usable_from_time
        if ufi is None:
            object.__setattr__(self, "usable_from_index", ci)
            ufi = ci
        if uft is None:
            object.__setattr__(self, "usable_from_time", ct)
            uft = ct
        _require_int(ufi, "usable_from_index", min_value=0)
        _require_dt(uft, "usable_from_time")
        if int(ufi) < ci:
            raise ValueError("usable_before_confirmation")
        if uft < ct:
            raise ValueError("usable_time_before_confirmation_time")

    @property
    def confirmed(self) -> bool:
        return self.status == StructureStatus.CONFIRMED

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["kind"] = self.kind.value
        d["status"] = self.status.value
        d["origin_time"] = self.origin_time.isoformat()
        d["confirmed_time"] = self.confirmed_time.isoformat()
        d["usable_from_time"] = self.usable_from_time.isoformat() if self.usable_from_time else None
        return d

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "StructurePoint":
        def _dt(v: Any, name: str) -> datetime:
            if isinstance(v, datetime):
                return v
            if isinstance(v, str):
                # accept ISO format; naive/aware preserved as encoded
                return datetime.fromisoformat(v)
            raise ValueError(f"invalid_{name}")

        usable_time = data.get("usable_from_time")
        return cls(
            id=str(data["id"]),
            kind=StructureKind(data["kind"]),
            symbol=str(data["symbol"]),
            timeframe=str(data["timeframe"]),
            origin_index=int(data["origin_index"]),
            origin_time=_dt(data["origin_time"], "origin_time"),
            price=float(data["price"]),
            confirmed_index=int(data["confirmed_index"]),
            confirmed_time=_dt(data["confirmed_time"], "confirmed_time"),
            status=StructureStatus(data.get("status", StructureStatus.CONFIRMED.value)),
            usable_from_index=(
                None if data.get("usable_from_index") is None else int(data["usable_from_index"])
            ),
            usable_from_time=(None if usable_time is None else _dt(usable_time, "usable_from_time")),
            source=str(data.get("source", "price_pivot")),
            metadata=dict(data.get("metadata") or {}),
        )
