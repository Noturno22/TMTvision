from strategies.boom.verdict import (
    BoomVerdict,
    confidence_from_rr,
    outcome_of,
)


def test_confidence_from_rr_scales_and_clamps():
    assert confidence_from_rr(0.0) == 0.0
    assert confidence_from_rr(1.5) == 0.5
    assert confidence_from_rr(3.0) == 1.0
    assert confidence_from_rr(9.0) == 1.0
    assert confidence_from_rr(-2.0) == 0.0


def test_verdict_to_row_has_all_fields():
    v = BoomVerdict(
        asset="XAUUSD",
        timeframe="M5",
        technique="boom_clock_marks",
        timestamp="2024-01-05 00:25",
        mark=30,
        direction="long",
        signal="bullish",
        confidence=0.5,
        postboom=True,
    )
    row = v.to_row()
    assert row["asset"] == "XAUUSD"
    assert row["technique"] == "boom_clock_marks"
    assert row["mark"] == 30
    assert row["direction"] == "long"
    assert row["signal"] == "bullish"
    assert row["confidence"] == 0.5
    assert row["postboom"] is True
    assert set(row) == set(BoomVerdict.__dataclass_fields__)


def test_verdict_row_roundtrip():
    v = BoomVerdict(
        asset="XAUUSD", timeframe="M5", technique="boom_clock_marks",
        timestamp="2024-01-05 00:25", mark=30, direction="short",
        signal="bearish", confidence=0.4, postboom=True,
    )
    assert BoomVerdict(**v.to_row()) == v


def test_outcome_long_hit():
    # entry 100, sl 99, tp 101.5 -> price reaches tp before sl
    result = outcome_of("long", 100.0, 99.0, 101.5, highs=[100.5, 101.6], lows=[99.5, 100.0])
    assert result == "hit"


def test_outcome_long_miss():
    result = outcome_of("long", 100.0, 99.0, 101.5, highs=[100.5, 100.8], lows=[99.4, 98.9])
    assert result == "miss"


def test_outcome_short_hit():
    result = outcome_of("short", 100.0, 101.0, 99.0, highs=[100.5, 100.8], lows=[99.5, 98.9])
    assert result == "hit"


def test_outcome_short_miss():
    result = outcome_of("short", 100.0, 101.0, 99.0, highs=[100.5, 101.2], lows=[99.5, 99.2])
    assert result == "miss"


def test_outcome_sl_first_is_conservative():
    # Both levels inside the same bar -> pessimistic: stop-loss wins.
    result = outcome_of("long", 100.0, 99.0, 101.5, highs=[101.6], lows=[98.9])
    assert result == "miss"


def test_outcome_na_without_levels():
    assert outcome_of("long", 0.0, 99.0, 101.5, highs=[101.6], lows=[99.5]) == "na"
    assert outcome_of("long", 100.0, 99.0, 101.5, highs=[], lows=[]) == "na"


def test_outcome_na_on_unknown_direction():
    assert outcome_of("none", 100.0, 99.0, 101.5, highs=[101.6], lows=[99.5]) == "na"


def test_outcome_na_when_unresolved_within_window():
    # Neither tp nor sl touched -> unresolved, excluded from scoring.
    result = outcome_of("long", 100.0, 99.0, 101.5, highs=[100.2, 100.4], lows=[99.6, 99.8])
    assert result == "na"
