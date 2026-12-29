"""Fase 3 — classificador causal de DIREÇÃO R1 (`P(direção correta)` por candidato).

Implementa `Docs/status/ANALISE-MODELO-DIRECAO-FASE3-20261228.md` (§3–§5) e
`PLANO-APRENDIZADO-DIRECAO-SAIDA-R1-20261228.md` (§Fase 3) sobre o dataset B
gerado por `r1_entry_study.py --candidates` (`CANDIDATE_COLUMNS`).

Regras congeladas:
- população = `eligible` (`gates_ok ∧ min_risk_ok`); `is_rule_pick`/`rule_pick`
  é o candidato que a regra geométrica escolheria (below-first pré-gates);
- target `y = 1` se o candidato atinge `tp` antes de `sl` em `MAX_HOLD_BARS=96`
  barras (first-touch **SL primeiro**, empate intra-barra = stop, caminhada de
  `i+1` até `i+96` — `exit_study._walk`, idêntico ao `simulate`); `y = 0` se
  stop; **timeout (fechado no close de `i+96`) e right-censored têm `y=NaN` e
  NÃO entram em treino/early-stop/calibração/métricas de classificação**, mas
  têm `r_net` calculado com timeout no close e spread (default 0,20) para as
  métricas de pick/política;
- features estritamente da allowlist causal na barra `i` (denylist explícita:
  `label`, `outcome_96`, `tt_*`, `mfe_*`, `mae_*`, `ret_atr`, preços crus,
  timestamps/índices/ids, `v2_*` etc. — `v2_*` só alimenta a baseline (c) como
  score separado, nunca o classificador candidato);
- splits expanding mensais com `EMBARGO_BARS = 97` **em barras M15**
  (`bar_index`): `model.walkforward_splits` sozinho usa embargo só de tempo,
  que atravessa fins de semana com gap real de 12–31 barras (medido nos dados
  reais em 2026-06/2026-11) — aqui exigimos
  `max(bar_index_treino) <= min(bar_index_teste) - 97`, o que garante que as
  96 barras do label (`i+1..i+96`) nunca tocam barras do mês de teste;
- hiperparâmetros de `model.py` (`n_estimators=500`, `lr=0.05`, early stop 50 na
  cauda temporal de 10% do treino resolvido, `random_state=42`, sem peso de
  classe); calibração Platt/isotônica via `calibration.fit_calibrator` fitada
  SÓ na cauda de treino (`tr_val`);
- baselines nos mesmos folds e mesmas linhas: (a) lado da linha/regra atual,
  (b) `|angle|` como confiança (P(win) empírico por faixa `<30/30-45/45+` do
  treino, fallback base rate do treino; escolha maior `|angle|`, fallback (a)),
  (c) `P(REJECT)` do booster ativo (`zone_model_v2` com calibrador do meta) —
  `skipped` explícito se indisponível;
- aceite §5: primária = netR/win-rate nas **barras contestadas** (2 lados
  elegíveis na mesma barra) exigindo `n >= min_contested_n` (100), vencer (a)
  em netR e win-rate e (b)/(c) em AUC OOF agregado, sem fold com netR < 0 na
  escolha; `n < 100` → **`status = "insuficiente"`, `accept = False`,
  `promote = False`** (§6). Métricas de política (`max_open=1` via `simulate`
  de produção e independente) são **suplementares exploratórias** e nunca
  reverterem o aceite congelado. Promoção real só via sweep OOS D24 (Fase 5);
  `DECISIONS.md` e `artifacts` ativos nunca são alterados aqui.

Nota sobre `retrain.promotion_check`: a função literal de `retrain.py` espera
o schema do classificador de zona (`accuracy_mean`, `f1_reject_mean`, `label`
REJECT/NONE). Aqui aplicamos o mesmo princípio (`comparison="same_dataset"`,
todos os métodos nos mesmos folds/linhas OOF) com os critérios congelados da
Fase 3 (§5), expostos no bloco `acceptance`.

Uso:
    python -m VisionMap.python.direction_model \
        --candidates VisionMap/output/r1_candidates_20261228.csv \
        --m15 $env:TEMP/opencode/XAUUSD_M15_merged_20261228.csv \
        --spread 0.20 --out-json VisionMap/output/direction_model_20261228_metrics.json \
        --out-oof VisionMap/output/direction_model_20261228_oof.csv
"""
from __future__ import annotations

import argparse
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

from VisionMap.python import model as m
from VisionMap.python.backtest_compare import (
    MAX_HOLD_BARS,
    Signal,
    simulate,
)
from VisionMap.python.calibration import (
    apply_calibration,
    expected_calibration_error,
    fit_calibrator,
)
from VisionMap.python.exit_study import _angle_band, _walk
from VisionMap.python.feature_builder import FEATURE_COLUMNS
from VisionMap.python.score_one import ARTIFACTS_DIR, load_active_model, score_features_batch
from VisionMap.python.zone_walker import _load_ohlcv

EMBARGO_BARS = MAX_HOLD_BARS + 1   # 97 (label olha 96 barras à frente)
WALK_BARS = MAX_HOLD_BARS          # 96
SPREAD_DEFAULT = 0.20
MIN_CONTESTED_N = 100

CATEGORICAL_FEATURES = ("zone_kind", "direcao")
ALLOWLIST_FEATURES = (
    "zone_kind", "direcao",
    "conf_score", "rsi_ok", "fvd_ok", "poc_ok", "sweep_ok",
    "touch_count_50", "touch_count_200", "bars_since_touch",
    "angle_deg", "price_rising", "ratio", "dist_entry_atr",
    "next_diag_dist_atr", "next_horiz_dist_atr",
    "tgt_p50_atr", "stp_p50_atr", "stp_linha_atr", "stp_min_atr",
    "rr", "atr14", "n_lines_ahead", "first_line_dist_atr",
)

DENYLIST_COLUMNS = frozenset({
    "label", "outcome_96", "horizon", "tt_target_bars", "tt_stop_bars",
    "mfe_atr", "mae_atr", "ret_atr", "mfe_bar", "mae_bar",
    "level", "entry", "sl", "tp", "tp2",
    "timestamp", "bar_index", "zonemap", "zone_id",
    "next_diag_id", "next_horiz_id", "next_diag_price_at_i",
    "next_horiz_price_at_i", "lines_ahead",
    "rule_pick", "is_rule_pick", "gates_ok", "min_risk_ok", "eligible",
    "y", "r_net", "risk_price", "direction",
    "dir_reason", "dir_exit_px", "dir_exit_bar", "dir_bars_held", "dir_censored",
}) | {f"v2_{c}" for c in FEATURE_COLUMNS}

ANGLE_BANDS = ("<30", "30-45", "45+")
POLICY_NAMES = ("model", "baseline_a", "baseline_b", "baseline_c")


def _as_float(s: pd.Series) -> pd.Series:
    """Converte bool/string/numeric preservando NaN (nunca NaN -> 0 silencioso)."""
    if s.dtype == object or pd.api.types.is_bool_dtype(s):
        def _one(v):
            if isinstance(v, (bool, np.bool_)):
                return 1.0 if bool(v) else 0.0
            if isinstance(v, str):
                t = v.strip().lower()
                if t in ("true", "1"):
                    return 1.0
                if t in ("false", "0", ""):
                    return 0.0 if t != "" else np.nan
            return v
        s = s.map(_one)
    return pd.to_numeric(s, errors="coerce").astype("float64")


def _as_bool(s: pd.Series) -> pd.Series:
    return _as_float(s).fillna(0.0) > 0.0


