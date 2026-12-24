"""Charts por-trade do gate `wyckoff_accum` @ G3 — evidência visual do D51.

Padrão de referência: `magic/magicboom/new/backtest/` (HANDOFF-WYCKOFF-
VISIONMAP-20261223 §7). Dois subcomandos:

    python -m VisionMap.python.wyckoff_charts --dump     # ~4 min (1 precompute)
    python -m VisionMap.python.wyckoff_charts --render   # 169 PNGs + grades

`--dump` roda o MESMO harness do `sweep_gates` (spread 0.20, janela completa
33691 barras, zonemap default, exit hmin/p50, warmup 850) nas três configs —
pure (209), C0 `ma_cross,ltf` (168) e G3 `+wyckoff_accum` (flat 0.20 ·
tol 1.00 · minT 1 · range 1.5) — com UM único precompute do ctx Wyckoff
compartilhado, e grava em `VisionMap/output/wyckoff_charts_g3/`:

- `kept.csv` (161) / `blocked.csv` (6) / `cascade.csv` (1) / `new.csv` (1) /
  `pure.csv` (209) + `wyckoff_phases_g3.csv`;
- a tag sai da PRÓPRIA lógica do gate: `blocked` = trade do C0 cuja fase na
  entrada é ACCUMULATION (rejeitado por `wyckoff_accum`); `cascade` = sumiu
  do G3 mas a fase NÃO é ACCUM (efeito do `max_open=1`: o bloqueio libera a
  vaga e outro sinal entra no lugar); `new` = trade que só existe no G3.

`--render` desenha os 169 PNGs: candles M15, fundo = fase Wyckoff por barra,
linha da zona, caixa risco/recompensa, seta de entrada, SL/TP tracejados,
marca de saída, selos BLOCKED/CASCATA/NEW + grades (`trade_grid_P*`,
`blocked_grid`, `cascade_grid`).
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

OUT_DIR = _ROOT / "VisionMap" / "output" / "wyckoff_charts_g3"

SPREAD_DEFAULT = 0.20
G3_FLAT = 0.20
G3_TOL = 1.00
G3_MIN_TOUCHES = 1
G3_RANGE = 1.5
GATES_C0 = ("ma_cross", "ltf")
GATES_G3 = ("ma_cross", "ltf", "wyckoff_accum")
EXPECTED = {"pure": 209, "c0": 168, "g3": 162, "blocked": 6}
ACCUM_VALUE = "ACCUMULATION"
CSV_COLS = ["nnn", "tag", "entry_bar", "entry_time", "exit_bar", "exit_time",
            "direction", "entry", "sl", "tp", "exit_price", "r", "r_net",
            "reason", "zone_id", "level"]
PHASE_COLORS = {
    "ACCUMULATION": ("#ffb300", 0.32),
    "DISTRIBUTION": ("#e57373", 0.26),
    "MARKUP": ("#66bb6a", 0.16),
    "MARKDOWN": ("#42a5f5", 0.16),
    "DECLINE": ("#9e9e9e", 0.24),
}
BAR_DAYS = 15.0 / 1440.0
W_BEFORE = 20
W_AFTER = 8
COST_NOTE = "custos 0.20 (spread)"


def _key(t) -> tuple:
    return (int(t.entry_bar), str(t.zone_id), int(t.direction))


def _signal_levels(signals) -> dict[tuple, float]:
    return {_key(s): float(getattr(s, "level", 0.0) or 0.0) for s in signals}


def _rows(trades, levels: dict, tag: str, nnn_map: dict | None = None):
    rows = []
    for t in trades:
        k = _key(t)
        rows.append({
            "nnn": (nnn_map[k] if nnn_map else len(rows) + 1),
            "tag": tag,
            "entry_bar": int(t.entry_bar),
            "entry_time": str(t.entry_time),
            "exit_bar": int(t.exit_bar),
            "exit_time": str(t.exit_time),
            "direction": int(t.direction),
            "entry": float(t.entry),
            "sl": float(t.sl),
            "tp": float(t.tp),
            "exit_price": float(t.exit_price),
            "r": float(t.r),
            "r_net": float(t.r_net),
            "reason": str(t.reason),
            "zone_id": str(t.zone_id),
            "level": levels.get(k, 0.0),
        })
    return rows


def cmd_dump(args) -> int:
    import pandas as pd

    from VisionMap.python.backtest_compare import (
        MODE_B_HEUR,
        gen_mode_heuristic,
        simulate,
    )
    from VisionMap.python.feature_builder import FeatureBuilder
    from VisionMap.python.heur_gates import build_gate_contexts
    from VisionMap.python.market_data import atr as atr_series
    from VisionMap.python.zone_sources import build_source
    from VisionMap.python.zone_walker import _load_ohlcv

    t0 = time.time()
    m15 = _load_ohlcv(args.m15)
    h1 = _load_ohlcv(args.h1)
    m5 = _load_ohlcv(args.m5)
    print(f"M15: {len(m15)} barras {m15.index[0]} -> {m15.index[-1]}",
          file=sys.stderr)
    zp = args.zonemap if Path(args.zonemap).exists() else None
    source = build_source(zp, m15)
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, h1)
    cost = dict(spread=SPREAD_DEFAULT, commission_r=0.0)

    pure = gen_mode_heuristic(m15, source, atr, builder)
    pure_res = simulate(MODE_B_HEUR, pure, m15, **cost)
    print(f"pure: {len(pure_res.trades)} trades "
          f"({time.time() - t0:.0f}s)", file=sys.stderr)

    print("precompute G3 (1x, wyckoff ~5.5 min)...", file=sys.stderr)
    ctxs_g3 = build_gate_contexts(
        m15, atr, GATES_G3, builder=builder, m5=m5,
        wyckoff_min_touches=G3_MIN_TOUCHES,
        wyckoff_range_atr=G3_RANGE,
        wyckoff_flat_atr=G3_FLAT,
        wyckoff_tol_atr=G3_TOL)
    ctxs_c0 = {k: v for k, v in ctxs_g3.items() if k in GATES_C0}
    print(f"contextos prontos ({time.time() - t0:.0f}s)", file=sys.stderr)

    c0_sigs = gen_mode_heuristic(m15, source, atr, builder,
                                 gates=GATES_C0, gate_ctxs=ctxs_c0)
    c0_res = simulate(MODE_B_HEUR, c0_sigs, m15, **cost)
    g3_sigs = gen_mode_heuristic(m15, source, atr, builder,
                                 gates=GATES_G3, gate_ctxs=ctxs_g3)
    g3_res = simulate(MODE_B_HEUR, g3_sigs, m15, **cost)
    print(f"C0: {len(c0_res.trades)} | G3: {len(g3_res.trades)} "
          f"({time.time() - t0:.0f}s)", file=sys.stderr)

    counts = {"pure": len(pure_res.trades), "c0": len(c0_res.trades),
              "g3": len(g3_res.trades)}
    for name, want in EXPECTED.items():
        if name == "blocked":
            continue
        assert counts[name] == want, \
            f"{name}: {counts[name]} trades, esperado {want}"

    from VisionMap.python.heur_gates import apply_gates

    c0_rejected = [s for s in c0_sigs
                   if not apply_gates(("wyckoff_accum",), ctxs_g3,
                                      int(s.entry_bar), int(s.direction),
                                      None, float(s.level))]

    c0_keys = [_key(t) for t in c0_res.trades]
    g3_keys = [_key(t) for t in g3_res.trades]
    assert len(c0_keys) == len(set(c0_keys)), "chave duplicada no C0"
    assert len(g3_keys) == len(set(g3_keys)), "chave duplicada no G3"
    c0_set, g3_set = set(c0_keys), set(g3_keys)

    phases = ctxs_g3["_wyckoff"].phases
    phase_by_bar = {i: str(p) for i, p in enumerate(phases)}
    c0_levels = _signal_levels(c0_sigs)
    g3_levels = _signal_levels(g3_sigs)
    pure_levels = _signal_levels(pure)

    def _tag(t) -> str:
        if _key(t) in g3_set:
            return "kept"
        return ("blocked"
                if phase_by_bar.get(int(t.entry_bar)) == ACCUM_VALUE
                else "cascade")

    kept = [t for t in c0_res.trades if _tag(t) == "kept"]
    blocked = [t for t in c0_res.trades if _tag(t) == "blocked"]
    cascade = [t for t in c0_res.trades if _tag(t) == "cascade"]
    new = [t for t in g3_res.trades if _key(t) not in c0_set]
    assert len(kept) + len(blocked) + len(cascade) == len(c0_res.trades)

    nnn_map = {k: i for i, k in enumerate(c0_keys, start=1)}
    for i, t in enumerate(new, start=len(c0_keys) + 1):
        nnn_map[_key(t)] = i

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({
        "bar": range(len(phases)),
        "timestamp": [str(ts) for ts in m15.index],
        "phase": [str(p) for p in phases],
    }).to_csv(OUT_DIR / "wyckoff_phases_g3.csv", index=False)
    pd.DataFrame(_rows(kept, c0_levels, "kept", nnn_map)).to_csv(
        OUT_DIR / "kept.csv", index=False)
    pd.DataFrame(_rows(blocked, c0_levels, "blocked", nnn_map)).to_csv(
        OUT_DIR / "blocked.csv", index=False)
    pd.DataFrame(_rows(cascade, c0_levels, "cascade", nnn_map)).to_csv(
        OUT_DIR / "cascade.csv", index=False)
    pd.DataFrame(_rows(new, g3_levels, "new", nnn_map)).to_csv(
        OUT_DIR / "new.csv", index=False)
    pd.DataFrame(_rows(pure_res.trades, pure_levels, "pure")).to_csv(
        OUT_DIR / "pure.csv", index=False)

    acc = sum(1 for p in phases if str(p) == ACCUM_VALUE)
    assert len(blocked) == EXPECTED["blocked"], \
        f"blocked direto={len(blocked)}, esperado {EXPECTED['blocked']}"
    print(f"dump: kept={len(kept)} blocked={len(blocked)} "
          f"cascade={len(cascade)} new={len(new)} "
          f"pure={len(pure_res.trades)} | sinais C0 rejeitados pelo gate="
          f"{len(c0_rejected)}/{len(c0_sigs)} | fases ACCUM={acc}/"
          f"{len(phases)} | {OUT_DIR} ({time.time() - t0:.0f}s)",
          file=sys.stderr)
    for label, group in (("blocked", blocked), ("cascade", cascade)):
        print(f"{label}:", file=sys.stderr)
        for t in group:
            print(f"  nnn={nnn_map[_key(t)]} bar={t.entry_bar} "
                  f"{t.entry_time} {t.zone_id} fase="
                  f"{phase_by_bar.get(int(t.entry_bar), 'UNKNOWN')} "
                  f"R={t.r_net:+.2f}", file=sys.stderr)
    if new:
        print("new (so no G3, cascata do max_open=1):", file=sys.stderr)
        for t in new:
            print(f"  nnn={nnn_map[_key(t)]} bar={t.entry_bar} "
                  f"{t.entry_time} {t.zone_id} R={t.r_net:+.2f}",
                  file=sys.stderr)
    return 0


def _draw_candles(ax, idx, o, h, l, c, a, b, lw=0.7, body=220):
    import matplotlib.dates
    from matplotlib.patches import Rectangle

    for t in range(a, b + 1):
        x = matplotlib.dates.date2num(idx[t])
        col = "#26a69a" if c[t] >= o[t] else "#ef5350"
        ax.plot([x, x], [l[t], h[t]], color=col, linewidth=lw, zorder=2)
        ax.add_patch(Rectangle((x - body / 86400, min(o[t], c[t])),
                               2 * body / 86400,
                               max(abs(c[t] - o[t]), 0.01),
                               facecolor=col, edgecolor=col, zorder=3))


def _draw_phases(ax, idx, phase_by_bar, a, b):
    import matplotlib.dates

    run_start = a
    run_val = phase_by_bar.get(a)
    for t in range(a + 1, b + 2):
        val = phase_by_bar.get(t) if t <= b else None
        if val == run_val:
            continue
        if run_val in PHASE_COLORS:
            col, alpha = PHASE_COLORS[run_val]
            x0 = matplotlib.dates.date2num(idx[run_start]) - BAR_DAYS / 2
            x1 = matplotlib.dates.date2num(idx[min(t - 1, b)]) + BAR_DAYS / 2
            ax.axvspan(x0, x1, facecolor=col, alpha=alpha, zorder=0,
                       linewidth=0)
        run_start, run_val = t, val


def _xnum(idx, bar):
    import matplotlib.dates

    return matplotlib.dates.date2num(idx[bar])


def _draw_trade(ax, idx, o, h, l, c, phase_by_bar, r, detail=True):
    eb, xb = int(r["entry_bar"]), int(r["exit_bar"])
    a = max(0, eb - W_BEFORE)
    b = min(len(idx) - 1, xb + W_AFTER)
    _draw_phases(ax, idx, phase_by_bar, a, b)
    _draw_candles(ax, idx, o, h, l, c, a, b,
                  lw=0.7 if detail else 0.45, body=220 if detail else 170)

    level = float(r["level"] or 0.0)
    if level > 0:
        ax.plot([_xnum(idx, a), _xnum(idx, b)], [level, level],
                color="#7e57c2", linewidth=1.0, linestyle="-.",
                zorder=4, alpha=0.9)

    entry, sl, tp = float(r["entry"]), float(r["sl"]), float(r["tp"])
    x0, x1 = _xnum(idx, max(0, eb - 3)), _xnum(idx, min(len(idx) - 1, xb + 3))
    if abs(entry - sl) > 0:
        lo, hi = min(entry, sl), max(entry, sl)
        ax.add_patch(_rect(x0, x1, lo, hi, "#e53935", 0.14))
    if tp > 0 and abs(tp - entry) > 0:
        lo, hi = min(entry, tp), max(entry, tp)
        ax.add_patch(_rect(x0, x1, lo, hi, "#43a047", 0.12))

    ax.plot([x0, x1], [sl, sl], color="#e53935", linewidth=1.2,
            linestyle="--", zorder=5)
    if detail:
        ax.annotate(f"SL {sl:.2f}", (x1, sl), fontsize=7.5, color="#e53935",
                    va="center")
    if tp > 0:
        ax.plot([x0, x1], [tp, tp], color="#43a047", linewidth=1.2,
                linestyle="--", zorder=5)
        if detail:
            ax.annotate(f"TP {tp:.2f}", (x1, tp), fontsize=7.5,
                        color="#43a047", va="center")

    long_ = int(r["direction"]) > 0
    ax.scatter([_xnum(idx, eb)], [entry], marker="^" if long_ else "v",
               s=110 if detail else 45, color="#2962ff" if long_ else "#d500f0",
               zorder=6, edgecolors="white", linewidths=0.8)
    if detail:
        ax.annotate("ENTRADA", (_xnum(idx, eb), entry),
                    textcoords="offset points",
                    xytext=(0, 14 if long_ else -20), ha="center", fontsize=8,
                    color="#2962ff" if long_ else "#d500f0", fontweight="bold")

    ax.scatter([_xnum(idx, xb)], [float(r["exit_price"])], marker="X",
               s=90 if detail else 40, color="#212121", zorder=6,
               edgecolors="white", linewidths=0.8)
    if detail:
        ax.annotate(f"SAIDA R={float(r['r_net']):+.2f}",
                    (_xnum(idx, xb), float(r["exit_price"])),
                    textcoords="offset points", xytext=(0, -18), ha="center",
                    fontsize=8, fontweight="bold",
                    color="#2e7d32" if float(r["r_net"]) > 0 else "#c62828")

    ax.grid(True, alpha=0.25)
    ax.set_xlim(_xnum(idx, a) - 0.0007, _xnum(idx, b) + 0.0007)
    return a, b


def _rect(x0, x1, lo, hi, color, alpha):
    from matplotlib.patches import Rectangle

    return Rectangle((x0, lo), x1 - x0, hi - lo, facecolor=color,
                     edgecolor=color, alpha=alpha, zorder=1, linewidth=0)


def _fmt_time(entry_time: str) -> str:
    s = str(entry_time).replace("-", "").replace(":", "").replace(" ", "_")
    return s[:13]


def _fname(r) -> str:
    tag = str(r["tag"])
    dirn = "LONG" if int(r["direction"]) > 0 else "SHORT"
    return (f"trade_{int(r['nnn']):03d}_{_fmt_time(r['entry_time'])}_"
            f"{dirn}_{tag}_R{float(r['r_net']):+.2f}.png")


def _title(r, phase: str, tag: str) -> str:
    dirn = "LONG" if int(r["direction"]) > 0 else "SHORT"
    return (f"#{int(r['nnn']):03d} {str(r['entry_time'])[:16]} {dirn} "
            f"[{tag}] R={float(r['r_net']):+.2f} fase={phase}\n"
            f"zona {r['zone_id']} | saida {str(r['exit_time'])[:16]} "
            f"| {r['reason']} | {COST_NOTE}")


def cmd_render(args) -> int:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.dates
    import matplotlib.pyplot as plt
    import pandas as pd

    from VisionMap.python.zone_walker import _load_ohlcv

    t0 = time.time()
    m15 = _load_ohlcv(args.m15)
    idx = m15.index
    o = m15["open"].to_numpy(float)
    h = m15["high"].to_numpy(float)
    l = m15["low"].to_numpy(float)
    c = m15["close"].to_numpy(float)
    phases = pd.read_csv(OUT_DIR / "wyckoff_phases_g3.csv")
    phase_by_bar = dict(zip(phases["bar"].astype(int), phases["phase"]))
    frames = {name: pd.read_csv(OUT_DIR / f"{name}.csv")
              for name in ("kept", "blocked", "cascade", "new")
              if (OUT_DIR / f"{name}.csv").exists()}
    all_rows = (pd.concat(list(frames.values()), ignore_index=True)
                .sort_values("nnn").reset_index(drop=True))
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    seals = {"blocked": ("BLOCKED", "#c62828"),
             "cascade": ("CASCATA", "#ef6c00"),
             "new": ("NEW", "#6a1b9a")}
    for n, r in enumerate(all_rows.to_dict("records"), start=1):
        out = OUT_DIR / _fname(r)
        if out.exists() and not args.force:
            continue
        fig, ax = plt.subplots(figsize=(13, 6.2), dpi=110)
        eb = int(r["entry_bar"])
        phase = str(phase_by_bar.get(eb, "UNKNOWN"))
        _draw_trade(ax, idx, o, h, l, c, phase_by_bar, r)
        seal = seals.get(str(r["tag"]))
        if seal:
            ax.text(0.5, 0.90, seal[0], transform=ax.transAxes, fontsize=24,
                    color=seal[1], alpha=0.85, fontweight="bold", ha="center",
                    zorder=10)
        ax.set_title(_title(r, phase, str(r["tag"])), fontsize=10)
        ax.set_ylabel("USD")
        ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter(
            "%d %H:%M"))
        ax.tick_params(labelsize=7)
        fig.autofmt_xdate(rotation=90)
        fig.tight_layout()
        fig.savefig(out)
        plt.close(fig)
        if n % 25 == 0:
            print(f"...{n} PNGs", flush=True)
    print(f"{len(all_rows)} PNGs de trade em {OUT_DIR} "
          f"({time.time() - t0:.0f}s)", flush=True)

    _grid(all_rows, idx, o, h, l, c, phase_by_bar, "trade_grid",
          rows=5, cols=6, force=args.force,
          title="universo C0 + cascata (161 kept | 6 blocked | "
                "1 cascata | 1 new)")
    _grid(frames.get("blocked", all_rows.iloc[0:0]), idx, o, h, l, c,
          phase_by_bar, "blocked_grid", rows=2, cols=3, force=args.force,
          zoom=1.4, single=True,
          title="6 trades BLOQUEADOS pelo wyckoff_accum @ G3 "
                "(fase ACCUMULATION na entrada)")
    anom = pd.concat([frames.get("cascade", all_rows.iloc[0:0]),
                      frames.get("new", all_rows.iloc[0:0])],
                     ignore_index=True)
    if len(anom):
        _grid(anom, idx, o, h, l, c, phase_by_bar, "cascade_grid",
              rows=1, cols=len(anom), force=args.force, zoom=1.3,
              single=True,
              title="efeito cascata do max_open=1 (1 perdido + 1 ganho)")
    return 0


def _grid(frame, idx, o, h, l, c, phase_by_bar, stem, rows, cols, force,
          zoom=1.0, single=False, title=""):
    import matplotlib.dates
    import matplotlib.pyplot as plt
    import numpy as np

    per = rows * cols
    recs = frame.to_dict("records")
    pages = max(1, (len(recs) + per - 1) // per)
    for p in range(pages):
        chunk = recs[p * per:(p + 1) * per]
        out = OUT_DIR / (f"{stem}.png" if single
                         else f"{stem}_P{p + 1}.png")
        if out.exists() and not force:
            continue
        fig, axes = plt.subplots(rows, cols,
                                 figsize=(cols * 3.6 * zoom, rows * 2.6 * zoom),
                                 dpi=100)
        axes = np.atleast_1d(axes).ravel()
        for ax in axes:
            ax.axis("off")
        for ax, r in zip(axes, chunk):
            ax.axis("on")
            eb = int(r["entry_bar"])
            phase = str(phase_by_bar.get(eb, "UNKNOWN"))
            _draw_trade(ax, idx, o, h, l, c, phase_by_bar, r, detail=False)
            dirn = "L" if int(r["direction"]) > 0 else "S"
            lab = (f"#{int(r['nnn']):03d} {str(r['entry_time'])[:16]} "
                   f"{dirn} [{r['tag']}] R={float(r['r_net']):+.2f} "
                   f"{phase}")
            ax.set_title(lab, fontsize=7.5,
                         color="#c62828" if str(r["tag"]) in ("blocked",
                                                               "cascade")
                                else ("#2e7d32" if float(r["r_net"]) > 0
                                      else "#c62828"))
            ax.tick_params(labelsize=6)
            ax.xaxis.set_major_formatter(
                matplotlib.dates.DateFormatter("%d %H:%M"))
        fig.suptitle(f"{title} — pág. {p + 1}/{pages}", fontsize=11)
        fig.tight_layout(rect=(0, 0, 1, 0.96))
        fig.savefig(out)
        plt.close(fig)
        print(f"salvo: {out}", flush=True)


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        description="Charts por-trade do gate wyckoff_accum @ G3 (D51)")
    ap.add_argument("--dump", action="store_true",
                    help="roda o harness nas 3 configs e grava os CSVs")
    ap.add_argument("--render", action="store_true",
                    help="gera os 168 PNGs + grades a partir dos CSVs")
    ap.add_argument("--force", action="store_true",
                    help="re-renderiza mesmo se o PNG ja existir")
    ap.add_argument("--m15", default=str(_ROOT / "dataset" / "XAUUSD_M15.csv"))
    ap.add_argument("--h1", default=str(_ROOT / "dataset" / "XAUUSD_H1.csv"))
    ap.add_argument("--m5", default=str(_ROOT / "dataset" / "XAUUSD_M5.csv"))
    ap.add_argument("--zonemap", default=str(
        Path(__file__).resolve().parent / "zones" / "zonemap_ref.json"))
    args = ap.parse_args(argv)
    if not args.dump and not args.render:
        ap.error("escolha --dump e/ou --render")
    if args.dump:
        cmd_dump(args)
    if args.render:
        cmd_render(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
