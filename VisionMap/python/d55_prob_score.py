"""Fase A — score causal de probabilidade `p` + gatilho condicional (analise §4.1).

Implementa `Docs/status/ANALISE-D55-HFT-PROBABILIDADE-20261229.md` §3 (criterios
congelados ANTES do run): populacao = entradas R1 canonica do harness de producao
(`gen_mode_heuristic` + `filter_min_risk 6.0` + `ma_cross,ltf` + `hmin/p50`,
`simulate(max_open=1, spread=0.20)`, `FeatureBuilder(m15, h1)` + `day_ids`,
identico a `d55_causal_gate.py`); rotulo `y=1` = TP antes de SL no walk de 96
barras SL-primeiro (`exit_study._walk`); allowlist fechada de features causais
(<= i); 10 folds mensais 2026-03..2026-12 com embargo >= 97 em `bar_index`
atravessando fins de semana + H1/H2 de D56; calibração Platt fitada só em
`tr_val` de cada fold.

Nada de `label`, MFE/MAE pos-entrada nem features de barras `> i`. Nenhum
default, `DECISIONS.md`, `/score` ou `MQL5/**` e alterado por este modulo.

Uso:
    python -m VisionMap.python.d55_prob_score \
        --m15 dataset/XAUUSD_M15.csv --m5 dataset/XAUUSD_M5.csv \
        --h1 dataset/XAUUSD_H1.csv \
        --map ref=VisionMap/python/zones/zonemap_ref.json ...
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.preprocessing import StandardScaler

from VisionMap.python import model as m
from VisionMap.python.backtest_compare import (
    DEFAULT_EXIT_MODE,
    DEFAULT_EXIT_VARIANT,
    MAX_HOLD_BARS,
    MIN_RR,
    MODE_B_HEUR,
    Signal,
    _dist_exit,
    _make_signal,
    simulate,
)
from VisionMap.python.calibration import (
    apply_calibration,
    expected_calibration_error,
    fit_calibrator,
)
from VisionMap.python.d55_causal_gate import (
    D55GateCtx,
    MAX_DD_TOL,
    MIN_RISK_USD,
    POC_LOOKBACK,
    SPREAD,
    build_m15_signals,
    d55_decision,
    d24_criteria,
    metrics_from_trades,
    zone_lookup,
)
from VisionMap.python.diag_confluence import confluence_score
from VisionMap.python.exit_study import _walk
from VisionMap.python.feature_builder import FeatureBuilder
from VisionMap.python.heur_gates import DEFAULT_HEUR_GATES
from VisionMap.python.model import walkforward_splits
from VisionMap.python.zone_sources import build_source

MAX_OPEN = 1
EMBARGO_BARS = MAX_HOLD_BARS + 1
WALK_BARS = MAX_HOLD_BARS
MIN_TRAIN_MONTHS = 6
TAU = 0.50
MIN_DECILES_N = 20
N_DECILES = 10
MIN_CALIB_FOLDS = 8
MIN_OOS_HIGH_P = 50
HFT_SCALP_ATR = 0.50
HFT_SCALP_BARS = 8
HFT_SCALP_WEIGHT = 0.5
HFT_SPREAD_GRID = (0.20, 0.30, 0.50)
HFT_COMMISSION_R_GRID = (0.00, 0.05, 0.10)
HFT_COMMISSION_R_BASE = 0.05

ALLOWLIST = (
    "d55_quadrant",
    "d55_breakout",
    "d55_rsi_signed",
    "d55_poc_dist_atr",
    "angle_deg",
    "lado",
    "rr",
    "risk_atr",
    "dist_level_atr",
    "atr14",
    "h1_bias_aligned",
    "ema9_21_aligned",
    "bar_range_atr",
    "touch_count_50",
    "bars_since_touch",
    "in_range",
)

DENYLIST = frozenset({
    "label", "outcome_96", "mfe_atr", "mae_atr", "ret_atr", "v2_label",
    "y", "r_net", "reason", "timestamp", "bar_index", "zone_id", "source",
    "entry", "sl", "tp", "level", "direction", "month",
})

DEFAULT_MAPS = (
    "ref=VisionMap/python/zones/zonemap_ref.json",
    "bigmap=VisionMap/python/zones/zonemap_bigmap.json",
    "big_view=VisionMap/python/zones/zonemap_big_view.json",
    "minmap_m15big=VisionMap/python/zones/zonemap_minmap_m15big.json",
    "auto_20260515=VisionMap/python/zones/auto/zonemap_auto_20260515.json",
)


def _clean_features(df: pd.DataFrame) -> np.ndarray:
    leaked = [c for c in ALLOWLIST if c in DENYLIST]
    if leaked:
        raise ValueError(f"vazamento na allowlist: {leaked}")
    missing = [c for c in ALLOWLIST if c not in df.columns]
    if missing:
        raise ValueError(f"colunas ausentes na allowlist: {missing}")
    X = df[list(ALLOWLIST)].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    return np.where(np.isfinite(X), X, np.nan)


def _impute_fit(X: np.ndarray) -> np.ndarray:
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    return med


def _impute_apply(X: np.ndarray, med: np.ndarray) -> np.ndarray:
    out = X.copy()
    bad = ~np.isfinite(out)
    if bad.any():
        out[bad] = np.take(med, np.where(bad)[1])
    return out


def fit_fold(X: np.ndarray, y: np.ndarray, timestamps: np.ndarray,
             tr: np.ndarray, te: np.ndarray) -> tuple[np.ndarray, np.ndarray, dict]:
    """Logístico + StandardScaler + Platt calibrado SÓ em `tr_val`."""
    y = np.asarray(y, dtype=float)
    tr = np.asarray(tr, dtype=int)
    te = np.asarray(te, dtype=int)
    tr_res = tr[np.isfinite(y[tr])]
    if tr_res.size < 30 or np.unique(y[tr_res]).size < 2:
        raise ValueError("fold sem treino resolvido com as 2 classes")
    tr_fit, tr_val = m._early_stop_slice(tr_res, pd.DataFrame({"timestamp": timestamps}))
    if tr_val.size < 50:
        cut = max(30, int(tr_res.size * 0.8))
        order = np.argsort(timestamps[tr_res], kind="stable")
        srt = tr_res[order]
        tr_fit, tr_val = srt[:cut], srt[cut:]
    if tr_val.size < 10 or np.unique(y[tr_val]).size < 2:
        tr_fit, tr_val = tr_res, tr_res

    med = _impute_fit(X[tr_fit])
    scaler = StandardScaler().fit(_impute_apply(X[tr_fit], med))
    clf = LogisticRegression(max_iter=1000, C=1.0, random_state=42)
    clf.fit(scaler.transform(_impute_apply(X[tr_fit], med)), y[tr_fit].astype(int))

    p_raw_te = np.asarray(clf.predict_proba(
        scaler.transform(_impute_apply(X[te], med)))[:, 1], dtype=float)
    p_raw_val = np.asarray(clf.predict_proba(
        scaler.transform(_impute_apply(X[tr_val], med)))[:, 1], dtype=float)
    calib = fit_calibrator(y[tr_val], p_raw_val)
    p_cal_te = np.asarray(apply_calibration(p_raw_te, calib), dtype=float)
    info = {
        "n_train_res": int(tr_res.size),
        "n_fit": int(tr_fit.size),
        "n_val": int(tr_val.size),
        "calib_method": str(calib.get("method", "none")),
        "calib_reason": str(calib.get("reason", "")),
        "base_rate_train": float(np.mean(y[tr_res])),
    }
    return p_cal_te, p_raw_te, info


def fold_splits(df: pd.DataFrame, *, embargo_bars: int = EMBARGO_BARS,
                min_train_months: int = MIN_TRAIN_MONTHS
                ) -> list[tuple[np.ndarray, np.ndarray, str]]:
    """Expanding mensal + embargo >= 97 em `bar_index` (Fase 3/4)."""
    out: list[tuple[np.ndarray, np.ndarray, str]] = []
    bars = df["bar_index"].to_numpy(dtype=np.int64)
    for tr, te, month_str in walkforward_splits(
            df, min_train_months=min_train_months, embargo_bars=embargo_bars):
        min_te_bar = int(bars[te].min())
        tr_kept = tr[bars[tr] <= min_te_bar - int(embargo_bars)]
        if tr_kept.size == 0 or te.size == 0:
            continue
        gap = int(bars[te].min() - bars[tr_kept].max())
        if gap < embargo_bars or bars[tr_kept].max() >= bars[te].min():
            raise RuntimeError(f"embargo/look-ahead violado no fold {month_str}")
        out.append((tr_kept, te, month_str))
    if not out:
        raise ValueError("nenhum fold sobreviveu ao embargo")
    return out


def decile_table(y: np.ndarray, p: np.ndarray,
                 n_bins: int = N_DECILES) -> tuple[list[dict], bool]:
    """Decis por `p` e monotonicidade (sem decil inferior > superior)."""
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    ok = np.isfinite(y) & np.isfinite(p)
    y, p = y[ok], p[ok]
    if y.size < MIN_DECILES_N:
        return [], False
    s = pd.Series(p)
    try:
        bins = pd.qcut(s, n_bins, labels=False, duplicates="drop")
    except ValueError:
        return [], False
    bins = np.asarray(bins, dtype=int)
    table: list[dict] = []
    for b in sorted(np.unique(bins).tolist()):
        mask = bins == b
        table.append({
            "decil": b + 1,
            "n": int(mask.sum()),
            "p_min": float(p[mask].min()),
            "p_max": float(p[mask].max()),
            "mean_p": float(p[mask].mean()),
            "win_rate_y": float(y[mask].mean()),
        })
    rates = [d["win_rate_y"] for d in table]
    mono = all(rates[i] <= rates[j] + 1e-12
               for i in range(len(rates)) for j in range(i + 1, len(rates)))
    return table, bool(mono)


def calibration_criteria(folds: list[dict], deciles: list[dict],
                         monotonic: bool, n_high_p: int, *,
                         min_folds: int = MIN_CALIB_FOLDS,
                         min_high_p: int = MIN_OOS_HIGH_P) -> dict:
    """Criterio de calibração congelado §3.4 (antes do run)."""
    auc_beats = [bool(f["auc_model"] is not None
                      and f["auc_model"] > f["auc_baseline"])
                 for f in folds]
    n_beats = int(sum(auc_beats))
    checks = {
        "auc_ge_8_10_folds": bool(len(folds) >= min_folds and n_beats >= min_folds),
        "deciles_monotonic": bool(monotonic and len(deciles) >= 2),
        "n_high_p_ge_50": bool(n_high_p >= min_high_p),
    }
    status = "CALIBRADO" if all(checks.values()) else "INSUFICIENTE"
    return {"checks": checks, "n_folds": len(folds), "n_folds_auc_better": n_beats,
            "n_high_p": int(n_high_p), "tau": TAU, "status": status}


def _scalp_overlay_r(sig: Signal, m15: pd.DataFrame, spread: float,
                     commission_r: float) -> tuple[float, str]:
    """Perna scalp adicional no MESMO lado/sinal (nunca troca lado).

    Entrada na barra `sig.entry_bar`, alvo/stop = `±HFT_SCALP_ATR*ATR14`,
    first-touch SL-primeiro em `HFT_SCALP_BARS` barras, peso
    `HFT_SCALP_WEIGHT`; custo = `spread/risk_scalp + commission_r`.
    """
    i = int(sig.entry_bar)
    atr = m15["atr14_fase_a"].to_numpy(float) if "atr14_fase_a" in m15.columns else None
    if atr is None:
        raise ValueError("atr14_fase_a ausente")
    atr_i = float(atr[i])
    if not (atr_i > 0) or i >= len(m15) - 1:
        return 0.0, "invalid"
    risk = HFT_SCALP_ATR * atr_i
    target = sig.entry + sig.direction * risk
    stop = sig.entry - sig.direction * risk
    highs = m15["high"].to_numpy(float)
    lows = m15["low"].to_numpy(float)
    closes = m15["close"].to_numpy(float)
    reason, px, _held, _cens = _walk(highs, lows, closes, i, sig.direction,
                                     target, stop, walk=HFT_SCALP_BARS)
    gross = sig.direction * (px - sig.entry) / risk
    cost = (spread / risk) + commission_r
    return float(HFT_SCALP_WEIGHT * (gross - cost)), reason


def _metrics_from_r(rs: list[float]) -> dict:
    rr = np.asarray(rs, dtype=float)
    n = int(rr.size)
    gp = float(rr[rr > 0].sum())
    gl = float(-rr[rr < 0].sum())
    cum = np.cumsum(rr)
    dd = float((np.maximum.accumulate(cum) - cum).max()) if n else 0.0
    return {
        "n_trades": n,
        "win_rate": float((rr > 0).mean()) if n else 0.0,
        "profit_factor": (gp / gl if gl > 0 else
                          (float("inf") if gp > 0 else 0.0)),
        "netR": float(rr.sum()),
        "maxDD": dd,
        "expectancy_r": float(rr.mean()) if n else 0.0,
    }


def profit_criteria(cand: dict, base: dict) -> dict:
    """D24 adaptado §3.5: 4 condições + sem queda de n."""
    c = d24_criteria(cand, base)
    no_drop = bool(cand["n_trades"] >= base["n_trades"])
    checks = dict(c["checks"])
    checks["no_n_drop"] = no_drop
    strict = bool(c["strict_no_n_drop"] and no_drop)
    verdict = ("INCONCLUSIVO" if not checks["n50"]
               else ("PASS" if all(checks.values()) and strict else "FAIL"))
    return {"checks": checks, "strict_no_n_drop": strict, "verdict": verdict}


def build_population(m15: pd.DataFrame, m5: pd.DataFrame, h1: pd.DataFrame | None,
                     maps: list[tuple[str, str]], *, spread: float = SPREAD,
                     min_risk_usd: float = MIN_RISK_USD,
                     gates: tuple[str, ...] = DEFAULT_HEUR_GATES
                     ) -> tuple[pd.DataFrame, dict, list[Signal]]:
    """Monta a populacao dedup de sinais R1 com rotulo causal e features."""
    atr = m15["atr14_fase_a"].to_numpy(float)
    builder = FeatureBuilder(m15, h1)
    d55_ctx = D55GateCtx(m15)
    pooled: dict[tuple[int, int], tuple[Signal, str]] = {}
    by_map: dict[str, int] = {}
    for name, path in maps:
        sigs, source, _a, _ = build_m15_signals(
            m15, path, m5, h1, gates=gates, min_risk_usd=min_risk_usd)
        by_map[name] = len(sigs)
        for s in sigs:
            pooled.setdefault((s.entry_bar, s.direction), (s, path))
    signals = [v[0] for v in pooled.values()]
    sources = {path: build_source(path, m15) for _s, path in pooled.values()}

    highs = m15["high"].to_numpy(float)
    lows = m15["low"].to_numpy(float)
    closes = m15["close"].to_numpy(float)
    rows: list[dict] = []
    lines_by_key: dict[tuple[int, int], list[float]] = {}
    for s in signals:
        i = int(s.entry_bar)
        d = int(s.direction)
        src = sources[pooled[(s.entry_bar, s.direction)][1]]
        zones_i = src.zones_at(i)
        lines_by_key[(i, d)] = [float(zz.price_at(i)) for zz in zones_i]
        z = zone_lookup(src, i, s.zone_id)
        dec = d55_decision(d55_ctx, i, d, s.level, z)
        want = "buy" if d > 0 else "sell"
        bf = builder.bar_features(i)
        atr_i = float(atr[i])
        tol = 0.25 * atr_i
        tstats = builder.touch_stats(i, z, tol) if z is not None and atr_i > 0 else {
            "touch_count_50": 0, "bars_since_touch": 9999}
        cscore = None
        if z is not None and getattr(z, "kind", "") == "diagonal":
            cscore = int(confluence_score(
                builder, m15["atr14_fase_a"].to_numpy(float), i, d)["conf_score"])
        exit_atr = (_dist_exit(DEFAULT_EXIT_VARIANT, d, z, cscore)
                    if z is not None else None)
        reason, px, _held, _cens = _walk(highs, lows, closes, i, d,
                                         s.tp, s.sl, walk=WALK_BARS)
        risk = abs(s.entry - s.sl)
        rn = (float(d * (px - s.entry) / risk - spread / risk)
              if risk > 0 else float("nan"))
        y = 1.0 if reason == "target" else (0.0 if reason == "stop" else float("nan"))
        poc_v = dec.poc_v
        rows.append({
            "bar_index": i,
            "timestamp": pd.Timestamp(m15.index[i]),
            "month": str(m15.index[i])[:7],
            "zone_id": s.zone_id,
            "source": s.source,
            "direction": d,
            "level": float(s.level),
            "entry": float(s.entry),
            "sl": float(s.sl),
            "tp": float(s.tp),
            "rr": float(s.rr),
            "y": y,
            "reason": reason,
            "r_net_ind": rn,
            "d55_quadrant": 1.0 if dec.quadrant == want else 0.0,
            "d55_breakout": 1.0 if dec.breakout_filtered == want else 0.0,
            "d55_rsi_signed": (d * (dec.rsi_v - 50.0) / 50.0
                               if math.isfinite(dec.rsi_v) else np.nan),
            "d55_poc_dist_atr": (d * (closes[i] - poc_v) / atr_i
                                 if atr_i > 0 and math.isfinite(poc_v) else np.nan),
            "angle_deg": (float(z.angle_deg)
                          if z is not None and getattr(z, "angle_deg", None) is not None
                          and math.isfinite(float(z.angle_deg)) else np.nan),
            "lado": 1.0 if dec.lado == "acima" else -1.0,
            "risk_atr": (risk / atr_i if atr_i > 0 else np.nan),
            "dist_level_atr": (d * (closes[i] - s.level) / atr_i
                               if atr_i > 0 else np.nan),
            "atr14": float(bf["atr14"]),
            "h1_bias_aligned": float(d * int(bf["h1_bias"])),
            "ema9_21_aligned": float(d * int(bf["ema9_21_state"])),
            "bar_range_atr": float(bf["bar_range_atr"]),
            "touch_count_50": float(tstats["touch_count_50"]),
            "bars_since_touch": float(tstats["bars_since_touch"]),
            "in_range": float(bf["in_range"]),
            "target_atr": (float(exit_atr[0])
                           if exit_atr is not None else float("nan")),
        })
    if not rows:
        raise ValueError("build_population: 0 sinais R1 na populacao")
    df = pd.DataFrame(rows).sort_values(["bar_index", "direction"]).reset_index(drop=True)
    meta = {"maps": by_map, "n_signals_pooled": len(signals),
            "atr": atr, "builder": builder, "lines_by_key": lines_by_key,
            "day_ids": [str(ts.date()) for ts in m15.index]}
    return df, meta, signals


def _scale_variant_signals(signals: list[Signal], pop: pd.DataFrame,
                           atr: np.ndarray, m15: pd.DataFrame,
                           high_mask: np.ndarray,
                           lines_by_key: dict[tuple[int, int], list[float]]
                           | None = None) -> list[Signal]:
    out: list[Signal] = []
    hi = pop.loc[high_mask]
    high_targets = {(int(r.bar_index), int(r.direction)): float(r.target_atr)
                    for r in hi.itertuples()}
    closes = m15["close"].to_numpy(float)
    for s in signals:
        key = (int(s.entry_bar), int(s.direction))
        if key not in high_targets:
            out.append(s)
            continue
        tgt_atr = high_targets[key]
        lines = (lines_by_key or {}).get(key) or [s.level]
        if not math.isfinite(tgt_atr) or tgt_atr <= 0:
            out.append(s)
            continue
        i = int(s.entry_bar)
        d = int(s.direction)
        atr_i = float(atr[i])
        risk = abs(s.entry - s.sl)
        near = s.entry + d * tgt_atr * atr_i
        need = s.entry + d * MIN_RR * risk
        closer = (near < s.tp) if d > 0 else (near > s.tp)
        passes_min_rr = (near >= need) if d > 0 else (near <= need)
        if atr_i > 0 and closer and passes_min_rr:
            alt = _make_signal(i, d, s.level, float(closes[i]),
                               atr_i, lines, s.zone_id,
                               exit_atr=(tgt_atr, risk / atr_i),
                               exit_mode="scale")
            if alt is not None and alt.tp2 > 0.0:
                alt.source = s.source
                alt.score = s.score
                out.append(alt)
                continue
        out.append(s)
    return out


def run(m15: pd.DataFrame, m5: pd.DataFrame, h1: pd.DataFrame | None,
        maps: list[tuple[str, str]], *, spread: float = SPREAD,
        min_risk_usd: float = MIN_RISK_USD,
        gates: tuple[str, ...] = DEFAULT_HEUR_GATES,
        embargo_bars: int = EMBARGO_BARS,
        min_train_months: int = MIN_TRAIN_MONTHS
        ) -> tuple[dict, pd.DataFrame]:
    """Executa Fase A completa e devolve `(resultado, populacao_com_p)`."""
    from VisionMap.python.market_data import atr as atr_series

    m15 = m15.copy()
    m15["atr14_fase_a"] = atr_series(m15, 14).to_numpy(float)
    pop, meta, signals = build_population(
        m15, m5, h1, maps, spread=spread, min_risk_usd=min_risk_usd,
        gates=gates)
    X = _clean_features(pop)
    y = pop["y"].to_numpy(float)
    ts = pd.to_datetime(pop["timestamp"]).to_numpy()
    splits = fold_splits(pop, embargo_bars=embargo_bars,
                         min_train_months=min_train_months)

    p_cal = np.full(len(pop), np.nan)
    p_raw = np.full(len(pop), np.nan)
    fold_rows: list[dict] = []
    for tr, te, month_str in splits:
        pc, pr, info = fit_fold(X, y, ts, tr, te)
        p_cal[te] = pc
        p_raw[te] = pr
        te_res = te[np.isfinite(y[te])]
        base_rate = float(info["base_rate_train"])
        auc_m = (float(roc_auc_score(y[te_res], pc[np.isfinite(y[te])]))
                 if np.unique(y[te_res]).size == 2 else None)
        auc_b = 0.5 if np.unique(y[te_res]).size == 2 else None
        fold_rows.append({
            "month": str(month_str),
            **info,
            "n_test": int(te.size),
            "n_test_resolved": int(te_res.size),
            "embargo_gap_bars": int(pop["bar_index"].to_numpy(int)[te].min()
                                    - pop["bar_index"].to_numpy(int)[tr].max()),
            "auc_model": auc_m,
            "auc_baseline": auc_b,
            "brier_model": (float(brier_score_loss(y[te_res], pc[np.isfinite(y[te])]))
                            if te_res.size else None),
            "base_rate_test_resolved": (float(np.mean(y[te_res]))
                                        if te_res.size else None),
        })

    pop["p"] = p_cal
    pop["p_raw"] = p_raw
    pop["fold_month"] = ""
    for tr, te, month_str in splits:
        pop.loc[pop.index[te], "fold_month"] = str(month_str)
    oof = pop["p"].notna().to_numpy()
    oof_res = oof & np.isfinite(y)
    deciles, mono = decile_table(y[oof_res], p_cal[oof_res])
    high_mask = oof & (p_cal >= TAU)
    calib = calibration_criteria(fold_rows, deciles, mono, int(high_mask.sum()))

    day_ids = meta["day_ids"]
    oof_pop = pop.loc[oof].reset_index(drop=True)
    oof_keys = set(zip(oof_pop["bar_index"].astype(int),
                       oof_pop["direction"].astype(int)))
    oof_signals = [s for s in signals
                   if (int(s.entry_bar), int(s.direction)) in oof_keys]
    oof_high = (oof_pop["p"].to_numpy(float) >= TAU)
    base_sim = simulate(MODE_B_HEUR, oof_signals, m15, spread=spread,
                        max_open=MAX_OPEN, day_ids=day_ids)
    a4_signals = _scale_variant_signals(
        oof_signals, oof_pop, meta["atr"], m15, oof_high,
        lines_by_key=meta["lines_by_key"])
    a4_sim = simulate(MODE_B_HEUR, a4_signals, m15, spread=spread,
                      max_open=MAX_OPEN, day_ids=day_ids)

    pop_by_key = {(int(r.bar_index), int(r.direction)): r
                  for r in pop.itertuples()}
    month_of = {int(r.bar_index): str(r.month) for r in pop.itertuples()}

    def _subset(trades, months: set[str] | None) -> list:
        return [t for t in trades
                if months is None or month_of.get(int(t.entry_bar)) in months]

    def _metrics(scopes: dict[str, set[str] | None], base_trades, a4_trades
                 ) -> dict:
        out: dict = {}
        for label, months in scopes.items():
            b = metrics_from_trades(_subset(base_trades, months))
            a4 = metrics_from_trades(_subset(a4_trades, months))
            out[label] = {
                "metrics": {"B0": b, "A4": a4},
                "criteria": {"A4": profit_criteria(a4, b)},
            }
        return out

    oof_months = sorted(oof_pop["month"].unique().tolist())
    mid = len(oof_months) // 2
    scopes_oof = {
        "oof_full": None,
        "oof_H1": set(oof_months[:mid]),
        "oof_H2": set(oof_months[mid:]),
    }
    profit_oof = _metrics(scopes_oof, base_sim.trades, a4_sim.trades)

    hft_grid: list[dict] = []
    for sp in HFT_SPREAD_GRID:
        for cm in HFT_COMMISSION_R_GRID:
            row = {"spread": sp, "commission_r": cm, "scopes": {}}
            for label, months in scopes_oof.items():
                bt = _subset(base_sim.trades, months)
                adj = []
                for t in bt:
                    pr = pop_by_key.get((int(t.entry_bar), int(t.direction)))
                    if pr is not None and float(pr.p) >= TAU:
                        add, _rsn = _scalp_overlay_r(t, m15, sp, cm)
                    else:
                        add = 0.0
                    adj.append(t.r_net + add)
                cand = _metrics_from_r(adj)
                b = metrics_from_trades(bt)
                row["scopes"][label] = {
                    "metrics": {"B0": b, "A5": cand},
                    "criteria": {"A5": profit_criteria(cand, b)},
                }
            hft_grid.append(row)

    decisive = list(scopes_oof)
    a4_pass = all(
        profit_oof[s]["criteria"]["A4"]["verdict"] == "PASS"
        for s in decisive)
    a4_strict = all(
        profit_oof[s]["criteria"]["A4"]["strict_no_n_drop"]
        and profit_oof[s]["metrics"]["A4"]["netR"] > profit_oof[s]["metrics"]["B0"]["netR"]
        for s in decisive)
    base_hft = next(r for r in hft_grid
                    if r["spread"] == spread and r["commission_r"] == HFT_COMMISSION_R_BASE)
    a5_pass = all(base_hft["scopes"][s]["criteria"]["A5"]["verdict"] == "PASS"
                  for s in decisive)
    a5_strict = all(
        base_hft["scopes"][s]["criteria"]["A5"]["strict_no_n_drop"]
        and base_hft["scopes"][s]["metrics"]["A5"]["netR"]
        > base_hft["scopes"][s]["metrics"]["B0"]["netR"]
        for s in decisive)
    if calib["status"] != "CALIBRADO":
        final = "INSUFICIENTE_CALIBRACAO"
    elif (a4_pass and a4_strict) or (a5_pass and a5_strict):
        final = "KEEP"
    else:
        final = "NAO_PROMOVER"

    auc_oof_vals = [f["auc_model"] for f in fold_rows if f["auc_model"] is not None]
    result = {
        "schema": "visionmap.d55_prob_score.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "config": {
            "spread": float(spread), "commission_r_base": HFT_COMMISSION_R_BASE,
            "min_risk_usd": float(min_risk_usd), "max_open": MAX_OPEN,
            "gates": list(gates), "exit": f"{DEFAULT_EXIT_MODE}/{DEFAULT_EXIT_VARIANT}",
            "walk_bars": WALK_BARS, "embargo_bars": int(embargo_bars),
            "min_train_months": int(min_train_months),
            "sl_first_tie": True, "tau": TAU, "allowlist": list(ALLOWLIST),
            "model": "LogisticRegression(C=1.0) + StandardScaler + Platt(tr_val)",
            "hft_scalp_atr": HFT_SCALP_ATR, "hft_scalp_bars": HFT_SCALP_BARS,
            "hft_scalp_weight": HFT_SCALP_WEIGHT,
            "hft_spread_grid": list(HFT_SPREAD_GRID),
            "hft_commission_r_grid": list(HFT_COMMISSION_R_GRID),
        },
        "population": {
            "maps": meta["maps"], "n_signals_pooled": meta["n_signals_pooled"],
            "n_oof": int(oof.sum()), "n_oof_resolved": int(oof_res.sum()),
            "n_oof_high_p": int(high_mask.sum()),
            "base_rate_oof_resolved": (float(np.mean(y[oof_res]))
                                       if oof_res.any() else None),
            "auc_oof_pooled": (float(roc_auc_score(y[oof_res], p_cal[oof_res]))
                               if oof_res.any() and np.unique(y[oof_res]).size == 2 else None),
            "brier_oof_pooled": (float(brier_score_loss(y[oof_res], p_cal[oof_res]))
                                 if oof_res.any() else None),
            "ece_oof_pooled": (float(expected_calibration_error(y[oof_res], p_cal[oof_res]))
                               if oof_res.any() else None),
            "auc_fold_mean": (float(np.mean(auc_oof_vals)) if auc_oof_vals else None),
            "reason_counts": {str(k): int(v) for k, v
                              in pd.Series(pop["reason"]).value_counts().items()},
        },
        "folds": fold_rows,
        "deciles": deciles,
        "deciles_monotonic": mono,
        "calibration": calib,
        "profit_oof": profit_oof,
        "hft_cost_sensitivity": hft_grid,
        "final_verdict": final,
        "promote": False,
        "decisions_md_untouched": True,
        "mql5_untouched": True,
    }
    return result, pop


def _fmt(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        if math.isnan(v):
            return "NaN"
        if math.isinf(v):
            return "inf"
        return f"{v:.2f}"
    return str(v)


def format_markdown(res: dict) -> str:
    cal = res["calibration"]
    pop = res["population"]
    lines = [
        "# Fase A — score causal `p` + gatilho HFT condicional · 2026-12-29",
        "",
        f"> **`{res['final_verdict']}`** · calibração = `{cal['status']}` · "
        "critérios congelados em `Docs/status/ANALISE-D55-HFT-PROBABILIDADE-20261229.md` §3. "
        "Nenhum default, `DECISIONS.md` (D56), `/score` ou `MQL5/**` alterado.",
        "",
        "## 1. População e protocolo",
        "",
        f"- {pop['n_signals_pooled']} sinais R1 dedup em {len(pop['maps'])} mapas "
        f"({pop['maps']}); OOF = {pop['n_oof']} sinais / {pop['n_oof_resolved']} resolvidos "
        f"(target antes do stop, walk 96 SL-primeiro); `τ = {cal['tau']}` retém "
        f"**{cal['n_high_p']}** sinais OOS.",
        f"- Base rate OOF resolvido = {_fmt(pop['base_rate_oof_resolved'])}; "
        f"AUC OOF pooled = {_fmt(pop['auc_oof_pooled'])}; "
        f"Brier = {_fmt(pop['brier_oof_pooled'])}; ECE = {_fmt(pop['ece_oof_pooled'])}; "
        f"média folds = {_fmt(pop['auc_fold_mean'])}.",
        f"- Allowlist fechada ({len(res['config']['allowlist'])} features): "
        + ", ".join(res["config"]["allowlist"]) + ".",
        f"- Embargo ≥ {res['config']['embargo_bars']} barras M15 em `bar_index`, "
        "logístico + Platt fitado só em `tr_val` de cada fold.",
        "",
        "## 2. Calibração (§3.4)",
        "",
        "| critério | valor |",
        "|---|---|",
        f"| AUC(model) > AUC(constante) em ≥ 8/10 folds | "
        f"{cal['n_folds_auc_better']}/{cal['n_folds']} → "
        f"{'OK' if cal['checks']['auc_ge_8_10_folds'] else 'NO'} |",
        f"| decis monotônicos | {'OK' if cal['checks']['deciles_monotonic'] else 'NO'} |",
        f"| `p ≥ {cal['tau']}` retém n ≥ 50 | n={cal['n_high_p']} → "
        f"{'OK' if cal['checks']['n_high_p_ge_50'] else 'NO'} |",
        "",
        "| mês | n_res | AUC model | AUC const | Brier | base train | calib |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for f in res["folds"]:
        lines.append(
            f"| {f['month']} | {f['n_test_resolved']} | {_fmt(f['auc_model'])} | "
            f"{_fmt(f['auc_baseline'])} | {_fmt(f['brier_model'])} | "
            f"{_fmt(f['base_rate_train'])} | {f['calib_method']} |")
    lines += ["", "### 2.1 Decis OOF (por `p`)", "",
              "| decil | n | p médio | win% real |", "|---|---:|---:|---:|"]
    for d in res["deciles"]:
        lines.append(f"| {d['decil']} | {d['n']} | {d['mean_p']:.3f} | "
                     f"{d['win_rate_y']:.3f} |")
    lines += ["", "## 3. Lucro OOF contra B0 (§3.5, D24 adaptado)",
              "", "Critério: `netR ≥`, `PF ≥`, `n ≥ 50`, `maxDD ≤ 1,2×`, "
              "**sem queda de n** em `oof_full`, `oof_H1`, `oof_H2`.",
              ""]
    for label, block in res["profit_oof"].items():
        b, a4 = block["metrics"]["B0"], block["metrics"]["A4"]
        c = block["criteria"]["A4"]
        chk = "/".join("OK" if c["checks"][k] else "NO"
                       for k in ("netR", "pf", "n50", "dd", "no_n_drop"))
        lines += [
            f"### 3.{list(res['profit_oof']).index(label) + 1} {label}",
            "",
            "| braço | n | netR | PF | maxDD | WR | D24+no_drop | veredito |",
            "|---|---:|---:|---:|---:|---:|---|---|",
            f"| B0 | {b['n_trades']} | {_fmt(b['netR'])} | {_fmt(b['profit_factor'])} | "
            f"{_fmt(b['maxDD'])} | {b['win_rate']:.1%} | — | baseline |",
            f"| A4 scale-out cond | {a4['n_trades']} | {_fmt(a4['netR'])} | "
            f"{_fmt(a4['profit_factor'])} | {_fmt(a4['maxDD'])} | {a4['win_rate']:.1%} | "
            f"{chk} | {c['verdict']} |",
            "",
        ]
    base_hft = next(r for r in res["hft_cost_sensitivity"]
                    if r["spread"] == res["config"]["spread"]
                    and r["commission_r"] == res["config"]["commission_r_base"])
    lines += ["### 3.4 A5 scalp overlay (custo base = spread "
              f"{base_hft['spread']:.2f} + comissão {base_hft['commission_r']:.2f}R/perna)",
              "",
              "| escopo | n | netR B0 | netR A5 | PF A5 | maxDD A5 | veredito |",
              "|---|---:|---:|---:|---:|---:|---|"]
    for label, block in base_hft["scopes"].items():
        b, a5 = block["metrics"]["B0"], block["metrics"]["A5"]
        lines.append(
            f"| {label} | {a5['n_trades']} | {_fmt(b['netR'])} | {_fmt(a5['netR'])} | "
            f"{_fmt(a5['profit_factor'])} | {_fmt(a5['maxDD'])} | "
            f"{block['criteria']['A5']['verdict']} |")
    lines += ["", "### 3.5 Sensibilidade de custo HFT (grid)",
              "", "| spread | comissão R/perna | A5 PASS em 3/3 | netR oof_full A5 |",
              "|---|---:|---|---:|"]
    for row in res["hft_cost_sensitivity"]:
        ok = all(row["scopes"][s]["criteria"]["A5"]["verdict"] == "PASS"
                 for s in res["profit_oof"])
        lines.append(f"| {row['spread']:.2f} | {row['commission_r']:.2f} | "
                     f"{'SIM' if ok else 'nao'} | "
                     f"{_fmt(row['scopes']['oof_full']['metrics']['A5']['netR'])} |")
    lines += [
        "",
        "## 4. Conclusão",
        "",
        f"`{res['final_verdict']}`. Se calibração = `INSUFICIENTE`, o projeto para "
        "antes de qualquer wiring HFT (§3.4). Nada promovido, nada commitado.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Fase A — score causal p + calibração OOS (analise §4.1)")
    ap.add_argument("--m15", default="dataset/XAUUSD_M15.csv")
    ap.add_argument("--m5", default="dataset/XAUUSD_M5.csv")
    ap.add_argument("--h1", default="dataset/XAUUSD_H1.csv")
    ap.add_argument("--map", action="append", default=list(DEFAULT_MAPS),
                    help="name=path (repetível)")
    ap.add_argument("--spread", type=float, default=SPREAD)
    ap.add_argument("--min-risk-usd", type=float, default=MIN_RISK_USD)
    ap.add_argument("--embargo-bars", type=int, default=EMBARGO_BARS)
    ap.add_argument("--min-train-months", type=int, default=MIN_TRAIN_MONTHS)
    ap.add_argument("--report", default="Docs/status/RELATORIO-FASE-A-PROB-SCORE-20261229.md")
    ap.add_argument("--json", default="VisionMap/output/fase_a_prob_score_summary.json")
    ap.add_argument("--csv", default="VisionMap/output/fase_a_prob_score_oof.csv")
    args = ap.parse_args(argv)

    from VisionMap.python.zone_walker import _load_ohlcv

    m15 = _load_ohlcv(args.m15)
    m5 = _load_ohlcv(args.m5)
    h1 = _load_ohlcv(args.h1) if args.h1 else None
    maps = []
    for spec in args.map:
        name, path = spec.split("=", 1) if "=" in spec else (Path(spec).stem, spec)
        maps.append((name, path))
    res, pop = run(m15, m5, h1, maps, spread=args.spread,
                   min_risk_usd=args.min_risk_usd,
                   embargo_bars=args.embargo_bars,
                   min_train_months=args.min_train_months)
    out_json = Path(args.json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    out_csv = Path(args.csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    pop.to_csv(out_csv, index=False, encoding="utf-8")
    out_report = Path(args.report)
    out_report.parent.mkdir(parents=True, exist_ok=True)
    out_report.write_text(format_markdown(res), encoding="utf-8")
    print(f"FINAL VERDICT: {res['final_verdict']} "
          f"(calib={res['calibration']['status']}, "
          f"n_high_p={res['calibration']['n_high_p']})")
    print(f"report -> {out_report}")
    print(f"json -> {out_json}")
    print(f"csv -> {out_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
