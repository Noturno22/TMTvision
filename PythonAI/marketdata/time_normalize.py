from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone, tzinfo
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


AmbiguousPolicy = Literal["raise", "earliest", "latest"]
NonexistentPolicy = Literal["raise", "shift_forward"]

EXNESS_SERVER_TZ = None  # Unknown/pending confirmation. Do NOT assume.
DEFAULT_EXNESS_CONVENTION = "unknown_server_tz"


class TimeNormalizationError(ValueError):
    """Raised when a timestamp cannot be normalized safely."""


@dataclass(frozen=True)
class NormalizedTime:
    original: datetime
    utc: datetime | None
    source_tz: str | None
    is_aware: bool
    status: str
    reason: str

    @property
    def instant_preserved(self) -> datetime:
        return self.original


def is_aware(ts: datetime) -> bool:
    if not isinstance(ts, datetime):
        raise TimeNormalizationError("invalid_type:timestamp")
    return ts.tzinfo is not None and ts.utcoffset() is not None


def _tz_name(tz: tzinfo | None) -> str | None:
    if tz is None:
        return None
    key = getattr(tz, "key", None)
    if key:
        return str(key)
    name = tz.tzname(None)
    return str(name) if name else tz.__class__.__name__


def resolve_timezone(source_tz: str | tzinfo | None) -> tzinfo | None:
    if source_tz is None:
        return None
    if isinstance(source_tz, tzinfo):
        return source_tz
    if not isinstance(source_tz, str) or not source_tz.strip():
        raise TimeNormalizationError("invalid_timezone_config")
    name = source_tz.strip()
    if name.upper() == "UTC":
        return timezone.utc
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise TimeNormalizationError(f"unknown_timezone:{name}") from exc


def _validate_timestamp(ts: Any) -> datetime:
    if not isinstance(ts, datetime):
        raise TimeNormalizationError("invalid_type:timestamp")
    return ts


def _round_trip_same(local_naive: datetime, tz: tzinfo, fold: int) -> bool:
    candidate = local_naive.replace(tzinfo=tz, fold=fold)
    try:
        back = candidate.astimezone(timezone.utc).astimezone(tz).replace(tzinfo=None)
    except Exception as exc:
        raise TimeNormalizationError("invalid_timezone_conversion") from exc
    return back == local_naive


def _is_ambiguous(local_naive: datetime, tz: tzinfo) -> bool:
    c0 = local_naive.replace(tzinfo=tz, fold=0)
    c1 = local_naive.replace(tzinfo=tz, fold=1)
    off0 = c0.utcoffset()
    off1 = c1.utcoffset()
    if off0 == off1:
        return False
    # both folds must represent the same wall time
    return _round_trip_same(local_naive, tz, 0) and _round_trip_same(local_naive, tz, 1)


def _is_nonexistent(local_naive: datetime, tz: tzinfo) -> bool:
    # nonexistent if neither fold round-trips to the same wall time
    return not _round_trip_same(local_naive, tz, 0) and not _round_trip_same(local_naive, tz, 1)


def _resolve_nonexistent_shift_forward(
    ts: datetime,
    tz: tzinfo,
    *,
    ambiguous: AmbiguousPolicy,
) -> datetime:
    """Resolve a nonexistent local time by finding the next valid wall minute.

    Scans minute-by-minute (not coarse fixed jumps) up to 6 hours to locate the
    first local wall time that exists in the target timezone. If no valid time
    is found, conversion is blocked. This covers real DST gaps (30/45/60/120 min)
    without guessing.
    """
    # Preserve second/microsecond offset from the requested minute boundary? For
    # market bars we expect minute precision; keep original seconds/micros by
    # applying the same offset to the discovered valid minute when possible.
    base = ts.replace(second=0, microsecond=0)
    seconds = timedelta(seconds=ts.second, microseconds=ts.microsecond)
    for i in range(1, 6 * 60 + 1):  # 1-minute steps, max 6 hours
        candidate_wall = base + timedelta(minutes=i)
        if _is_nonexistent(candidate_wall, tz):
            continue
        # Re-apply original intra-minute offset only if it still lands on a valid time.
        candidate = candidate_wall + seconds
        if _is_nonexistent(candidate, tz):
            candidate = candidate_wall
        if _is_ambiguous(candidate, tz):
            fold = 1 if ambiguous == "latest" else 0
            return candidate.replace(tzinfo=tz, fold=fold)
        return candidate.replace(tzinfo=tz, fold=0)
    raise TimeNormalizationError("nonexistent_local_time_unresolvable")


