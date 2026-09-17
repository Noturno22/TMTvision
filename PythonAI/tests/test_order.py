from strategies.aurum.order import build_exit


def test_build_exit_long_accepted():
    m = build_exit("long", entry=100.5, zone_top=101.0, zone_bottom=100.0, sl_level=99.0, atr5=0.4, target_swings=[103.0])
    assert m.accept
    assert m.direction == "long"
    assert m.sl < m.entry < m.tp
    assert m.rr >= 1.5


def test_build_exit_long_rejected_when_sl_offside():
    m = build_exit("long", entry=100.5, zone_top=101.0, zone_bottom=100.0, sl_level=100.45, atr5=0.4, target_swings=[103.0])
    assert not m.accept
    assert m.rr == 0.0


def test_build_exit_short_accepted():
    m = build_exit("short", entry=101.0, zone_top=103.0, zone_bottom=102.0, sl_level=105.0, atr5=0.4, target_swings=[99.0])
    assert m.accept
    assert m.sl > m.entry > m.tp
    assert m.rr >= 1.5