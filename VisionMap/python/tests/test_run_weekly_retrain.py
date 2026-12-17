from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from VisionMap.python import run_weekly_retrain as wr
from VisionMap.python.labels import LABEL_REJECT


def _check(promote=True):
    return {
        "gate_pass": promote,
        "accuracy_ok": promote,
        "f1_ok": promote,
        "promote": promote,
    }


def test_evaluate_promotion_blocks_without_elapsed_paper_gate():
    now = datetime(2026, 1, 10, tzinfo=timezone.utc)
    prior = {
        "candidate_version": 3,
        "dataset": "ds.csv",
        "promoted": False,
        "paper_until": (now + timedelta(hours=1)).isoformat(),
    }
    d = wr.evaluate_promotion(_check(True), prior, now=now, min_hours=168, candidate_version=3, dataset="ds.csv")
    assert d["promote_candidate"] is True
    assert d["paper_elapsed"] is False
    assert d["should_promote_now"] is False


def test_evaluate_promotion_allows_after_elapsed_gate():
    now = datetime(2026, 1, 10, tzinfo=timezone.utc)
    prior = {
        "candidate_version": 3,
        "dataset": "ds.csv",
        "promoted": False,
        "paper_until": (now - timedelta(seconds=1)).isoformat(),
    }
    d = wr.evaluate_promotion(_check(True), prior, now=now, min_hours=168, candidate_version=3, dataset="ds.csv")
    assert d["paper_elapsed"] is True
    assert d["should_promote_now"] is True
    assert d["reason"] == "promote"


def test_evaluate_promotion_rejects_gate_fail():
    now = datetime(2026, 1, 10, tzinfo=timezone.utc)
    d = wr.evaluate_promotion(_check(False), None, now=now, min_hours=168, candidate_version=3, dataset="ds.csv")
    assert d["promote_candidate"] is False
    assert d["should_promote_now"] is False
    assert d["reason"] == "gate_failed"


def test_main_dry_run_and_paper_gate_flow(monkeypatch, tmp_path):
    audit = tmp_path / "weekly_retrain_audit.jsonl"
    dataset = tmp_path / "zone_dataset_20260101.csv"
    dataset.write_text("x", encoding="utf-8")

    active = {"stem": "zone_model_v2", "meta": {"metrics": {"accuracy": 0.7, "f1": {LABEL_REJECT: 0.6}}}}
    monkeypatch.setattr(wr.r, "read_active", lambda: active)
    monkeypatch.setattr(wr.m, "load_dataset", lambda p: object())
    monkeypatch.setattr(wr.m, "select_task_rows", lambda df: df)

    calls = {"save": 0, "run": []}

    def fake_run_walkforward(df, **kwargs):
        calls["run"].append(kwargs)
        return {"summary": {"accuracy_mean": 0.75, "f1_reject_mean": 0.65, "gate_pass": True}}

    def fake_save(result, df, version, dataset_path):
        calls["save"] += 1
        return tmp_path / f"zone_model_v{version}.txt"

    monkeypatch.setattr(wr.m, "run_walkforward", fake_run_walkforward)
    monkeypatch.setattr(wr.m, "save_artifacts", fake_save)

    rc = wr.main(["--dataset", str(dataset), "--audit", str(audit), "--dry-run", "--min-hours", "168", "--no-perm"])
    assert rc == 0
    assert calls["save"] == 0
    recs = [json.loads(x) for x in audit.read_text(encoding="utf-8").splitlines()]
    assert len(recs) == 1
    assert recs[0]["promoted"] is False
    assert recs[0]["reason"] in ("dry_run", "paper_gate_not_elapsed")

    old = recs[0]
    old["paper_until"] = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    old["promoted"] = False
    old["candidate_version"] = 3
    old["dataset"] = str(dataset)
    audit.write_text(json.dumps(old) + "\n", encoding="utf-8")

    rc2 = wr.main(["--dataset", str(dataset), "--audit", str(audit), "--min-hours", "168", "--no-perm"])
    assert rc2 == 0
    assert calls["save"] == 1
    recs2 = [json.loads(x) for x in audit.read_text(encoding="utf-8").splitlines()]
    assert recs2[-1]["promoted"] is True
    assert recs2[-1]["reason"] == "promoted"


def test_refresh_dataset_uses_zone_walker(monkeypatch, tmp_path):
    ds = tmp_path / "zone_dataset_20260101.csv"
    ds.write_text("x", encoding="utf-8")
    called = {}

    def fake_main(argv):
        called["argv"] = argv
        return 0

    monkeypatch.setattr("VisionMap.python.zone_walker.main", fake_main)
    monkeypatch.setattr(wr, "find_latest_dataset", lambda: ds)
    out = wr._refresh_dataset(type("A", (), {"since": "2025-01-01"})())
    assert out == ds
    assert called["argv"] == ["--refresh", "--since", "2025-01-01"]
