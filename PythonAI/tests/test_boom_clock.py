import datetime as dt

from strategies.boom.clock import (
    in_postboom_window,
    in_postboom_window_capped,
    in_postboom_window_until_next_mark,
    in_preboom_window,
    is_clock_beat,
    minutes_since_last_mark,
    minutes_until_next_mark,
    server_marks_from_clock,
    tuple_marks,
)
from strategies.aurum.clock import default_clock_path, load_marks


def _marks():
    return tuple_marks(load_marks(default_clock_path()))


def test_tuple_marks_converts_hhmm_pairs_to_minutes():
    marks = tuple_marks([(0, 30), (23, 45)])
    assert marks == (30, 1425)


def test_server_marks_from_clock_angola_to_gmt0():
    # CLOCK.md is Angola local (UTC+1); server here is GMT+0 -> -1h, wrapped.
    marks = server_marks_from_clock([(0, 30), (23, 45)])
    assert marks == (23 * 60 + 30, 22 * 60 + 45)
    assert server_marks_from_clock([(0, 0)]) == (23 * 60,)


def test_minutes_until_next_mark_forward():
    marks = _marks()
    assert minutes_until_next_mark((0, 20), marks) == 10   # 00:30 next
    assert minutes_until_next_mark((0, 31), marks) == 44   # 01:15 next
    assert minutes_until_next_mark((0, 30), marks) == 0    # exactly a mark
    assert minutes_until_next_mark((23, 50), marks) == 40  # wrap to 00:30


def test_minutes_until_next_mark_wraps_midnight():
    marks = tuple_marks([(0, 30)])
    assert minutes_until_next_mark((23, 50), marks) == 40


def test_in_preboom_window_ok():
    marks = _marks()
    t = dt.datetime(2024, 1, 5, 0, 25)          # mark at 00:30 -> 5 min out
    assert in_preboom_window(t, marks, window_min=5, holdback_min=1)
    t = dt.datetime(2024, 1, 5, 0, 20)          # 10 min out -> outside
    assert not in_preboom_window(t, marks, window_min=5, holdback_min=1)
    t = dt.datetime(2024, 1, 5, 0, 30)          # at mark -> holdback blocks
    assert not in_preboom_window(t, marks, window_min=5, holdback_min=1)


def test_in_preboom_window_wrap():
    marks = tuple_marks([(0, 30)])
    t = dt.datetime(2024, 1, 5, 23, 55)         # 35 min to mark, window 40
    assert in_preboom_window(t, marks, window_min=40, holdback_min=1)
    assert not in_preboom_window(t, marks, window_min=5, holdback_min=1)


def test_minutes_since_last_mark():
    marks = _marks()
    assert minutes_since_last_mark((0, 35), marks) == 5   # 00:30 most recent
    assert minutes_since_last_mark((0, 30), marks) == 0    # exactly a mark
    assert minutes_since_last_mark((1, 20), marks) == 5    # 01:15 most recent
    assert minutes_since_last_mark((0, 10), marks) == 25   # wrap: 23:45 most recent


def test_in_postboom_window_ok():
    marks = tuple_marks([(0, 30)])
    t = dt.datetime(2024, 1, 5, 0, 35)          # mark at 00:30 -> 5 min after
    assert in_postboom_window(t, marks, wait_min=5, window_end_min=15)
    t = dt.datetime(2024, 1, 5, 0, 29)          # before the boom -> outside
    assert not in_postboom_window(t, marks, wait_min=5, window_end_min=15)
    t = dt.datetime(2024, 1, 5, 0, 50)          # 20 min after -> beyond window end
    assert not in_postboom_window(t, marks, wait_min=5, window_end_min=15)


def test_in_postboom_window_capped_bounds_after_mark():
    marks = tuple_marks([(0, 30), (1, 15)])
    # [mark+5, mark+15): 00:35/00:40 qualify; 00:30 (wait) and 00:45 (cap) do not.
    assert in_postboom_window_capped(dt.datetime(2024, 1, 5, 0, 35), marks, 5, 15)
    assert in_postboom_window_capped(dt.datetime(2024, 1, 5, 0, 40), marks, 5, 15)
    assert not in_postboom_window_capped(dt.datetime(2024, 1, 5, 0, 30), marks, 5, 15)
    assert not in_postboom_window_capped(dt.datetime(2024, 1, 5, 0, 45), marks, 5, 15)
    assert not in_postboom_window_capped(dt.datetime(2024, 1, 5, 1, 10), marks, 5, 15)


def test_is_clock_beat_passthrough():
    marks = _marks()
    assert is_clock_beat(dt.datetime(2024, 1, 5, 0, 30), marks, 0)
    assert not is_clock_beat(dt.datetime(2024, 1, 5, 0, 31), marks, 0)


def test_in_postboom_window_until_next_mark_ok():
    marks = tuple_marks([(0, 30), (1, 15)])
    # 00:35 -> since 5, until 40 -> qualifies
    t = dt.datetime(2024, 1, 5, 0, 35)
    assert in_postboom_window_until_next_mark(t, marks, wait_min=5)
    # 01:10 -> since 40, until 5 -> still qualifies
    t = dt.datetime(2024, 1, 5, 1, 10)
    assert in_postboom_window_until_next_mark(t, marks, wait_min=5)
    # 00:32 -> still inside wait phase after the boom -> blocked
    t = dt.datetime(2024, 1, 5, 0, 32)
    assert not in_postboom_window_until_next_mark(t, marks, wait_min=5)
    # exactly at the next mark -> window closes
    t = dt.datetime(2024, 1, 5, 1, 15)
    assert not in_postboom_window_until_next_mark(t, marks, wait_min=5)