from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

import pytest

from marketdata.time_normalize import (
    EXNESS_SERVER_TZ,
    TimeNormalizationError,
    is_aware,
    localize_naive,
    normalize_timestamp,
    resolve_timezone,
    safe_compare,
    to_utc,
)


def test_timestamp_utc_aware():
    ts = datetime(2026, 1, 2, 12, 0, tzinfo=timezone.utc)
    n = normalize_timestamp(ts)
    assert n.is_aware is True
    assert n.utc == ts
    assert n.original == ts
    assert n.instant_preserved == ts
    assert n.reason == "ok"


def test_timestamp_with_offset_converts_to_utc_preserves_instant():
    ts = datetime(2026, 1, 2, 12, 0, tzinfo=timezone(timedelta(hours=2)))  # 10:00 UTC
    n = normalize_timestamp(ts)
    assert n.is_aware is True
    assert n.utc == datetime(2026, 1, 2, 10, 0, tzinfo=timezone.utc)
    assert n.original == ts
    # instant preserved
    assert n.utc.timestamp() == ts.timestamp()


def test_naive_timestamp_not_assumed_utc():
    ts = datetime(2026, 1, 2, 12, 0)  # naive
    n = normalize_timestamp(ts)
    assert n.is_aware is False
    assert n.utc is None
    assert n.source_tz is None
    assert n.status == "naive_unknown_timezone"
    assert n.reason == "source_timezone_unknown"
    assert n.original == ts


def test_explicit_conversion_naive_to_utc_requires_source():
    ts = datetime(2026, 1, 2, 12, 0)
    with pytest.raises(TimeNormalizationError) as e:
        to_utc(ts)
    assert str(e.value) == "utc_conversion_requires_source_tz"


def test_explicit_conversion_naive_with_known_source():
    ts = datetime(2026, 1, 2, 12, 0)  # naive local
    out = to_utc(ts, source_tz="Europe/Lisbon")
    # Lisbon in January is UTC+0
    assert out == datetime(2026, 1, 2, 12, 0, tzinfo=timezone.utc)


def test_explicit_conversion_naive_new_york_winter():
    ts = datetime(2026, 1, 2, 12, 0)  # naive NY
    out = to_utc(ts, source_tz="America/New_York")
    assert out == datetime(2026, 1, 2, 17, 0, tzinfo=timezone.utc)


def test_ambiguous_timestamp_raises_by_default():
    # US fall back 2024-11-03 01:30 happens twice
    ts = datetime(2024, 11, 3, 1, 30)
    with pytest.raises(TimeNormalizationError) as e:
        to_utc(ts, source_tz="America/New_York")
    assert str(e.value) == "ambiguous_local_time"


def test_ambiguous_timestamp_earliest_latest():
    ts = datetime(2024, 11, 3, 1, 30)
    earliest = to_utc(ts, source_tz="America/New_York", ambiguous="earliest")
    latest = to_utc(ts, source_tz="America/New_York", ambiguous="latest")
    # earliest is DST (UTC-4) => 05:30 UTC; latest is standard (UTC-5) => 06:30 UTC
    assert earliest == datetime(2024, 11, 3, 5, 30, tzinfo=timezone.utc)
    assert latest == datetime(2024, 11, 3, 6, 30, tzinfo=timezone.utc)
    assert earliest < latest


def test_nonexistent_timestamp_raises_by_default():
    # US spring forward 2024-03-10 02:30 does not exist
    ts = datetime(2024, 3, 10, 2, 30)
    with pytest.raises(TimeNormalizationError) as e:
        to_utc(ts, source_tz="America/New_York")
    assert str(e.value) == "nonexistent_local_time"


def test_nonexistent_timestamp_shift_forward_us():
    ts = datetime(2024, 3, 10, 2, 30)
    out = to_utc(ts, source_tz="America/New_York", nonexistent="shift_forward")
    # shifted forward to first valid local minute: 03:00 EDT = 07:00 UTC
    assert out == datetime(2024, 3, 10, 7, 0, tzinfo=timezone.utc)


def test_nonexistent_timestamp_shift_forward_europe_lisbon():
    # EU DST starts 2024-03-31: 01:00 UTC jumps to 02:00 WEST; 01:30 local does not exist.
    ts = datetime(2024, 3, 31, 1, 30)
    out = to_utc(ts, source_tz="Europe/Lisbon", nonexistent="shift_forward")
    # next valid local minute is 02:00 WEST = 01:00 UTC
    assert out == datetime(2024, 3, 31, 1, 0, tzinfo=timezone.utc)