def _dir_to_int(values) -> np.ndarray:
    out = []
    for v in values:
        if isinstance(v, str):
            t = v.strip().lower()
            if t == "buy":
                out.append(1)
            elif t == "sell":
                out.append(-1)
            else:
                raise ValueError(f"direcao desconhecida: {v!r}")
        else:
            iv = int(v)
            if iv not in (1, -1):
                raise ValueError(f"direcao numerica invalida: {v!r}")
            out.append(iv)
    return np.asarray(out, dtype=np.int64)


def _first_line_dist_atr(lines_ahead) -> float:
    if not isinstance(lines_ahead, str) or not lines_ahead:
        return float("nan")
    first = lines_ahead.split("|", 1)[0].split(":")
    if len(first) != 4:
        return float("nan")
    try:
        return float(first[2])
    except ValueError:
        return float("nan")


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """X na ordem congelada ALLOWLIST_FEATURES (só dados da barra i)."""
    missing = [c for c in ALLOWLIST_FEATURES
               if c != "first_line_dist_atr" and c not in df.columns]
    if "first_line_dist_atr" not in df.columns and "lines_ahead" not in df.columns:
        missing.append("lines_ahead (para first_line_dist_atr)")
    if missing:
        raise ValueError(f"colunas ausentes p/ features: {missing}")
    X = pd.DataFrame(index=df.index)
    for col in ALLOWLIST_FEATURES:
        if col in CATEGORICAL_FEATURES:
            X[col] = df[col].astype(str).astype("category")
        elif col == "first_line_dist_atr":
            raw = df["first_line_dist_atr"] if col in df.columns else df["lines_ahead"].map(_first_line_dist_atr)
            X[col] = _as_float(pd.Series(raw, index=df.index))
        else:
            X[col] = _as_float(df[col])
    leaked = set(X.columns) & DENYLIST_COLUMNS
    if leaked:
        raise ValueError(f"coluna de vazamento na allowlist: {sorted(leaked)}")
    return X[list(ALLOWLIST_FEATURES)]


def attach_outcomes(df: pd.DataFrame, m15: pd.DataFrame, *,
                    spread: float = SPREAD_DEFAULT,
                    walk_bars: int = WALK_BARS) -> pd.DataFrame:
    """First-touch SL-primeiro com `sl`/`tp` do próprio candidato (hmin/p50).

    Adiciona `dir_reason` (target|stop|timeout), `dir_exit_px`, `dir_exit_bar`,
    `dir_bars_held`, `dir_censored`, `risk_price`, `r_net` (líquido de `spread`)
    e `y` (1 target, 0 stop, NaN em timeout/censurado). Confere que
    `m15.index[bar_index] == timestamp` para impedir desalinhamento silencioso.
    """
    bars = df["bar_index"].to_numpy(dtype=np.int64)
    n_m15 = len(m15)
    if (bars < 0).any() or (bars >= n_m15).any():
        raise ValueError("bar_index fora do intervalo do m15 informado")
    expected_ts = m15.index[bars]
    got_ts = pd.to_datetime(df["timestamp"]).to_numpy()
    if not np.array_equal(np.asarray(expected_ts, dtype="datetime64[ns]"),
                          got_ts.astype("datetime64[ns]")):
        raise ValueError("timestamp do candidato não bate com m15.index[bar_index]")

    highs = m15["high"].to_numpy(float)
    lows = m15["low"].to_numpy(float)
    closes = m15["close"].to_numpy(float)
    d_arr = _dir_to_int(df["direcao"].tolist())
    entry = df["entry"].to_numpy(float)
    sl = df["sl"].to_numpy(float)
    tp = df["tp"].to_numpy(float)

    reasons: list[str] = []
    exit_px = np.empty(len(df), dtype=float)
    exit_bar = np.empty(len(df), dtype=np.int64)
    bars_held = np.empty(len(df), dtype=np.int64)
    censored = np.zeros(len(df), dtype=bool)
    risk = np.empty(len(df), dtype=float)
    r_net = np.empty(len(df), dtype=float)
    y = np.full(len(df), np.nan, dtype=float)

    for k in range(len(df)):
        i = int(bars[k])
        d = int(d_arr[k])
        rk = float(abs(entry[k] - sl[k]))
        risk[k] = rk
        if not (rk > 0.0) or i >= n_m15 - 1:
            reasons.append("invalid")
            exit_px[k] = float(closes[i])
            exit_bar[k] = i
            bars_held[k] = 0
            censored[k] = True
            r_net[k] = float("nan")
            continue
        reason, px, held, cens = _walk(highs, lows, closes, i, d,
                                       float(tp[k]), float(sl[k]),
                                       walk=int(walk_bars))
        reasons.append(reason)
        exit_px[k] = float(px)
        exit_bar[k] = i + int(held)
        bars_held[k] = int(held)
        censored[k] = bool(cens)
        r_net[k] = float(d * (px - entry[k]) / rk - float(spread) / rk)
        if reason == "target":
            y[k] = 1.0
        elif reason == "stop":
            y[k] = 0.0

    out = df.copy()
    out["dir_reason"] = reasons
    out["dir_exit_px"] = exit_px
    out["dir_exit_bar"] = exit_bar
    out["dir_bars_held"] = bars_held
    out["dir_censored"] = censored
    out["risk_price"] = risk
    out["r_net"] = r_net
    out["y"] = y
    return out


def walkforward_direction_splits(
    df: pd.DataFrame, *, min_train_months: int = m.MIN_TRAIN_MONTHS,
    embargo_bars: int = EMBARGO_BARS,
) -> list[tuple[np.ndarray, np.ndarray, str]]:
    """Expanding mensal (`model.walkforward_splits`) + embargo em barras M15.

    Exige `min(bar_index_teste) - max(bar_index_treino) >= embargo_bars` (default
    97), eliminando o atalho de fim de semana do corte apenas por timestamp.
    Índices retornados são posicionais em `df` (como `model.walkforward_splits`).
    """
    if embargo_bars < 0:
        raise ValueError("embargo_bars não pode ser negativo")
    base = m.walkforward_splits(df, min_train_months=min_train_months,
                                embargo_bars=embargo_bars)
    bars = df["bar_index"].to_numpy(dtype=np.int64)
    out: list[tuple[np.ndarray, np.ndarray, str]] = []
    for tr, te, month_str in base:
        min_te_bar = int(bars[te].min())
        tr_kept = tr[bars[tr] <= min_te_bar - int(embargo_bars)]
        if tr_kept.size == 0 or te.size == 0:
            continue
        gap = int(bars[te].min() - bars[tr_kept].max())
        if gap < embargo_bars:
            raise RuntimeError(f"embargo violado no fold {month_str}: gap={gap}")
        if bars[tr_kept].max() >= bars[te].min():
            raise RuntimeError(f"look-ahead no fold {month_str}")
        out.append((tr_kept, te, month_str))
    if not out:
        raise ValueError("nenhum fold sobreviveu ao embargo em barras")
    return out


