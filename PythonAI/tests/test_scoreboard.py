import csv
import json

import pytest

from validation.scoreboard import (
    load_verdict_rows,
    score_rows,
    update_scoreboard,
)


def _row(technique, asset, timeframe, outcome, pnl_r=None, confidence="0.5"):
    row = {
        "technique": technique,
        "asset": asset,
        "timeframe": timeframe,
        "outcome": outcome,
        "confidence": confidence,
    }
    if pnl_r is not None:
        row["pnl_r"] = pnl_r
    return row


def test_score_rows_groups_and_metrics():
    rows = [
        _row("boom_clock_marks", "XAUUSD", "M5", "hit", pnl_r=2.0),
        _row("boom_clock_marks", "XAUUSD", "M5", "hit", pnl_r=1.5),
        _row("boom_clock_marks", "XAUUSD", "M5", "miss", pnl_r=-1.0),
        _row("boom_clock_marks", "XAUUSD", "M5", "na"),
    ]
    scores = score_rows(rows, last_updated="2026-09-17T00:00:00")
    assert len(scores) == 1
    s = scores[0]
    assert s["technique"] == "boom_clock_marks"
    assert s["asset"] == "XAUUSD"
    assert s["timeframe"] == "M5"
    assert s["n"] == 3
    assert s["n_total"] == 4
    assert s["hits"] == 2
    assert s["hit_rate"] == pytest.approx(2.0 / 3.0)
    assert s["profit_factor"] == pytest.approx(3.5)
    assert s["sharpe"] == pytest.approx(0.635, abs=0.001)
    assert s["last_updated"] == "2026-09-17T00:00:00"


def test_score_rows_separates_groups():
    rows = [
        _row("boom_clock_marks", "XAUUSD", "M5", "hit", pnl_r=1.0),
        _row("aurum", "XAUUSD", "M5", "miss", pnl_r=-1.0),
    ]
    scores = score_rows(rows)
    keys = {(s["technique"], s["asset"], s["timeframe"]) for s in scores}
    assert keys == {("boom_clock_marks", "XAUUSD", "M5"), ("aurum", "XAUUSD", "M5")}


def test_score_rows_all_wins_has_no_profit_factor():
    rows = [_row("boom_clock_marks", "XAUUSD", "M5", "hit", pnl_r=1.0)]
    s = score_rows(rows)[0]
    assert s["profit_factor"] is None


def test_score_rows_derives_r_from_confidence_when_absent():
    rows = [
        _row("boom_clock_marks", "XAUUSD", "M5", "hit", confidence="1.0"),
        _row("boom_clock_marks", "XAUUSD", "M5", "miss", confidence="1.0"),
    ]
    s = score_rows(rows)[0]
    # hit: rr = confidence * 3 = 3.0 ; miss: -1.0
    assert s["profit_factor"] == pytest.approx(3.0)


def test_update_scoreboard_from_csv(tmp_path):
    rows = [
        _row("boom_clock_marks", "XAUUSD", "M5", "hit", pnl_r=2.0),
        _row("boom_clock_marks", "XAUUSD", "M5", "miss", pnl_r=-1.0),
    ]
    csv_path = tmp_path / "verdicts.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    scores = update_scoreboard(csv_path, out_dir=tmp_path)

    assert len(scores) == 1
    assert load_verdict_rows(csv_path)[0]["outcome"] == "hit"
    json_path = tmp_path / "technique_scores.json"
    csv_out = tmp_path / "technique_scores.csv"
    assert json_path.exists() and csv_out.exists()
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload[0]["technique"] == "boom_clock_marks"
    assert payload[0]["profit_factor"] == pytest.approx(2.0)
