from VisionMap.python import retrain as r
from VisionMap.python.labels import LABEL_REJECT


def _active():
    return {
        "meta": {
            "metrics": {"accuracy": 0.7363, "f1": {LABEL_REJECT: 0.6806}}
        },
        "stem": "zone_model_v2",
    }


def _candidate(acc, f1, gate=True):
    return {"summary": {
        "accuracy_mean": acc,
        "f1_reject_mean": f1,
        "gate_pass": gate,
    }}


def test_promotion_requires_no_regression_and_gate():
    current = _active()
    assert r.promotion_check(current, _candidate(0.7360, 0.6790))["promote"] is True
    assert r.promotion_check(current, _candidate(0.7313, 0.6800))["promote"] is True
    assert r.promotion_check(current, _candidate(0.7312, 0.6800))["promote"] is False
    assert r.promotion_check(current, _candidate(0.7360, 0.6606))["promote"] is True
    assert r.promotion_check(current, _candidate(0.7360, 0.6605))["promote"] is False
    assert r.promotion_check(current, _candidate(0.7500, 0.7000, gate=False))["promote"] is False


def test_next_version():
    assert r.next_version("zone_model_v2") == 3


def test_write_audit(tmp_path):
    path = tmp_path / "audit.jsonl"
    r.write_audit({"ok": True}, path)
    r.write_audit({"ok": False}, path)
    assert len(path.read_text(encoding="utf-8").splitlines()) == 2