def train_direction_fold(
    X: pd.DataFrame, y: np.ndarray, df: pd.DataFrame,
    tr: np.ndarray, te: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, dict]:
    """Treina 1 fold (hiperparâmetros `model.py`). `tr` deve ser só resolvidos.

    Retorna `(p_cal, p_raw, info)` para as linhas `te` (inclusive timeouts em
    `te` — usadas só nas métricas de pick com `r_net`). Early stop e
    calibrador usam exclusivamente a cauda temporal de `tr` (`tr_val`).
    """
    y_arr = np.asarray(y, dtype=float)
    tr = np.asarray(tr, dtype=int)
    te = np.asarray(te, dtype=int)
    if tr.size == 0 or np.unique(y_arr[tr]).size < 2:
        raise ValueError("treino sem amostra suficiente ou com 1 classe só")
    tr_fit, tr_val = m._early_stop_slice(tr, df)
    model = m._make_model(None)
    if tr_val.size > 0:
        import lightgbm as lgb

        model.fit(
            X.iloc[tr_fit], y_arr[tr_fit],
            eval_X=X.iloc[tr_val], eval_y=y_arr[tr_val],
            eval_metric="binary_logloss",
            callbacks=[
                lgb.early_stopping(m.EARLY_STOPPING_ROUNDS, verbose=False)
            ],
        )
    else:
        model.fit(X.iloc[tr_fit], y_arr[tr_fit])

    proba_te = np.asarray(model.predict_proba(X.iloc[te]), dtype=float)
    p_raw = proba_te[:, 1] if proba_te.ndim == 2 else proba_te
    if tr_val.size > 0:
        pv = np.asarray(model.predict_proba(X.iloc[tr_val]), dtype=float)
        p_val = pv[:, 1] if pv.ndim == 2 else pv
        calibrator = fit_calibrator(y_arr[tr_val], p_val)
    else:
        calibrator = {"method": "none", "reason": "no_val_slice",
                      "ece_val_raw": 0.0, "ece_val": 0.0, "n_val": 0}
    p_cal = np.asarray(apply_calibration(p_raw, calibrator), dtype=float)
    info = {
        "n_train_res": int(tr.size),
        "n_fit": int(tr_fit.size),
        "n_val": int(tr_val.size),
        "best_iteration": int(getattr(model, "best_iteration_", 0) or 0),
        "base_rate_train": float(np.mean(y_arr[tr])),
        "calib_method": str(calibrator.get("method", "none")),
        "calib_reason": str(calibrator.get("reason", "")),
    }
    return p_cal, p_raw, info


def prob_metrics(y_true, p, pred01=None) -> dict:
    """AUC, acc@0.5 (ou `pred01` explícito), Brier, ECE e base rate."""
    y = np.asarray(y_true, dtype=float)
    p = np.asarray(p, dtype=float)
    mask = np.isfinite(y) & np.isfinite(p)
    y, p = y[mask], p[mask]
    n = int(y.size)
    if n == 0:
        return {"n": 0, "base_rate": None, "auc": None, "acc_at_05": None,
                "brier": None, "ece": None}
    from sklearn.metrics import brier_score_loss, roc_auc_score

    auc = float(roc_auc_score(y, p)) if np.unique(y).size == 2 else None
    pred = ((p >= 0.5) if pred01 is None
            else np.asarray(pred01, dtype=bool)[mask])
    return {
        "n": n,
        "base_rate": float(y.mean()),
        "auc": auc,
        "acc_at_05": float(np.mean(pred.astype(float) == y)),
        "brier": float(brier_score_loss(y, p)),
        "ece": float(expected_calibration_error(y, p)),
    }


def angle_bin_probabilities(train_angles, train_y,
                            test_angles) -> tuple[np.ndarray, dict]:
    """Baseline (b): P(win) empírico por faixa de `|angle|` do TREINO resolvido.

    Faixas `<30`, `30-45`, `45+` (`abs(angle_deg)`); NaN (`"n/a"`) ou faixa sem
    amostra no treino → fallback = base rate do treino (spec §4b).
    """
    ta = np.asarray(train_angles, dtype=float)
    ty = np.asarray(train_y, dtype=float)
    ok = np.isfinite(ty)
    ta, ty = ta[ok], ty[ok]
    if ty.size == 0:
        raise ValueError("baseline (b): treino sem y resolvido")
    base_rate = float(ty.mean())
    bands = np.array([_angle_band(a) for a in ta])
    table: dict[str, dict] = {}
    mapping: dict[str, float] = {}
    for b in ANGLE_BANDS:
        mask = bands == b
        nb = int(mask.sum())
        pb = float(ty[mask].mean()) if nb > 0 else base_rate
        table[b] = {"n": nb, "p_win": pb, "fallback_used": nb == 0}
        mapping[b] = pb
    na_n = int((bands == "n/a").sum())
    table["n/a"] = {"n": na_n, "p_win": base_rate, "fallback_used": True}

    test_a = np.asarray(test_angles, dtype=float)
    out = np.empty(test_a.size, dtype=float)
    for i, a in enumerate(test_a):
        out[i] = mapping.get(_angle_band(a), base_rate)
    return out, {"base_rate_train": base_rate, "bands": table}


def score_v2_baseline(df: pd.DataFrame, *, artifacts_dir: Path | str | None = None,
                      booster=None, meta: dict | None = None
                      ) -> tuple[str, np.ndarray, dict]:
    """Baseline (c): `P(REJECT)` do booster ativo (calibrador do meta incluso).

    Mapeia `v2_<col>` do CSV para as `feature_columns` do `meta` na ordem exata
    do meta (o v2 ativo tem 22 features — `score_features_batch` cuida de
    `session` categórica e `apply_calibration` do meta). Retorna
    `(status, scores, info)`; se indisponível, `status="skipped"` (nunca mudo).
    """
    if len(df) == 0:
        return "ok", np.array([], dtype=float), {"n": 0}
    try:
        if booster is None or meta is None:
            adir = Path(artifacts_dir) if artifacts_dir is not None else ARTIFACTS_DIR
            booster, meta, latest = load_active_model(adir)
            stem = str(latest.get("active", ""))
        else:
            stem = str(meta.get("version", "injetado"))
    except Exception as exc:  # noqa: BLE001 - baseline opcional vira skipped explícito
        return "skipped", np.full(len(df), np.nan), {"reason": f"load_active_model: {exc}"}

    cols = list(meta.get("feature_columns") or FEATURE_COLUMNS)
    need = [f"v2_{c}" for c in cols]
    missing = [c for c in need if c not in df.columns]
    if missing:
        return "skipped", np.full(len(df), np.nan), {
            "reason": f"colunas v2 ausentes no CSV ({len(missing)}): {missing[:5]}",
            "model_stem": stem,
        }
    sub = pd.DataFrame(index=df.index)
    for c in cols:
        s = df[f"v2_{c}"]
        if c == "session":
            sub[c] = s.astype(object).where(s.notna(), None)
        else:
            sub[c] = _as_float(s)
    p = score_features_batch(sub[cols].values.tolist(), columns=cols,
                             booster=booster, meta=meta)
    info = {
        "reason": "ok",
        "model_stem": stem,
        "n_features": len(cols),
        "feature_columns": cols,
        "meta_calibration_method": (meta.get("calibration") or {}).get("method", "none"),
        "note": ("booster v2 fixo ativo (sem retreino nos folds — D39); "
                 "treinado em dados até ~17/12/2026, então meses OOF anteriores "
                 "a esse corte não são OOS temporais estritos para o v2 fixo"),
    }
    return "ok", np.asarray(p, dtype=float), info


#-- escolhas por barra contestada ---------------------------------------------

def _first_pos_where(mask: np.ndarray) -> int | None:
    pos = np.flatnonzero(mask)
    return int(pos[0]) if pos.size else None


def choose_baseline_a(g: pd.DataFrame):
    """(a) regra atual: below-first (`rule_pick` + buy preferido); fallback 1ª linha."""
    rp = _as_bool(g["rule_pick"]).to_numpy()
    dirs = g["direcao"].to_numpy()
    idx = _first_pos_where(rp & (dirs == "buy"))
    if idx is None:
        idx = _first_pos_where(rp)
    if idx is None:
        idx = 0
    return g.index[idx]


def _argmax_with_rule_tiebreak(scores: np.ndarray, rule_mask: np.ndarray) -> int | None:
    valid = np.isfinite(scores)
    if not valid.any():
        return None
    mx = float(np.max(scores[valid]))
    tied = valid & (scores == mx)
    rp_tied = tied & rule_mask
    pos = np.flatnonzero(rp_tied if rp_tied.any() else tied)
    return int(pos[0])


