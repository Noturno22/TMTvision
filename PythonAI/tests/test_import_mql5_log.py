from validation.import_mql5_log import import_log, parse_outcome, parse_verdict
from validation.scoreboard import score_rows

SAMPLE = "\n".join([
    "some unrelated journal noise",
    "[BOOM-VERDICT]|2024-01-05 00:25|30|long|2.00",
    "[BOOM-OUTCOME]|2024-01-05 00:55|30|long|hit",
    "[BOOM-VERDICT]|2024-01-05 01:10|75|short|1.50",
    "[BOOM-OUTCOME]|2024-01-05 01:40|75|short|miss",
    "[BOOM-VERDICT]|2024-01-05 09:25|570|long|1.80",
])


def test_parse_verdict_and_outcome():
    v = parse_verdict("[BOOM-VERDICT]|2024-01-05 00:25|30|long|2.00")
    assert v == {"timestamp": "2024-01-05 00:25", "mark": 30, "direction": "long",
                 "rr": 2.00, "confidence": 2.00 / 3.0}
    o = parse_outcome("[BOOM-OUTCOME]|2024-01-05 00:55|30|long|hit")
    assert o == {"mark": 30, "direction": "long", "outcome": "hit"}
    assert parse_verdict("irrelevant") is None
    assert parse_outcome("irrelevant") is None


def test_import_pairs_by_mark_and_direction(tmp_path):
    log = tmp_path / "journal.log"
    log.write_text(SAMPLE, encoding="utf-8")

    rows = import_log(log)

    assert len(rows) == 3
    assert rows[0]["outcome"] == "hit"
    assert rows[0]["signal"] == "bullish"
    assert rows[0]["technique"] == "boom_clock_marks"
    assert rows[0]["asset"] == "XAUUSD"
    assert rows[1]["outcome"] == "miss"
    assert rows[1]["signal"] == "bearish"
    # last verdict has no outcome -> na
    assert rows[2]["mark"] == 570
    assert rows[2]["outcome"] == "na"


def test_imported_rows_are_scorable(tmp_path):
    log = tmp_path / "journal.log"
    log.write_text(SAMPLE, encoding="utf-8")
    scores = score_rows(import_log(log))
    assert len(scores) == 1
    assert scores[0]["n"] == 2
    assert scores[0]["hit_rate"] == 0.5
