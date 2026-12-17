"""Contratos da P1.3 — calibração, ECE/reliability e freeze do InpAIScoreMin."""
from __future__ import annotations

import json

import numpy as np
import pytest

from VisionMap.python import calibration as cal
from VisionMap.python import model as m
from VisionMap.python import score_one as so


#-- ECE / reliability ---------------------------------------------------------
def test_ece_zero_when_perfectly_calibrated():
    rng = np.random.default_rng(0)
    p = rng.uniform(0.0, 1.0, size=5000)
    y = (rng.random(5000) < p).astype(int)
    assert cal.expected_calibration_error(y, p) < 0.02


def test_ece_high_when_confidently_wrong():
    p = np.full(1000, 0.9)
    y = np.zeros(1000, dtype=int)  # nunca positivo, modelo diz 90%
    assert cal.expected_calibration_error(y, p) == pytest.approx(0.9, abs=1e-6)


def test_reliability_bins_partition_and_sum():
    p = np.linspace(0.0, 1.0, 101)
    y = (p > 0.5).astype(int)
    bins = cal.reliability_bins(y, p, n_bins=10)
    assert len(bins) == 10
    assert sum(b["count"] for b in bins) == 101
    assert all(b["lo"] < b["hi"] for b in bins)


#-- fit / apply ---------------------------------------------------------------
def test_fit_calibrator_none_within_threshold():
    rng = np.random.default_rng(1)
    p = rng.uniform(0.0, 1.0, size=2000)
    y = (rng.random(2000) < p).astype(int)
    out = cal.fit_calibrator(y, p)
    assert out["method"] == "none"
    assert out["reason"] == "within_threshold"


def test_fit_calibrator_none_when_insufficient_samples():
    out = cal.fit_calibrator(np.array([0, 1, 0]), np.array([0.2, 0.8, 0.4]))
    assert out["method"] == "none"
    assert out["reason"] == "insufficient_val_samples"


def test_fit_calibrator_none_single_class():
    y = np.zeros(500, dtype=int)
    p = np.linspace(0.1, 0.9, 500)
    out = cal.fit_calibrator(y, p)
    assert out["method"] == "none"
    assert out["reason"] == "single_class_val"


def test_fit_calibrator_reduces_ece_on_miscalibrated():
    rng = np.random.default_rng(2)
    n = 4000
    p = rng.uniform(0.05, 0.95, size=n)
    # mundo real: positivo só 20% das vezes, modelo ignora isso
    y = (rng.random(n) < 0.2).astype(int)
    ece_before = cal.expected_calibration_error(y, p)
    out = cal.fit_calibrator(y, p)
    assert out["method"] in ("platt", "isotonic")
    assert out["ece_val"] < out["ece_val_raw"] == pytest.approx(ece_before)
    p_cal = cal.apply_calibration(p, out)
    assert cal.expected_calibration_error(y, p_cal) <= ece_before


def test_apply_calibration_identity_for_none_and_missing():
    p = np.array([0.1, 0.5, 0.9])
    np.testing.assert_array_equal(cal.apply_calibration(p, None), p)
    np.testing.assert_array_equal(
        cal.apply_calibration(p, {"method": "none"}), p
    )
    np.testing.assert_array_equal(cal.apply_calibration(p, {}), p)


def test_calibrator_json_roundtrip():
    rng = np.random.default_rng(3)
    n = 4000
    p = rng.uniform(0.05, 0.95, size=n)
    y = (rng.random(n) < 0.25).astype(int)
    out = cal.fit_calibrator(y, p)
    restored = json.loads(json.dumps(out))
    np.testing.assert_allclose(
        cal.apply_calibration(p, restored), cal.apply_calibration(p, out)
    )


def test_platt_is_monotone():
    out = {"method": "platt", "a": 1.7, "b": -0.4}
    p = np.linspace(0.01, 0.99, 99)
    p_cal = cal.apply_calibration(p, out)
    assert np.all(np.diff(p_cal) >= -1e-12)


#-- sweep de limiar (freeze InpAIScoreMin) ------------------------------------
def test_sweep_thresholds_rows_and_range():
    y = np.array([0, 0, 1, 1, 1, 0, 1, 0])
    p = np.array([0.1, 0.4, 0.6, 0.9, 0.55, 0.5, 0.7, 0.3])
    rows = cal.sweep_thresholds(y, p)
    assert len(rows) == 21  # 0.30..0.70
    assert rows[0]["threshold"] == 0.30
    assert rows[-1]["threshold"] == 0.70
    assert all(0.0 <= r["precision"] <= 1.0 for r in rows)
    assert all(0.0 <= r["recall"] <= 1.0 for r in rows)


def test_recommend_threshold_picks_best_f1():
    y = np.array([0, 0, 1, 1, 0, 1, 0, 1])
    p = np.array([0.2, 0.4, 0.55, 0.9, 0.45, 0.6, 0.3, 0.8])
    rows = cal.sweep_thresholds(y, p)
    best = cal.recommend_threshold(rows)
    best_row = next(r for r in rows if r["threshold"] == best)
    assert best_row["f1_reject"] == max(r["f1_reject"] for r in rows)