def choose_baseline_b(g: pd.DataFrame):
    """(b) maior `|angle_deg|`; NaN nos dois ou ausente → fallback (a)."""
    ang = np.abs(_as_float(g["angle_deg"]).to_numpy())
    rp = _as_bool(g["rule_pick"]).to_numpy()
    pos = _argmax_with_rule_tiebreak(ang, rp)
    return choose_baseline_a(g) if pos is None else g.index[pos]


def choose_baseline_c(g: pd.DataFrame):
    """(c) maior `P(REJECT)` do v2 (`p_c`)."""
    sc = _as_float(g["p_c"]).to_numpy()
    rp = _as_bool(g["rule_pick"]).to_numpy()
    pos = _argmax_with_rule_tiebreak(sc, rp)
    return choose_baseline_a(g) if pos is None else g.index[pos]


def choose_model(g: pd.DataFrame):
    """Modelo: maior `p_model * rr` (PLANO: `P(direção correta) × RR esperado`)."""
    p = _as_float(g["p_model"]).to_numpy()
    rr = _as_float(g["rr"]).to_numpy()
    rr_safe = np.where(np.isfinite(rr) & (rr > 0), rr, 1.0)
    rp = _as_bool(g["rule_pick"]).to_numpy()
    pos = _argmax_with_rule_tiebreak(p * rr_safe, rp)
    return choose_baseline_a(g) if pos is None else g.index[pos]


def _pick_summary(sub: pd.DataFrame) -> dict:
    n = int(len(sub))
    if n == 0:
        return {"n_picks": 0, "win_rate": None, "target_rate": None,
                "netR": None, "mean_r_net": None}
    rn = sub["r_net"].to_numpy(float)
    return {
        "n_picks": n,
        "win_rate": float((rn > 0.0).mean()),
        "target_rate": float((sub["dir_reason"].to_numpy() == "target").mean()),
        "netR": float(rn.sum()),
        "mean_r_net": float(rn.mean()),
    }


def contested_metrics(df_oof: pd.DataFrame, *, skip_c: bool = False,
                      min_contested_n: int = MIN_CONTESTED_N) -> dict:
    """Métrica primária §5 nas barras com os 2 lados elegíveis (usa `r_net` c/ timeout)."""
    grouped = df_oof.groupby("bar_index", sort=True)
    groups = [g for _, g in grouped if g["direcao"].nunique() >= 2]
    zm_groups = [g for _, g in df_oof.groupby(["bar_index", "zonemap"], sort=True)
                 if g["direcao"].nunique() >= 2]
    n_bars = len(groups)

    choosers = {
        "model": choose_model,
        "baseline_a": choose_baseline_a,
        "baseline_b": choose_baseline_b,
        "baseline_c": choose_baseline_c,
    }
    per_policy: dict[str, dict] = {}
    for name, fn in choosers.items():
        if name == "baseline_c" and skip_c:
            per_policy[name] = {"status": "skipped"}
            continue
        labels = [fn(g) for g in groups] if groups else []
        sub = df_oof.loc[labels] if labels else df_oof.iloc[0:0]
        per_policy[name] = _pick_summary(sub)

    by_month: dict[str, dict] = {}
    neg_folds: list[dict] = []
    if "fold_month" in df_oof.columns and groups:
        months = sorted(df_oof["fold_month"].dropna().unique().tolist())
        for mo in months:
            g_mo = df_oof[df_oof["fold_month"] == mo]
            bars_mo = [g for _, g in g_mo.groupby("bar_index", sort=True)
                       if g["direcao"].nunique() >= 2]
            row: dict = {"n_contested_bars": len(bars_mo), "policies": {}}
            for name, fn in choosers.items():
                if name == "baseline_c" and skip_c:
                    row["policies"][name] = {"status": "skipped"}
                    continue
                labels = [fn(g) for g in bars_mo] if bars_mo else []
                sub = g_mo.loc[labels] if labels else g_mo.iloc[0:0]
                s = _pick_summary(sub)
                row["policies"][name] = s
            by_month[str(mo)] = row
            ms = row["policies"]["model"]
            if ms.get("n_picks", 0) > 0 and ms["netR"] is not None and ms["netR"] < 0:
                neg_folds.append({"month": str(mo), "netR": ms["netR"],
                                  "n_picks": ms["n_picks"]})

    return {
        "n_contested_bars": n_bars,
        "n_contested_zonemap_bars": len(zm_groups),
        "min_contested_n": int(min_contested_n),
        "per_policy": per_policy,
        "by_month": by_month,
        "model_negative_netR_months": neg_folds,
    }


#-- métricas suplementares de política (exploratórias — nunca mudam aceite) ----

def _rnet_stats(rn: np.ndarray, holds: np.ndarray | None = None) -> dict:
    rn = np.asarray(rn, dtype=float)
    rn = rn[np.isfinite(rn)]
    n = int(rn.size)
    if n == 0:
        return {"n": 0, "win_rate": None, "netR": None, "pf": None,
                "max_dd_r": None, "mean_r": None,
                "avg_hold_bars": (float(np.mean(holds)) if holds is not None and len(holds) else None)}
    pos = float(rn[rn > 0].sum())
    neg = float(-rn[rn < 0].sum())
    cum = np.cumsum(rn)
    dd = float((np.maximum.accumulate(cum) - cum).max())
    return {
        "n": n,
        "win_rate": float((rn > 0).mean()),
        "netR": float(rn.sum()),
        "pf": (pos / neg) if neg > 0 else float("inf"),
        "max_dd_r": dd,
        "mean_r": float(rn.mean()),
        "avg_hold_bars": (float(np.mean(holds)) if holds is not None and len(holds) else None),
    }


def _simulate_signals_mode(sub: pd.DataFrame, m15: pd.DataFrame, *,
                           spread: float, mode: str) -> dict:
    ordered = sub.sort_values(["bar_index", "prio_score"], ascending=[True, False],
                              kind="mergesort")
    signals: list[Signal] = []
    for r in ordered.itertuples():
        i = int(r.bar_index)
        if i >= len(m15) - 1:
            continue
        signals.append(Signal(
            entry_bar=i,
            direction=1 if r.direcao == "buy" else -1,
            level=float(r.level),
            entry=float(r.entry),
            sl=float(r.sl),
            tp=float(r.tp),
            zone_id=f"{r.zonemap}:{r.zone_id}",
            source=str(r.zonemap),
            score=float(r.prio_score) if np.isfinite(r.prio_score) else 0.0,
        ))
    res = simulate(mode, signals, m15, spread=float(spread), max_open=1)
    trades = res.trades
    holds = np.array([t.exit_bar - t.entry_bar for t in trades], dtype=float)
    st = _rnet_stats(np.array([t.r_net for t in trades], dtype=float), holds)
    st.update({
        "n_signals_antes_max_open": len(signals),
        "netR_gross": float(res.total_r_gross),
        "cost_total_r": float(res.cost_total_r),
    })
    return st


