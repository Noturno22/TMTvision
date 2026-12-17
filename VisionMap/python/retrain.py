"""Re-treino batch do VisionMap com promoção protegida.

Uso:
    python -m VisionMap.python.retrain
    python -m VisionMap.python.retrain --dataset ... --dry-run
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from VisionMap.python import model as m

ARTIFACTS_DIR = m.ARTIFACTS_DIR
AUDIT_PATH = ARTIFACTS_DIR / "retrain_audit.jsonl"
ACC_TOLERANCE_PP = 0.5
F1_TOLERANCE_PP = 2.0


def read_active(artifacts_dir: Path = ARTIFACTS_DIR) -> dict:
    latest = json.loads((artifacts_dir / "latest.json").read_text(encoding="utf-8"))
    stem = latest["active"]
    meta = json.loads((artifacts_dir / f"{stem}.meta.json").read_text(encoding="utf-8"))
    return {"latest": latest, "stem": stem, "meta": meta}


def promotion_check(current: dict, candidate: dict) -> dict:
    """Só promove se o gate passou e não regrediu além das tolerâncias."""
    cur_metrics = current["meta"]["metrics"]
    cand = candidate["summary"]
    cur_acc = float(cur_metrics["accuracy"])
    cur_f1 = float(cur_metrics["f1"][m.LABEL_REJECT])
    cand_acc = float(cand["accuracy_mean"])
    cand_f1 = float(cand["f1_reject_mean"])
    acc_ok = cand_acc >= cur_acc - ACC_TOLERANCE_PP / 100.0
    f1_ok = cand_f1 >= cur_f1 - F1_TOLERANCE_PP / 100.0
    gate_ok = bool(cand["gate_pass"])
    return {
        "gate_pass": gate_ok,
        "current_accuracy": cur_acc,
        "candidate_accuracy": cand_acc,
        "accuracy_delta_pp": (cand_acc - cur_acc) * 100.0,
        "accuracy_ok": acc_ok,
        "current_f1_reject": cur_f1,
        "candidate_f1_reject": cand_f1,
        "f1_delta_pp": (cand_f1 - cur_f1) * 100.0,
        "f1_ok": f1_ok,
        "promote": bool(gate_ok and acc_ok and f1_ok),
    }


def write_audit(record: dict, path: Path = AUDIT_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def next_version(stem: str) -> int:
    suffix = stem.rsplit("_v", 1)[-1]
    return int(suffix) + 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset", default=str(
        m._ROOT / "VisionMap/python/datasets/zone_dataset_20261217.csv"
    ))
    ap.add_argument("--class-weight", choices=("none", "balanced"), default="none")
    ap.add_argument("--min-train-months", type=int, default=m.MIN_TRAIN_MONTHS)
    ap.add_argument("--embargo-bars", type=int, default=m.EMBARGO_BARS)
    ap.add_argument("--no-perm", action="store_true")
    ap.add_argument("--dry-run", action="store_true",
                    help="avalia e registra auditoria sem salvar nem promover")
    args = ap.parse_args(argv)

    active = read_active()
    raw = m.load_dataset(args.dataset)
    df = m.select_task_rows(raw)
    result = m.run_walkforward(
        df,
        compute_perm=not args.no_perm,
        min_train_months=args.min_train_months,
        embargo_bars=args.embargo_bars,
        class_weight=None if args.class_weight == "none" else "balanced",
    )
    check = promotion_check(active, result)
    version = next_version(active["stem"])
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "dataset": args.dataset,
        "embargo_bars": args.embargo_bars,
        "active": active["stem"],
        "candidate_version": version,
        "check": check,
        "dry_run": args.dry_run,
        "promoted": False,
    }
    if check["promote"] and not args.dry_run:
        m.save_artifacts(result, df, version, args.dataset)
        record["promoted"] = True
    write_audit(record)

    print(f"ativo: {active['stem']}  candidato: zone_model_v{version}")
    print(f"acc {check['current_accuracy']:.4f} -> {check['candidate_accuracy']:.4f} "
          f"({check['accuracy_delta_pp']:+.2f}pp) {'OK' if check['accuracy_ok'] else 'FAIL'}")
    print(f"F1(REJECT) {check['current_f1_reject']:.4f} -> "
          f"{check['candidate_f1_reject']:.4f} ({check['f1_delta_pp']:+.2f}pp) "
          f"{'OK' if check['f1_ok'] else 'FAIL'}")
    print(f"gate: {'PASS' if check['gate_pass'] else 'FAIL'}  "
          f"promoção: {'SIM' if record['promoted'] else 'NÃO'}")
    return 0 if check["promote"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
