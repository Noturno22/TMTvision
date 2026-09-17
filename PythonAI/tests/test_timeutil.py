import datetime as dt

from strategies.aurum.timeutil import parse_mt5_time


def test_parse_mt5_time_default_format():
    t = parse_mt5_time("2024.01.05", "12:30")
    assert t == dt.datetime(2024, 1, 5, 12, 30)


def test_parse_mt5_time_without_padding():
    t = parse_mt5_time("2024.1.5", "9:5")
    assert t == dt.datetime(2024, 1, 5, 9, 5)