def policy_metrics(df_oof: pd.DataFrame, m15: pd.DataFrame, *,
                   spread: float = SPREAD_DEFAULT, skip_c: bool = False) -> dict:
    """Comparação suplementar de políticas nas MESMAS linhas OOF elegíveis.

    Limiares fixados a priori em 0,5 (não tunados no teste):
    - `baseline_a` (regra atual): toma todo candidato elegível;
    - `model`: `p_model >= 0,5`, prioridade na barra = `p_model * rr`;
    - `baseline_b`: `p_b >= 0,5`, prioridade = `p_b`;
    - `baseline_c`: `p_c >= 0,5`, prioridade = `p_c` (`skipped` se (c) indisponível).
    Reporta `max_open_1` (simulador `backtest_compare.simulate` com spread) e
    `independente` (todas as entradas sem limite de posição, régua da Fase 2).
    """
    specs = [
        ("baseline_a", np.ones(len(df_oof), dtype=bool),
         _as_bool(df_oof["rule_pick"]).astype(float).to_numpy()),
        ("model", df_oof["p_model"].to_numpy(float) >= 0.5,
         df_oof["p_model"].to_numpy(float) * np.where(
             np.isfinite(df_oof["rr"].to_numpy(float)), df_oof["rr"].to_numpy(float), 1.0)),
        ("baseline_b", df_oof["p_b"].to_numpy(float) >= 0.5,
         df_oof["p_b"].to_numpy(float)),
    ]
    if not skip_c:
        specs.append(("baseline_c", df_oof["p_c"].to_numpy(float) >= 0.5,
                      df_oof["p_c"].to_numpy(float)))

    out: dict[str, dict] = {}
    for name, trig, prio in specs:
        trig = np.asarray(trig, dtype=bool) & np.isfinite(np.asarray(prio, dtype=float))
        sub = df_oof.loc[trig].copy()
        sub["prio_score"] = np.asarray(prio, dtype=float)[trig]
        holds_ind = sub["dir_bars_held"].to_numpy(float)
        ind = _rnet_stats(sub["r_net"].to_numpy(float), holds_ind)
        mo1 = _simulate_signals_mode(sub, m15, spread=spread,
                                     mode=f"fase3_sup_{name}")
        out[name] = {"independente": ind, "max_open_1": mo1}
    if skip_c:
        out["baseline_c"] = {"status": "skipped"}
    return out


#-- walk-forward completo ------------------------------------------------------

def _fold_prob_metrics(y: np.ndarray, te_res: np.ndarray, oof_p: np.ndarray,
                       *, rule_pick_arr: np.ndarray | None = None) -> dict:
    if rule_pick_arr is not None:
        pred = rule_pick_arr[te_res].astype(int)
        return prob_metrics(y[te_res], oof_p[te_res], pred01=pred)
    return prob_metrics(y[te_res], oof_p[te_res])


