"""VisionMap scoreboard por zona — padrão validation/scoreboard.py.

Agrega linhas de decisão/resultado (CSV) em métricas por zona.
Usa arquivos locais (CSV/JSON) como o scoreboard WD-GANN.
"""
from __future__ import annotations

import csv
import json
import os
from datetime import datetime
from pathlib import Path

GROUP_KEYS = ("zone_id", "zone_kind")
SCORE_FIELDS = (
    "zone_id", "zone_kind", "n", "n_total", "hits", "hit_rate",
    "reject_precision", "reject_coverage", "last_updated",
)
DECISION_FIELDS = (
    "timestamp", "bar_time", "symbol", "timeframe", "zone_id", "zone_kind",
    "zone_price", "model_version", "features_hash", "features_json",
    "pred_reject", "pred_none", "p_break", "score_setup", "approve", "action",
    "latency_ms", "outcome", "correct",
)
DEFAULT_DECISIONS = Path(__file__).resolve().parent / "artifacts" / "zone_decisions.csv"


def ensure_columns(path) -> None:
    """Migra CSVs antigos para o header atual (coluna nova = valor vazio).

    Idempotente e atômico (tmp + os.replace). DictReader tolera header
    divergente, mas o append não — sem isso a mistura de 18/19 colunas
    quebraria o arquivo.
    """
    path = Path(path)
    if not path.exists():
        return
    with path.open("r", newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    if not rows or rows[0] == list(DECISION_FIELDS):
        return
    header = rows[0]
    idx = {name: i for i, name in enumerate(header)}
    body = [
        [row[idx[c]] if c in idx and idx[c] < len(row) else ""
         for c in DECISION_FIELDS]
        for row in rows[1:]
    ]
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(DECISION_FIELDS)
        writer.writerows(body)
    os.replace(tmp, path)


def append_decision(row: dict, path=DEFAULT_DECISIONS) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    ensure_columns(path)
    is_new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=DECISION_FIELDS, extrasaction="ignore")
        if is_new:
            writer.writeheader()
        writer.writerow(row)
    return path


def load_rows(path) -> list[dict]:
    with Path(path).open("r", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _as_bool(value) -> bool | None:
    if value is None:
        return None
    v = str(value).strip().lower()
    if v in {"1", "true", "yes"}:
        return True
    if v in {"0", "false", "no"}:
        return False
    return None


def score_rows(rows: list[dict], last_updated: str | None = None) -> list[dict]:
    if last_updated is None:
        last_updated = datetime.now().isoformat(timespec="seconds")
    groups: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        key = tuple(str(row.get(k, "")) for k in GROUP_KEYS)
        groups.setdefault(key, []).append(row)

    scores = []
    for key in sorted(groups):
        group = groups[key]
        resolved = [r for r in group if str(r.get("outcome", "")).strip()]
        hits = sum(1 for r in resolved if _as_bool(r.get("correct")) is True)
        pred_reject = [r for r in resolved if str(r.get("action", "")).upper() == "REJECT"]
        pred_reject_hits = sum(
            1 for r in pred_reject
            if str(r.get("outcome", "")).upper() == "REJECT"
        )
        true_reject = [r for r in resolved if str(r.get("outcome", "")).upper() == "REJECT"]
        covered = sum(1 for r in true_reject if str(r.get("action", "")).upper() == "REJECT")
        n = len(resolved)
        scores.append({
            "zone_id": key[0],
            "zone_kind": key[1],
            "n": n,
            "n_total": len(group),
            "hits": hits,
            "hit_rate": (hits / n) if n else 0.0,
            "reject_precision": (pred_reject_hits / len(pred_reject)) if pred_reject else 0.0,
            "reject_coverage": (covered / len(true_reject)) if true_reject else 0.0,
            "last_updated": last_updated,
        })
    return scores


def write_scores(scores: list[dict], json_path, csv_path=None) -> None:
    json_path = Path(json_path)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(scores, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if csv_path is not None:
        csv_path = Path(csv_path)
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        with csv_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(SCORE_FIELDS))
            writer.writeheader()
            writer.writerows(scores)


def update_scoreboard(decisions_csv, out_dir) -> list[dict]:
    rows = load_rows(decisions_csv)
    scores = score_rows(rows)
    out_dir = Path(out_dir)
    write_scores(scores, out_dir / "zone_scores.json", out_dir / "zone_scores.csv")
    return scores