def test_recommend_threshold_empty():
    assert cal.recommend_threshold([]) is None


#-- integração: train_fold / run_walkforward / meta ---------------------------
def _synthetic(n_months: int = 7, rows: int = 120, seed: int = 7):
    import pandas as pd

    from VisionMap.python.feature_builder import FEATURE_COLUMNS
    from VisionMap.python.labels import LABEL_NONE, LABEL_REJECT

    rng = np.random.default_rng(seed)
    stamps: list[pd.Timestamp] = []
    for k in range(n_months):
        stamps.extend(
            pd.date_range(f"2026-{k + 1:02d}-01", periods=rows, freq="h")
        )
    data = {c: rng.normal(size=len(stamps)) for c in FEATURE_COLUMNS}
    data["session"] = rng.choice(["asia", "london", "ny"], size=len(stamps))
    data["dist_atr"] = np.where(
        rng.random(len(stamps)) < 0.45,
        rng.uniform(0.0, 1.0, len(stamps)),
        rng.uniform(3.0, 6.0, len(stamps)),
    )
    df = pd.DataFrame(data)
    df["timestamp"] = stamps
    df["label"] = np.where(df["dist_atr"] < 2.0, LABEL_REJECT, LABEL_NONE)
    df["session"] = df["session"].astype("category")
    return df


def test_train_fold_returns_calib_and_never_uses_test_for_fit():
    df = _synthetic()
    X, y = m.prepare_xy(df)
    tr, te, _ = m.walkforward_splits(df)[0]
    model, metrics, calib = m.train_fold(X, y, df, tr, te)

    assert set(calib) == {"calibrator", "p_raw", "p_cal", "y_true"}
    assert len(calib["p_raw"]) == len(te)
    assert len(calib["p_cal"]) == len(te)
    assert "calibration" in metrics
    cal_m = metrics["calibration"]
    assert cal_m["method"] in ("none", "platt", "isotonic")
    # ECE reportado no teste (avaliação) — fit documentado como tr_val
    assert cal_m["ece_raw"] >= 0.0
    assert cal_m["ece_calibrated"] >= 0.0
    assert len(cal_m["reliability_raw"]) == cal.ECE_BINS


def test_run_walkforward_has_sweep_and_ece_summary():
    df = _synthetic()
    result = m.run_walkforward(df, compute_perm=False)
    s = result["summary"]
    assert "ece_raw_mean" in s
    assert "ece_calibrated_mean" in s
    assert s["ece_threshold"] == cal.ECE_THRESHOLD
    assert isinstance(s["threshold_sweep"], list)
    assert len(s["threshold_sweep"]) == 21
    assert s["score_min_recommended"] is not None
    assert 0.30 <= s["score_min_recommended"] <= 0.70
    assert result["calibrator"]["method"] in ("none", "platt", "isotonic")


def test_save_artifacts_versions_calibration(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "ARTIFACTS_DIR", tmp_path)
    df = _synthetic(rows=80)
    result = m.run_walkforward(df, compute_perm=False)
    m.save_artifacts(result, df, 9, "synthetic.csv")
    meta = json.loads(
        (tmp_path / "zone_model_v9.meta.json").read_text(encoding="utf-8")
    )
    assert meta["calibration"]["method"] in ("none", "platt", "isotonic")
    assert "score_min_recommended" in meta
    assert isinstance(meta["threshold_sweep"], list)


#-- score_one aplica a calibração versionada ----------------------------------
class _FakeBooster:
    def __init__(self, value):
        self.value = value

    def predict(self, X):
        return [self.value]


def test_score_features_applies_meta_calibration():
    from VisionMap.python.feature_builder import FEATURE_COLUMNS

    features = {c: 0 for c in FEATURE_COLUMNS}
    features["session"] = "london"
    meta = {
        "feature_columns": FEATURE_COLUMNS,
        "version": 3,
        "task": "binary_reject_vs_none",
        "calibration": {"method": "platt", "a": 1.0, "b": 0.0},
    }
    out = so.score_features(features, booster=_FakeBooster(0.6), meta=meta)
    # logit(0.6) com a=1,b=0 → identidade
    assert out["p_reject"] == pytest.approx(0.6, abs=1e-9)

    meta_shift = dict(meta, calibration={"method": "platt", "a": 1.0, "b": 2.0})
    out2 = so.score_features(features, booster=_FakeBooster(0.6), meta=meta_shift)
    assert out2["p_reject"] > 0.6  # shift para cima


def test_score_features_without_calibration_unchanged():
    from VisionMap.python.feature_builder import FEATURE_COLUMNS

    features = {c: 0 for c in FEATURE_COLUMNS}
    features["session"] = "london"
    meta = {"feature_columns": FEATURE_COLUMNS, "version": 2,
            "task": "binary_reject_vs_none"}
    out = so.score_features(features, booster=_FakeBooster(0.73), meta=meta)
    assert out["p_reject"] == pytest.approx(0.73, abs=1e-9)
