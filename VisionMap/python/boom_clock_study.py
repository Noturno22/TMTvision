"""TREINO boom_clock Fase 1 — estudo empirico dos horarios magicos.

Entradas: magic/magicboom/clockmagic.txt (marks 29 + retorno 31 +
regreco 1) e CLOCK.md (grade 00:30+45k, 32 unicos). Metricas por
observacao (barra no horario alvo; janela p/ frente SEM cruzar gap —
span <= 60min):

  range_f = excursao p/ frente (close[t] .. extremos dos proximos N
            barras) / ATR14   (N=10 M5, N=4 M15)
  range_1 = barra seguinte imediata / ATR14
  ret_f   = (close[t+N] - close[t]) / ATR14
  big75/big90 = range_f >= q75/q90 do universo ok do proprio TF
                (thresholds fixos 1.0/1.5/2.0 saturam: q50 M5=2.92)

Baseline aleatoria: B=1000 sorteios de |S| dentre os quarter-hours
mensuraveis do dia (93 M5 / 92 M15 — 21:15..21:45 caem no gap da
noite; mesma estrutura de grade dos marks) -> nul dist -> z e p
unilateral. Diario: marks com big75 por dia so na union, com
denominador = todos os dias ok. Dado: dataset XAUUSD_{M5,M15}.csv
(rotulos UTC apos fix DST 2026-12-21). Seed 20261221.
Saida: stdout + tabelas por slot em VisionMap/output/boom_clock_slots.md.
Resultado: Docs/status/ANALISE-BOOM-CLOCK-20261221.md.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(r"C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5")
sys.path.insert(0, str(ROOT))

from VisionMap.python.market_data import atr as atr_series  # noqa: E402

B = 1000
SEED = 20261221
TM = re.compile(r"^([0-2]\d):([0-5]\d)$")
KEYS = ("mean_rf", "mean_are", "mean_r1", "p_b75", "p_b90")


def parse_sets() -> dict[str, list[str]]:
    lines = [l.strip() for l in
             (ROOT / "magic/magicboom/clockmagic.txt").read_text(encoding="utf-8").splitlines()]
    sets: dict[str, list[str]] = {"marks": [], "retorno": [], "regreco": []}
    sec = "marks"
    for l in lines:
        low = l.lower()
        if low.startswith("retorno"):
            sec = "retorno"
            continue
        if low.startswith("regre"):
            sec = "regreco"
            continue
        if TM.match(l):
            sets[sec].append(l)
    clock = re.findall(r"^([0-2]\d:[0-5]\d)",
                       (ROOT / "CLOCK.md").read_text(encoding="utf-8"), re.M)
    seen: list[str] = []
    for t in clock:
        if t not in seen:
            seen.append(t)
    sets["clock"] = seen
    sets["union"] = sorted(set(sets["marks"]) | set(sets["retorno"]) | set(sets["regreco"]))
    return sets


def load(tf: str) -> pd.DataFrame:
    df = pd.read_csv(ROOT / f"dataset/XAUUSD_{tf}.csv", index_col=0)
    df.index = pd.to_datetime(df.index)
    return df


def obs_table(df: pd.DataFrame, n_fwd: int, span_max_min: int) -> pd.DataFrame:
    atr = atr_series(df, 14).to_numpy(float)
    high = df["high"].to_numpy(float)
    low = df["low"].to_numpy(float)
    close = df["close"].to_numpy(float)
    idx = df.index
    n = len(df)
    fut_high = pd.Series(high).rolling(n_fwd).max().shift(-n_fwd).to_numpy()
    fut_low = pd.Series(low).rolling(n_fwd).min().shift(-n_fwd).to_numpy()
    span = np.full(n, np.nan)
    span[:-n_fwd] = (idx[n_fwd:] - idx[:-n_fwd]).total_seconds() / 60.0
    ok = np.isfinite(atr) & (atr > 0) & np.isfinite(fut_high) & (span <= span_max_min)
    rng_f = np.where(ok, (np.fmax(fut_high, close) - np.fmin(fut_low, close)) / atr, np.nan)
    r1 = np.full(n, np.nan)
    r1[:-1] = (np.maximum(high[1:], close[:-1]) - np.minimum(low[1:], close[:-1])) / atr[:-1]
    r1 = np.where(ok, r1, np.nan)
    ret_f = np.full(n, np.nan)
    ret_f[:-n_fwd] = (close[n_fwd:] - close[:-n_fwd]) / atr[:-n_fwd]
    ret_f = np.where(ok, ret_f, np.nan)
    return pd.DataFrame({"slot": idx.strftime("%H:%M"), "range_f": rng_f,
                         "range_1": r1, "ret_f": ret_f, "ok": ok}, index=idx)


def agg(range_v: np.ndarray, ret_v: np.ndarray, r1_v: np.ndarray,
        t75: float, t90: float) -> dict[str, float]:
    r = range_v[np.isfinite(range_v)]
    if len(r) == 0:
        return {k: np.nan for k in KEYS} | {"n": 0.0}
    e = ret_v[np.isfinite(ret_v)]
    a1 = r1_v[np.isfinite(r1_v)]
    return {"n": float(len(r)), "mean_rf": float(r.mean()),
            "mean_are": float(np.abs(e).mean()) if len(e) else np.nan,
            "mean_r1": float(a1.mean()) if len(a1) else np.nan,
            "p_b75": float((r >= t75).mean()), "p_b90": float((r >= t90).mean())}


def slot_arrays(obs: pd.DataFrame) -> dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]]:
    out = {}
    for s, g in obs[obs["ok"]].groupby("slot"):
        out[s] = (g["range_f"].to_numpy(), g["ret_f"].to_numpy(),
                  g["range_1"].to_numpy())
    return out


def metrics_from(slots: list[str], by: dict, t75: float, t90: float) -> dict[str, float]:
    rs, es, r1s = [], [], []
    for s in slots:
        if s in by:
            rs.append(by[s][0])
            es.append(by[s][1])
            r1s.append(by[s][2])
    if not rs:
        return {k: np.nan for k in KEYS} | {"n": 0.0}
    return agg(np.concatenate(rs), np.concatenate(es), np.concatenate(r1s), t75, t90)


def null_dist(qh_slots: list[str], by: dict, size: int, t75: float, t90: float,
              rng: np.random.Generator) -> dict[str, np.ndarray]:
    dists = {k: np.empty(B) for k in KEYS}
    for b in range(B):
        pick = rng.choice(len(qh_slots), size=size, replace=False)
        a = metrics_from([qh_slots[i] for i in pick], by, t75, t90)
        for k in KEYS:
            dists[k][b] = a[k]
    return dists


def z_p(obs_v: float, null: np.ndarray) -> tuple[float, float]:
    m, s = float(np.nanmean(null)), float(np.nanstd(null))
    z = (obs_v - m) / s if s > 0 else np.nan
    p = float((1 + np.sum(null >= obs_v)) / (len(null) + 1))
    return z, p


def main() -> None:
    sets = parse_sets()
    print("SETS:", {k: len(v) for k, v in sets.items()})
    rng = np.random.default_rng(SEED)
    frag: list[str] = []
    for tf, n_fwd, span_max in (("M5", 10, 60), ("M15", 4, 60)):
        df = load(tf)
        obs = obs_table(df, n_fwd, span_max)
        by = slot_arrays(obs)
        ok_df = obs[obs["ok"]]
        qh = sorted(s for s in by if int(s[3:]) % 15 == 0)
        assert len(qh) >= 90, f"universo qh suspeito: {len(qh)}"
        t75, t90 = (float(np.nanquantile(ok_df["range_f"], q))
                    for q in (0.75, 0.90))
        n_days = int(ok_df.index.normalize().nunique())
        g = metrics_from(qh, by, t75, t90)
        print(f"\n=== {tf} === barras_ok={len(ok_df)} dias={n_days} "
              f"q75={t75:.2f} q90={t90:.2f}")
        print(f"global: mean_rf={g['mean_rf']:.3f} p_b75={g['p_b75']:.3f} "
              f"p_b90={g['p_b90']:.3f} mean_r1={g['mean_r1']:.3f}")
        print(f"{'set':>8} {'n':>6} {'mean_rf':>8} {'z':>6} {'p':>7} | "
              f"{'p_b75':>6} {'z':>6} {'p':>7} | {'p_b90':>6} {'z':>6} {'p':>7} | "
              f"{'mean|ret|':>9} {'mean_r1':>8}")
        for name in ("marks", "retorno", "regreco", "union", "clock"):
            eff = [s for s in sets[name] if s in by]
            a = metrics_from(eff, by, t75, t90)
            nd = null_dist(qh, by, len(eff), t75, t90, rng)
            z1, p1 = z_p(a["mean_rf"], nd["mean_rf"])
            z2, p2 = z_p(a["p_b75"], nd["p_b75"])
            z3, p3 = z_p(a["p_b90"], nd["p_b90"])
            print(f"{name:>8} {int(a['n']):>6} {a['mean_rf']:>8.3f} {z1:>6.2f} {p1:>7.3f} | "
                  f"{a['p_b75']:>6.3f} {z2:>6.2f} {p2:>7.3f} | {a['p_b90']:>6.3f} "
                  f"{z3:>6.2f} {p3:>7.3f} | {a['mean_are']:>9.3f} {a['mean_r1']:>8.3f}")
        # --- diario: marks com big75 por dia (union) x null (qh) ---
        union_set = set(s for s in sets["union"] if s in by)
        hits = {s: int((g_["range_f"] >= t75).sum()) for s, g_ in
                ok_df.groupby("slot")}
        obs_daily = sum(hits.get(s, 0) for s in union_set) / n_days
        null_daily = np.empty(B)
        for b in range(B):
            pick = rng.choice(len(qh), size=len(union_set), replace=False)
            null_daily[b] = sum(hits.get(qh[i], 0) for i in pick) / n_days
        zd, pdv = z_p(obs_daily, null_daily)
        print(f"union big75/dia = {obs_daily:.2f} vs null "
              f"{null_daily.mean():.2f}+-{null_daily.std():.2f} z={zd:.2f} p={pdv:.3f}")
        # media nao-ponderada por slot (fases x clock)
        for name in ("marks", "retorno", "clock", "regreco"):
            ms = [by[s][0].mean() for s in sets[name] if s in by]
            print(f"  {name}: media nao-ponderada dos slots = {np.mean(ms):.3f} "
                  f"(n_slots={len(ms)})")
        # tabela por slot (union)
        frag.append(f"\n## {tf} — por slot (union) | q75={t75:.2f} q90={t90:.2f}\n")
        frag.append("| slot | n | mean_rf | delta_vs_global | p_b75 | p_b90 |")
        frag.append("|---|---:|---:|---:|---:|---:|")
        for s in sets["union"]:
            if s not in by:
                frag.append(f"| {s} | 0 | — | — | — | — |")
                continue
            r, _, _ = by[s]
            mr = float(r.mean())
            frag.append(f"| {s} | {len(r)} | {mr:.3f} | {mr / g['mean_rf'] - 1:+.1%} | "
                        f"{(r >= t75).mean():.3f} | {(r >= t90).mean():.3f} |")
    tmp = ROOT / "VisionMap/output/boom_clock_slots.md"
    tmp.write_text("\n".join(frag), encoding="utf-8")
    print(f"\nfragmento -> {tmp}")


if __name__ == "__main__":
    main()
