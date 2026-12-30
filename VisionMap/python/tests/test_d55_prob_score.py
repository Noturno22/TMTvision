"""Testes da Fase A — score causal `p` + calibração OOS (analise §4.1)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

_ROOT = Path(__file__).resolve().parents[3]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from VisionMap.python.backtest_compare import Signal
from VisionMap.python.d55_prob_score import (
    ALLOWLIST,
    DENYLIST,
    EMBARGO_BARS,
    TAU,
    _clean_features,
    _metrics_from_r,
    _scale_variant_signals,
    _scalp_overlay_r,
    build_population,
    calibration_criteria,
    decile_table,
    fit_fold,
    fold_splits,
    format_markdown,
    profit_criteria,
)
from VisionMap.python.market_data import atr as atr_series


def _pop_df(n: int = 120, *, increasing: bool = True) -> pd.DataFrame:
    p = np.linspace(0.05, 0.95, n)
    y = np.linspace(0.0, 1.0, n)
    if not increasing:
        p = p[::-1]
        y = y[::-1]
    return pd.DataFrame({
        "bar_index": np.arange(n, dtype=int) * 10,
        "timestamp": pd.date_range("2026-01-01", periods=n, freq="15min"),
        "y": (y >= 0.5).astype(float),
        "p": p,
    })


def _m15(n: int = 960, base: float = 100.0) -> pd.DataFrame:
    idx = pd.date_range("2026-11-24", periods=n, freq="15min")
    k = np.arange(n, dtype=float)
    close = base + 3.0 * np.sin(k / 7.0) + 0.01 * k
    high = close + 1.2
    low = close - 1.2
    opn = close - 0.3 * np.sin(k / 3.0)
    return pd.DataFrame(
        {"open": opn, "high": high, "low": low, "close": close,
         "volume": np.full(n, 100.0, dtype=float)}, index=idx)


def test_allowlist_closed_and_denylist_enforced():
    df = pd.DataFrame({c: np.ones(3) for c in ALLOWLIST})
    X = _clean_features(df)
    assert X.shape == (3, len(ALLOWLIST))
    assert set(ALLOWLIST).isdisjoint(DENYLIST)
    X[0, 0] = np.nan
    assert np.isnan(_clean_features(df.assign(**{ALLOWLIST[0]: [np.nan, 1.0, 2.0]}))[0, 0])
    with pytest.raises(ValueError, match="colunas ausentes"):
        _clean_features(df.drop(columns=[ALLOWLIST[0]]))


def test_decile_table_monotonic_positive_and_negative():
    p = np.linspace(0.05, 0.95, 200)
    y = (np.arange(200) >= 100).astype(float)
    table, mono = decile_table(y, p)
    assert len(table) == 10
    assert mono is True
    y_bad = (np.arange(200) < 100).astype(float)
    _table_bad, mono_bad = decile_table(y_bad, p)
    assert mono_bad is False
    assert decile_table(np.array([1.0, 0.0]), np.array([0.9, 0.1])) == ([], False)


def test_calibration_criteria_frozen_thresholds():
    folds = [{"auc_model": 0.6, "auc_baseline": 0.5} for _ in range(10)]
    ok = calibration_criteria(folds, [{"decil": 1}, {"decil": 2}], True, 60)
    assert ok["status"] == "CALIBRADO"
    assert all(ok["checks"].values())
    few_folds = folds[:7] + [{"auc_model": 0.5, "auc_baseline": 0.5} for _ in range(3)]
    assert calibration_criteria(few_folds, [{"decil": 1}, {"decil": 2}], True, 60)["status"] == "INSUFICIENTE"
    assert calibration_criteria(folds, [{"decil": 1}, {"decil": 2}], True, 49)["status"] == "INSUFICIENTE"
    assert calibration_criteria(folds, [{"decil": 1}, {"decil": 2}], False, 60)["status"] == "INSUFICIENTE"


def test_fit_fold_calibrates_only_on_train_val_and_is_causal():
    rng = np.random.default_rng(11)
    n = 500
    X = rng.normal(size=(n, 4))
    y = (X[:, 0] + rng.normal(scale=0.6, size=n) > 0).astype(float)
    ts = pd.date_range("2026-01-01", periods=n, freq="15min").to_numpy()
    tr = np.arange(0, 350)
    te = np.arange(350, 500)
    p1, raw1, info = fit_fold(X, y, ts, tr, te)
    y2 = y.copy()
    y2[te] = 1.0 - y2[te]
    p2, raw2, _ = fit_fold(X, y2, ts, tr, te)
    np.testing.assert_allclose(p1, p2)
    np.testing.assert_allclose(raw1, raw2)
    assert info["n_val"] > 0
    assert info["calib_method"] in ("none", "platt", "isotonic")
    assert ((p1 >= 0.0) & (p1 <= 1.0)).all()


def test_fold_splits_embargo_97_bars():
    days = pd.bdate_range("2026-01-01", "2026-06-30")
    stamps = [d + pd.Timedelta(hours=h) for d in days for h in range(0, 24, 3)]
    n = len(stamps)
    df = pd.DataFrame({
        "bar_index": np.arange(n, dtype=int),
        "timestamp": pd.DatetimeIndex(stamps),
        "y": np.tile([0.0, 1.0], n // 2 + 1)[:n],
    })
    splits = fold_splits(df, embargo_bars=EMBARGO_BARS, min_train_months=1)
    months = sorted(df["timestamp"].dt.to_period("M").astype(str).unique())
    assert [m for _tr, _te, m in splits] == months[1:]
    assert len(splits) == len(months) - 1
    bars = df["bar_index"].to_numpy(int)
    for tr, te, _month in splits:
        assert bars[te].min() - bars[tr].max() >= EMBARGO_BARS
        assert bars[tr].max() < bars[te].min()


def test_profit_criteria_requires_no_n_drop():
    base = {"netR": 40.0, "profit_factor": 1.5, "maxDD": 13.0, "n_trades": 100}
    good = {"netR": 45.0, "profit_factor": 1.6, "maxDD": 12.0, "n_trades": 100}
    c = profit_criteria(good, base)
    assert c["verdict"] == "PASS" and c["checks"]["no_n_drop"] is True
    drop = dict(good, netR=45.0, n_trades=99)
    assert profit_criteria(drop, base)["verdict"] == "FAIL"
    few = dict(good, n_trades=49)
    assert profit_criteria(few, base)["verdict"] == "INCONCLUSIVO"
    dd = dict(good, maxDD=15.7)
    assert profit_criteria(dd, base)["verdict"] == "FAIL"


def test_metrics_from_r_matches_exact_values():
    m = _metrics_from_r([2.0, -1.0, 3.0, -1.0])
    assert m["n_trades"] == 4
    assert m["netR"] == pytest.approx(3.0)
    assert m["profit_factor"] == pytest.approx(5.0 / 2.0)
    assert m["maxDD"] == pytest.approx(1.0)
    assert m["win_rate"] == pytest.approx(0.5)


def test_scalp_overlay_same_side_cost_and_no_lookahead():
    m15 = _m15(80)
    m15["atr14_fase_a"] = atr_series(m15, 14).to_numpy(float)
    sig = Signal(entry_bar=40, direction=+1, level=99.0, zone_id="z",
                 entry=float(m15["close"].iloc[40]), sl=95.0, tp=110.0)
    r_low, reason = _scalp_overlay_r(sig, m15, 0.20, 0.0)
    r_high, _ = _scalp_overlay_r(sig, m15, 0.50, 0.10)
    assert reason in ("target", "stop", "timeout")
    assert r_low > r_high
    assert abs(r_low) <= 1.0
    future = m15.copy()
    future.iloc[49:, :] = 9999.0
    future["atr14_fase_a"] = atr_series(future, 14).to_numpy(float)
    r_future, _ = _scalp_overlay_r(sig, future, 0.20, 0.0)
    assert r_future == pytest.approx(r_low)


def test_build_population_causal_labels_and_dedup(tmp_path):
    n = 960
    idx = pd.date_range("2026-11-24", periods=n, freq="15min")
    k = np.arange(n, dtype=float)
    close = 100.0 + 3.0 * np.sin(k / 7.0)
    opn = pd.Series(close).shift(1).fillna(close[0]).to_numpy()
    high = np.maximum(opn, close) + 0.8
    low = np.minimum(opn, close) - 0.8
    m15 = pd.DataFrame(
        {"open": opn, "high": high, "low": low, "close": close,
         "volume": np.full(n, 100.0, dtype=float)}, index=idx)
    m15["atr14_fase_a"] = atr_series(m15, 14).to_numpy(float)
    zmap = {
        "validation": {"passed": True},
        "horizontals": [{"id": "H1", "price": 101.5},
                        {"id": "H2", "price": 98.5}],
        "time_range": {"start": str(m15.index[0]), "end": str(m15.index[-1])},
    }
    zp = tmp_path / "zmap.json"
    zp.write_text(json.dumps(zmap), encoding="utf-8")
    pop, meta, signals = build_population(m15, m15, None, [("s", str(zp))], gates=(), min_risk_usd=0.0)
    assert len(signals) > 0
    assert len(pop) == len(signals)
    assert len(pop.drop_duplicates(["bar_index", "direction"])) == len(pop)
    assert set(ALLOWLIST).issubset(pop.columns)
    assert set(pop["reason"]).issubset({"target", "stop", "timeout"})
    assert set(pop.loc[np.isfinite(pop["y"]), "y"]).issubset({0.0, 1.0})
    assert meta["n_signals_pooled"] == len(signals)
    assert pd.api.types.is_datetime64_any_dtype(pop["timestamp"])
    assert all(k in meta["lines_by_key"] for k in
               zip(pop["bar_index"].astype(int), pop["direction"].astype(int)))


def test_scale_variant_only_changes_high_p_and_preserves_risk_and_lines():
    m15 = _m15(200)
    atr = atr_series(m15, 14).to_numpy(float)
    atr50 = float(atr[50])
    entry = float(m15["close"].iloc[50])
    level = entry - 1.0
    s = Signal(entry_bar=50, direction=+1, level=level, zone_id="z",
               entry=entry, sl=level - 0.5 * atr50, tp=entry + 25.0)
    far = Signal(entry_bar=60, direction=+1, level=entry - 1.0, zone_id="z",
                 entry=float(m15["close"].iloc[60]), sl=entry - 2.0, tp=entry + 30.0)
    pop = pd.DataFrame({
        "bar_index": [50, 60], "direction": [1, 1],
        "target_atr": [2.5, 2.5],
    })
    mask = np.array([True, False])
    lines = {(50, 1): [level, float(s.tp)]}
    out = _scale_variant_signals([s, far], pop, atr, m15, mask, lines)
    assert len(out) == 2
    assert out[1] is far
    a = out[0]
    assert a.entry == pytest.approx(s.entry)
    assert a.sl == pytest.approx(s.sl)
    assert a.direction == s.direction and a.entry_bar == s.entry_bar
    assert a.tp2 == pytest.approx(s.tp)
    assert a.tp == pytest.approx(entry + 2.5 * atr50)
    assert a.tp < a.tp2
    assert a.tp >= entry + 1.5 * (a.entry - a.sl) - 1e-9


def test_format_markdown_smoke():
    res = {
        "final_verdict": "INSUFICIENTE_CALIBRACAO",
        "calibration": {"status": "INSUFICIENTE", "tau": TAU,
                        "n_high_p": 10,
                        "checks": {"auc_ge_8_10_folds": False,
                                   "deciles_monotonic": False,
                                   "n_high_p_ge_50": False},
                        "n_folds": 10, "n_folds_auc_better": 5},
        "population": {"n_signals_pooled": 100, "maps": {"ref": 100},
                       "n_oof": 50, "n_oof_resolved": 45,
                       "base_rate_oof_resolved": 0.4, "auc_oof_pooled": 0.55,
                       "brier_oof_pooled": 0.24, "ece_oof_pooled": 0.02,
                       "auc_fold_mean": 0.52, "reason_counts": {"target": 20}},
        "config": {"spread": 0.20, "commission_r_base": 0.05,
                   "embargo_bars": 97, "allowlist": list(ALLOWLIST)},
        "folds": [{"month": "2026-03", "n_test_resolved": 5, "auc_model": 0.5,
                   "auc_baseline": 0.5, "brier_model": 0.25,
                   "base_rate_train": 0.4, "calib_method": "none"}],
        "deciles": [{"decil": 1, "n": 5, "mean_p": 0.2, "win_rate_y": 0.2}],
        "profit_oof": {"oof_full": {"metrics": {
            "B0": {"n_trades": 10, "netR": 5.0, "profit_factor": 1.2,
                   "maxDD": 2.0, "win_rate": 0.5},
            "A4": {"n_trades": 10, "netR": 6.0, "profit_factor": 1.3,
                   "maxDD": 2.0, "win_rate": 0.6}},
            "criteria": {"A4": {"checks": {"netR": True, "pf": True, "n50": False,
                                           "dd": True, "no_n_drop": True},
                                "verdict": "INCONCLUSIVO"}}}},
        "hft_cost_sensitivity": [{
            "spread": 0.20, "commission_r": 0.05,
            "scopes": {"oof_full": {
                "metrics": {"B0": {"n_trades": 10, "netR": 5.0},
                            "A5": {"n_trades": 10, "netR": 6.0,
                                   "profit_factor": 1.3, "maxDD": 2.0}},
                "criteria": {"A5": {"verdict": "INCONCLUSIVO"}}}}},
        ],
    }
    md = format_markdown(res)
    assert "INSUFICIENTE_CALIBRACAO" in md
    assert "oof_full" in md
