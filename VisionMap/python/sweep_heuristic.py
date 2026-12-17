"""Sweep 2: A fiel (sem gate de confluência) + heurística com reação."""
import sys
import time
from pathlib import Path

ROOT = Path(r"C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5")
sys.path[:0] = [str(ROOT), str(ROOT / "PythonAI")]

import numpy as np
import pandas as pd

from VisionMap.python.market_data import atr as atr_series
from VisionMap.python.backtest_compare import (
    MODE_A, MODE_B_HEUR, _make_signal, _reaction, gen_mode_a, simulate,
)
from VisionMap.python.feature_builder import FeatureBuilder
from VisionMap.python.zone_sources import build_source
from VisionMap.python.zone_walker import DEFAULT_WARMUP, _load_ohlcv

MAX_DIST = 1.5

m15 = _load_ohlcv(str(ROOT / "dataset" / "XAUUSD_M15.csv"))
m15 = m15[m15.index >= "2025-12-15"]
h1 = _load_ohlcv(str(ROOT / "dataset" / "XAUUSD_H1.csv"))
source = build_source(str(ROOT / "VisionMap/python/zones/zonemap_ref.json"), m15)
atr = atr_series(m15, 14).to_numpy(float)
builder = FeatureBuilder(m15, h1)
n = len(m15)
closes = builder.close
opens = m15["open"].to_numpy(float)
highs = m15["high"].to_numpy(float)
lows = m15["low"].to_numpy(float)

t0 = time.perf_counter()
cands: dict[int, list] = {}
for i in range(DEFAULT_WARMUP, n):
    atr_i = float(atr[i])
    if not (atr_i > 0):
        continue
    zones = source.zones_at(i)
    if not zones:
        continue
    lines = [z.price_at(i) for z in zones]
    close = float(closes[i])
    tol = 0.25 * atr_i
    lst = []
    for z, lv in zip(zones, lines):
        d = (close - lv) / atr_i
        if abs(d) > MAX_DIST:
            continue
        st = builder.touch_stats(i, z, tol)
        lst.append((d, lv, z, st["touch_count_50"], st["bars_since_touch"]))
    if lst:
        cands[i] = lst
print(f"precalc {time.perf_counter()-t0:.0f}s", file=sys.stderr)


def brief(r):
    return (f"trades={r.n_trades:5d} WR={r.win_rate:6.1%} PF={r.profit_factor:5.2f} "
            f"totalR={r.total_r:8.2f} exp={r.expectancy_r:5.2f} DD={r.max_drawdown_r:7.2f}")


#-- A fiel: sem gate de confluência (GannEngine só pontua, não veta) ---------
for mc in (0, 1, 2):
    sigs = gen_mode_a(m15, source, atr, min_confluence=mc)
    r = simulate(MODE_A, sigs, m15)
    print(f"A conf>={mc}   {brief(r)}")

#-- heurística com confirmação de reação (causal) ----------------------------
def gen_heur_react(dist_max, bs_max, bias_mode):
    sigs = []
    for i, lst in cands.items():
        atr_i = float(atr[i])
        bias = int(builder.h1_bias[i])
        close = float(closes[i])
        tol = 0.25 * atr_i
        o, h, l, c = float(opens[i]), float(highs[i]), float(lows[i]), close
        lines = [z.price_at(i) for z in source.zones_at(i)]

        def ok_bias(d):
            if bias_mode == "none":
                return True
            if bias_mode == "align":
                return bias >= 0 if d > 0 else bias <= 0
            return bias == d

        below = [x for x in lst if 0 < x[0] <= dist_max and x[3] >= 1
                 and x[4] <= bs_max]
        above = [x for x in lst if 0 < -x[0] <= dist_max and x[3] >= 1
                 and x[4] <= bs_max]
        sig = None
        if below:
            x = max(below, key=lambda t: t[0])
            if ok_bias(+1) and _reaction(o, h, l, c, x[1], +1, tol):
                sig = _make_signal(i, +1, x[1], close, atr_i, lines, x[2].id)
        if sig is None and above:
            x = min(above, key=lambda t: t[0])
            if ok_bias(-1) and _reaction(o, h, l, c, x[1], -1, tol):
                sig = _make_signal(i, -1, x[1], close, atr_i, lines, x[2].id)
        if sig is not None:
            sigs.append(sig)
    return sigs


for name, dm, bs, bias in [
    ("R1 d1.0 bs12 none", 1.0, 12, "none"),
    ("R2 d1.0 bs12 align", 1.0, 12, "align"),
    ("R3 d1.5 bs20 none", 1.5, 20, "none"),
    ("R4 d1.5 bs20 align", 1.5, 20, "align"),
    ("R5 d1.0 bs8 strict", 1.0, 8, "strict"),
    ("R6 d0.75 bs8 align", 0.75, 8, "align"),
]:
    sigs = gen_heur_react(dm, bs, bias)
    r = simulate(MODE_B_HEUR, sigs, m15)
    print(f"{name:20s} {brief(r)}")
print(f"total {time.perf_counter()-t0:.0f}s", file=sys.stderr)
