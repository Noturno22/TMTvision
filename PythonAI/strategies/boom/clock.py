"""BOOM clock helpers — CLOCK.md marks as minutes-of-day.

Mirror of MQL5/Filters/BoomClock.mqh. `marks` used throughout this
package is a tuple of minutes-of-day (0..1439).

CLOCK.md is stored in ANGOLA local time (UTC+1) while the MT5 terminal
runs GMT+0, so the server minute-of-day used by the engines is
ANGOLA - 1h (see `server_marks_from_clock`).
"""

import datetime as dt

DAY_MINUTES = 24 * 60

# Angola is UTC+1; MT5 server here is GMT+0 -> subtract 60 min.
ANGOLA_TO_MT5_MIN = 60


def tuple_marks(hhmm_pairs) -> tuple:
    """Convert sorted (hour, minute) pairs to a tuple of minutes-of-day."""
    return tuple(h * 60 + m for h, m in hhmm_pairs)


def server_marks_from_clock(hhmm_pairs) -> tuple:
    """Convert CLOCK.md pairs (Angola local, UTC+1) to MT5 server
    minutes-of-day (GMT+0). Mirrors BoomClock.mqh BoomMarks()."""
    return tuple((h * 60 + m - ANGOLA_TO_MT5_MIN) % DAY_MINUTES
                for h, m in hhmm_pairs)


def _minute_of_day(t) -> int:
    """Minutes-of-day for a naive datetime or an (hour, minute) pair."""
    if isinstance(t, dt.datetime):
        return t.hour * 60 + t.minute
    h, m = t
    return h * 60 + m


def minutes_until_next_mark(t, marks) -> int:
    """Circular minutes forward from t to the next mark (0 = at a mark)."""
    cur = _minute_of_day(t)
    best = DAY_MINUTES
    for mark in marks:
        dist = (mark - cur) % DAY_MINUTES
        if dist < best:
            best = dist
    return best


def minutes_since_last_mark(t, marks) -> int:
    """Circular minutes since the most recent mark (0 = at a mark)."""
    cur = _minute_of_day(t)
    best = DAY_MINUTES
    for mark in marks:
        dist = (cur - mark) % DAY_MINUTES
        if dist < best:
            best = dist
    return best


def in_preboom_window(t: dt.datetime, marks, window_min: int, holdback_min: int) -> bool:
    """Bar close time t qualifies when within [mark - window, mark - holdback]."""
    until = minutes_until_next_mark(t, marks)
    return holdback_min <= until <= window_min


def in_postboom_window(t: dt.datetime, marks, wait_min: int, window_end_min: int) -> bool:
    """Bar close time t qualifies when the boom fired and t is within
    [mark + wait, mark + window_end] (post-boom entry). Mirrors MQL5
    `IsPostBoomWindow`: the window is capped at `window_end` (EMA-cross
    mode uses `InpBoomWindowMaxMin`; classic FVG mode uses holdback)."""
    since = minutes_since_last_mark(t, marks)
    return wait_min <= since <= window_end_min


def in_postboom_window_capped(t: dt.datetime, marks, wait_min: int,
                              max_window_min: int) -> bool:
    """Bar close time t qualifies when within `[mark + wait, mark + max_window)`
    after the most recent mark. Mirrors MQL5 4-arg
    `IsPostBoomWindowUntilNextMark` (bounded post-boom slice)."""
    since = minutes_since_last_mark(t, marks)
    return wait_min <= since < max_window_min


def in_postboom_window_until_next_mark(t: dt.datetime, marks, wait_min: int) -> bool:
    """Bar close time t qualifies when the boom fired, we waited `wait_min`,
    and the next mark has not arrived yet (full cycle coverage). Mirrors
    MQL5 `IsPostBoomWindowUntilNextMark` (BoomClock.mqh)."""
    since = minutes_since_last_mark(t, marks)
    until = minutes_until_next_mark(t, marks)
    return since >= wait_min and until > 0


def is_clock_beat(t: dt.datetime, marks, tolerance_minutes: int = 0) -> bool:
    """True when t is within circular tolerance of a mark."""
    cur = _minute_of_day(t)
    return any(
        min(abs(cur - m), DAY_MINUTES - abs(cur - m)) <= tolerance_minutes
        for m in marks
    )