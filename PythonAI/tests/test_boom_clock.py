import datetime as dt

from strategies.boom.clock import (
    in_preboom_window,
    is_clock_beat,
    minutes_until_next_mark,
    tuple_marks,
)
from strategies.aurum.clock import default_clock_path, load_marks


def _marks():
    return tuple_marks(load_marks(default_clock_path()))


def test_tuple_marks_converts_hhmm_pairs_to_minutes():
    marks = tuple_marks([(0, 30), (23, 45)])
    assert marks == (30, 1425)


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


def test_is_clock_beat_passthrough():
    marks = _marks()
    assert is_clock_beat(dt.datetime(2024, 1, 5, 0, 30), marks, 0)
    assert not is_clock_beat(dt.datetime(2024, 1, 5, 0, 31), marks, 0)