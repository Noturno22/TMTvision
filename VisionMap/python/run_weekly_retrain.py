"""Orquestrador semanal de retreino do VisionMap."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from VisionMap.python import model as m
from VisionMap.python import retrain as r

_ROOT = Path(__file__).resolve().parents[2]
DATASETS_DIR = _ROOT / "VisionMap" / "python" / "datasets"
DEFAULT_AUDIT = _ROOT / "VisionMap" / "python" / "artifacts" / "weekly_retrain_audit.jsonl"
DEFAULT_REQUEST = _ROOT / "VisionMap" / "python" / "artifacts" / "retrain_request.json"
# fase5: schema completo (25 features, inclui Fase 2a) e historico >=6m.
# zone_dataset_20261217.csv falta node_dist_atr/touch_h_200/touch_d_200.
# D54 (2026-12-27): dataset fresco (17 fontes, ate 24/12) - o de 19/12
# terminava em 14/12 (sem o auto_20261215).
RETRAIN_DATASET = DATASETS_DIR / "fase5" / "zone_dataset_20261227.csv"
MAX_REQUEST_ATTEMPTS = 3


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
        "comparison": check.get("comparison", "legacy"),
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


def _read_request(path: Path) -> dict | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"_corrupt": True}


def _write_request(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    from VisionMap.python.scoreboard import replace_with_retry
    replace_with_retry(tmp, path)


def _drop_request(path: Path) -> None:
    try:
        path.unlink()
    except FileNotFoundError:
        return


def consume_request(
    request_path: Path = DEFAULT_REQUEST,
    *,
    audit_path: Path = DEFAULT_AUDIT,
    dataset: str | Path = RETRAIN_DATASET,
    min_hours: int = 168,
    dry_run: bool = False,
    no_perm: bool = False,
    main_fn=None,
) -> dict:
    req = _read_request(request_path)
    if req is None:
        return {"consumed": False, "reason": "no_request"}
    attempts = int(req.get("attempts", 0) or 0)
    run = main if main_fn is None else main_fn
    try:
        rc = run([
            "--dataset", str(dataset),
            "--audit", str(audit_path),
            "--min-hours", str(min_hours),
            *(["--dry-run"] if dry_run else []),
            *(["--no-perm"] if no_perm else []),
        ])
        record = _load_last_record(Path(audit_path)) or {}
        if record.get("promoted"):
            result = "promoted"
        elif record.get("reason") == "dry_run":
            result = "dry_run"
        elif rc == 0 and bool(record.get("check", {}).get("promote")):
            result = "candidate_waiting_paper_gate"
        else:
            result = "gate_failed"
        out = {
            "consumed": True, "result": result, "rc": rc,
            "reason": record.get("reason", result),
            "dataset": str(dataset), "attempts": attempts,
        }
        _drop_request(request_path)
        return out
    except (SystemExit, Exception) as exc:  # noqa: BLE001 - consumidor nao pode morrer
        attempts += 1
        out = {
            "consumed": False, "result": "error", "attempts": attempts,
            "error": str(exc), "dataset": str(dataset),
        }
        if attempts >= MAX_REQUEST_ATTEMPTS:
            out["consumed"] = True
            out["result"] = "abandoned"
            _drop_request(request_path)
        else:
            payload = {k: v for k, v in req.items() if not str(k).startswith("_")}
            payload["attempts"] = attempts
            payload["last_error"] = str(exc)
            payload["last_attempt_at"] = datetime.now(timezone.utc).isoformat()
            _write_request(request_path, payload)
        return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset", default=None)
    ap.add_argument("--refresh-dataset", action="store_true")
    ap.add_argument("--since", default=None)
    ap.add_argument("--no-perm", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--min-hours", type=int, default=168)
    ap.add_argument("--audit", default=str(DEFAULT_AUDIT))
    ap.add_argument("--consume-request", action="store_true",
                    help="consome retrain_request.json (ack ao concluir, retry/abandona em falha)")
    ap.add_argument("--request-path", default=str(DEFAULT_REQUEST))
    args = ap.parse_args(argv)

    if args.consume_request:
        out = consume_request(
            Path(args.request_path), audit_path=Path(args.audit),
            dataset=args.dataset or RETRAIN_DATASET, min_hours=args.min_hours,
            dry_run=args.dry_run, no_perm=args.no_perm,
        )
        print(json.dumps(out, ensure_ascii=False))
        return 0 if out["result"] != "gate_failed" else 1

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
    # D39 (opção b): ativo reavaliado nos MESMOS folds do dataset novo;
    # None → promotion_check cai no modo legado (comparison: "legacy").
    current_new = r.evaluate_active_on_dataset(
        active,
        df,
        min_train_months=m.MIN_TRAIN_MONTHS,
        embargo_bars=m.EMBARGO_BARS,
    )
    check = r.promotion_check(active, result, current_new)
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
