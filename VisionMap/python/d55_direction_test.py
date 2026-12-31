"""D55 larger validation: LTA/LTB quadrant + RSI/POC breakout filter (causal).

Tests the D55 rule on a larger multi-zonemap M15 sample (walk-forward by month):
- quadrant: BUY when LTA (price_rising) and touch from above (lado=acima);
            SELL when LTB and touch from below (lado=abaixo).
- breakout_filtered: outside quadrant, take breakout direction only when
  RSI momentum favors (rsi14>=50 buy / <=50 sell) and POC is behind price
  (POC below close for buy, above for sell).
- combined: quadrant else breakout_filtered.

Metrics (no label/lookahead): symmetric first-touch direction hit at 2 ATR and
3 ATR; and D37 p50 exit netR (spread applied). Splits by month and by zonemap.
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

from VisionMap.python.diag_confluence import confluence_score, rsi14
from VisionMap.python.diag_exit import exit_for
from VisionMap.python.d55_causal_gate import price_rising_at
from VisionMap.python.feature_builder import FeatureBuilder
from VisionMap.python.market_data import atr as atr_series
from VisionMap.python.touch_audit import iter_touches, parse_kinds
from VisionMap.python.zone_sources import build_source
from VisionMap.python.zone_walker import _load_ohlcv

WALK = 96
SPREAD = 0.20


def _poc(close: np.ndarray, high: np.ndarray, low: np.ndarray, volume: np.ndarray,
         i: int, lookback: int = 200, bins: int = 30) -> float:
    lo = max(0, i - lookback + 1)
    if i - lo < 30:
        return float("nan")
    h = high[lo:i + 1]; l = low[lo:i + 1]; v = volume[lo:i + 1]
    pmin = float(np.nanmin(l)); pmax = float(np.nanmax(h))
    if not (pmax > pmin):
        return float("nan")
    edges = np.linspace(pmin, pmax, bins + 1)
    vol_bins = np.zeros(bins, dtype=float)
    for hb, lb, vb in zip(h, l, v):
        if not (np.isfinite(vb) and vb > 0):
            continue
        a = max(float(lb), pmin); b = min(float(hb), pmax)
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


def _first_touch_sym(close, high, low, i: int, direction: int, k_atr: float,
                     atr_i: float, walk: int = WALK) -> str:
    if direction == 0 or not (atr_i > 0):
        return ""
    entry = float(close[i])
    tgt = entry + direction * k_atr * atr_i
    stp = entry - direction * k_atr * atr_i
    j1 = min(i + walk, len(close) - 1)
    for j in range(i + 1, j1 + 1):
        hit_t = high[j] >= tgt if direction > 0 else low[j] <= tgt
        hit_s = low[j] <= stp if direction > 0 else high[j] >= stp
        if hit_t and hit_s:
            return "both"
        if hit_t:
            return "win"
        if hit_s:
            return "loss"
    return "timeout"


def _first_touch_r(close, high, low, i: int, direction: int, target_atr: float,
                   stop_atr: float, atr_i: float, walk: int = WALK, spread: float = SPREAD):
    if direction == 0 or not (target_atr > 0 and stop_atr > 0 and atr_i > 0):
        return None
    entry = float(close[i])
    tgt = entry + direction * target_atr * atr_i
    stp = entry - direction * stop_atr * atr_i
    risk = stop_atr * atr_i
    j1 = min(i + walk, len(close) - 1)
    reason = "timeout"; exit_px = float(close[j1]); bars = j1 - i
    for j in range(i + 1, j1 + 1):
        hit_t = high[j] >= tgt if direction > 0 else low[j] <= tgt
        hit_s = low[j] <= stp if direction > 0 else high[j] >= stp
        if hit_t and hit_s:
            reason, exit_px, bars = "both", stp, j - i  # SL-first (conservative)
            break
        if hit_s:
            reason, exit_px, bars = "stop", stp, j - i
            break
        if hit_t:
            reason, exit_px, bars = "target", tgt, j - i
            break
    r_net = direction * (exit_px - entry) / risk - spread / risk
    return {"reason": reason, "r_net": r_net, "bars": bars}


def _dir_from_name(name: str | None) -> int:
    return 1 if name == "buy" else (-1 if name == "sell" else 0)


def _zone_by_id(source, i: int, zid: str):
    """Zona `zid` ativa na barra `i` (p/ `price_rising_at`); None se não achar."""
    for z in source.zones_at(i):
        if z.id == zid:
            return z
    return None


def evaluate(m15: pd.DataFrame, zonemap: str, source_name: str, *,
             kinds: tuple[str, ...] | list[str] = ("diagonal",),
             warmup: int = 0) -> list[dict]:
    source = build_source(zonemap, m15)
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, None)
    close = builder.close; high = builder.high; low = builder.low; vol = builder.volume
    rsi = rsi14(close)
    rows = []
    touches = list(iter_touches(m15, source, n_label=40,
                                kinds=kinds, warmup=warmup))
    for t in touches:
        i = int(t["bar_index"])
        if i < 200 or i + WALK >= len(close):
            continue
        atr_i = float(atr[i])
        if not (np.isfinite(atr_i) and atr_i > 0):
            continue
        lado = t["lado"]  # acima/abaixo
        zone_kind = t.get("zone_kind", "diagonal")
        # quadrant rule (D55) com guard de kind (decisão 2026-12-31): uma
        # horizontal nunca decide quadrante (lado="abaixo" viraria "sell"
        # indevidamente — bool("")=False bugava o evaluate); diagonal usa
        # price_rising_at causal (angle_deg → fallback slope), mesma fonte
        # de d55_causal_gate.d55_decision (que fica intacto).
        quadrant = None
        if zone_kind == "diagonal":
            zone = _zone_by_id(source, i, t["zone_id"])
            if zone is not None:
                rising = price_rising_at(zone, i)
            else:
                rising = bool(t.get("price_rising"))
            if rising and lado == "acima":
                quadrant = "buy"
            elif (not rising) and lado == "abaixo":
                quadrant = "sell"
        else:
            pr = t.get("price_rising")
            rising = bool(pr) if pr != "" and pr is not None else False
        # naive baseline: follow approach side
        naive = "buy" if lado == "acima" else "sell"
        # breakout direction: close beyond line
        zp = float(t["zone_price"])
        c = float(close[i])
        breakout = "buy" if c > zp else ("sell" if c < zp else None)
        rsi_v = float(rsi[i]) if np.isfinite(rsi[i]) else float("nan")
        poc = _poc(close, high, low, vol, i)
        def rsi_ok(d):
            return (rsi_v >= 50.0) if d == "buy" else (rsi_v <= 50.0)
        def poc_ok(d):
            if not np.isfinite(poc):
                return False
            return (poc < c) if d == "buy" else (poc > c)
        brk_filtered = breakout if (breakout and quadrant is None and rsi_ok(breakout) and poc_ok(breakout)) else None
        combined = quadrant or brk_filtered
        # conf for D37 exit
        conf = confluence_score(builder, atr, i, _dir_from_name(combined) or _dir_from_name(naive) or 1)
        conf_s = int(conf["conf_score"])
        rec = {
            "timestamp": t["timestamp"], "bar_index": i, "source": source_name,
            "zone_id": t["zone_id"], "zone_kind": zone_kind,
            "lado": lado, "price_rising": rising,
            "quadrant": quadrant or "", "naive": naive, "breakout": breakout or "",
            "breakout_filtered": brk_filtered or "", "combined": combined or "",
            "rsi14": rsi_v, "poc": poc, "conf_score": conf_s,
        }
        for name, dname in [("quadrant", quadrant), ("naive", naive), ("breakout_filtered", brk_filtered), ("combined", combined)]:
            d = _dir_from_name(dname)
            for k in (2, 3):
                rec[f"{name}_sym{k}"] = _first_touch_sym(close, high, low, i, d, k, atr_i) if d else ""
            # D37 p50 R
            spec = exit_for(dname, conf_s, "p50") if dname in ("buy", "sell") else None
            if d and spec:
                out = _first_touch_r(close, high, low, i, d, spec.target_atr, spec.stop_atr, atr_i)
                rec[f"{name}_r"] = out["r_net"] if out else ""
                rec[f"{name}_reason"] = out["reason"] if out else ""
            else:
                rec[f"{name}_r"] = ""
                rec[f"{name}_reason"] = ""
        rows.append(rec)
    return rows


def summarize(rows: list[dict], rule: str) -> dict:
    # direction accuracy on entries (exclude empty)
    def acc(k):
        vals = [r[f"{rule}_sym{k}"] for r in rows if r.get(f"{rule}_sym{k}") in ("win", "loss")]
        n = len(vals); w = sum(1 for v in vals if v == "win")
        return n, (w / n if n else float("nan"))
    n2, a2 = acc(2); n3, a3 = acc(3)
    rs = [float(r[f"{rule}_r"]) for r in rows if r.get(f"{rule}_r") not in ("", None) and not (isinstance(r.get(f"{rule}_r"), float) and math.isnan(r[f"{rule}_r"]))]
    net = sum(rs); n = len(rs); wins = sum(1 for x in rs if x > 0)
    gross_pos = sum(x for x in rs if x > 0); gross_neg = -sum(x for x in rs if x < 0)
    pf = (gross_pos / gross_neg) if gross_neg > 0 else (float("inf") if gross_pos > 0 else float("nan"))
    return {"rule": rule, "entries": n, "dir_n2": n2, "dir_acc2": a2, "dir_n3": n3, "dir_acc3": a3,
            "netR": net, "meanR": (net / n if n else float("nan")), "winrate": (wins / n if n else float("nan")), "pf": pf}


def agg(rows: list[dict], rule: str, key: str) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for r in rows:
        groups.setdefault(str(r.get(key, "")), []).append(r)
    out = []
    for k in sorted(groups):
        s = summarize(groups[k], rule); s[key] = k; s["touches"] = len(groups[k])
        out.append(s)
    return out


def to_md_table(items: list[dict], cols: list[str]) -> str:
    head = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join(["---"] * len(cols)) + " |"
    lines = [head, sep]
    for it in items:
        row = []
        for c in cols:
            v = it.get(c, "")
            if isinstance(v, float):
                if math.isnan(v):
                    v = ""
                elif c in ("dir_acc2", "dir_acc3", "winrate"):
                    v = f"{v:.1%}"
                elif c in ("netR", "meanR", "pf"):
                    v = f"{v:.2f}"
                else:
                    v = f"{v:.4g}"
            row.append(str(v))
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description="D55 larger direction test")
    ap.add_argument("--m15", required=True)
    ap.add_argument("--zonemaps", nargs="+", required=True, help="label=path pairs or paths")
    ap.add_argument("--out", default="VisionMap/output/d55_direction_test_20261228.md")
    ap.add_argument("--csv", default="VisionMap/output/d55_direction_test_20261228.csv")
    ap.add_argument("--kinds", default=None,
                    help="csv de TOUCH_KINDS (default: diagonal); "
                         "ex.: diagonal,horizontal")
    ap.add_argument("--since", default=None,
                    help="recorta M15 a partir desta data (YYYY-MM-DD) — "
                         "mesmo corte do touch_audit")
    ap.add_argument("--warmup", type=int, default=0,
                    help="descarta toques com âncora antes desta barra "
                         "(dataset usou 850)")
    args = ap.parse_args()
    m15 = _load_ohlcv(args.m15)
    if args.since:
        cut = pd.Timestamp(args.since)
        m15 = m15[m15.index >= cut]
        if len(m15) < 1000:
            raise SystemExit(f"--since {args.since} deixa so {len(m15)} barras")
    kinds = parse_kinds(args.kinds)
    all_rows: list[dict] = []
    per_source = []
    for spec in args.zonemaps:
        if "=" in spec:
            name, path = spec.split("=", 1)
        else:
            path = spec
            name = Path(spec).stem
        rows = evaluate(m15, path, name, kinds=kinds, warmup=args.warmup)
        for r in rows:
            ts = pd.Timestamp(r["timestamp"])
            r["month"] = ts.strftime("%Y-%m")
        all_rows.extend(rows)
        per_source.append({"source": name, "touches": len(rows), "path": path})
        print(f"{name}: {len(rows)} toques", flush=True)

    out_csv = Path(args.csv); out_csv.parent.mkdir(parents=True, exist_ok=True)
    if all_rows:
        with out_csv.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
            w.writeheader(); w.writerows(all_rows)

    rules = ["naive", "quadrant", "breakout_filtered", "combined"]
    overall = [summarize(all_rows, r) for r in rules]
    by_month = []
    for r in rules:
        for row in agg(all_rows, r, "month"):
            by_month.append(row)
    by_source = []
    for r in rules:
        for row in agg(all_rows, r, "source"):
            by_source.append(row)

    # walk-forward: expanding? simple split by month halves
    months = sorted({r["month"] for r in all_rows})
    mid = len(months) // 2
    splits = [("H1_" + (months[0] if months else ""), [m for m in months[:mid]]),
              ("H2_" + (months[mid] if mid < len(months) else ""), [m for m in months[mid:]])]
    by_half = []
    for label, ms in splits:
        sub = [r for r in all_rows if r["month"] in ms]
        for r in rules:
            s = summarize(sub, r); s["half"] = label; s["months"] = ",".join(ms); s["touches"] = len(sub)
            by_half.append(s)

    lines = []
    lines.append("# D55 direction test (larger) - LTA/LTB + RSI/POC")
    lines.append("")
    lines.append(f"- M15: `{args.m15}` ({len(m15)} barras)")
    lines.append(f"- zonemaps: {len(args.zonemaps)} | touches evaluated: {len(all_rows)} (walk={WALK}, spread={SPREAD}, ATR=14)")
    lines.append("- Direction accuracy = symmetric first-touch (target=stop=k*ATR), no label. R metric = D37 p50 exit, SL-first, spread 0.20.")
    lines.append("- Causal: quadrant uses zone angle/side at touch; breakout uses close beyond line + RSI14>=/<50 + POC behind (lookback 200).")
    lines.append("")
    lines.append("## Overall")
    lines.append(to_md_table(overall, ["rule","entries","dir_n2","dir_acc2","dir_n3","dir_acc3","netR","meanR","winrate","pf"]))
    lines.append("")
    lines.append("## By month (combined)")
    lines.append(to_md_table([r for r in by_month if r["rule"]=="combined"], ["month","touches","entries","dir_n2","dir_acc2","netR","meanR","winrate","pf"]))
    lines.append("")
    lines.append("## By month (naive baseline)")
    lines.append(to_md_table([r for r in by_month if r["rule"]=="naive"], ["month","touches","entries","dir_n2","dir_acc2","netR","meanR","winrate","pf"]))
    lines.append("")
    lines.append("## By half (walk-forward style)")
    lines.append(to_md_table(by_half, ["half","rule","touches","entries","dir_n2","dir_acc2","netR","meanR","winrate","pf"]))
    lines.append("")
    lines.append("## By source (combined)")
    lines.append(to_md_table([r for r in by_source if r["rule"]=="combined"], ["source","touches","entries","dir_n2","dir_acc2","netR","meanR","winrate","pf"]))
    lines.append("")
    lines.append("## By kind (quadrant)")
    lines.append(to_md_table(agg(all_rows, "quadrant", "zone_kind"),
                             ["zone_kind","touches","entries","dir_n2","dir_acc2","netR","meanR","winrate","pf"]))
    lines.append("")
    lines.append("## By kind (combined)")
    lines.append(to_md_table(agg(all_rows, "combined", "zone_kind"),
                             ["zone_kind","touches","entries","dir_n2","dir_acc2","netR","meanR","winrate","pf"]))
    lines.append("")
    lines.append("## Sources")
    for s in per_source:
        lines.append(f"- {s['source']}: {s['touches']} touches (`{s['path']}`)")
    lines.append("")
    lines.append("## Notes")
    lines.append("- `naive` = buy when touch came from above else sell (directional baseline).")
    lines.append("- `quadrant` enters only preferred LTA/LTB quadrant (others skipped).")
    lines.append("- `breakout_filtered` enters only non-quadrant touches where breakout passes RSI+POC filter.")
    lines.append("- `combined` = quadrant else breakout_filtered (the D55 rule).")
    lines.append("- Guard de kind (2026-12-31): `zone_kind=horizontal` nunca recebe `quadrant` "
                 "(só diagonal usa `price_rising_at` com fallback de slope); "
                 "`zone_kind` está em cada linha do CSV.")
    lines.append("- Confirm promotion only if combined beats naive on netR and dir_acc across BOTH halves and most months; else keep as study (D55 caution).")

    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"report -> {out}")
    print(f"csv -> {out_csv}")
    # console summary
    for s in overall:
        print(f"{s['rule']}: entries={s['entries']} dir2={s['dir_acc2']:.2%} netR={s['netR']:.2f} pf={s['pf']:.2f}" if s['entries'] else f"{s['rule']}: entries=0")

if __name__ == "__main__":
    main()