def localize_naive(
    ts: datetime,
    source_tz: str | tzinfo,
    *,
    ambiguous: AmbiguousPolicy = "raise",
    nonexistent: NonexistentPolicy = "raise",
) -> datetime:
    """Localize a naive datetime with explicit DST handling. Never assumes UTC."""
    ts = _validate_timestamp(ts)
    if is_aware(ts):
        raise TimeNormalizationError("timestamp_already_aware")
    tz = resolve_timezone(source_tz)
    if tz is None:
        raise TimeNormalizationError("missing_source_timezone")
    if ambiguous not in ("raise", "earliest", "latest"):
        raise TimeNormalizationError("invalid_ambiguous_policy")
    if nonexistent not in ("raise", "shift_forward"):
        raise TimeNormalizationError("invalid_nonexistent_policy")

    if _is_nonexistent(ts, tz):
        if nonexistent == "raise":
            raise TimeNormalizationError("nonexistent_local_time")
        return _resolve_nonexistent_shift_forward(ts, tz, ambiguous=ambiguous)

    if _is_ambiguous(ts, tz):
        if ambiguous == "raise":
            raise TimeNormalizationError("ambiguous_local_time")
        fold = 0 if ambiguous == "earliest" else 1
        return ts.replace(tzinfo=tz, fold=fold)

    return ts.replace(tzinfo=tz, fold=0)


def to_utc(
    ts: datetime,
    *,
    source_tz: str | tzinfo | None = None,
    ambiguous: AmbiguousPolicy = "raise",
    nonexistent: NonexistentPolicy = "raise",
) -> datetime:
    """Convert timestamp to UTC explicitly.

    - aware timestamps are converted directly.
    - naive timestamps require explicit source_tz (never assumed UTC).
    """
    ts = _validate_timestamp(ts)
    if is_aware(ts):
        return ts.astimezone(timezone.utc)
    if source_tz is None:
        raise TimeNormalizationError("utc_conversion_requires_source_tz")
    localized = localize_naive(ts, source_tz, ambiguous=ambiguous, nonexistent=nonexistent)
    return localized.astimezone(timezone.utc)


def normalize_timestamp(
    ts: datetime,
    *,
    source_tz: str | tzinfo | None = None,
    ambiguous: AmbiguousPolicy = "raise",
    nonexistent: NonexistentPolicy = "raise",
) -> NormalizedTime:
    """Normalize timestamp while preserving origin and making UTC explicit.

    Naive timestamps without source_tz are NOT assumed UTC; utc is None.
    """
    ts = _validate_timestamp(ts)
    aware = is_aware(ts)

    if aware:
        if source_tz is not None:
            # source_tz is informational when ts is already aware; do not reinterpret instant
            tz = resolve_timezone(source_tz)
            src_name = _tz_name(tz)
        else:
            src_name = _tz_name(ts.tzinfo)
        return NormalizedTime(
            original=ts,
            utc=ts.astimezone(timezone.utc),
            source_tz=src_name,
            is_aware=True,
            status="aware_converted_to_utc",
            reason="ok",
        )

    tz = resolve_timezone(source_tz)
    if tz is None:
        return NormalizedTime(
            original=ts,
            utc=None,
            source_tz=None,
            is_aware=False,
            status="naive_unknown_timezone",
            reason="source_timezone_unknown",
        )

    localized = localize_naive(ts, tz, ambiguous=ambiguous, nonexistent=nonexistent)
    return NormalizedTime(
        original=ts,
        utc=localized.astimezone(timezone.utc),
        source_tz=_tz_name(tz),
        is_aware=False,
        status="localized_to_utc",
        reason="ok",
    )


def safe_compare(a: datetime, b: datetime) -> int:
    """Compare instants safely.

    - both aware: compare instants (Python does this correctly across timezones).
    - both naive: compare only as naive (no tz assumption) and return result.
    - mixed aware/naive: raise (unsafe).
    """
    a = _validate_timestamp(a)
    b = _validate_timestamp(b)
    a_aware = is_aware(a)
    b_aware = is_aware(b)
    if a_aware != b_aware:
        raise TimeNormalizationError("unsafe_compare_mixed_aware_naive")
    if a < b:
        return -1
    if a > b:
        return 1
    return 0
