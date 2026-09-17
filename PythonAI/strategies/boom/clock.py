"""BOOM clock helpers — CLOCK.md marks as minutes-of-day.

Mirror of MQL5/Filters/BoomClock.mqh. `marks` used throughout this
package is a tuple of minutes-of-day (0..1439).
"""

import datetime as dt

DAY_MINUTES = 24 * 60


def tuple_marks(hhmm_pairs) -> tuple:
    """Convert sorted (hour, minute) pairs to a tuple of minutes-of-day."""
    return tuple(h * 60 + m for h, m in hhmm_pairs)


def _minute_of_day(t) -> int:
    """Minutes-of-day for a naive datetime or an (hour, minute) pair."""
    if isinstance(t, dt.datetime):
        return t.hour * 60 + t.minute
    h, m = t
    return h * 60 + m


def minutes_until_next_mark(t: dt.datetime, marks) -> int:
    """Circular minutes forward from t to the next mark (0 = at a mark)."""
    cur = _minute_of_day(t)
    best = DAY_MINUTES
    for mark in marks:
        dist = (mark - cur) % DAY_MINUTES
        if dist < best:
            best = dist
    return best


def in_preboom_window(t: dt.datetime, marks, window_min: int, holdback_min: int) -> bool:
    """Bar close time t qualifies when within [mark - window, mark - holdback]."""
    until = minutes_until_next_mark(t, marks)
    return holdback_min <= until <= window_min


def is_clock_beat(t: dt.datetime, marks, tolerance_minutes: int = 0) -> bool:
    """True when t is within circular tolerance of a mark."""
    cur = _minute_of_day(t)
    return any(
        min(abs(cur - m), DAY_MINUTES - abs(cur - m)) <= tolerance_minutes
        for m in marks
    )