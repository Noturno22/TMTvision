"""Fase 4 — tabela de saída condicional de quantis (PLANO-APRENDIZADO-DIRECAO-SAIDA-R1).

Labels de treino (`attach_exit_labels`): walk único até `MAX_HOLD_BARS` (96)
com **SL primeiro** em `sl_ref` (SL de linha de produção `level ∓ 0,5*ATR`) e
`tp_ref` (TP `hmin/p50` do sinal na barra `i`), acumulando MFE/MAE **somente nas
barras anteriores ao evento** (a barra que toca SL ou TP não entra na excursão —
sem excursão pós-stop e sem viés de sequência intra-barra). Labels de treino
nunca entram na chave: chave é `(direcao, conf_band, angle_band, kind_alvo)`,
100% causal na barra `i`.

Avaliação OOF (`fit_walkforward_tables` + `resolver_from_folds`): expanding
window mensal com duplo embargo de 97 barras M15 (no timestamp pelo
`model.walkforward_splits` e em `bar_index` via `walkforward_direction_splits`),
tabela de cada mês treinada **exclusivamente** nas linhas não censuradas com
`bar_index <= min(bar_index_teste) - 97`. Meses fora de folds recebem `{}`
(fallback `linha`/`hmin` conforme o braço) — **nunca** a tabela full-sample.

Uso:
    python -m VisionMap.python.exit_table_model --only-table \
        --entries <r1_entries.csv> --m15 <XAUUSD_M15.csv> \
        --table-out <arquivo_para_literal>
    python -m VisionMap.python.exit_table_model \
        --entries <r1_entries.csv> --m15 <M15> --m5 <M5> --h1 <H1> \
        --zonemaps <zm1> ... --metrics-out <json> --trades-out <csv> \
        --report <md>
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from VisionMap.python.backtest_compare import (
    DEFAULT_EXIT_VARIANT,
    MAX_HOLD_BARS,
    MIN_RR,
    SL_ATR_MULT,
    _dist_exit,
    _make_signal,
    filter_min_risk,
    gen_mode_heuristic,
    simulate,
)
from VisionMap.python.diag_confluence import confluence_score
from VisionMap.python.diag_exit import (
    COND_K_PRIOR,
    MIN_N,
    build_cond_table,
    cond_band_of,
    cond_exit_for,
    format_cond_table_literal,
    kind_alvo_of,
    parse_lines_ahead,
    angle_band_of,
)
from VisionMap.python.direction_model import (
    EMBARGO_BARS,
    walkforward_direction_splits,
)
from VisionMap.python.feature_builder import FeatureBuilder
from VisionMap.python.heur_gates import DEFAULT_HEUR_GATES, build_gate_contexts
from VisionMap.python.market_data import atr as atr_series
from VisionMap.python.zone_sources import build_source
from VisionMap.python.zone_walker import _load_ohlcv

VM_DIR = Path(__file__).resolve().parents[1]
ZONES_DIR = VM_DIR / "python" / "zones"

DEFAULT_SPREAD = 0.20
PISO_RISK_USD = 6.0
MIN_TRADES_GLOBAL = 50
MIN_TRAIN_MONTHS_DEFAULT = 6

ARMS: dict[str, dict] = {
    "B0_hmin": {
        "exit_mode": "hmin", "exit_variant": "p50", "cond_fallback": "linha",
        "uses_cond": False,
        "desc": "baseline D38 ativo (hmin/p50, SL de linha, TP min(linha,p50))",
    },
    "C1_cond": {
        "exit_mode": "cond", "exit_variant": "cond", "cond_fallback": "linha",
        "uses_cond": True,
        "desc": "tabela condicional cond (alvo mfe50, stop min(stp_linha,mae50)), fallback linha",
    },
    "C2_cond_line": {
        "exit_mode": "cond", "exit_variant": "cond_line", "cond_fallback": "linha",
        "uses_cond": True,
        "desc": "tabela condicional só alvo (cond_line: stop de linha), fallback linha",
    },
    "C3_cond_hmin": {
        "exit_mode": "cond", "exit_variant": "cond", "cond_fallback": "hmin",
        "uses_cond": True,
        "desc": "tabela condicional cond com fallback hmin/p50 (guarda MIN_RR)",
    },
}

#: ordem fixa final de desempate do candidato (§6 item 4 da análise §4.1)
TIE_BREAK_ORDER = ("C2_cond_line", "C3_cond_hmin", "C1_cond")

DEFAULT_ZONEMAP_PATHS: tuple[str, ...] = (
    str(ZONES_DIR / "zonemap_ref.json"),
    str(ZONES_DIR / "zonemap_bigmap.json"),
    str(ZONES_DIR / "zonemap_big_view.json"),
    str(ZONES_DIR / "zonemap_minmap_m15big.json"),
    str(ZONES_DIR / "auto" / "zonemap_auto_20260515.json"),
)


def _zlabel(path: str | Path) -> str:
    stem = Path(path).stem
    return stem[len("zonemap_"):] if stem.startswith("zonemap_") else stem


def _bool_arr(s: pd.Series) -> np.ndarray:
    if s.dtype == object or str(s.dtype).startswith("string"):
        true_vals = {"true", "1"}
        return s.fillna(False).map(
            lambda v: v is True or v == 1
            or (isinstance(v, str) and v.strip().lower() in true_vals)
        ).to_numpy(dtype=bool)
    return s.fillna(False).to_numpy(dtype=bool)


def _valid_label_mask(df: pd.DataFrame) -> np.ndarray:
    mfe = pd.to_numeric(df["mfe_pre_stop_atr"], errors="coerce").to_numpy(float)
    mae = pd.to_numeric(df["mae_pre_tgt_atr"], errors="coerce").to_numpy(float)
    mask = df["direcao"].isin(("buy", "sell")).to_numpy(dtype=bool, copy=True)
    mask &= np.isfinite(mfe) & np.isfinite(mae) & (mfe >= 0) & (mae >= 0)
    if "censored" in df.columns:
        mask &= ~_bool_arr(df["censored"])
    return mask


# ---------------------------------------------------------------------------
# 1. Labels pré-stop (walk único, SL primeiro, sem acumular barra do evento)
# ---------------------------------------------------------------------------
def attach_exit_labels(df: pd.DataFrame, m15: pd.DataFrame, *,
                       walk: int = MAX_HOLD_BARS) -> pd.DataFrame:
    """Acrescenta labels pré-stop e bandas causais às entradas de `df`.

    Não muta `df`. Valida `bar_index` em `[0, len(m15))` e
    `m15.index[bar_index] == timestamp` para **todas** as linhas (`ValueError`
    em qualquer divergência — proteção contra slice/mês desalinhado).

    Definição (§4 da análise §4.1):
    - `sl_ref = level ∓ SL_ATR_MULT*atr14` (mesmo SL de linha de `_make_signal`),
      `tp_ref = tp` (TP `hmin/p50` da barra `i`);
    - loop `j` em `i+1 .. min(i+walk, n_m15-1)`: se SL tocou (`low<=sl` buy /
      `high>=sl` sell) -> `sl_ref`, para **sem acumular `j`**; senão se TP
      referência tocou -> `tp_ref`, para **sem acumular `j`**; senão acumula
      `high`/`low` de `j`;
    - sem evento até `j1`: todas as barras `i+1..j1` foram acumuladas;
      `censored = (i + walk > n_m15 - 1)` e `label_reason` = `censored`/`horizon`;
    - `label_bars` = nº de barras acumuladas; `label_exit_bar` = `j_exit`
      (`_walk` bate 100% em `reason`/`bars == label_exit_bar - i`/`censored`).

    Entradas inválidas (sem barra futura `i == n_m15-1`, `atr<=0`, lado
    inválido, `sl`/`tp` não finito ou `risk==0`) saem com `censored=True`,
    `label_reason="censored"`, labels `NaN` (excluídas do fit).
    """
    if int(walk) < 1:
        raise ValueError(f"walk deve ser >= 1, recebido {walk!r}")
    required = {"bar_index", "timestamp", "direcao", "level", "entry", "tp",
                "atr14", "conf_score"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"colunas ausentes em df: {sorted(missing)}")

    out = df.copy()
    n_m15 = len(m15)
    ts = pd.to_datetime(out["timestamp"])
    bars = pd.to_numeric(out["bar_index"], errors="raise").to_numpy(np.int64)
    if len(bars) and (int(bars.min()) < 0 or int(bars.max()) >= n_m15):
        raise ValueError("bar_index fora do intervalo [0, len(m15))")

    idx_arr = m15.index.to_numpy(dtype="datetime64[ns]")
    ts_arr = pd.DatetimeIndex(ts).to_numpy(dtype="datetime64[ns]")
    if len(bars) and not np.array_equal(idx_arr[bars], ts_arr):
        bad = int(np.flatnonzero(idx_arr[bars] != ts_arr)[0])
        raise ValueError(
            f"timestamp não bate com m15.index[bar_index] na posição {bad} "
            f"(linha bar_index={int(bars[bad])}): {ts_arr[bad]} vs {idx_arr[bars[bad]]}"
        )

    highs = m15["high"].to_numpy(float)
    lows = m15["low"].to_numpy(float)
    n_rows = len(out)

    mfe_arr = np.full(n_rows, np.nan, dtype=float)
    mae_arr = np.full(n_rows, np.nan, dtype=float)
    reason_arr = np.full(n_rows, "censored", dtype=object)
    bars_arr = np.zeros(n_rows, dtype=np.int64)
    label_bars_arr = np.zeros(n_rows, dtype=np.int64)
    cens_arr = np.ones(n_rows, dtype=bool)
    sl_ref_arr = np.full(n_rows, np.nan, dtype=float)

    direcoes = out["direcao"].tolist()
    levels = pd.to_numeric(out["level"], errors="coerce").to_numpy(float)
    entries = pd.to_numeric(out["entry"], errors="coerce").to_numpy(float)
    tps = pd.to_numeric(out["tp"], errors="coerce").to_numpy(float)
    atrs = pd.to_numeric(out["atr14"], errors="coerce").to_numpy(float)

    for pos in range(n_rows):
        i = int(bars[pos])
        bars_arr[pos] = i
        d = 1 if direcoes[pos] == "buy" else (-1 if direcoes[pos] == "sell" else 0)
        if d == 0:
            continue
        level = float(levels[pos])
        entry = float(entries[pos])
        tp_ref = float(tps[pos])
        atr = float(atrs[pos])
        sl_ref = (level - SL_ATR_MULT * atr if d > 0
                  else level + SL_ATR_MULT * atr)
        sl_ref_arr[pos] = sl_ref
        if not (atr > 0 and math.isfinite(entry) and math.isfinite(tp_ref)
                and math.isfinite(sl_ref) and abs(entry - sl_ref) > 0):
            continue
        if i >= n_m15 - 1:
            continue

        j1 = min(i + int(walk), n_m15 - 1)
        fav_best = entry
        adv_worst = entry
        reason: str | None = None
        j_exit = j1
        for j in range(i + 1, j1 + 1):
            hit_sl = lows[j] <= sl_ref if d > 0 else highs[j] >= sl_ref
            if hit_sl:
                reason = "sl_ref"
                j_exit = j
                break
            hit_tp = highs[j] >= tp_ref if d > 0 else lows[j] <= tp_ref
            if hit_tp:
                reason = "tp_ref"
                j_exit = j
                break
            if d > 0:
                fav_best = max(fav_best, highs[j])
                adv_worst = min(adv_worst, lows[j])
            else:
                fav_best = min(fav_best, lows[j])
                adv_worst = max(adv_worst, highs[j])

        if reason is None:
            cens = (i + int(walk)) > (n_m15 - 1)
            reason = "censored" if cens else "horizon"
            lbl_bars = j_exit - i
        else:
            cens = False
            lbl_bars = j_exit - i - 1

        mfe_arr[pos] = max(0.0, d * (fav_best - entry) / atr)
        mae_arr[pos] = max(0.0, d * (entry - adv_worst) / atr)
        reason_arr[pos] = reason
        bars_arr[pos] = j_exit
        label_bars_arr[pos] = lbl_bars
        cens_arr[pos] = cens

    out["sl_ref"] = sl_ref_arr
    out["tp_ref"] = tps
    out["mfe_pre_stop_atr"] = mfe_arr
    out["mae_pre_tgt_atr"] = mae_arr
    out["label_reason"] = reason_arr
    out["label_bars"] = label_bars_arr
    out["label_exit_bar"] = bars_arr
    out["censored"] = cens_arr

    out["conf_band"] = [cond_band_of(v) for v in out["conf_score"].tolist()]
    raw_ang = (out["angle_deg"].tolist() if "angle_deg" in out.columns
               else [None] * n_rows)
    out["angle_band"] = [angle_band_of(a) for a in raw_ang]

    la_col = out["lines_ahead"] if "lines_ahead" in out.columns else [None] * n_rows
    ka_out: list[str] = []
    for pos in range(n_rows):
        d = 1 if direcoes[pos] == "buy" else (-1 if direcoes[pos] == "sell" else 0)
        sl_ref = sl_ref_arr[pos]
        entry = entries[pos]
        if d == 0 or not math.isfinite(sl_ref) or not (atr_ref_ok(atrs[pos])):
            ka_out.append("sem_linha")
            continue
        risk_price = abs(entry - sl_ref)
        lines_kp = parse_lines_ahead(la_col.iloc[pos] if isinstance(la_col, pd.Series) else la_col[pos])
        ka_out.append(kind_alvo_of(lines_kp, float(entry), d, risk_price,
                                   min_rr=MIN_RR))
    out["kind_alvo"] = ka_out
    return out


def atr_ref_ok(atr) -> bool:
    try:
        return math.isfinite(float(atr)) and float(atr) > 0
    except (TypeError, ValueError):
        return False


# ---------------------------------------------------------------------------
# 2. Folds OOF com embargo em barras + resolver por mês (nunca full-sample)
# ---------------------------------------------------------------------------
def fit_walkforward_tables(df_labels: pd.DataFrame, *,
                           min_train_months: int = MIN_TRAIN_MONTHS_DEFAULT,
                           embargo_bars: int = EMBARGO_BARS) -> list[dict]:
    """Tabelas walk-forward mês a mês, treinadas só em treino não censurado.

    Usa `walkforward_direction_splits` (expanding mensal de
    `model.walkforward_splits` + reforço `bar_index <= min_te_bar - embargo`).
    Cada item traz metadados do fold (incluindo `embargo_gap_bars` em barras M15)
    e `table` pronta para `cond_exit_for(..., table=item['table'])`.
    """
    if int(min_train_months) < 1 or int(embargo_bars) < 0:
        raise ValueError("min_train_months >= 1 e embargo_bars >= 0 obrigatórios")
    df = df_labels.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("bar_index", kind="mergesort").reset_index(drop=True)

    try:
        splits = walkforward_direction_splits(
            df, min_train_months=int(min_train_months),
            embargo_bars=int(embargo_bars))
    except SystemExit as exc:
        raise ValueError(f"dados insuficientes para walk-forward: {exc}") from exc

    bars_all = df["bar_index"].to_numpy(dtype=np.int64)
    out: list[dict] = []
    for tr, te, month_str in splits:
        tr_bars = bars_all[tr]
        te_bars = bars_all[te]
        gap = int(te_bars.min() - tr_bars.max())
        tr_df = df.iloc[tr]
        n_valid = int(_valid_label_mask(tr_df).sum())
        table = build_cond_table(tr_df)
        out.append({
            "month": str(month_str),
            "n_train_raw": int(len(tr_df)),
            "n_train_valid": n_valid,
            "embargo_gap_bars": gap,
            "min_train_bar": int(tr_bars.min()),
            "max_train_bar": int(tr_bars.max()),
            "min_test_bar": int(te_bars.min()),
            "max_test_bar": int(te_bars.max()),
            "n_test_rows": int(len(te)),
            "n_cells": int(len(table)),
            "table": table,
        })
    return out


def resolver_from_folds(folds: list[dict], m15_index) -> Callable[[int], dict]:
    """`i` (barra M15) -> `table` do fold daquele mês, ou `{}` se fora de fold.

    NUNCA retorna `EXIT_COND_TABLE` nem tabela pooled: meses sem fold caem em
    `{}` (fallback do braço). Expõe `.fold_table` para inspeção.
    """
    fold_table = {str(f["month"]): f["table"] for f in folds}
    months = pd.DatetimeIndex(pd.to_datetime(m15_index)).to_period("M").astype(str)
    months_arr = months.to_numpy()

    def _resolver(i: int) -> dict:
        return fold_table.get(str(months_arr[int(i)]), {})

    _resolver.fold_table = fold_table  # type: ignore[attr-defined]
    return _resolver


# ---------------------------------------------------------------------------
# 3. Métricas de portfólio, janelas, veredito congelado e concentração
# ---------------------------------------------------------------------------
def _records(rows) -> list[dict]:
    if isinstance(rows, pd.DataFrame):
        return rows.to_dict("records")
    return list(rows)


def portfolio_metrics(rows) -> dict:
    """netR (`r_net`), PF, maxDD, win%, hold e motivos de saída.

    Drawdown mede a curva de `r_net` ordenada por `(exit_bar, entry_bar,
    zonemap)`, partindo de equity inicial 0 (peak inicial = 0, para contar
    drawdown logo na primeira sequência perdedora). PF = ganho bruto /
    perda bruta (com perda 0 e ganho > 0 -> `inf`; ganho e perda 0 -> `inf`
    seguindo a convenção de `simulate`).
    """
    rs_rows = _records(rows)
    n = len(rs_rows)
    if n == 0:
        return {
            "n_trades": 0, "netR": 0.0, "profit_factor": 0.0, "maxDD": 0.0,
            "win_rate": 0.0, "expectancy_r": 0.0, "avg_rr_win": 0.0,
            "hold_med": 0.0, "hold_mean": 0.0,
            "pct_time": 0.0, "pct_eod": 0.0, "pct_sl": 0.0, "pct_tp": 0.0,
        }
    ordered = sorted(
        rs_rows,
        key=lambda r: (int(r["exit_bar"]), int(r["entry_bar"]),
                       str(r.get("zonemap", ""))))
    rs = [float(r["r_net"]) for r in ordered]
    wins = [x for x in rs if x > 0]
    losses = [x for x in rs if x <= 0]
    gross_w = math.fsum(wins)
    gross_l = abs(math.fsum(losses))
    pf = (gross_w / gross_l) if gross_l > 0 else float("inf")
    cum = np.concatenate([[0.0], np.cumsum(np.asarray(rs, dtype=float))])
    dd = float(np.max(np.maximum.accumulate(cum) - cum))
    holds = [int(r["exit_bar"]) - int(r["entry_bar"]) for r in ordered]
    reasons = [str(r.get("reason", "")) for r in ordered]

    def _share(pred) -> float:
        return sum(1 for r in reasons if pred(r)) / n

    return {
        "n_trades": int(n),
        "netR": float(math.fsum(rs)),
        "profit_factor": float(pf),
        "maxDD": dd,
        "win_rate": len(wins) / n,
        "expectancy_r": float(math.fsum(rs)) / n,
        "avg_rr_win": (math.fsum(wins) / len(wins)) if wins else 0.0,
        "hold_med": float(np.median(holds)),
        "hold_mean": float(np.mean(holds)),
        "pct_time": _share(lambda s: s.startswith("time")),
        "pct_eod": _share(lambda s: s.startswith("eod")),
        "pct_sl": _share(lambda s: s == "sl"),
        "pct_tp": _share(lambda s: s.startswith("tp")),
    }


def filter_window(rows, start_ts, end_ts) -> list[dict]:
    """Filtra trades por `entry_time` (ou `entry_ts`) em `[start_ts, end_ts]`."""
    rs_rows = _records(rows)
    lo = pd.Timestamp(start_ts)
    hi = pd.Timestamp(end_ts)
    out = []
    for r in rs_rows:
        ts = r.get("entry_ts")
        t = pd.Timestamp(ts) if ts is not None else pd.Timestamp(r["entry_time"])
        if lo <= t <= hi:
            out.append(r)
    return out


def window_bounds(fold_months: list[str]) -> dict[str, tuple[str, str]]:
    """Janelas A e B pelos meses de fold (`fold_months` ordenado)."""
    fm = sorted(str(m) for m in fold_months)
    if not fm:
        raise ValueError("fold_months vazio")
    mid = len(fm) // 2
    if mid == 0:
        raise ValueError("fold_months precisa de pelo menos 2 meses p/ A/B")
    a_lo = f"{fm[0]}-01"
    a_hi = pd.Period(fm[mid - 1], freq="M").end_time.isoformat()
    b_lo = f"{fm[mid]}-01"
    b_hi = pd.Period(fm[-1], freq="M").end_time.isoformat()
    return {"janela_a": (a_lo, a_hi), "janela_b": (b_lo, b_hi)}


def slice_improvement(m_cand: dict, m_base: dict) -> bool:
    """Critério congelado num recorte: netR >, PF >=, maxDD <=, n >= B0.

    Comparação de `netR` estrita (sem tolerância — empate exato não passa).
    """
    return (
        float(m_cand["netR"]) > float(m_base["netR"])
        and float(m_cand["profit_factor"]) >= float(m_base["profit_factor"])
        and float(m_cand["maxDD"]) <= float(m_base["maxDD"])
        and int(m_cand["n_trades"]) >= int(m_base["n_trades"])
    )


def apta_fase5(arm_slices: dict[str, dict], base_slices: dict[str, dict], *,
               min_trades_global: int = MIN_TRADES_GLOBAL,
               required_slices: tuple[str, ...] = ("oos_full", "janela_a",
                                                   "janela_b")) -> bool:
    """True sse os 4 critérios valem nos 3 recortes E sanidade global de n."""
    if int(base_slices["oos_full"]["n_trades"]) < int(min_trades_global):
        return False
    if int(arm_slices["oos_full"]["n_trades"]) < int(min_trades_global):
        return False
    for sl in required_slices:
        if sl not in arm_slices or sl not in base_slices:
            return False
        if not slice_improvement(arm_slices[sl], base_slices[sl]):
            return False
    return True


def phase4_verdict(arms_slices: dict[str, dict[str, dict]], *,
                   base_key: str = "B0_hmin",
                   min_trades_global: int = MIN_TRADES_GLOBAL) -> dict:
    """Veredito congelado da Fase 4 (§6). `promote_default` é SEMPRE False.

    Escolha entre aptos: maior `netR` OOS completo -> maior `PF` OOS completo
    -> ordem fixa `TIE_BREAK_ORDER` (`C2_cond_line`, `C3_cond_hmin`, `C1_cond`).
    """
    if base_key not in arms_slices:
        raise KeyError(f"baseline {base_key!r} ausente em arms_slices")
    base_slices = arms_slices[base_key]
    aptas = {
        arm: apta_fase5(slices, base_slices,
                        min_trades_global=min_trades_global)
        for arm, slices in arms_slices.items() if arm != base_key
    }
    elig = [arm for arm, ok in aptas.items() if ok]

    def _rank(arm: str) -> tuple:
        m = arms_slices[arm]["oos_full"]
        fixed = TIE_BREAK_ORDER.index(arm) if arm in TIE_BREAK_ORDER else 999
        return (-float(m["netR"]), -float(m["profit_factor"]), fixed, arm)

    elig_sorted = sorted(elig, key=_rank)
    chosen = elig_sorted[0] if elig_sorted else None
    b0_full = base_slices["oos_full"]
    if chosen is None:
        reason = (
            "Nenhum braço condicional superou B0 (hmin/p50) simultaneamente nos "
            "3 recortes (OOS full, Janela A, Janela B) nos 4 critérios congelados "
            f"(netR B0={b0_full['netR']:.2f}R, PF={b0_full['profit_factor']:.3f}, "
            f"DD={b0_full['maxDD']:.2f}R, n={b0_full['n_trades']}). "
            "Tabela condicional NÃO promovida."
        )
    else:
        mc = arms_slices[chosen]["oos_full"]
        reason = (
            f"{chosen} passou nos 4 critérios em OOS full/A/B (OOS full: "
            f"netR {mc['netR']:.2f}R vs {b0_full['netR']:.2f}R, "
            f"PF {mc['profit_factor']:.3f} vs {b0_full['profit_factor']:.3f}, "
            f"DD {mc['maxDD']:.2f} vs {b0_full['maxDD']:.2f} R, "
            f"n {mc['n_trades']} vs {b0_full['n_trades']}) e é o candidato para "
            "a Fase 5 (protocolo D24). NÃO é promoção: DEFAULT_* inalterado."
        )
    return {
        "verdict": "candidato_para_fase5" if chosen else "nao_promover",
        "chosen": chosen,
        "aptas": aptas,
        "elegiveis_ordenados": elig_sorted,
        "promote_default": False,
        "reason": reason,
    }


def concentration_report(cand_rows, base_rows) -> dict:
    """Decomposição do delta `netR` contra B0 (pares por `(zonemap, entry_bar)`).

    Identidade exata: `delta_total = delta_pareado + r_somente_cand - r_somente_base`.
    Marca `FRAGIL_1TRADE` se um único par explica >=50% do ganho líquido total
    (ou ganha muito com ganho líquido total <= 0), com fórmula explícita no dict.
    """
    c_list = _records(cand_rows)
    b_list = _records(base_rows)
    c_map = {(str(r["zonemap"]), int(r["entry_bar"])): r for r in c_list}
    b_map = {(str(r["zonemap"]), int(r["entry_bar"])): r for r in b_list}
    paired_keys = sorted(set(c_map) & set(b_map))

    pairs = []
    for k in paired_keys:
        rc = float(c_map[k]["r_net"])
        rb = float(b_map[k]["r_net"])
        dr = rc - rb
        pairs.append({
            "key": k,
            "dr": dr,
            "rc": rc,
            "rb": rb,
            "tp_changed": float(c_map[k]["tp"]) != float(b_map[k]["tp"]),
            "sl_changed": float(c_map[k]["sl"]) != float(b_map[k]["sl"]),
        })

    delta_paired = math.fsum(p["dr"] for p in pairs)
    only_c = sorted(set(c_map) - set(b_map))
    only_b = sorted(set(b_map) - set(c_map))
    r_only_c = math.fsum(float(c_map[k]["r_net"]) for k in only_c)
    r_only_b = math.fsum(float(b_map[k]["r_net"]) for k in only_b)
    total_delta = math.fsum(float(r["r_net"]) for r in c_list) - math.fsum(
        float(r["r_net"]) for r in b_list)

    gains = [p["dr"] for p in pairs if p["dr"] > 0]
    gross_pair_gain = math.fsum(gains)
    losses_abs = math.fsum(-p["dr"] for p in pairs if p["dr"] < 0)
    top_sorted = sorted(pairs, key=lambda p: -p["dr"])
    top5 = top_sorted[:5]
    top1_delta = top5[0]["dr"] if top5 else 0.0
    top5_gain_sum = math.fsum(max(0.0, p["dr"]) for p in top5)
    top1_share = (top1_delta / gross_pair_gain) if gross_pair_gain > 0 else None
    top5_share = (top5_gain_sum / gross_pair_gain) if gross_pair_gain > 0 else None

    tp_alt = [p for p in pairs if p["tp_changed"]]
    n_tp_alt = len(tp_alt)
    n_tp_alt_better = sum(1 for p in tp_alt if p["dr"] > 0)
    n_tp_alt_worse = sum(1 for p in tp_alt if p["dr"] < 0)

    fragil = bool(top1_delta > 0 and (total_delta <= 0 or top1_delta >= 0.5 * total_delta))

    return {
        "n_base_trades": len(b_list),
        "n_cand_trades": len(c_list),
        "n_pares": len(paired_keys),
        "n_so_cand": len(only_c),
        "n_so_base": len(only_b),
        "netr_base": math.fsum(float(r["r_net"]) for r in b_list),
        "netr_cand": math.fsum(float(r["r_net"]) for r in c_list),
        "delta_total": total_delta,
        "delta_pareado": delta_paired,
        "r_so_cand": r_only_c,
        "r_so_base": r_only_b,
        "reconciliacao_erro": (delta_paired + r_only_c - r_only_b) - total_delta,
        "gross_pair_gain": gross_pair_gain,
        "gross_pair_loss": losses_abs,
        "n_pares_melhoram": sum(1 for p in pairs if p["dr"] > 0),
        "n_pares_pioram": sum(1 for p in pairs if p["dr"] < 0),
        "n_pares_iguais": sum(1 for p in pairs if p["dr"] == 0),
        "top1_delta": top1_delta,
        "top5_sum_delta": math.fsum(p["dr"] for p in top5),
        "top5_melhores": [
            {"zonemap": p["key"][0], "entry_bar": p["key"][1],
             "dr": p["dr"]} for p in top5
        ],
        "top1_share_gross_gain": top1_share,
        "top5_share_gross_gain": top5_share,
        "n_tp_alterado": n_tp_alt,
        "pct_tp_alterado": (n_tp_alt / len(pairs)) if pairs else 0.0,
        "pct_tp_alterado_melhorou": ((n_tp_alt_better / n_tp_alt)
                                     if n_tp_alt else None),
        "pct_tp_alterado_piorou": ((n_tp_alt_worse / n_tp_alt)
                                   if n_tp_alt else None),
        "fragil_1trade": fragil,
        "fragil_regra": ("FRAGIL_1TRADE sse top1_delta > 0 e (delta_total <= 0 ou "
                         "top1_delta >= 0.5 * delta_total)"),
    }


# ---------------------------------------------------------------------------
# 4. Execução OOS por mapa (continuous simulate por mapa, max_open=1)
# ---------------------------------------------------------------------------
def _sl_linha_atr(level: float, direction: int, atr_i: float) -> float:
    sl = (level - SL_ATR_MULT * atr_i if direction > 0
          else level + SL_ATR_MULT * atr_i)
    return sl


def cond_signal_diagnostics(m15: pd.DataFrame, source, atr: np.ndarray,
                            builder: FeatureBuilder, sigs: list,
                            base_sigs: list, resolver: Callable[[int], dict], *,
                            exit_variant: str,
                            cond_fallback: str) -> dict:
    """Cobertura L3/L2/L1/L0/fallback, mediana de alvo/stop e % alterado vs B0.

    Medido sobre os sinais finais do braço (pós-gates e pós-piso de risco),
    comparando com os sinais finais de B0 casados por `(entry_bar, zone_id)`.
    """
    levels = {"L3": 0, "L2": 0, "L1": 0, "L0": 0, "fallback": 0}
    t_atrs: list[float] = []
    s_atrs: list[float] = []
    cell_ns: list[int] = []
    base_map = {(int(s.entry_bar), str(s.zone_id)): s for s in base_sigs}
    n_matched = 0
    n_sl_ch = 0
    n_tp_ch = 0
    n_both_ch = 0
    n_missing_fold = 0

    for sig in sigs:
        i = int(sig.entry_bar)
        d = int(sig.direction)
        atr_i = float(atr[i])
        close = float(sig.entry)
        level = float(sig.level)
        sl_linha = _sl_linha_atr(level, d, atr_i)
        risk_linha = close - sl_linha if d > 0 else sl_linha - close

        zones = source.zones_at(i)
        z = next((zz for zz in zones if str(zz.id) == str(sig.zone_id)), None)
        lines = [float(zz.price_at(i)) for zz in zones]
        lines_kp = [(str(getattr(zz, "kind", "")), float(ll))
                    for zz, ll in zip(zones, lines)]
        kind_alvo = kind_alvo_of(lines_kp, close, d, risk_linha, min_rr=MIN_RR)
        cs = int(confluence_score(builder, atr, i, d)["conf_score"])
        tbl = resolver(i)
        if not tbl:
            n_missing_fold += 1

        spec = cond_exit_for(
            "buy" if d > 0 else "sell", cs,
            getattr(z, "angle_deg", None) if z is not None else None,
            kind_alvo, exit_variant,
            stp_linha_atr=(risk_linha / atr_i) if atr_i > 0 else 0.0,
            table=tbl if tbl is not None else {})

        exit_atr = None
        lvl_label = "fallback"
        if (spec is not None and atr_i > 0 and risk_linha > 0
                and spec.target_atr >= MIN_RR * spec.stop_atr):
            exit_atr = (spec.target_atr, spec.stop_atr)
            lvl_label = spec.level
            t_atrs.append(float(spec.target_atr))
            s_atrs.append(float(spec.stop_atr))
            cell_ns.append(int(spec.n))
        levels[lvl_label] = levels.get(lvl_label, 0) + 1

        fallback_atr = None
        if cond_fallback == "hmin":
            z_for_fb = z if z is not None else sig
            cs_diag = cs if getattr(z_for_fb, "kind", "") == "diagonal" else None
            fallback_atr = _dist_exit(DEFAULT_EXIT_VARIANT, d, z_for_fb, cs_diag)

        rebuilt = _make_signal(
            i, d, level, close, atr_i, lines, str(sig.zone_id),
            exit_atr=exit_atr, exit_mode="cond", cond_fallback=cond_fallback,
            fallback_atr=fallback_atr)
        b0 = base_map.get((i, str(sig.zone_id)))
        if b0 is not None and rebuilt is not None:
            n_matched += 1
            sl_c = float(rebuilt.sl) != float(b0.sl)
            tp_c = float(rebuilt.tp) != float(b0.tp)
            n_sl_ch += int(sl_c)
            n_tp_ch += int(tp_c)
            n_both_ch += int(sl_c or tp_c)

    n_sig = len(sigs)
    return {
        "n_sinais": n_sig,
        "cobertura_n": levels,
        "cobertura_pct": {k: (v / n_sig if n_sig else 0.0)
                          for k, v in levels.items()},
        "mediana_target_atr": (float(np.median(t_atrs)) if t_atrs else None),
        "mediana_stop_atr": (float(np.median(s_atrs)) if s_atrs else None),
        "mediana_n_celula": (float(np.median(cell_ns)) if cell_ns else None),
        "n_matched_b0": n_matched,
        "n_sl_alterado": n_sl_ch,
        "n_tp_alterado": n_tp_ch,
        "n_sl_ou_tp_alterado": n_both_ch,
        "pct_alterado_vs_b0_matched": (n_both_ch / n_matched
                                       if n_matched else None),
        "pct_alterado_vs_b0_todos": (n_both_ch / n_sig if n_sig else 0.0),
        "n_sinais_mes_sem_fold": n_missing_fold,
    }


def run_oos_backtests(
        m15: pd.DataFrame, m5: pd.DataFrame | None, h1: pd.DataFrame | None,
        zonemaps: dict[str, object], *, folds: list[dict],
        spread: float = DEFAULT_SPREAD, min_risk_usd: float = PISO_RISK_USD,
        gates: tuple[str, ...] = DEFAULT_HEUR_GATES, max_open: int = 1,
        min_train_months: int = MIN_TRAIN_MONTHS_DEFAULT,
        embargo_bars: int = EMBARGO_BARS,
        verbose: bool = True) -> tuple[dict, pd.DataFrame]:
    """Roda os 4 braços nos meses de fold, contínuo por mapa (`simulate`).

    `zonemaps` mapeia rótulo -> `source` (objeto com `.zones_at`) ou caminho de
    JSON. Cada mapa tem seu próprio `simulate(..., max_open=max_open)` contínuo
    (não reiniciado mês a mês). Janelas A/B filtram trades por `entry_time`
    depois da simulação contínua (posições que cruzam a fronteira ficam na
    janela da sua entrada — §5.3 da análise §4.1).
    """
    t_start = time.time()
    if not folds:
        raise ValueError("folds vazio")
    fold_months = sorted(str(f["month"]) for f in folds)
    fold_set = set(fold_months)
    wins = window_bounds(fold_months)
    a_start, a_end = wins["janela_a"]
    b_start, b_end = wins["janela_b"]

    resolver = resolver_from_folds(folds, m15.index)
    first_oos_month = fold_months[0]
    first_oos_ts = pd.Timestamp(f"{first_oos_month}-01")
    first_oos_bar = int(np.searchsorted(
        m15.index.to_numpy(dtype="datetime64[ns]"),
        np.datetime64(first_oos_ts), side="left"))

    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, h1)
    needs_m5 = any(g == "ltf" or g.startswith("wyckoff_") for g in gates)
    m5_used = m5 if needs_m5 else None
    gate_ctxs = (build_gate_contexts(m15, atr, gates, builder=builder,
                                     m5=m5_used)
                 if gates else None)

    all_records: list[dict] = []
    signals_counts: dict[str, dict[str, dict]] = {arm: {} for arm in ARMS}
    cond_diags: dict[str, dict[str, dict]] = {arm: {} for arm in ARMS if ARMS[arm]["uses_cond"]}
    b0_final_sigs: dict[str, list] = {}

    src_objects: dict[str, object] = {}
    for label, src in zonemaps.items():
        src_objects[label] = build_source(str(src), m15) if isinstance(src, (str, Path)) else src

    for label, source in src_objects.items():
        for arm_name, cfg in ARMS.items():
            t0 = time.time()
            cond_arg = resolver if cfg["uses_cond"] else None
            sigs = gen_mode_heuristic(
                m15, source, atr, builder, gates=gates, gate_ctxs=gate_ctxs,
                exit_variant=cfg["exit_variant"], exit_mode=cfg["exit_mode"],
                cond_table=cond_arg, cond_fallback=cfg["cond_fallback"])
            sigs_oos = [
                s for s in sigs
                if int(s.entry_bar) >= first_oos_bar
                and str(pd.Timestamp(m15.index[int(s.entry_bar)]).to_period("M")) in fold_set
            ]
            sigs_r = (filter_min_risk(sigs_oos, min_risk_usd)
                      if min_risk_usd > 0 else list(sigs_oos))
            signals_counts[arm_name][label] = {
                "n_gen_total": len(sigs),
                "n_oos_pre_risk": len(sigs_oos),
                "n_oos_pos_risk": len(sigs_r),
            }
            mr = simulate(f"{arm_name}:{label}", sigs_r, m15, spread=spread,
                          max_open=max_open)
            for t in mr.trades:
                all_records.append({
                    "arm": arm_name, "zonemap": label,
                    "zone_id": str(t.zone_id), "direction": int(t.direction),
                    "entry_bar": int(t.entry_bar), "exit_bar": int(t.exit_bar),
                    "entry": float(t.entry), "sl": float(t.sl), "tp": float(t.tp),
                    "exit_price": float(t.exit_price), "r": float(t.r),
                    "cost_r": float(t.cost_r), "r_net": float(t.r_net),
                    "reason": str(t.reason), "entry_time": str(t.entry_time),
                    "exit_time": str(t.exit_time),
                    "hold_bars": int(t.exit_bar) - int(t.entry_bar),
                })
            if arm_name == "B0_hmin":
                b0_final_sigs[label] = sigs_r
            elif cfg["uses_cond"]:
                cond_diags[arm_name][label] = cond_signal_diagnostics(
                    m15, source, atr, builder, sigs_r, b0_final_sigs.get(label, []),
                    resolver, exit_variant=cfg["exit_variant"],
                    cond_fallback=cfg["cond_fallback"])
            if verbose:
                print(f"  [{label} / {arm_name}] gen={len(sigs_oos)} "
                      f"pós-piso={len(sigs_r)} trades={mr.n_trades} "
                      f"({time.time() - t0:.1f}s)", file=sys.stderr)

    trades_df = pd.DataFrame(all_records)
    if trades_df.empty:
        trades_df = pd.DataFrame(columns=[
            "arm", "zonemap", "zone_id", "direction", "entry_bar", "exit_bar",
            "entry", "sl", "tp", "exit_price", "r", "cost_r", "r_net", "reason",
            "entry_time", "exit_time", "hold_bars"])

    rows_by_arm: dict[str, list[dict]] = {}
    slices_by_arm: dict[str, dict] = {}
    for arm_name in ARMS:
        sub = trades_df.loc[trades_df["arm"] == arm_name] if len(trades_df) else trades_df
        recs = sub.to_dict("records")
        rows_by_arm[arm_name] = recs
        slices_by_arm[arm_name] = {
            "oos_full": portfolio_metrics(recs),
            "janela_a": portfolio_metrics(filter_window(recs, a_start, a_end)),
            "janela_b": portfolio_metrics(filter_window(recs, b_start, b_end)),
            "por_mes": {
                m: portfolio_metrics(filter_window(
                    recs, f"{m}-01", pd.Period(m, freq="M").end_time.isoformat()))
                for m in fold_months
            },
            "por_zonemap": {
                zm: portfolio_metrics([r for r in recs if r["zonemap"] == zm])
                for zm in sorted(src_objects.keys())
            },
        }

    verdict = phase4_verdict(slices_by_arm)
    concentration = {
        arm: concentration_report(rows_by_arm[arm], rows_by_arm["B0_hmin"])
        for arm in ARMS if arm != "B0_hmin"
    }

    def _merge_cond_diag(per_map: dict[str, dict]) -> dict:
        levels = {"L3": 0, "L2": 0, "L1": 0, "L0": 0, "fallback": 0}
        tot_sig = 0
        tot_matched = 0
        tot_sl = tot_tp = tot_both = 0
        for d in per_map.values():
            for k in levels:
                levels[k] += int(d["cobertura_n"].get(k, 0))
            tot_sig += int(d["n_sinais"])
            tot_matched += int(d["n_matched_b0"])
            tot_sl += int(d["n_sl_alterado"])
            tot_tp += int(d["n_tp_alterado"])
            tot_both += int(d["n_sl_ou_tp_alterado"])
        return {
            "cobertura_n": levels,
            "cobertura_pct": {k: (v / tot_sig if tot_sig else 0.0)
                              for k, v in levels.items()},
            "n_sinais": tot_sig,
            "n_matched_b0": tot_matched,
            "n_sl_alterado": tot_sl,
            "n_tp_alterado": tot_tp,
            "n_sl_ou_tp_alterado": tot_both,
            "pct_alterado_vs_b0_matched": (tot_both / tot_matched
                                           if tot_matched else None),
            "por_mapa": per_map,
        }

    arms_out: dict[str, dict] = {}
    for arm_name, cfg in ARMS.items():
        counts = signals_counts[arm_name]
        arms_out[arm_name] = {
            "desc": cfg["desc"],
            "params": {k: v for k, v in cfg.items() if k != "desc"},
            "n_sinais_oos_pre_risk": sum(v["n_oos_pre_risk"] for v in counts.values()),
            "n_sinais_oos_pos_risk": sum(v["n_oos_pos_risk"] for v in counts.values()),
            "sinais_por_mapa": counts,
            "slices": slices_by_arm[arm_name],
            **({"cond": _merge_cond_diag(cond_diags[arm_name])} if arm_name in cond_diags else {}),
        }

    metrics = {
        "protocol": {
            "spread": float(spread), "min_risk_usd": float(min_risk_usd),
            "max_open": int(max_open), "gates": list(gates),
            "max_hold_bars": MAX_HOLD_BARS, "min_rr": MIN_RR,
            "sl_atr_mult": SL_ATR_MULT, "min_n": MIN_N, "k_prior": COND_K_PRIOR,
            "min_train_months": int(min_train_months),
            "embargo_bars": int(embargo_bars),
            "fold_months": fold_months, "first_oos_month": first_oos_month,
            "first_oos_bar": first_oos_bar,
            "m15_bars": len(m15),
            "m15_inicio": str(m15.index[0]), "m15_fim": str(m15.index[-1]),
            "janelas": wins,
            "metodo": ("4 braços simulados continuamente por mapa no M15 completo, "
                       "entradas restritas a meses de fold (entry_bar >= first_oos_bar "
                       "e mês em fold_months), simulate max_open conforme protocolo; "
                       "janelas A/B filtram por entry_time após simulação."),
        },
        "folds": [{k: v for k, v in f.items() if k != "table"} for f in folds],
        "arms": arms_out,
        "verdict": verdict,
        "concentration": concentration,
        "elapsed_seconds": time.time() - t_start,
    }
    return metrics, trades_df


# ---------------------------------------------------------------------------
# 5. Relatório markdown e serialização JSON
# ---------------------------------------------------------------------------
def _fmt_num(x, nd: int = 2) -> str:
    if x is None:
        return "—"
    if isinstance(x, float) and math.isinf(x):
        return "inf"
    if isinstance(x, float) and math.isnan(x):
        return "nan"
    return f"{float(x):.{nd}f}"


def _metric_row(label: str, m: dict, base: dict | None = None) -> str:
    ok = ""
    if base is not None and label != "B0_hmin":
        ok = "SIM" if slice_improvement(m, base) else "não"
    cells = [
        label, str(m["n_trades"]), _fmt_num(m["netR"]), _fmt_num(m["profit_factor"]),
        _fmt_num(m["maxDD"]), f"{100.0 * m['win_rate']:.1f}%",
        _fmt_num(m["hold_med"], 1), f"{100.0 * m['pct_time']:.1f}%",
    ]
    if ok:
        cells.append(ok)
    return "| " + " | ".join(cells) + " |"


def _slice_table(title: str, slice_key: str, slices_by_arm: dict) -> list[str]:
    lines = [
        f"### {title}",
        "",
        "| Braço | Trades | netR (R) | PF | maxDD (R) | Win% | Hold med | %time | 4 critérios vs B0 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    base = slices_by_arm["B0_hmin"][slice_key]
    for arm in ARMS:
        lines.append(_metric_row(arm, slices_by_arm[arm][slice_key], base))
    lines.append("")
    return lines


def format_markdown(metrics: dict, *, title: str = "Fase 4 — Tabela de saída condicional") -> str:
    p = metrics["protocol"]
    arms = metrics["arms"]
    slices_by_arm = {k: v["slices"] for k, v in arms.items()}
    verdict = metrics["verdict"]

    lines: list[str] = [
        f"# {title} (2026-12-28)",
        "",
        "> Estudo OOF — **sem alteração de `DEFAULT_*` e sem `DECISIONS.md`**.",
        "> Promoção real só pode ocorrer na Fase 5 (protocolo D24) se o braço",
        "> for candidato e passar na checagem D24 contra baseline re-medida.",
        "",
        "## 1. Protocolo (congelado antes do run)",
        "",
        f"- **Janela OOS:** {len(p['fold_months'])} folds mensais "
        f"`{p['fold_months'][0]}`..`{p['fold_months'][-1]}` (treino inicial "
        f"`min_train_months={p['min_train_months']}` meses).",
        f"- **Embargo duplo:** no timestamp (walk-forward expanding mensal) **e** em "
        f"`bar_index` (`>= {p['embargo_bars']}` barras M15 entre último treino e 1ª barra "
        f"de teste — elimina o atalho de fim de semana); labels usam só barras `<= i+96` "
        f"do treino (`min_te_bar - 97 >= max_train_bar + 96` garante que nenhuma barra "
        f"de label cruza `min_te_bar`).",
        "- **Labels (treino):** walk único 96 barras com SL primeiro em `sl_ref` "
        "(`level ∓ 0,5*ATR`, SL de linha de produção) e `tp_ref` (TP `hmin/p50` da "
        "barra `i`); barras `i+1` até a barra **anterior** ao evento acumulam MFE/MAE "
        "(barras do evento excluídas — sem viés intra-barra); censuras excluídas do fit.",
        f"- **Chave causal:** `(direcao, conf_band, angle_band, kind_alvo)` com "
        f"backoff L3→L2→L1→L0, `MIN_N={p['min_n']}` em todo nível e na raiz, "
        f"shrinkage com prior do pai em float64 não arredondado (`K_PRIOR={p['k_prior']}`).",
        "- **Alvo/stop (`cond`):** `target = mfe_p50` da célula, `stop = min(stp_linha, mae_p50)`; "
        "`cond_line` mantém `stop = stp_linha`. Ambos com guarda `MIN_RR=1.5` **sem epsilon**.",
        f"- **Simulação:** spread `{p['spread']:.2f}`, piso de risco D50/D51 "
        f"`{p['min_risk_usd']:.1f}`, `max_open={p['max_open']}`, gates "
        f"`{','.join(p['gates']) if p['gates'] else 'nenhum'}`, `MAX_HOLD_BARS={p['max_hold_bars']}`, "
        "SL antes de TP em toda barra (inclusive na abertura da barra seguinte à entrada).",
        f"- **Simulação contínua por mapa:** cada braço roda contínuo em cada um dos 5 mapas "
        f"no M15 completo (`{p['m15_bars']}` barras, `{p['m15_inicio']}` → `{p['m15_fim']}`), "
        "com sinais restritos a meses de fold; Janela A e B filtram trades por `entry_time` "
        "após a simulação (posições abertas numa janela ficam nela mesmo que fechem na seguinte).",
        f"- **Braços pré-registrados:** "
        + "; ".join(f"**{k}** = {v['desc']}" for k, v in ARMS.items()) + ".",
        "",
        "## 2. Veredito congelado (§6 da análise §4.1)",
        "",
        f"- **Veredito:** `{verdict['verdict']}`"
        + (f" — candidato para Fase 5: **`{verdict['chosen']}`**" if verdict["chosen"] else "") + ".",
        f"- **`promote_default`:** `{verdict['promote_default']}` (Fase 4 nunca promove default).",
        f"- **Braços aptos nos 3 recortes:** `{verdict['aptas']}`",
        f"- **Justificativa:** {verdict['reason']}",
        "",
        "**Critérios congelados (todos simultâneos):** `apta_fase5(X)` exige `netR_X > netR_B0`, "
        "`PF_X >= PF_B0`, `maxDD_X <= maxDD_B0` e `n_X >= n_B0` em **OOS completo, Janela A e "
        "Janela B**, além de `n >= 50` global em B0 e em X. Desempate do candidato: maior "
        "`netR` OOS completo → maior `PF` OOS completo → ordem fixa `C2_cond_line, C3_cond_hmin, C1_cond`.",
        "",
        "## 3. Métricas OOS por recorte",
        "",
    ]

    j = p["janelas"]
    a_lo = pd.Timestamp(j["janela_a"][0]).strftime("%Y-%m-%d")
    a_hi = pd.Timestamp(j["janela_a"][1]).strftime("%Y-%m-%d")
    b_lo = pd.Timestamp(j["janela_b"][0]).strftime("%Y-%m-%d")
    b_hi = pd.Timestamp(j["janela_b"][1]).strftime("%Y-%m-%d")
    lines += _slice_table("OOS completo", "oos_full", slices_by_arm)
    lines += _slice_table(f"Janela A ({a_lo} → {a_hi})", "janela_a", slices_by_arm)
    lines += _slice_table(f"Janela B ({b_lo} → {b_hi})", "janela_b", slices_by_arm)

    lines += [
        "## 4. Folds walk-forward e amostra de treino",
        "",
        "| Mês OOS | n treino bruto | n treino válido (não cens.) | gap mín. (barras) | células na tabela | L0 / L1 / L2 / L3 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for f in metrics["folds"]:
        lv = metrics.get("folds_cells_by_level", {}).get(f["month"])
        if lv:
            lv_txt = f"{lv['L0']} / {lv['L1']} / {lv['L2']} / {lv['L3']}"
        else:
            lv_txt = "—"
        lines.append(
            f"| {f['month']} | {f['n_train_raw']} | {f['n_train_valid']} | "
            f"{f['embargo_gap_bars']} | {f['n_cells']} | {lv_txt} |")
    lines += [
        "",
        "`n treino válido` exclui labels `censored` e não-finitos (entradas perto do corte "
        "cujas 96 barras cruzariam para além do embargo são **removidas inteiras** se "
        "censuradas, e além disso o embargo de 97 barras afasta o último treino de "
        "`min_te_bar` por mais que as 96 barras do walk máximo).",
        "",
        "## 5. Cobertura da tabela condicional e transparência dos sinais",
        "",
        "| Braço | Sinais OOS (pré-piso / pós-piso / trades) | % L3 | % L2 | % L1 | % L0 | % fallback | % sinais c/ SL ou TP ≠ B0 |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for arm, a in arms.items():
        cov = a.get("cond")
        s_tot = f"{a['n_sinais_oos_pre_risk']} / {a['n_sinais_oos_pos_risk']} / {slices_by_arm[arm]['oos_full']['n_trades']}"
        if cov is None:
            lines.append(f"| {arm} | {s_tot} | — | — | — | — | — | 0% (baseline) |")
        else:
            cp = cov["cobertura_pct"]
            pa = cov["pct_alterado_vs_b0_matched"]
            lines.append(
                f"| {arm} | {s_tot} | {100*cp.get('L3',0):.1f}% | {100*cp.get('L2',0):.1f}% | "
                f"{100*cp.get('L1',0):.1f}% | {100*cp.get('L0',0):.1f}% | "
                f"{100*cp.get('fallback',0):.1f}% | "
                f"{('—' if pa is None else f'{100*pa:.1f}%')} |")
    lines += [
        "",
        "`fallback` = chave sem spec válida ou `target_atr < MIN_RR*stop_atr` (cai no "
        "fallback do braço, `linha` ou `hmin`). `% sinais c/ SL ou TP ≠ B0` mede sobre "
        "sinais finais do braço casados com B0 em `(entry_bar, zone_id)`.",
        "",
        "## 6. Concentração do delta vs B0 (pares por `(zonemap, entry_bar)`)",
        "",
        "| Candidato | Δ netR total | Δ pareado | R só cand. | R só base | Pares melhoram / pioram | Top-1 Δ | % ganho bruto em top1 / top5 | % TP alterado (melhora / piora) | FRÁGIL 1-trade |",
        "|---|---:|---:|---:|---:|---|---:|---|---|---|",
    ]
    for arm, c in metrics["concentration"].items():
        s1 = c["top1_share_gross_gain"]
        s5 = c["top5_share_gross_gain"]
        pm = c["pct_tp_alterado_melhorou"]
        pw = c["pct_tp_alterado_piorou"]
        lines.append(
            f"| {arm} | {_fmt_num(c['delta_total'])} | {_fmt_num(c['delta_pareado'])} | "
            f"{_fmt_num(c['r_so_cand'])} | {_fmt_num(c['r_so_base'])} | "
            f"{c['n_pares_melhoram']} / {c['n_pares_pioram']} (de {c['n_pares']}) | "
            f"{_fmt_num(c['top1_delta'])} | "
            f"{('—' if s1 is None else f'{100*s1:.1f}%')} / {('—' if s5 is None else f'{100*s5:.1f}%')} | "
            f"{_fmt_num(100*c['pct_tp_alterado'], 1)}% "
            f"({('—' if pm is None else f'{100*pm:.1f}%')} / {('—' if pw is None else f'{100*pw:.1f}%')}) | "
            f"{'**SIM**' if c['fragil_1trade'] else 'não'} |")
    lines.append("")

    lines += [
        "## 7. Desempenho por mês (netR / PF / n)",
        "",
        "| Mês | B0_hmin | C1_cond | C2_cond_line | C3_cond_hmin |",
        "|---|---|---|---|---|",
    ]
    for m in p["fold_months"]:
        cells = []
        for arm in ARMS:
            mm = slices_by_arm[arm]["por_mes"][m]
            cells.append(f"{_fmt_num(mm['netR'])} / {_fmt_num(mm['profit_factor'])} / {mm['n_trades']}")
        lines.append(f"| {m} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## 8. Desempenho por zonemap (netR / PF / maxDD / n)",
        "",
    ]
    map_labels = sorted({zm for arm in ARMS for zm in slices_by_arm[arm]["por_zonemap"]})
    lines += [
        "| Zonemap | B0_hmin | C1_cond | C2_cond_line | C3_cond_hmin |",
        "|---|---|---|---|---|",
    ]
    for zm in map_labels:
        cells = []
        for arm in ARMS:
            mm = slices_by_arm[arm]["por_zonemap"][zm]
            cells.append(
                f"{_fmt_num(mm['netR'])} / {_fmt_num(mm['profit_factor'])} / "
                f"{_fmt_num(mm['maxDD'])} / {mm['n_trades']}")
        lines.append(f"| {zm} | " + " | ".join(cells) + " |")

    lines += [
        "",
        "## 9. Notas de implementação e integridade",
        "",
        "- `EXIT_TABLE`/`VARIANT_SPEC`/`exit_for` (D37) e defaults `hmin`/`p50` (D38) "
        "**inalterados**; `diag_exit --check` legado preservado.",
        "- `live_features.py` **não foi editado** (permanece em `sujo alheio`): `r1_signal` "
        "já delega validação e cálculo a `signal_r1.heuristic_signal_at` e captura "
        "`ValueError` retornando `None`; defaults `hmin`/`p50` inalterados. A docstring "
        "de `live_features.r1_signal` lista apenas modos antigos, mas comportamento "
        "passa por pass-through testado.",
        "- `EXIT_COND_TABLE` embutida (full-sample) serve **somente** para referência "
        "e CLI local default; no OOS deste relatório cada barra `i` resolve apenas a "
        "`table` do fold do seu mês (`resolver_from_folds`), que nunca cai na tabela "
        "full-sample quando o mês não está nos folds (`{}`).",
        "",
    ]
    return "\n".join(lines)


def _json_default(obj):
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    raise TypeError(f"objeto não serializável: {type(obj)!r}")


def compute_full_sample_table(entries_csv: str | Path,
                              m15_csv: str | Path) -> tuple[dict, pd.DataFrame, dict]:
    """Labels do CSV de entradas + `build_cond_table` full-sample (referência)."""
    df = pd.read_csv(entries_csv)
    m15 = _load_ohlcv(m15_csv)
    labeled = attach_exit_labels(df, m15)
    table = build_cond_table(labeled)
    valid = _valid_label_mask(labeled)
    n_by_reason = pd.Series(labeled["label_reason"]).value_counts().to_dict()
    lv_counts = {"L0": 0, "L1": 0, "L2": 0, "L3": 0}
    for k in table:
        lv_counts[{0: "L0", 2: "L1", 3: "L2", 4: "L3"}[len(k)]] += 1
    info = {
        "n_rows_csv": int(len(df)),
        "n_valid_labels": int(valid.sum()),
        "n_censored_excluded": int(labeled["censored"].sum()),
        "label_reason_counts": {str(k): int(v) for k, v in n_by_reason.items()},
        "n_cells_full": len(table),
        "cells_by_level_full": lv_counts,
    }
    return table, labeled, info


def _count_levels_by_fold(labeled_valid_df: pd.DataFrame,
                          folds: list[dict], m15_index) -> dict[str, dict]:
    """Conta L0..L3 das tabelas de cada fold (para a tabela do relatório)."""
    out: dict[str, dict] = {}
    for f in folds:
        lv = {"L0": 0, "L1": 0, "L2": 0, "L3": 0}
        for k in f["table"]:
            lv[{0: "L0", 2: "L1", 3: "L2", 4: "L3"}[len(k)]] += 1
        out[f["month"]] = lv
    return out


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        description="Fase 4 — tabela condicional de saída (labels, tabela e OOF D24-prep)")
    ap.add_argument("--entries", default=str(VM_DIR / "output" / "r1_entries_20261228.csv"))
    ap.add_argument("--m15", default=str(_ROOT / "dataset" / "XAUUSD_M15.csv"))
    ap.add_argument("--m5", default=str(_ROOT / "dataset" / "XAUUSD_M5.csv"))
    ap.add_argument("--h1", default=str(_ROOT / "dataset" / "XAUUSD_H1.csv"))
    ap.add_argument("--zonemaps", nargs="+", default=list(DEFAULT_ZONEMAP_PATHS))
    ap.add_argument("--spread", type=float, default=DEFAULT_SPREAD)
    ap.add_argument("--min-risk-usd", type=float, default=PISO_RISK_USD)
    ap.add_argument("--max-open", type=int, default=1)
    ap.add_argument("--heur-gate", default=",".join(DEFAULT_HEUR_GATES))
    ap.add_argument("--min-train-months", type=int, default=MIN_TRAIN_MONTHS_DEFAULT)
    ap.add_argument("--embargo-bars", type=int, default=EMBARGO_BARS)
    ap.add_argument("--only-table", action="store_true",
                    help="só calcula labels e EXIT_COND_TABLE full-sample")
    ap.add_argument("--table-out", default=None,
                    help="caminho para gravar o literal Python de EXIT_COND_TABLE")
    ap.add_argument("--metrics-out",
                    default=str(VM_DIR / "output" / "exit_table_model_metrics.json"))
    ap.add_argument("--trades-out",
                    default=str(VM_DIR / "output" / "exit_table_model_trades.csv"))
    ap.add_argument("--labels-out", default=None,
                    help="CSV de entradas com labels anexados (auditoria)")
    ap.add_argument("--report", default=None,
                    help="caminho do relatório .md")
    args = ap.parse_args(argv)

    t0 = time.time()
    print("Carregando entradas e M15 + anexando labels pré-stop...", file=sys.stderr)
    full_table, labeled, table_info = compute_full_sample_table(
        args.entries, args.m15)
    print(f"Labels: {table_info['n_valid_labels']}/{table_info['n_rows_csv']} válidos; "
          f"{table_info['n_cells_full']} células full-sample "
          f"({time.time() - t0:.1f}s)", file=sys.stderr)

    if args.table_out:
        Path(args.table_out).write_text(
            format_cond_table_literal(full_table), encoding="utf-8")
    if args.labels_out:
        Path(args.labels_out).parent.mkdir(parents=True, exist_ok=True)
        labeled.to_csv(args.labels_out, index=False)
    if args.only_table:
        print(format_cond_table_literal(full_table))
        return 0

    m15 = _load_ohlcv(args.m15)
    gates = tuple(g.strip() for g in args.heur_gate.split(",") if g.strip())
    needs_m5 = any(g == "ltf" or g.startswith("wyckoff_") for g in gates)
    m5 = _load_ohlcv(args.m5) if needs_m5 and args.m5 else None
    h1 = _load_ohlcv(args.h1) if args.h1 else None

    print("Montando folds walk-forward com duplo embargo...", file=sys.stderr)
    folds = fit_walkforward_tables(
        labeled, min_train_months=args.min_train_months,
        embargo_bars=args.embargo_bars)
    fold_lv = _count_levels_by_fold(labeled, folds, m15.index)
    print(f"Folds: {len(folds)} ({folds[0]['month']}..{folds[-1]['month']})",
          file=sys.stderr)

    zonemaps = {_zlabel(p): str(p) for p in args.zonemaps}
    metrics, trades_df = run_oos_backtests(
        m15, m5, h1, zonemaps, folds=folds, spread=args.spread,
        min_risk_usd=args.min_risk_usd, gates=gates, max_open=args.max_open,
        min_train_months=args.min_train_months, embargo_bars=args.embargo_bars,
        verbose=True)
    metrics["labels_info"] = table_info
    metrics["folds_cells_by_level"] = fold_lv

    # Conferência de população B0 vs CSV de origem (integridade de dados)
    if Path(args.entries).exists():
        b0_csv_map = pd.read_csv(args.entries)
        check_pop: dict[str, dict] = {}
        for label in zonemaps:
            # contagem esperada de trades/sinais B0 OOS vs CSV OOS do mapa
            sub = b0_csv_map.loc[b0_csv_map["zonemap"] == label]
            sub_ts = pd.to_datetime(sub["timestamp"])
            sub_oos = sub.loc[(sub_ts >= pd.Timestamp(f"{metrics['protocol']['first_oos_month']}-01"))
                              & (sub_ts.dt.to_period("M").astype(str).isin(metrics["protocol"]["fold_months"]))]
            b0_trades = trades_df.loc[(trades_df["arm"] == "B0_hmin") & (trades_df["zonemap"] == label)]
            tr_keys = set(zip(b0_trades["entry_bar"].astype(int), b0_trades["zone_id"].astype(str)))
            csv_oos_keys = set(zip(sub_oos["bar_index"].astype(int), sub_oos["zone_id"].astype(str)))
            check_pop[label] = {
                "csv_rows_total": int(len(sub)),
                "csv_rows_oos": int(len(sub_oos)),
                "b0_oos_trades_simulados": int(len(b0_trades)),
                "csv_oos_entradas_executadas_em_b0_sim": int(len(csv_oos_keys & tr_keys)),
                "pct_csv_oos_executado_em_b0": (len(csv_oos_keys & tr_keys) / len(csv_oos_keys)
                                                if csv_oos_keys else None),
            }
        metrics["population_check"] = check_pop

    m_out = Path(args.metrics_out)
    t_out = Path(args.trades_out)
    m_out.parent.mkdir(parents=True, exist_ok=True)
    t_out.parent.mkdir(parents=True, exist_ok=True)
    m_out.write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False, default=_json_default),
        encoding="utf-8")
    trades_df.to_csv(t_out, index=False)

    report_txt = format_markdown(
        metrics, title="Fase 4 — Tabela de saída condicional (OOF 2026-03..2026-12)")
    if args.report:
        r_out = Path(args.report)
        r_out.parent.mkdir(parents=True, exist_ok=True)
        r_out.write_text(report_txt, encoding="utf-8")

    print(f"\nVeredito Fase 4: {metrics['verdict']['verdict']} "
          f"(chosen={metrics['verdict']['chosen']}, "
          f"promote_default={metrics['verdict']['promote_default']})")
    print(metrics["verdict"]["reason"])
    print(f"JSON: {m_out}\nTrades: {t_out}"
          + (f"\nRelatório: {args.report}" if args.report else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