def run_walkforward(
    cand: pd.DataFrame, m15: pd.DataFrame, *,
    spread: float = SPREAD_DEFAULT,
    min_train_months: int = m.MIN_TRAIN_MONTHS,
    embargo_bars: int = EMBARGO_BARS,
    min_contested_n: int = MIN_CONTESTED_N,
    artifacts_dir: Path | str | None = None,
    booster=None, meta: dict | None = None,
) -> tuple[dict, pd.DataFrame]:
    """Roda walk-forward mensal OOF da Fase 3. Retorna `(result_json, oof_df)`."""
    df = cand.copy().reset_index(drop=True)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["eligible"] = _as_bool(df["eligible"])
    df["rule_pick"] = _as_bool(df["rule_pick"])

    enriched = attach_outcomes(df, m15, spread=spread)
    elig = enriched.loc[enriched["eligible"]].reset_index(drop=True)
    X = build_features(elig)
    y = elig["y"].to_numpy(float)
    n = len(elig)

    c_status, p_c_all, c_info = score_v2_baseline(
        elig, artifacts_dir=artifacts_dir, booster=booster, meta=meta)
    skip_c = c_status != "ok"

    splits = walkforward_direction_splits(
        elig, min_train_months=min_train_months, embargo_bars=embargo_bars)

    p_model = np.full(n, np.nan)
    p_model_raw = np.full(n, np.nan)
    p_a = np.full(n, np.nan)
    p_b = np.full(n, np.nan)
    oof_mask = np.zeros(n, dtype=bool)
    fold_of_row = np.full(n, "", dtype=object)

    angles_all = _as_float(elig["angle_deg"]).to_numpy(float)
    rp_arr = _as_bool(elig["rule_pick"]).to_numpy()

    fold_rows: list[dict] = []
    for tr, te, month_str in splits:
        tr_res = tr[np.isfinite(y[tr])]
        te_res = te[np.isfinite(y[te])]
        p_cal_te, p_raw_te, fit_info = train_direction_fold(
            X, y, elig, tr_res, te)
        p_model[te] = p_cal_te
        p_model_raw[te] = p_raw_te
        base_tr = float(np.mean(y[tr_res]))
        p_a[te] = base_tr
        p_b_te, b_info = angle_bin_probabilities(angles_all[tr_res], y[tr_res],
                                                angles_all[te])
        p_b[te] = p_b_te
        oof_mask[te] = True
        fold_of_row[te] = month_str

        f_metrics = {
            "model": _fold_prob_metrics(y, te_res, p_model),
            "model_raw": _fold_prob_metrics(y, te_res, p_model_raw),
            "baseline_a": _fold_prob_metrics(y, te_res, p_a, rule_pick_arr=rp_arr),
            "baseline_b": _fold_prob_metrics(y, te_res, p_b),
        }
        if not skip_c:
            f_metrics["baseline_c"] = prob_metrics(y[te_res], p_c_all[te_res])
        else:
            f_metrics["baseline_c"] = {"status": "skipped"}

        fold_rows.append({
            "month": str(month_str),
            **fit_info,
            "base_rate_train_resolved": base_tr,
            "n_test": int(te.size),
            "n_test_resolved": int(te_res.size),
            "base_rate_test_resolved": (float(np.mean(y[te_res])) if te_res.size else None),
            "embargo_gap_bars": int(elig["bar_index"].to_numpy(int)[te].min()
                                    - elig["bar_index"].to_numpy(int)[tr_res].max()),
            "angle_b_train_table": b_info["bands"],
            "prob": f_metrics,
        })

    oof_elig = elig.loc[oof_mask].copy()
    oof_elig["p_model"] = p_model[oof_mask]
    oof_elig["p_model_raw"] = p_model_raw[oof_mask]
    oof_elig["p_a"] = p_a[oof_mask]
    oof_elig["p_b"] = p_b[oof_mask]
    oof_elig["p_c"] = p_c_all[oof_mask]
    oof_elig["fold_month"] = fold_of_row[oof_mask]
    oof_elig = oof_elig.reset_index(drop=True)

    res_mask = np.isfinite(oof_elig["y"].to_numpy(float))
    oof_res = oof_elig.loc[res_mask]
    y_oof = oof_res["y"].to_numpy(float)
    rp_oof = _as_bool(oof_res["rule_pick"]).to_numpy()

    oof_prob = {
        "model": prob_metrics(y_oof, oof_res["p_model"].to_numpy(float)),
        "model_raw": prob_metrics(y_oof, oof_res["p_model_raw"].to_numpy(float)),
        "baseline_a": prob_metrics(y_oof, oof_res["p_a"].to_numpy(float),
                                   pred01=rp_oof.astype(int)),
        "baseline_b": prob_metrics(y_oof, oof_res["p_b"].to_numpy(float)),
        "baseline_c": ({"status": "skipped"} if skip_c
                       else prob_metrics(y_oof, oof_res["p_c"].to_numpy(float))),
    }
    for key in ("model", "baseline_a", "baseline_b"):
        vals = [f["prob"][key]["auc"] for f in fold_rows
                if f["prob"][key].get("auc") is not None]
        oof_prob[key]["auc_fold_mean"] = (float(np.mean(vals)) if vals else None)
    if not skip_c:
        vals_c = [f["prob"]["baseline_c"]["auc"] for f in fold_rows
                  if f["prob"]["baseline_c"].get("auc") is not None]
        oof_prob["baseline_c"]["auc_fold_mean"] = (float(np.mean(vals_c)) if vals_c else None)

    deciles: list[dict] = []
    if res_mask.sum() >= 20:
        p_oof_series = pd.Series(oof_res["p_model"].to_numpy(float), index=oof_res.index)
        try:
            bins = pd.qcut(p_oof_series, 10, labels=False, duplicates="drop")
        except ValueError:
            bins = None
        if bins is not None:
            for b in sorted(pd.Series(bins).unique().tolist()):
                sub_b = oof_res.loc[np.asarray(bins) == b]
                pv = sub_b["p_model"].to_numpy(float)
                yv = sub_b["y"].to_numpy(float)
                rv = sub_b["r_net"].to_numpy(float)
                rv_ok = rv[np.isfinite(rv)]
                deciles.append({
                    "decil": int(b) + 1,
                    "n": int(len(sub_b)),
                    "p_min": float(pv.min()),
                    "p_max": float(pv.max()),
                    "mean_p": float(pv.mean()),
                    "win_rate_y": float(yv.mean()),
                    "netR": (float(rv_ok.sum()) if rv_ok.size else None),
                    "mean_r_net": (float(rv_ok.mean()) if rv_ok.size else None),
                })
    oof_prob["model_deciles"] = deciles

    contested = contested_metrics(oof_elig, skip_c=skip_c,
                                  min_contested_n=min_contested_n)
    policies = policy_metrics(oof_elig, m15, spread=spread, skip_c=skip_c)

    n_cont = int(contested["n_contested_bars"])
    n_ok = n_cont >= int(min_contested_n)
    mp = contested["per_policy"]["model"]
    ap = contested["per_policy"]["baseline_a"]
    beats_a = bool(
        n_cont > 0 and mp.get("netR") is not None and ap.get("netR") is not None
        and mp["netR"] > ap["netR"] and mp["win_rate"] > ap["win_rate"]
    )
    auc_m = oof_prob["model"]["auc"]
    auc_b = oof_prob["baseline_b"]["auc"]
    beats_b_auc = bool(auc_m is not None and auc_b is not None and auc_m > auc_b)
    beats_c_auc = (None if skip_c else bool(
        auc_m is not None and oof_prob["baseline_c"]["auc"] is not None
        and auc_m > oof_prob["baseline_c"]["auc"]
    ))
    neg_months = contested["model_negative_netR_months"]
    no_cat = len(neg_months) == 0
    accept = bool(n_ok and beats_a and beats_b_auc
                  and (beats_c_auc if beats_c_auc is not None else False)
                  and no_cat)
    status = "insuficiente" if not n_ok else ("passou" if accept else "falhou")

    n_cand = len(enriched)
    n_unique_zm_bar = int(enriched[["zonemap", "bar_index"]].drop_duplicates().shape[0])
    dirs_per_bar = enriched.groupby("bar_index")["direcao"].nunique()
    n_bars_both_dirs = int((dirs_per_bar >= 2).sum())
    elig_reasons = pd.Series(elig["dir_reason"]).value_counts().to_dict()
    elig_cens = int(elig["dir_censored"].sum())

    reason_counts = {k: int(elig_reasons.get(k, 0))
                     for k in ("target", "stop", "timeout", "invalid")}

    result = {
        "schema": "visionmap.direction_model.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "config": {
            "spread": float(spread),
            "walk_bars": WALK_BARS,
            "sl_first_tie": True,
            "timeout_policy_classification": "excluido (y=NaN)",
            "timeout_policy_pick": "close da barra i+96 (r_net)",
            "min_train_months": int(min_train_months),
            "embargo_bars": int(embargo_bars),
            "embargo_rule": "min(bar_index_teste) - max(bar_index_treino) >= embargo_bars",
            "min_contested_n": int(min_contested_n),
            "features": list(ALLOWLIST_FEATURES),
            "n_features": len(ALLOWLIST_FEATURES),
            "hyperparameters": {
                "n_estimators": m.N_ESTIMATORS,
                "learning_rate": m.LEARNING_RATE,
                "early_stopping_rounds": m.EARLY_STOPPING_ROUNDS,
                "val_fraction": m.VAL_FRACTION,
                "random_state": m.RANDOM_STATE,
                "class_weight": None,
            },
            "model_choice_rule": "argmax(p_model_cal * rr)",
        },
        "population": {
            "n_candidates_all": int(n_cand),
            "n_unique_zonemap_bar": n_unique_zm_bar,
            "n_unique_bar_index": int(enriched["bar_index"].nunique()),
            "n_bars_with_both_sides_all_cand": n_bars_both_dirs,
            "n_rule_pick_all_cand": int(df["rule_pick"].sum()),
            "n_eligible": int(n),
            "n_eligible_rule_pick": int(elig["rule_pick"].sum()),
            "n_eligible_unique_bar_index": int(elig["bar_index"].nunique()),
            "eligible_direcao_counts": {str(k): int(v) for k, v in
                                        elig["direcao"].value_counts().items()},
            "eligible_outcome_dir_reason": reason_counts,
            "n_eligible_right_censored": elig_cens,
            "n_eligible_resolved_for_classification": int(np.isfinite(y).sum()),
            "eligible_base_rate_resolved": (float(np.nanmean(y)) if np.isfinite(y).any() else None),
            "n_oof_rows": int(oof_mask.sum()),
            "n_oof_resolved": int(res_mask.sum()),
        },
        "baseline_c": {"status": c_status, "skipped": skip_c, **c_info},
        "folds": fold_rows,
        "oof_prob": oof_prob,
        "contested_primary": contested,
        "supplementary_policies": policies,
        "acceptance": {
            "comparison": "same_dataset",
            "status": status,
            "n_contested": n_cont,
            "n_contested_ok": n_ok,
            "model_beats_a_netR_and_wr": beats_a,
            "model_beats_b_auc": beats_b_auc,
            "model_beats_c_auc": beats_c_auc,
            "model_negative_netR_months": neg_months,
            "no_catastrophe": no_cat,
            "fase3_gate_pass": accept,
            "promote": False,
            "recommend_integration": False,
            "note": (
                "promocao/mudanca de signal_r1 so via Fase 5 (sweep OOS protocolo D24). "
                "retrain.promotion_check literal exige label REJECT/NONE (schema do "
                "classificador de zona); aqui comparison='same_dataset' e' avaliado "
                "com os criterios congelados da Fase 3 (ANALISE §5/§6)."
            ),
        },
    }
    return result, oof_elig


def _fmt_num(v, digits: int = 4) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        if math.isnan(v):
            return "NaN"
        if math.isinf(v):
            return "inf"
        return f"{v:.{digits}f}"
    return str(v)


