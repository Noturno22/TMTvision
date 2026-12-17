"""Orquestrador semanal de retreino do VisionMap."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from VisionMap.python import model as m
from VisionMap.python import retrain as r

_ROOT = Path(__file__).resolve().parents[2]
DATASETS_DIR = _ROOT / "VisionMap" / "python" / "datasets"
DEFAULT_AUDIT = _ROOT / "VisionMap" / "python" / "artifacts" / "weekly_retrain_audit.jsonl"


def find_latest_dataset(datasets_dir: Path = DATASETS_DIR) -> Path:
    candidates = sorted(datasets_dir.glob("zone_dataset_*.csv"))
    if not candidates:
        raise SystemExit(f"nenhum dataset encontrado em {datasets_dir}")
    return max(candidates, key=lambda p: p.stat().st_mtime)


def _load_last_record(path: Path) -> dict | None:
    if not path.exists():
        return None
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not lines:
        return None
    try:
        return json.loads(lines[-1])
    except json.JSONDecodeError:
        return None


def evaluate_promotion(
    check: dict,
    prior_record: dict | None,
    *,
    now: datetime,
    min_hours: int,
    candidate_version: int,
    dataset: str,
) -> dict:
    promote_candidate = bool(check.get("promote"))
    paper_elapsed = False
    reason = "gate_failed"
    if promote_candidate:
        reason = "paper_gate_not_elapsed"
        if prior_record and not prior_record.get("promoted"):
            same = (
                prior_record.get("candidate_version") == candidate_version
                and str(prior_record.get("dataset")) == str(dataset)
                and prior_record.get("paper_until")
            )
            if same:
                try:
                    until = datetime.fromisoformat(prior_record["paper_until"])
                except ValueError:
                    until = None
                if until is not None:
                    if until.tzinfo is None:
                        until = until.replace(tzinfo=timezone.utc)
                    paper_elapsed = now >= until
        if paper_elapsed:
            reason = "promote"
    return {
        "promote_candidate": promote_candidate,
        "paper_elapsed": paper_elapsed,
        "should_promote_now": bool(promote_candidate and paper_elapsed),
        "reason": reason,
    }


def _build_record(
    *,
    now: datetime,
    dataset: str,
    check: dict,
    candidate_version: int,
    min_hours: int,
    promoted: bool,
    reason: str,
    dry_run: bool,
    active: str,
) -> dict:
    return {
        "timestamp": now.isoformat(),
        "dataset": str(dataset),
        "active": active,
        "candidate_version": candidate_version,
        "check": check,
        "paper_until": (now + timedelta(hours=min_hours)).isoformat(),
        "min_hours": min_hours,
        "promoted": promoted,
        "dry_run": dry_run,
        "reason": reason,
    }


def _refresh_dataset(args) -> Path:
    from VisionMap.python import zone_walker

    walker_args = ["--refresh"]
    if args.since:
        walker_args.extend(["--since", args.since])
    rc = zone_walker.main(walker_args)
    if rc not in (0, 1):
        raise SystemExit(rc)
    return find_latest_dataset()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset", default=None)
    ap.add_argument("--refresh-dataset", action="store_true")
    ap.add_argument("--since", default=None)
    ap.add_argument("--no-perm", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--min-hours", type=int, default=168)
    ap.add_argument("--audit", default=str(DEFAULT_AUDIT))
    args = ap.parse_args(argv)

    if args.refresh_dataset:
        dataset = _refresh_dataset(args)
    elif args.dataset:
        dataset = Path(args.dataset)
    else:
        dataset = find_latest_dataset()
    dataset = str(dataset)

    now = datetime.now(timezone.utc)
    active = r.read_active()
    raw = m.load_dataset(dataset)
    df = m.select_task_rows(raw)
    result = m.run_walkforward(
        df,
        compute_perm=not args.no_perm,
        min_train_months=m.MIN_TRAIN_MONTHS,
        embargo_bars=m.EMBARGO_BARS,
        class_weight=None,
    )
    check = r.promotion_check(active, result)
    version = r.next_version(active["stem"])
    audit_path = Path(args.audit)
    prior = _load_last_record(audit_path)
    decision = evaluate_promotion(
        check, prior, now=now, min_hours=args.min_hours,
        candidate_version=version, dataset=dataset,
    )

    if decision["should_promote_now"] and not args.dry_run:
        m.save_artifacts(result, df, version, dataset)
        record = _build_record(
            now=now, dataset=dataset, check=check, candidate_version=version,
            min_hours=args.min_hours, promoted=True, reason="promoted",
            dry_run=False, active=active["stem"],
        )
        r.write_audit(record, audit_path)
        print(f"promoted: zone_model_v{version}")
        return 0

    reason = decision["reason"]
    if args.dry_run and decision["promote_candidate"]:
        reason = "dry_run"
    record = _build_record(
        now=now, dataset=dataset, check=check, candidate_version=version,
        min_hours=args.min_hours, promoted=False, reason=reason,
        dry_run=args.dry_run, active=active["stem"],
    )
    r.write_audit(record, audit_path)
    print(f"promoted: False reason={reason} candidate=zone_model_v{version}")
    return 0 if decision["promote_candidate"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