def test_nonexistent_timestamp_shift_forward_lord_howe_30min():
    # Lord Howe (Australia/Lord_Howe) has a 30-minute DST shift.
    # 2021-10-03: 01:59:59 +10:30 then jumps to 02:30:00 +11:00; 02:00-02:29 do not exist.
    ts = datetime(2021, 10, 3, 2, 5)
    out = to_utc(ts, source_tz="Australia/Lord_Howe", nonexistent="shift_forward")
    # first valid local minute is 02:30 LHDT (+11:00) = 15:30 UTC previous day? compute:
    # 2021-10-03 02:30 +11:00 == 2021-10-02 15:30 UTC
    assert out == datetime(2021, 10, 2, 15, 30, tzinfo=timezone.utc)


def test_ambiguous_europe_lisbon_earliest_latest():
    # EU DST ends 2024-10-27: 02:00 local repeats (01:00 UTC WEST, then 01:00 UTC becomes 01:00 WET)
    ts = datetime(2024, 10, 27, 1, 30)
    earliest = to_utc(ts, source_tz="Europe/Lisbon", ambiguous="earliest")
    latest = to_utc(ts, source_tz="Europe/Lisbon", ambiguous="latest")
    assert earliest == datetime(2024, 10, 27, 0, 30, tzinfo=timezone.utc)  # WEST +1
    assert latest == datetime(2024, 10, 27, 1, 30, tzinfo=timezone.utc)    # WET +0
    assert earliest < latest


def test_shift_forward_invalid_policy_rejected():
    ts = datetime(2026, 1, 1, 12, 0)
    with pytest.raises(TimeNormalizationError):
        localize_naive(ts, "America/New_York", ambiguous="bad")  # type: ignore[arg-type]


def test_shift_forward_invalid_nonexistent_policy_rejected():
    ts = datetime(2024, 3, 10, 2, 30)
    with pytest.raises(TimeNormalizationError):
        localize_naive(ts, "America/New_York", nonexistent="skip")  # type: ignore[arg-type]


def test_comparison_between_timezones_safe():
    # same instant expressed in different zones
    a = datetime(2026, 1, 2, 10, 0, tzinfo=timezone.utc)
    b = datetime(2026, 1, 2, 12, 0, tzinfo=timezone(timedelta(hours=2)))
    assert safe_compare(a, b) == 0


def test_comparison_different_instants():
    a = datetime(2026, 1, 2, 10, 0, tzinfo=timezone.utc)
    b = datetime(2026, 1, 2, 11, 0, tzinfo=timezone.utc)
    assert safe_compare(a, b) == -1
    assert safe_compare(b, a) == 1


def test_mixed_aware_naive_comparison_rejected():
    a = datetime(2026, 1, 2, 10, 0, tzinfo=timezone.utc)
    b = datetime(2026, 1, 2, 10, 0)
    with pytest.raises(TimeNormalizationError) as e:
        safe_compare(a, b)
    assert str(e.value) == "unsafe_compare_mixed_aware_naive"


def test_preserves_original_instant_aware():
    ts = datetime(2026, 6, 1, 15, 30, tzinfo=ZoneInfo("America/New_York"))
    n = normalize_timestamp(ts)
    assert n.original is ts or n.original == ts
    assert n.utc is not None
    assert n.utc.timestamp() == ts.timestamp()


def test_reject_invalid_timezone_config():
    ts = datetime(2026, 1, 2, 12, 0)
    with pytest.raises(TimeNormalizationError) as e:
        to_utc(ts, source_tz="Mars/Olympus")
    assert str(e.value).startswith("unknown_timezone:")


def test_reject_empty_timezone_config():
    with pytest.raises(TimeNormalizationError):
        resolve_timezone("")


def test_reject_non_string_timezone_config():
    with pytest.raises(TimeNormalizationError):
        resolve_timezone(123)  # type: ignore[arg-type]


def test_exness_server_tz_unknown():
    # Do not invent; must remain unknown until confirmed.
    assert EXNESS_SERVER_TZ is None


def test_normalize_naive_with_source_preserves_original():
    ts = datetime(2026, 1, 2, 12, 0)
    n = normalize_timestamp(ts, source_tz="UTC")
    assert n.original == ts
    assert n.is_aware is False
    assert n.source_tz == "UTC"
    assert n.utc == datetime(2026, 1, 2, 12, 0, tzinfo=timezone.utc)


def test_invalid_timestamp_type_rejected():
    with pytest.raises(TimeNormalizationError):
        to_utc("2026-01-02T12:00:00Z")  # type: ignore[arg-type]


def test_is_aware():
    assert is_aware(datetime(2026, 1, 1, tzinfo=timezone.utc)) is True
    assert is_aware(datetime(2026, 1, 1)) is False