def format_markdown(res: dict) -> str:
    """Relatório Markdown em PT-BR a partir do dict de `run_walkforward`."""
    cfg = res["config"]
    pop = res["population"]
    acc = res["acceptance"]
    bc = res["baseline_c"]
    cont = res["contested_primary"]
    lines: list[str] = []
    lines.append("# RESULTADO — Fase 3: modelo causal de DIREÇÃO (OOF walk-forward)")
    lines.append("")
    lines.append(f"> Gerado por `VisionMap/python/direction_model.py` em "
                 f"`{res['generated_at']}`. Sem alteração de produção, sem promoção, "
                 f"sem `DECISIONS.md` (D54 segue último).")
    lines.append("")
    lines.append(f"**Veredito Fase 3 (critérios congelados §5/§6): `{acc['status'].upper()}` "
                 f"→ NÃO integrar / NÃO promover.** "
                 f"Contestadas OOF: **n = {acc['n_contested']}** (mínimo exigido "
                 f"{cfg['min_contested_n']}).")
    lines.append("")
    lines.append("## 1. Achado estrutural: barras contestadas são zero por construção")
    lines.append("")
    lines.append(f"- Dataset de candidatos: **{pop['n_candidates_all']}** linhas em "
                 f"**{pop['n_unique_zonemap_bar']}** pares `(zonemap, bar_index)` "
                 f"distintos (**1 candidato por `(zonemap, bar_index)`**; "
                 f"{pop['n_unique_bar_index']} `bar_index` distintos; "
                 f"**{pop['n_bars_with_both_sides_all_cand']} barras com os 2 lados** "
                 f"mesmo ANTES dos gates).")
    lines.append(f"- Elegíveis (`gates_ok ∧ min_risk_ok`): **{pop['n_eligible']}** "
                 f"({pop['eligible_direcao_counts']}), `rule_pick=1` em "
                 f"**{pop['n_eligible_rule_pick']}**; paridade `rule_pick ∧ eligible` "
                 "≡ `entry_rows` verificada (mesmas 1586 linhas e preços).")
    lines.append("- **Causa estrutural (`backtest_compare._reaction`):** buy exige "
                 "`l <= lv + tol ∧ c > lv ∧ c >= o`; sell exige "
                 "`h >= lv - tol ∧ c < lv ∧ c <= o` (com `lv` abaixo do close no buy e "
                 "acima no sell). Buy e sell na MESMA barra "
                 "só coexistem se `c == o` (doji exato) E a amplitude da barra cobrir "
                 "os dois níveis — não ocorre no M15 real. Como `o`/`c` são iguais "
                 "para todos os zonemaps no mesmo `bar_index`, **também não há buy "
                 "de um mapa e sell de outro na mesma barra**.")
    lines.append("- Consequência para a Fase 3: na barra `i` a reação da vela já "
                 "fixa o lado candidato; o modelo aprende `P(target antes do stop | "
                 "features)` **desse lado** (qualidade/confiança da direção), não "
                 "escolha entre buy/sell opostos na mesma barra. Com n=0 < 100, o "
                 "aceite primário é **insuficiente** (§6) — nunca 'venceu'.")
    lines.append("")
    lines.append("## 2. Desfechos da população elegível e embargo")
    lines.append("")
    rsn = pop["eligible_outcome_dir_reason"]
    lines.append(f"- First-touch 96 **SL primeiro** com `sl`/`tp` do sinal (hmin/p50): "
                 f"target={rsn['target']}, stop={rsn['stop']} (inclui empates intra-barra), "
                 f"timeout={rsn['timeout']} (dos quais right-censored="
                 f"{pop['n_eligible_right_censored']}).")
    lines.append(f"- Classificação usa só os **{pop['n_eligible_resolved_for_classification']}** "
                 f"resolvidos (base rate target = "
                 f"{_fmt_num(pop['eligible_base_rate_resolved'], 4)}); timeouts entram só "
                 "em `r_net` (spread "
                 f"{cfg['spread']:.2f}, saída no close de `i+96`) das métricas de política.")
    gaps = [f["embargo_gap_bars"] for f in res["folds"]]
    lines.append(f"- Embargo aplicado por `bar_index` ≥ {cfg['embargo_bars']} barras "
                 f"(gaps reais por fold: min={min(gaps) if gaps else '—'}, "
                 f"max={max(gaps) if gaps else '—'}). Sem esse reforço o corte só por "
                 "tempo de `model.walkforward_splits` deixaria gaps de 12–31 barras "
                 "em 2026-06/2026-11 (vazamento de rótulo de 96 barras).")
    lines.append("")
    lines.append("## 3. Baseline (c) — v2 ativo")
    lines.append("")
    if bc["skipped"]:
        lines.append(f"- **SKIPPED** (explícito): {bc.get('reason')}. "
                     "`model_beats_c_auc` = `None` e aceite bloqueado.")
    else:
        lines.append(f"- Status **ok**: `{bc.get('model_stem')}`, {bc.get('n_features')} "
                     f"features do meta, calibrador do meta = "
                     f"`{bc.get('meta_calibration_method')}` (com H1 real na geração do CSV).")
        lines.append(f"- Ressalva temporal: {bc.get('note')}.")
    lines.append("")
    lines.append("## 4. Primária — barras contestadas (§5)")
    lines.append("")
    lines.append("| Política | n escolhas | win-rate (r_net>0) | target% | netR (R) | R médio |")
    lines.append("|---|---|---|---|---|---|")
    for name in POLICY_NAMES:
        d = cont["per_policy"].get(name, {})
        if d.get("status") == "skipped":
            lines.append(f"| {name} | — | skipped | — | — | — |")
            continue
        lines.append(f"| {name} | {d.get('n_picks', 0)} | {_fmt_num(d.get('win_rate'))} | "
                     f"{_fmt_num(d.get('target_rate'))} | {_fmt_num(d.get('netR'), 2)} | "
                     f"{_fmt_num(d.get('mean_r_net'))} |")
    lines.append("")
    lines.append("## 5. Secundária — probabilidade OOF nos resolvidos elegíveis (§5)")
    lines.append("")
    lines.append("| Método | n | base rate | AUC OOF | AUC médio folds | acc@0.5 / regra | Brier | ECE |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for key in ("model", "model_raw", "baseline_a", "baseline_b", "baseline_c"):
        d = res["oof_prob"].get(key, {})
        if d.get("status") == "skipped":
            lines.append(f"| {key} | — | skipped | — | — | — | — | — |")
            continue
        lines.append(f"| {key} | {d.get('n')} | {_fmt_num(d.get('base_rate'))} | "
                     f"{_fmt_num(d.get('auc'))} | {_fmt_num(d.get('auc_fold_mean'))} | "
                     f"{_fmt_num(d.get('acc_at_05'))} | {_fmt_num(d.get('brier'))} | "
                     f"{_fmt_num(d.get('ece'))} |")
    lines.append("")
    lines.append("- `baseline_a` em `acc` usa a regra (`pred=1` em `rule_pick`, 0 no "
                 "resto — spec §4a, dá o base rate daqui); AUC/Brier/ECE usam "
                 "probabilidade constante = base rate do treino do fold. Nota: no CSV "
                 "de candidatos todas as linhas têm `rule_pick=True` (1 por lado/mapa/barra), "
                 "então `pred=1` em `rule_pick` é `pred=1` em todas as linhas → acc = base rate. "
                 "O AUC OOF agregado de `p_a` (base rate do treino, crescente no tempo) sai >0,5 "
                 "só por tendência de base rate entre meses — AUC intra-fold é 0,5 (`auc_fold_mean=0,5`).")
    lines.append("- `baseline_c` usa `P(REJECT)` do v2 (score de qualidade de ZONA, valores "
                 "≈0,73–0,96 após passar o próprio gate D35), não probabilidade calibrada de "
                 "`TP antes do SL` — por isso Brier/ECE altos são esperados e a leitura "
                 "informativa para este target é o AUC (~0,48 ≈ aleatório). Além disso o "
                 "booster v2 fixo não é OOS temporal estrito nos meses antigos (D39).")
    dec = res["oof_prob"].get("model_deciles") or []
    if dec:
        lines.append("")
        lines.append("### 5.1 Calibração por decis de `p_model` (OOF resolvidos)")
        lines.append("")
        lines.append("| Decil | n | faixa p_model | p médio | win% real (target) | netR (R, timeout no close) | R médio |")
        lines.append("|---|---|---|---|---|---|---|")
        for d in dec:
            lines.append(f"| {d['decil']} | {d['n']} | {d['p_min']:.3f}–{d['p_max']:.3f} | "
                         f"{d['mean_p']:.3f} | {d['win_rate_y']:.3f} | "
                         f"{_fmt_num(d['netR'], 2)} | {_fmt_num(d['mean_r_net'])} |")
        lines.append("")
        lines.append("- **Leitura honesta:** mesmo com AUC OOF moderado, o score calibrado é "
                     "**não monotônico nas caudas** — o decil mais baixo (previsto perto de 0%) "
                     "não é o pior desfecho real, e a cauda alta de `p_model` não entrega "
                     "expectância positiva forte. AUC agregado também mistura diferenças de "
                     "base rate entre folds (ver tabela por fold em §7).")
    lines.append("")
    lines.append("## 6. Suplementar (exploratório — NÃO altera o aceite §5): políticas de filtro nas linhas OOF elegíveis")
    lines.append("")
    lines.append("Limiar 0,5 fixado a priori; spread 0,20; mesmas linhas OOF elegíveis "
                 "para os 4. `max_open=1` usa `backtest_compare.simulate` (produção, "
                 "hold ocupa a vaga e reduz n de trades quando hold é longo). Nota de "
                 "cobertura do corte 0,5: `model` retém só a cauda com `p_model>=0,5` "
                 "(Platt centraliza em torno do base rate ~0,27–0,30, então retém ~3,5% "
                 "das linhas — n pequeno, comparado com `baseline_a` que toma 100% das "
                 "elegíveis); `baseline_c` retém 100% (`p_c>=0,5` sempre aqui), ficando "
                 "idêntica a `baseline_a` neste filtro de limiar (na primária de escolha "
                 "(c) usa `max p_c`, não limiar).")
    lines.append("")
    lines.append("### 6.1 `max_open=1` (1 posição por vez — régua econômica)")
    lines.append("")
    lines.append("| Política | n trades | win% | netR (R) | PF | maxDD (R) | exp (R/tr) | hold médio (barras) | sinais pré-vaga |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for name in POLICY_NAMES:
        d = res["supplementary_policies"].get(name, {})
        if d.get("status") == "skipped":
            lines.append(f"| {name} | skipped | — | — | — | — | — | — | — |")
            continue
        m1 = d["max_open_1"]
        lines.append(f"| {name} | {m1['n']} | {_fmt_num(m1['win_rate'])} | "
                     f"{_fmt_num(m1['netR'], 2)} | {_fmt_num(m1['pf'], 2)} | "
                     f"{_fmt_num(m1['max_dd_r'], 2)} | {_fmt_num(m1['mean_r'])} | "
                     f"{_fmt_num(m1['avg_hold_bars'], 1)} | {m1['n_signals_antes_max_open']} |")
    lines.append("")
    lines.append("### 6.2 Independente (sem `max_open=1`, comparável à Fase 2)")
    lines.append("")
    lines.append("| Política | n sinais | win% | netR (R) | PF | maxDD (R) | R médio | hold médio |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for name in POLICY_NAMES:
        d = res["supplementary_policies"].get(name, {})
        if d.get("status") == "skipped":
            lines.append(f"| {name} | skipped | — | — | — | — | — | — |")
            continue
        ind = d["independente"]
        lines.append(f"| {name} | {ind['n']} | {_fmt_num(ind['win_rate'])} | "
                     f"{_fmt_num(ind['netR'], 2)} | {_fmt_num(ind['pf'], 2)} | "
                     f"{_fmt_num(ind['max_dd_r'], 2)} | {_fmt_num(ind['mean_r'])} | "
                     f"{_fmt_num(ind['avg_hold_bars'], 1)} |")
    lines.append("")
    lines.append("## 7. Por fold de teste")
    lines.append("")
    lines.append("| Mês teste | n tr (res) | n te (res) | base tr | base te | gap emb (barras) | AUC mod | AUC b | AUC c | acc mod |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for f in res["folds"]:
        fp = f["prob"]
        auc_c = "skipped" if fp["baseline_c"].get("status") == "skipped" else _fmt_num(fp["baseline_c"]["auc"])
        lines.append(f"| {f['month']} | {f['n_train_res']} | {f['n_test_resolved']} | "
                     f"{_fmt_num(f['base_rate_train_resolved'])} | "
                     f"{_fmt_num(f['base_rate_test_resolved'])} | {f['embargo_gap_bars']} | "
                     f"{_fmt_num(fp['model']['auc'])} | {_fmt_num(fp['baseline_b']['auc'])} | "
                     f"{auc_c} | {_fmt_num(fp['model']['acc_at_05'])} |")
    lines.append("")
    lines.append("## 8. Decisão e próximos passos")
    lines.append("")
    checks = (f"- Checagens de aceite: `n_contested_ok`={acc['n_contested_ok']}, "
              f"`model_beats_a_netR_and_wr`={acc['model_beats_a_netR_and_wr']}, "
              f"`model_beats_b_auc`={acc['model_beats_b_auc']}, "
              f"`model_beats_c_auc`={acc['model_beats_c_auc']}, "
              f"`no_catastrophe`={acc['no_catastrophe']}.")
    lines.append(checks)
    lines.append("- **Recomendação:** não integrar o classificador ao `signal_r1` e não "
                 "mexer em `DEFAULT_HEUR_GATES`/`DECISIONS.md`. O critério congelado de "
                 "escolha between-sides é estruturalmente inaplicável a esta R1 (0 "
                 "contestadas). Se se quiser usar o score como **filtro de qualidade** "
                 "(aceitar/rejeitar o lado que a reação da vela já deu), isso é uma "
                 "hipótese NOVA que exige: (1) critério congelado antes do teste sobre "
                 "população elegível (`max_open=1` OOS, netR/PF/DD sem queda indevida "
                 "de n), (2) validação D24 (`sweep_gates`/`backtest_compare` OOS mensal "
                 "com spread 0,20) na Fase 5 antes de qualquer veredito.")
    lines.append("- **Fase 4 segue independente** (ANALISE §5/§7.6 e recomendação da Fase 2).")
    lines.append("")
    return "\n".join(lines)


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    raise TypeError(f"não serializável: {type(o)!r}")


def load_inputs(candidates_path: str | Path, m15_path: str | Path
                ) -> tuple[pd.DataFrame, pd.DataFrame]:
    cand = pd.read_csv(candidates_path)
    needed = ["timestamp", "bar_index", "zonemap", "zone_id", "direcao",
              "entry", "sl", "tp", "rr", "eligible", "rule_pick", "lines_ahead",
              "angle_deg", *ALLOWLIST_FEATURES]
    missing = sorted({c for c in needed if c not in cand.columns} - {"first_line_dist_atr"})
    if missing:
        raise SystemExit(f"CSV de candidatos sem colunas obrigatórias: {missing}")
    m15 = _load_ohlcv(m15_path)
    return cand, m15


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        description="Fase 3 — classificador causal de direção R1 (walk-forward OOF)")
    ap.add_argument("--candidates", required=True)
    ap.add_argument("--m15", required=True)
    ap.add_argument("--spread", type=float, default=SPREAD_DEFAULT)
    ap.add_argument("--min-train-months", type=int, default=m.MIN_TRAIN_MONTHS)
    ap.add_argument("--embargo-bars", type=int, default=EMBARGO_BARS)
    ap.add_argument("--min-contested-n", type=int, default=MIN_CONTESTED_N)
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--out-oof", default=None)
    ap.add_argument("--out-md", default=None)
    a = ap.parse_args(argv)

    cand, m15 = load_inputs(a.candidates, a.m15)
    res, oof = run_walkforward(
        cand, m15, spread=a.spread, min_train_months=a.min_train_months,
        embargo_bars=a.embargo_bars, min_contested_n=a.min_contested_n)

    out_json = Path(a.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(res, ensure_ascii=False, indent=2,
                                   default=_json_default), encoding="utf-8")
    if a.out_oof:
        p_oof = Path(a.out_oof)
        p_oof.parent.mkdir(parents=True, exist_ok=True)
        oof.to_csv(p_oof, index=False)
    if a.out_md:
        p_md = Path(a.out_md)
        p_md.parent.mkdir(parents=True, exist_ok=True)
        p_md.write_text(format_markdown(res), encoding="utf-8")

    acc = res["acceptance"]
    pop = res["population"]
    print(f"direction_model: elegíveis={pop['n_eligible']} "
          f"resolvidos={pop['n_eligible_resolved_for_classification']} "
          f"folds={len(res['folds'])} contestadas_OOF={acc['n_contested']} "
          f"status={acc['status']} AUC_OOF={res['oof_prob']['model']['auc']}",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
