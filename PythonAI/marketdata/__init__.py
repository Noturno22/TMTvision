"""Market data primitives (data-quality foundation)."""

from .bar import MarketBar
from .validator import ValidationResult, validate_ohlc, validate_chronology
from .time_normalize import (
    NormalizedTime,
    TimeNormalizationError,
    normalize_timestamp,
    to_utc,
    localize_naive,
    safe_compare,
    is_aware,
    resolve_timezone,
    EXNESS_SERVER_TZ,
)

__all__ = [
    "MarketBar",
    "ValidationResult",
    "validate_ohlc",
    "validate_chronology",
    "NormalizedTime",
    "TimeNormalizationError",
    "normalize_timestamp",
    "to_utc",
    "localize_naive",
    "safe_compare",
    "is_aware",
    "resolve_timezone",
    "EXNESS_SERVER_TZ",
]
