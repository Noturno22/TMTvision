import datetime as dt

from strategies.aurum.clock import default_clock_path, is_clock_beat, load_marks


def test_load_marks_returns_32_empty_set():
    marks = load_marks(default_clock_path())
    assert len(marks) == 32
    assert len(set(marks)) == 32


def test_load_marks_extremes():
    marks = load_marks(default_clock_path())
    assert marks[0] == (0, 30)
    assert marks[-1] == (23, 45)


def test_is_clock_beat_exact():
    assert is_clock_beat(dt.datetime(2024, 1, 5, 0, 30), [(0, 30)], 0)
    assert not is_clock_beat(dt.datetime(2024, 1, 5, 0, 31), [(0, 30)], 0)


def test_is_clock_beat_tolerance():
    marks = [(0, 30)]
    assert is_clock_beat(dt.datetime(2024, 1, 5, 0, 33), marks, 3)
    assert is_clock_beat(dt.datetime(2024, 1, 5, 0, 27), marks, 3)
    assert not is_clock_beat(dt.datetime(2024, 1, 5, 0, 34), marks, 3)


def test_is_clock_beat_wraps_midnight():
    assert is_clock_beat(dt.datetime(2024, 1, 5, 0, 15), [(23, 45)], 30)
    assert not is_clock_beat(dt.datetime(2024, 1, 5, 0, 45), [(23, 45)], 30)