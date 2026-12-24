from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import math
from typing import Any, Mapping, Sequence

from .bar import MarketBar

REQUIRED_FIELDS = ("timestamp", "open", "high", "low", "close")
PRICE_FIELDS = ("open", "high", "low", "close")

_TIMEFRAME_DELTAS: dict[str, timedelta] = {
    "M1": timedelta(minutes=1),
    "M5": timedelta(minutes=5),
    "M15": timedelta(minutes=15),
    "M30": timedelta(minutes=30),
    "H1": timedelta(hours=1),
    "H4": timedelta(hours=4),
    "D1": timedelta(days=1),
}


@dataclass(frozen=True)
class ValidationResult:
    ok: bool
    reason: str = "ok"
    index: int | None = None
    timestamp: str | None = None

    @property
    def is_valid(self) -> bool:
        return self.ok


def _is_number(value: Any) -> bool:
    # bool is a subclass of int; reject it as a numeric price/timestamp value.
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _get(bar: Any, field: str) -> tuple[bool, Any]:
    if isinstance(bar, Mapping):
        if field not in bar:
            return False, None
        return True, bar[field]
    if not hasattr(bar, field):
        return False, None
    return True, getattr(bar, field)


def validate_ohlc(bar: MarketBar | Mapping[str, Any] | Any) -> ValidationResult:
    """Validate an OHLC candle deterministically.

    Returns ValidationResult(ok=False, reason=<technical reason>) for invalid input.
    No session/freshness/MTF/strategy rules are applied here.
    """
    # required fields present
    for field in REQUIRED_FIELDS:
        present, _ = _get(bar, field)
        if not present:
            return ValidationResult(False, f"missing_field:{field}")

    # timestamp
    _, ts = _get(bar, "timestamp")
    if not isinstance(ts, datetime) or isinstance(ts, bool):
        return ValidationResult(False, "invalid_type:timestamp")

    # numeric + finite + positive prices
    values: dict[str, float] = {}
    for field in PRICE_FIELDS:
        _, value = _get(bar, field)
        if not _is_number(value):
            return ValidationResult(False, f"invalid_type:{field}")
        num = float(value)
        if not math.isfinite(num):
            return ValidationResult(False, f"non_finite:{field}")
        if num <= 0:
            return ValidationResult(False, f"non_positive:{field}")
        values[field] = num

    # optional volume: when present, must be numeric, finite, non-negative
    present_vol, vol = _get(bar, "volume")
    if present_vol and vol is not None:
        if not _is_number(vol):
            return ValidationResult(False, "invalid_type:volume")
        if not math.isfinite(float(vol)):
            return ValidationResult(False, "non_finite:volume")
        if float(vol) < 0:
            return ValidationResult(False, "negative_volume:volume")

    o = values["open"]
    h = values["high"]
    l = values["low"]
    c = values["close"]

    if h < l:
        return ValidationResult(False, "high_below_low")
    if h < o:
        return ValidationResult(False, "high_below_open")
    if h < c:
        return ValidationResult(False, "high_below_close")
    if l > o:
        return ValidationResult(False, "low_above_open")
    if l > c:
        return ValidationResult(False, "low_above_close")

    return ValidationResult(True, "ok")


def _ts_to_str(ts: datetime) -> str:
    return ts.isoformat()


def _resolve_expected_delta(
    timeframe: str | timedelta | None,
    expected_delta: timedelta | None,
) -> timedelta | None:
    if expected_delta is not None:
        if not isinstance(expected_delta, timedelta) or expected_delta <= timedelta(0):
            raise ValueError("expected_delta must be a positive timedelta")
        return expected_delta
    if timeframe is None:
        return None
    if isinstance(timeframe, timedelta):
        if timeframe <= timedelta(0):
            raise ValueError("timeframe timedelta must be positive")
        return timeframe
    key = str(timeframe).strip().upper()
    if key not in _TIMEFRAME_DELTAS:
        raise ValueError(f"unsupported_timeframe:{timeframe}")
    return _TIMEFRAME_DELTAS[key]


def validate_chronology(
    bars: Sequence[MarketBar | Mapping[str, Any] | Any],
    timeframe: str | timedelta | None = None,
    expected_delta: timedelta | None = None,
) -> ValidationResult:
    """Validate chronological integrity of a bar sequence.

    Checks (in order): timestamp present/valid datetime, strict ascending order,
    duplicates, and gaps by timeframe when timeframe/expected_delta is provided.
    Returns the first failure with index and timestamp for auditability.
    """
    delta = _resolve_expected_delta(timeframe, expected_delta)
    prev_ts: datetime | None = None

    for i, bar in enumerate(bars):
        present, ts = _get(bar, "timestamp")
        if not present:
            return ValidationResult(False, "missing_timestamp", index=i, timestamp=None)
        if not isinstance(ts, datetime) or isinstance(ts, bool):
            return ValidationResult(False, "invalid_timestamp", index=i, timestamp=repr(ts))

        ts_str = _ts_to_str(ts)
        if prev_ts is not None:
            try:
                if ts == prev_ts:
                    return ValidationResult(False, "duplicate_timestamp", index=i, timestamp=ts_str)
                if ts < prev_ts:
                    return ValidationResult(False, "non_monotonic_timestamp", index=i, timestamp=ts_str)
            except TypeError:
                # mixed tz-aware/naive or otherwise non-comparable
                return ValidationResult(False, "invalid_timestamp_comparison", index=i, timestamp=ts_str)

            if delta is not None:
                gap = ts - prev_ts
                if gap > delta:
                    return ValidationResult(
                        False,
                        "timestamp_gap",
                        index=i,
                        timestamp=ts_str,
                    )

        prev_ts = ts

    return ValidationResult(True, "ok")
