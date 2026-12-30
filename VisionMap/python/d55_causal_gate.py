"""Gate D55 causal (AND sobre a R1) — teste limpo sob protocolo D24.

Conversão da regra D55 (quadrante LTA/LTB + filtro RSI/POC no rompimento) em
gate AND sobre os sinais da R1 ativa (`gen_mode_heuristic` + `filter_min_risk`),
sem nunca trocar lado nem alterar SL/TP/entrada. Tudo é calculado com barras
`<= i` fechadas e campos estáticos do zonemap: sem `label`, sem MFE/MAE futuro,
sem `zone_decisions`. Análise pré-código:
`Docs/status/ANALISE-D55-CAUSAL-D24-20261229.md`.

Uso:
    python -m VisionMap.python.d55_causal_gate \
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
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from VisionMap.python.backtest_compare import (
    DEFAULT_EXIT_MODE,
    DEFAULT_EXIT_VARIANT,
    MODE_B_HEUR,
    Signal,
    filter_min_risk,
    gen_mode_heuristic,
    simulate,
)
from VisionMap.python.diag_confluence import rsi14
from VisionMap.python.feature_builder import FeatureBuilder
from VisionMap.python.heur_gates import DEFAULT_HEUR_GATES, build_gate_contexts
from VisionMap.python.market_data import atr as atr_series
from VisionMap.python.zone_sources import ZoneMapSource, build_source
from VisionMap.python.zone_walker import _load_ohlcv

SPREAD = 0.20
MIN_RISK_USD = 6.0
MAX_OPEN = 1
RULES = ("B0", "naive", "quadrant", "breakout_filtered", "combined")
POC_LOOKBACK = 200
POC_BINS = 30
MIN_POC_BARS = 30
RSI_MID = 50.0
MAX_DD_TOL = 1.2
MIN_TRADES = 50


def poc_at(close: np.ndarray, high: np.ndarray, low: np.ndarray,
           volume: np.ndarray, i: int, lookback: int = POC_LOOKBACK,
           bins: int = POC_BINS) -> float:
    """POC (histograma preço×volume) dos barra `<= i`; espelho de
    `d55_direction_test._poc` (D55)."""
    lo = max(0, i - lookback + 1)
    if i - lo < MIN_POC_BARS:
        return float("nan")
    h = high[lo:i + 1]
    l = low[lo:i + 1]
    v = volume[lo:i + 1]
    pmin = float(np.nanmin(l))
    pmax = float(np.nanmax(h))
    if not (pmax > pmin):
        return float("nan")
    edges = np.linspace(pmin, pmax, bins + 1)
    vol_bins = np.zeros(bins, dtype=float)
    for hb, lb, vb in zip(h, l, v):
        if not (np.isfinite(vb) and vb > 0):
            continue
        a = max(float(lb), pmin)
        b = min(float(hb), pmax)
        if b <= a:
            idx = min(bins - 1, max(0, int((a - pmin) / (pmax - pmin) * bins)))
            vol_bins[idx] += vb
            continue
        width = b - a
        for k in range(bins):
            ov = max(0.0, min(b, edges[k + 1]) - max(a, edges[k]))
            if ov > 0:
                vol_bins[k] += vb * (ov / width)
    kmax = int(np.argmax(vol_bins))
    return float((edges[kmax] + edges[kmax + 1]) / 2.0)


def price_rising_at(zone, i: int) -> bool:
    """Inclinação causal da zona na barra `i`: `angle_deg < 0` (espelho de
    `touch_audit.py:331`); fallback = `price_at(i) > price_at(i-1)`."""
    ang = getattr(zone, "angle_deg", None)
    if ang is not None and math.isfinite(float(ang)):
        return bool(float(ang) < 0.0)
    if i > 0:
        return bool(zone.price_at(i) > zone.price_at(i - 1))
    return False


@dataclass
class GateDecision:
    direction: str | None
    quadrant: str | None
    breakout: str | None
    breakout_filtered: str | None
    rsi_ok: bool
    poc_ok: bool
    rising: bool
    lado: str
    rsi_v: float
    poc_v: float

    def by_rule(self, rule: str) -> str | None:
        if rule == "quadrant":
            return self.quadrant
        if rule == "breakout_filtered":
            return self.breakout_filtered
        if rule == "naive":
            return "buy" if self.lado == "acima" else "sell"
        return self.direction


class D55GateCtx:
    """Contexto causal pré-computado (RSI14) + POC lazy por barra."""

    def __init__(self, m15: pd.DataFrame):
        self.close = m15["close"].to_numpy(float)
        self.high = m15["high"].to_numpy(float)
        self.low = m15["low"].to_numpy(float)
        self.volume = m15["volume"].to_numpy(float)
        self.rsi = rsi14(self.close)
        self._poc_cache: dict[int, float] = {}

    def rsi_at(self, i: int) -> float:
        return float(self.rsi[i]) if 0 <= i < len(self.rsi) else float("nan")

    def poc_at(self, i: int) -> float:
        if i not in self._poc_cache:
            self._poc_cache[i] = poc_at(
                self.close, self.high, self.low, self.volume, i)
        return self._poc_cache[i]


def d55_decision(ctx: D55GateCtx, i: int, direction: int, level: float,
                 zone=None) -> GateDecision:
    """Regra D55 avaliada estritamente na barra `i` (sem futuro)."""
    lado = "acima" if direction > 0 else "abaixo"
    rising = price_rising_at(zone, i) if zone is not None else False
    quadrant = None
    if rising and lado == "acima":
        quadrant = "buy"
    elif (not rising) and lado == "abaixo":
        quadrant = "sell"
    c = float(ctx.close[i])
    breakout = "buy" if c > level else ("sell" if c < level else None)
    rsi_v = ctx.rsi_at(i)
    poc_v = ctx.poc_at(i)
    rsi_ok = (rsi_v >= RSI_MID) if breakout == "buy" else (
        (rsi_v <= RSI_MID) if breakout == "sell" else False)
    poc_ok = (math.isfinite(poc_v) and (
        (poc_v < c) if breakout == "buy" else
        ((poc_v > c) if breakout == "sell" else False)))
    brk_filtered = (breakout if (breakout and quadrant is None
                                 and rsi_ok and poc_ok) else None)
    combined = quadrant or brk_filtered
    return GateDecision(
        direction=combined, quadrant=quadrant, breakout=breakout,
        breakout_filtered=brk_filtered, rsi_ok=rsi_ok, poc_ok=poc_ok,
        rising=rising, lado=lado, rsi_v=rsi_v, poc_v=poc_v,
    )


def d55_gate_at(ctx: D55GateCtx, i: int, direction: int, level: float,
                zone=None, rule: str = "combined") -> bool:
    """Gate AND sobre a R1: True só quando a direção D55 concorda com `direction`.
    Nunca troca lado."""
    if rule == "B0":
        return True
    if direction not in (1, -1):
        return False
    dec = d55_decision(ctx, i, direction, level, zone)
    want = "buy" if direction > 0 else "sell"
    return dec.by_rule(rule) == want


def zone_lookup(source: ZoneMapSource, i: int, zid: str):
    for z in source.zones_at(i):
        if z.id == zid:
            return z
    return None


def filter_gate(signals: list[Signal], ctx: D55GateCtx, source: ZoneMapSource,
                rule: str) -> list[Signal]:
    """Subconjunto dos sinais R1 cuja direção D55 concorda (`gated ⊆ baseline`)."""
    if rule == "B0":
        return list(signals)
    out = []
    for s in signals:
        z = zone_lookup(source, s.entry_bar, s.zone_id)
        if d55_gate_at(ctx, s.entry_bar, s.direction, s.level, z, rule):
            out.append(s)
    return out


def metrics_from_trades(trades) -> dict:
    """Métricas idênticas às de `backtest_compare.simulate` (R líquido)."""
    n = len(trades)
    rs = [float(t.r_net) for t in trades]
    net = float(sum(rs))
    wins = sum(1 for x in rs if x > 0)
    gp = sum(x for x in rs if x > 0)
    gl = -sum(x for x in rs if x < 0)
    pf = (gp / gl) if gl > 0 else (float("inf") if gp > 0 else 0.0)
    cum = 0.0
    peak = 0.0
    dd = 0.0
    for x in rs:
        cum += x
        peak = max(peak, cum)
        dd = max(dd, peak - cum)
    return {"n_trades": n, "win_rate": (wins / n if n else 0.0),
            "profit_factor": pf, "netR": net, "maxDD": float(dd),
            "expectancy_r": (net / n if n else 0.0)}


def subset_trades(trades, months: set[str] | None = None,
                  month_of: dict[int, str] | None = None) -> list:
    if months is None or month_of is None:
        return list(trades)
    return [t for t in trades if month_of.get(t.entry_bar) in months]


def d24_criteria(cand: dict, base: dict) -> dict:
    """Critério D24 congelado (§6 da análise): 4 condições + veredito."""
    c = {
        "netR": bool(cand["netR"] >= base["netR"]),
        "pf": bool(cand["profit_factor"] >= base["profit_factor"]),
        "n50": bool(cand["n_trades"] >= MIN_TRADES),
        "dd": bool(cand["maxDD"] <= MAX_DD_TOL * base["maxDD"]),
    }
    strict = bool(cand["netR"] > base["netR"] and c["pf"] and c["dd"]
                  and cand["n_trades"] >= base.get("n_trades", 0))
    if not c["n50"]:
        verdict = "INCONCLUSIVO"
    elif all(c.values()) and strict:
        verdict = "PASS"
    else:
        verdict = "FAIL"
    return {"checks": c, "strict_no_n_drop": strict, "verdict": verdict}


def build_m15_signals(m15: pd.DataFrame, zonemap: str, m5: pd.DataFrame,
                      h1: pd.DataFrame | None = None,
                      gates: tuple[str, ...] = DEFAULT_HEUR_GATES,
                      min_risk_usd: float = MIN_RISK_USD) -> tuple[list[Signal], ZoneMapSource, np.ndarray, pd.DataFrame]:
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, h1)
    source = build_source(zonemap, m15)
    ctxs = build_gate_contexts(m15, atr, gates, builder=builder, m5=m5)
    sigs = gen_mode_heuristic(
        m15, source, atr, builder, gates=gates, gate_ctxs=ctxs,
        exit_mode=DEFAULT_EXIT_MODE, exit_variant=DEFAULT_EXIT_VARIANT)
    sigs = filter_min_risk(sigs, min_risk_usd)
    return sigs, source, atr, m15


def _month_of(m15: pd.DataFrame) -> dict[int, str]:
    return {i: str(ts)[:7] for i, ts in enumerate(m15.index)}


def _fmt(v: float) -> str:
    if isinstance(v, float) and math.isinf(v):
        return "inf"
    return f"{v:.2f}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="D55 causal gate — teste limpo D24 sobre a R1 ativa")
    ap.add_argument("--m15", default="dataset/XAUUSD_M15.csv")
    ap.add_argument("--m5", default="dataset/XAUUSD_M5.csv")
    ap.add_argument("--h1", default="dataset/XAUUSD_H1.csv")
    ap.add_argument("--map", action="append", required=True,
                    help="name=path (repetível)")
    ap.add_argument("--spread", type=float, default=SPREAD)
    ap.add_argument("--min-risk-usd", type=float, default=MIN_RISK_USD)
    ap.add_argument("--report", default="Docs/status/RELATORIO-D55-CAUSAL-D24-20261229.md")
    ap.add_argument("--csv", default="VisionMap/output/d55_causal_d24_trades.csv")
    ap.add_argument("--json", default="VisionMap/output/d55_causal_d24_summary.json")
    args = ap.parse_args(argv)

    m15 = _load_ohlcv(args.m15)
    m5 = _load_ohlcv(args.m5)
    h1 = _load_ohlcv(args.h1) if args.h1 else None
    day_ids = [str(ts.date()) for ts in m15.index]
    month_of = _month_of(m15)
    maps = []
    for spec in args.map:
        name, path = spec.split("=", 1) if "=" in spec else (Path(spec).stem, spec)
        maps.append((name, path))

    d55_ctx = D55GateCtx(m15)
    all_trades: list[dict] = []
    per_map: dict[str, dict] = {}
    for name, path in maps:
        sigs, source, _atr, _ = build_m15_signals(
            m15, path, m5, h1, min_risk_usd=args.min_risk_usd)
        res: dict[str, list] = {}
        sigs_by_rule: dict[str, list[Signal]] = {}
        for rule in RULES:
            gated = filter_gate(sigs, d55_ctx, source, rule)
            sigs_by_rule[rule] = gated
            sim = simulate(MODE_B_HEUR, gated, m15, spread=args.spread,
                           max_open=MAX_OPEN, day_ids=day_ids)
            res[rule] = sim.trades
            for t in sim.trades:
                all_trades.append({
                    "map": name, "rule": rule, "entry_bar": t.entry_bar,
                    "entry_time": t.entry_time, "month": month_of.get(t.entry_bar, ""),
                    "direction": t.direction, "zone_id": t.zone_id,
                    "r_net": t.r_net, "reason": t.reason,
                })
        per_map[name] = {"path": path, "n_signals": len(sigs),
                         "trades": {r: res[r] for r in RULES},
                         "sigs_by_rule": sigs_by_rule}
        print(f"{name}: sinais B0={len(sigs)} | " + " ".join(
            f"{r}={len(res[r])}t" for r in RULES), flush=True)

    # pooled com dedup por (entry_bar, direction) — mapas manuais sobrepostos
    # podem coincidir na barra; dedup evita contar o mesmo episódio duas vezes.
    pooled_sigs: dict[str, dict[tuple, Signal]] = {r: {} for r in RULES}
    for name in per_map:
        for rule in RULES:
            for s in per_map[name]["sigs_by_rule"][rule]:
                pooled_sigs[rule].setdefault((s.entry_bar, s.direction), s)
    pooled_trades = {
        rule: simulate(MODE_B_HEUR, list(pooled_sigs[rule].values()), m15,
                       spread=args.spread, max_open=MAX_OPEN,
                       day_ids=day_ids).trades
        for rule in RULES
    }

    months = sorted({month_of.get(t.entry_bar, "") for r in RULES
                     for t in pooled_trades[r] if month_of.get(t.entry_bar, "")})
    mid = len(months) // 2
    halves = [("H1", set(months[:mid])), ("H2", set(months[mid:]))]
    fold_months = [m for m in months if m >= "2026-03"]

    def _metrics(scope: str, subset_months: set[str] | None,
                 by_map: bool = False) -> dict:
        out = {}
        for rule in RULES:
            if by_map:
                ts = [t for name in per_map
                      for t in subset_trades(per_map[name]["trades"][rule],
                                             subset_months, month_of)]
            else:
                ts = subset_trades(pooled_trades[rule], subset_months, month_of)
            out[rule] = metrics_from_trades(ts)
        return out

    summary: dict = {
        "m15": args.m15, "m5": args.m5, "spread": args.spread,
        "min_risk_usd": args.min_risk_usd, "max_open": MAX_OPEN,
        "gates": list(DEFAULT_HEUR_GATES),
        "exit": f"{DEFAULT_EXIT_MODE}/{DEFAULT_EXIT_VARIANT}",
        "maps": {n: {"path": p["path"], "n_signals": p["n_signals"]}
                 for n, p in per_map.items()},
        "months": months, "halves": {k: sorted(v) for k, v in halves},
        "folds": fold_months,
        "scopes": {},
    }
    for label, subset, by_map in [
        ("pooled_full", None, False),
        ("pooled_H1", halves[0][1], False),
        ("pooled_H2", halves[1][1], False),
        ("maps_full", None, True),
        ("maps_H1", halves[0][1], True),
        ("maps_H2", halves[1][1], True),
    ]:
        m = _metrics(label, subset, by_map)
        verdicts = {r: d24_criteria(m[r], m["B0"]) for r in RULES if r != "B0"}
        summary["scopes"][label] = {"metrics": m, "criteria": verdicts}

    # veredito final congelado (§6): KEEP só se combined passa H1 E H2 E
    # pooled_full com netR> e sem queda de n; DROP só se falhar em AMBAS as
    # metades com n>=50; caso contrário NAO_PROMOVER (sem entrada DECISIONS).
    decisive = ["pooled_H1", "pooled_H2", "pooled_full"]
    all_pass = all(
        summary["scopes"][s]["criteria"]["combined"]["verdict"] == "PASS"
        and summary["scopes"][s]["criteria"]["combined"]["strict_no_n_drop"]
        for s in decisive)
    any_inconc = any(
        summary["scopes"][s]["criteria"]["combined"]["verdict"] == "INCONCLUSIVO"
        for s in decisive)
    both_halves_fail = all(
        summary["scopes"][s]["criteria"]["combined"]["verdict"] == "FAIL"
        for s in ("pooled_H1", "pooled_H2"))
    if all_pass:
        final_verdict = "KEEP"
    elif any_inconc:
        final_verdict = "INCONCLUSIVO"
    elif both_halves_fail:
        final_verdict = "DROP"
    else:
        final_verdict = "NAO_PROMOVER"
    brk_verdict = (
        "DROP" if all(
            summary["scopes"][s]["criteria"]["breakout_filtered"]["verdict"] == "FAIL"
            for s in ("pooled_H1", "pooled_H2")) else "NAO_PROMOVER")
    summary["final_verdict"] = final_verdict
    summary["breakout_filtered_verdict"] = brk_verdict
    summary["decisive_scopes"] = decisive

    out_csv = Path(args.csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(all_trades[0].keys()) if all_trades else
                           ["map", "rule", "entry_bar", "entry_time", "month",
                            "direction", "zone_id", "r_net", "reason"])
        w.writeheader()
        w.writerows(all_trades)
    out_json = Path(args.json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False),
                        encoding="utf-8")

    lines = [
        "# D55 causal — teste limpo sob protocolo D24 · 2026-12-29",
        "",
        f"> **Veredito D24 (`combined` = regra D55 como gate AND): `{final_verdict}`; "
        f"`breakout_filtered`: `{brk_verdict}`** "
        "(critério congelado em `Docs/status/ANALISE-D55-CAUSAL-D24-20261229.md` §6). "
        "Nenhum default alterado; `DECISIONS.md` só recebe veredito novo se a análise "
        "concluir KEEP ou DROP conclusivo em ambas as metades com `n ≥ 50`.",
        "",
        "## 1. Protocolo",
        "",
        f"- M15: `{args.m15}` ({len(m15)} barras) · M5: `{args.m5}` · H1: `{args.h1}`",
        f"- Receita ativa: R1 + `{','.join(DEFAULT_HEUR_GATES)}` + "
        f"`{DEFAULT_EXIT_MODE}/{DEFAULT_EXIT_VARIANT}`, piso `min_risk={args.min_risk_usd}`, "
        f"`max_open={MAX_OPEN}`, spread `{args.spread}`.",
        "- Gate D55 = AND sobre a R1 (nunca troca lado): `quadrant` (LTA+acima→buy, "
        "LTB+abaixo→sell) ou `breakout_filtered` (fora do quadrante, close além da "
        "linha + RSI14 ≥/≤50 + POC atrás do preço, lookback 200 ≤ i).",
        "- Painel de 5 mapas simulados **separadamente**; `pooled_*` dedup por "
        "`(entry_bar, direction)` para não inflar `n` com mapas manuais sobrepostos.",
        f"- OOS: H1={','.join(sorted(halves[0][1]))} · H2={','.join(sorted(halves[1][1]))}; "
        f"folds mensais={','.join(fold_months)}.",
        "- Critério D24: `netR ≥ B0`, `PF ≥ B0`, `n ≥ 50`, `maxDD ≤ 1,2× B0`, "
        "KEEP exige também `netR > B0` e sem queda de `n` em H1, H2 e pooled_full.",
        "",
    ]
    for k, label in enumerate(["pooled_full", "pooled_H1", "pooled_H2", "maps_full"], 1):
        m = summary["scopes"][label]["metrics"]
        c = summary["scopes"][label]["criteria"]
        lines += [
            f"## 2.{k} {label}",
            "",
            "| braço | n | netR | PF | maxDD | WR | D24 (netR/PF/n50/DD) | veredito |",
            "|---|---:|---:|---:|---:|---:|---|---|",
        ]
        for rule in RULES:
            mm = m[rule]
            crit = c.get(rule)
            chk = ("—" if crit is None else
                   "/".join("OK" if crit["checks"][k] else "NO"
                            for k in ("netR", "pf", "n50", "dd")))
            vd = "baseline" if crit is None else crit["verdict"]
            lines.append(
                f"| {rule} | {mm['n_trades']} | {_fmt(mm['netR'])} | "
                f"{_fmt(mm['profit_factor'])} | {_fmt(mm['maxDD'])} | "
                f"{mm['win_rate']:.1%} | {chk} | {vd} |")
        lines.append("")

    lines += [
        "## 3. Por mapa (full, B0 vs combined)",
        "",
        "| mapa | sinais B0 | B0 n/netR/PF/DD | combined n/netR/PF/DD |",
        "|---|---:|---|---|",
    ]
    for name, p in per_map.items():
        b = metrics_from_trades(subset_trades(p["trades"]["B0"]))
        g = metrics_from_trades(subset_trades(p["trades"]["combined"]))
        lines.append(
            f"| {name} | {p['n_signals']} | {b['n_trades']} / {_fmt(b['netR'])} / "
            f"{_fmt(b['profit_factor'])} / {_fmt(b['maxDD'])} | "
            f"{g['n_trades']} / {_fmt(g['netR'])} / {_fmt(g['profit_factor'])} / "
            f"{_fmt(g['maxDD'])} |")
    zero_maps = [n for n, p in per_map.items() if p["n_signals"] == 0]
    if zero_maps:
        lines += [
            "",
            "**Nota de cobertura:** " + ", ".join(zero_maps) +
            " gerou `0` sinais R1 elegíveis (`ma_cross ∧ ltf` + piso `6.0`) no "
            "M15 canônico; não entra no pooled nem altera o comparativo pareado, "
            "mas fica registrado como mapa sem amostra nesta janela.",
        ]
    lines += [
        "",
        "## 4. Conclusão",
        "",
        f"`combined` = **{final_verdict}** nos recortes decisivos "
        f"({', '.join(decisive)}). Ver detalhes em `{args.json}` e trades em "
        f"`{args.csv}`. Nada commitado; defaults e `DECISIONS.md` intactos neste run.",
        "",
    ]
    out_report = Path(args.report)
    out_report.parent.mkdir(parents=True, exist_ok=True)
    out_report.write_text("\n".join(lines), encoding="utf-8")
    print(f"FINAL VERDICT: {final_verdict}")
    print(f"report -> {out_report}")
    print(f"json -> {out_json}")
    print(f"csv -> {out_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
