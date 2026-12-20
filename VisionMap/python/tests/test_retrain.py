import pytest

from VisionMap.python import retrain as r
from VisionMap.python.labels import LABEL_REJECT


def _active():
    return {
        "meta": {
            "metrics": {"accuracy": 0.7363, "f1": {LABEL_REJECT: 0.6806}}
        },
        "stem": "zone_model_v2",
    }


def _active_new(acc, f1):
    """Ativo reavaliado nos MESMOS folds do dataset novo (D39 opção b)."""
    return {
        "summary": {"accuracy_mean": acc, "f1_reject_mean": f1},
        "folds": [],
        "eval_only": True,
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


def test_promotion_check_same_dataset_positive():
    # Regressão real da ANALISE-REGRESSAO-V3: acc bruto do candidato (0.71)
    # é MENOR que o ativo legacy (0.7363) — bloquearia no modo antigo —,
    # mas no MESMO dataset novo o ativo reavaliado fica em 0.69 → promove.
    current = _active()
    out = r.promotion_check(
        current, _candidate(0.7100, 0.6400),
        current_new=_active_new(0.6900, 0.6200),
    )
    assert out["comparison"] == "same_dataset"
    assert out["current_accuracy"] == 0.6900
    assert out["candidate_accuracy"] == 0.7100
    assert out["current_f1_reject"] == 0.6200
    assert out["accuracy_delta_pp"] == pytest.approx(2.0)
    assert out["f1_delta_pp"] == pytest.approx(2.0)
    assert out["promote"] is True


def test_promotion_check_same_dataset_negative():
    # Ativo reavaliado MELHOR que o candidato no mesmo dataset → não promove.
    current = _active()
    out = r.promotion_check(
        current, _candidate(0.7100, 0.6400),
        current_new=_active_new(0.7300, 0.6800),
    )
    assert out["comparison"] == "same_dataset"
    assert out["accuracy_ok"] is False
    assert out["f1_ok"] is False
    assert out["promote"] is False


def test_promotion_check_legacy_fallback_preserved():
    # Sem current_new (artifacts indisponíveis) → modo antigo, retro-compatível.
    out = r.promotion_check(_active(), _candidate(0.7360, 0.6790))
    assert out["comparison"] == "legacy"
    assert out["current_accuracy"] == 0.7363
    assert out["promote"] is True
    out_bad = r.promotion_check(_active(), _candidate(0.7312, 0.6800))
    assert out_bad["comparison"] == "legacy"
    assert out_bad["promote"] is False


def test_evaluate_active_on_dataset_fallback_without_artifacts(tmp_path):
    out = r.evaluate_active_on_dataset(
        {"stem": "zone_model_v99"}, df=None, artifacts_dir=tmp_path
    )
    assert out is None


def test_write_audit(tmp_path):
    path = tmp_path / "audit.jsonl"
    r.write_audit({"ok": True}, path)
    r.write_audit({"ok": False}, path)
    assert len(path.read_text(encoding="utf-8").splitlines()) == 2
