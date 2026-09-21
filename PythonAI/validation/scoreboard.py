"""WD-GANN scoreboard — technique x asset x timeframe accuracy.

Aggregates recorded `BoomVerdict` rows (plus their outcome) into the
`technique_scores` table described in
`William/boom-alinhamento-wdgann.md` (sections 4-5).

This phase is deliberately file-based (CSV in, JSON/CSV out): the main
project has no Postgres wired yet. The canonical SQL schema that mirrors
these numbers lives in `PythonAI/db/migrations/0001_gann_scoreboard.sql`
and can be applied unchanged when a database is added.
"""

import csv
import json
from datetime import datetime
from pathlib import Path

from analytics.performance import profit_factor, sharpe_ratio, win_rate
from strategies.boom.verdict import RR_CONFIDENCE_CAP

GROUP_KEYS = ("technique", "asset", "timeframe")
SCORE_FIELDS = (
    "technique", "asset", "timeframe", "n", "n_total", "hits",
    "hit_rate", "profit_factor", "sharpe", "last_updated",
)


def load_verdict_rows(path) -> list:
    """Read the verdicts+outcomes CSV into a list of dicts."""
    with Path(path).open("r", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _row_r(row: dict) -> float:
    """R-multiple of a resolved row (hit = +reward, miss = -1R)."""
    raw = row.get("pnl_r")
    if raw not in (None, ""):
        return float(raw)

    reward = row.get("rr")
    if reward in (None, ""):
        reward = float(row.get("confidence", 0.0) or 0.0) * RR_CONFIDENCE_CAP
    reward = float(reward)
    return reward if row.get("outcome") == "hit" else -1.0


def _serializable(value):
    if value == float("inf"):
        return None
    return value


def score_rows(rows, last_updated=None) -> list:
    """Aggregate rows into one score dict per (technique, asset, timeframe)."""
    if last_updated is None:
        last_updated = datetime.now().isoformat(timespec="seconds")

    groups = {}
    for row in rows:
        key = tuple(row.get(k, "") for k in GROUP_KEYS)
        groups.setdefault(key, []).append(row)

    scores = []
    for key in sorted(groups):
        group = groups[key]
        outcomes = [r.get("outcome", "na") for r in group]
        resolved = [r for r in group if r.get("outcome") in ("hit", "miss")]
        r_multiples = [_row_r(r) for r in resolved]
        hits = sum(1 for o in outcomes if o == "hit")
        scores.append({
            "technique": key[0],
            "asset": key[1],
            "timeframe": key[2],
            "n": len(resolved),
            "n_total": len(group),
            "hits": hits,
            "hit_rate": win_rate(outcomes),
            "profit_factor": _serializable(profit_factor(r_multiples)),
            "sharpe": sharpe_ratio(r_multiples),
            "last_updated": last_updated,
        })
    return scores


def write_scores(scores, json_path, csv_path=None) -> None:
    """Persist the scoreboard (JSON always, CSV when a path is given)."""
    json_path = Path(json_path)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(scores, indent=2) + "\n", encoding="utf-8",
    )
    if csv_path is not None:
        csv_path = Path(csv_path)
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        with csv_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(SCORE_FIELDS))
            writer.writeheader()
            writer.writerows(scores)


def update_scoreboard(verdicts_csv, out_dir) -> list:
    """Load verdicts, score them, and write technique_scores.json + .csv."""
    rows = load_verdict_rows(verdicts_csv)
    scores = score_rows(rows)
    out_dir = Path(out_dir)
    write_scores(
        scores,
        out_dir / "technique_scores.json",
        out_dir / "technique_scores.csv",
    )
    return scores
