"""Scoreboard por zona (VisionMap) — padrão validation/scoreboard.py."""

from VisionMap.python.scoreboard import score_rows, update_scoreboard


def _row(zone_id, zone_kind, action, outcome, correct):
    return {
        "zone_id": zone_id,
        "zone_kind": zone_kind,
        "action": action,
        "outcome": outcome,
        "correct": correct,
        "model_version": "v2",
    }


def test_score_rows_groups_by_zone():
    rows = [
        _row("H1", "horizontal", "REJECT", "REJECT", True),
        _row("H1", "horizontal", "NONE", "REJECT", False),
        _row("H1", "horizontal", "REJECT", "NONE", False),
        _row("D1", "diagonal", "NONE", "NONE", True),
    ]
    scores = score_rows(rows, last_updated="2026-12-17T00:00:00")
    assert len(scores) == 2
    h1 = next(s for s in scores if s["zone_id"] == "H1")
    assert h1["n"] == 3
    assert h1["hits"] == 1
    assert h1["hit_rate"] == 1 / 3
    assert h1["reject_precision"] == 0.5
    assert h1["reject_coverage"] == 0.5
    assert h1["last_updated"] == "2026-12-17T00:00:00"


def test_update_scoreboard_writes_files(tmp_path):
    csv_path = tmp_path / "zone_decisions.csv"
    csv_path.write_text(
        "zone_id,zone_kind,action,outcome,correct\nH1,horizontal,REJECT,REJECT,True\n",
        encoding="utf-8",
    )
    scores = update_scoreboard(csv_path, tmp_path / "out")
    assert scores[0]["zone_id"] == "H1"
    assert (tmp_path / "out" / "zone_scores.json").exists()
    assert (tmp_path / "out" / "zone_scores.csv").exists()
