"""Contratos do model.py — Fase 2 §10 (decisão B: REJECT vs NONE)."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from VisionMap.python import model as m
from VisionMap.python.feature_builder import FEATURE_COLUMNS
from VisionMap.python.labels import (
    LABEL_BREAK,
    LABEL_NONE,
    LABEL_REJECT,
    N_LABEL_BARS,
)


def _synthetic(n_months: int = 7, rows: int = 120, seed: int = 7) -> pd.DataFrame:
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


class _SpyModel:
    def __init__(self) -> None:
        self.fit_calls: list[list] = []

    def fit(self, X, y, **kwargs) -> None:
        self.fit_calls.append(list(X.index))

    def predict(self, X):
        return np.zeros(len(X), dtype=int)

    def predict_proba(self, X):
        return np.tile(np.array([0.5, 0.5]), (len(X), 1))


def test_walkforward_splits_all_test_after_train():
    df = _synthetic(rows=30)
    splits = m.walkforward_splits(df)
    assert len(splits) == 1
    for train_idx, test_idx, month in splits:
        assert df["timestamp"].iloc[test_idx].min() > df["timestamp"].iloc[train_idx].max()
        assert set(train_idx).isdisjoint(test_idx)
        assert df["timestamp"].iloc[test_idx].dt.strftime("%Y-%m").eq(month).all()


def test_walkforward_splits_apply_embargo():
    stamps = list(pd.date_range("2026-01-31 00:00", periods=96, freq="15min"))
    stamps += list(pd.date_range("2026-02-01 00:00", periods=96, freq="15min"))
    df = pd.DataFrame({"timestamp": stamps})
    no_embargo = m.walkforward_splits(df, min_train_months=1, embargo_bars=0)
    embargoed = m.walkforward_splits(df, min_train_months=1)

    assert m.EMBARGO_BARS == N_LABEL_BARS + 1
    assert len(no_embargo) == len(embargoed) == 1
    tr_raw, te, _ = no_embargo[0]
    tr, _, _ = embargoed[0]
    assert len(tr) < len(tr_raw)
    cutoff = df["timestamp"].iloc[te].min() - pd.Timedelta(
        minutes=15 * m.EMBARGO_BARS
    )
    assert df["timestamp"].iloc[tr].max() <= cutoff


def test_no_shuffle_in_fit(monkeypatch):
    df = _synthetic(rows=200)
    X, y = m.prepare_xy(df)
    train_idx, test_idx, _ = m.walkforward_splits(df)[0]
    spy = _SpyModel()
    monkeypatch.setattr(m, "_make_model", lambda class_weight=None: spy)
    m.train_fold(X, y, df, train_idx, test_idx)
    fitted = spy.fit_calls[0]
    assert fitted == sorted(fitted)
    assert df["timestamp"].iloc[test_idx].min() > df["timestamp"].iloc[fitted[-1]]


def test_train_tiny_synthetic_learns_separating_feature():
    df = _synthetic()
    result = m.run_walkforward(df, compute_perm=False)
    assert result["summary"]["accuracy_mean"] > 0.90
    assert result["classes"] == [LABEL_NONE, LABEL_REJECT]
    assert result["folds"][-1]["accuracy"] > 0.90


def test_binary_target_and_feature_order_contract():
    df = _synthetic(rows=20)
    X, y = m.prepare_xy(df)
    assert list(X.columns) == FEATURE_COLUMNS
    assert set(np.unique(y)) <= {0, 1}
    expected = (df["label"] == LABEL_REJECT).to_numpy(dtype=int)
    np.testing.assert_array_equal(y, expected)


def test_select_task_rows_excludes_break():
    df = _synthetic(rows=20)
    df.loc[df.index[:5], "label"] = LABEL_BREAK
    out = m.select_task_rows(df)
    assert len(out) == len(df) - 5
    assert set(out["label"]) == {LABEL_NONE, LABEL_REJECT}
    with pytest.raises(SystemExit):
        m.run_walkforward(df, compute_perm=False)


class _ConstBooster:
    """Booster fake: devolve sempre a mesma p(REJECT); conta as chamadas."""

    def __init__(self, p: float) -> None:
        self.p = p
        self.predicted_sizes: list[int] = []

    def predict(self, X):
        self.predicted_sizes.append(len(X))
        return np.full(len(X), self.p)


def test_evaluate_booster_on_folds_same_folds_without_retrain():
    df = _synthetic()
    splits = m.walkforward_splits(df)
    booster = _ConstBooster(0.9)  # prediz REJECT em tudo
    out = m.evaluate_booster_on_folds(booster, df)

    assert out["eval_only"] is True
    assert out["summary"]["eval_only"] is True
    assert out["summary"]["folds"] == len(splits)
    # só preveu nos índices de TESTE de cada fold — nunca treinou
    assert booster.predicted_sizes == [len(te) for _, te, _ in splits]
    for fold, (_, te, month) in zip(out["folds"], splits):
        assert fold["test_month"] == month
        assert fold["n_test"] == len(te)
        expected = float((df["label"].iloc[te] == LABEL_REJECT).mean())
        assert fold["accuracy"] == pytest.approx(expected)
        assert 0.0 <= fold["baseline"] <= 1.0
        assert set(fold["f1"]) == {LABEL_NONE, LABEL_REJECT}
    assert 0.0 <= out["summary"]["accuracy_mean"] <= 1.0
    assert out["summary"]["accuracy_min"] <= out["summary"]["accuracy_mean"]


def test_evaluate_booster_on_folds_honors_feature_columns_order():
    df = _synthetic(rows=20)
    seen: list[list[str]] = []

    class _ColsBooster(_ConstBooster):
        def predict(self, X):
            seen.append(list(X.columns))
            return super().predict(X)

    cols = list(reversed(FEATURE_COLUMNS))
    m.evaluate_booster_on_folds(_ColsBooster(0.5), df, feature_columns=cols)
    assert seen and seen[0] == cols


def test_evaluate_booster_on_folds_rejects_break_and_missing_cols():
    df = _synthetic(rows=20)
    df.loc[df.index[:5], "label"] = LABEL_BREAK
    with pytest.raises(SystemExit):
        m.evaluate_booster_on_folds(_ConstBooster(0.5), df)

    df_ok = _synthetic(rows=20)
    with pytest.raises(SystemExit):
        m.evaluate_booster_on_folds(
            _ConstBooster(0.5), df_ok, feature_columns=["col_inexistente"]
        )


def test_feature_order_contract_in_saved_meta(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "ARTIFACTS_DIR", tmp_path)
    df = _synthetic(rows=80)
    result = m.run_walkforward(df, compute_perm=False)
    m.save_artifacts(result, df, 9, "synthetic.csv")
    meta = json.loads((tmp_path / "zone_model_v9.meta.json").read_text(encoding="utf-8"))
    assert meta["schema"] == "visionmap.model.v2"
    assert meta["task"] == "binary_reject_vs_none"
    assert meta["feature_columns"] == FEATURE_COLUMNS
    assert meta["feature_order"] == "exact_as_dataset"
    assert meta["classes"] == [LABEL_NONE, LABEL_REJECT]
    assert meta["excluded_label"] == LABEL_BREAK
    assert meta["split"]["label_horizon_bars"] == N_LABEL_BARS
    assert meta["split"]["embargo_bars"] == m.EMBARGO_BARS
    latest = json.loads((tmp_path / "latest.json").read_text(encoding="utf-8"))
    assert latest["active"] == "zone_model_v9"
