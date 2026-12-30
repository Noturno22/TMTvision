import json
from pathlib import Path
from collections import Counter
import numpy as np
import cv2
import pandas as pd

ws = Path(r"C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5")
root = ws / "magic/tv_mapas/teste_bigmap"
out = root / "zonemap" / "tv_20261229_161603_teste_bigmap"
raw = json.loads((root / "tv_20261229_161603_teste_bigmap_drawings.json").read_text(encoding="utf-8"))
zm = json.loads((out / "zonemap.json").read_text(encoding="utf-8"))
pxb = zm["time_scale"]["step_px"]

chart = cv2.imread(str(root / "tv_20261229_161603_teste_bigmap_chart.png"))
H, W = chart.shape[:2]
gray = chart.astype(float).mean(axis=2)
b, g, r = [chart[:, :, i].astype(int) for i in range(3)]

# Find candle colors (teal/green and red) in pane
print("candle-ish green (g-r>40) count:", int(((g-r>40)&(g>100)).sum()), "red (r-g>60) count:", int(((r-g>60)&(r>120)).sum()))
greens = chart[(g-r>40)&(g>100)]
reds = chart[(r-g>60)&(r>120)]
print("top green BGR:", Counter(map(tuple, greens.tolist())).most_common(5))
print("top red BGR:", Counter(map(tuple, reds.tolist())).most_common(5))

# Candles x positions via green/red pixels
candle_mask = ((g-r>40)&(g>100)) | ((r-g>60)&(r>120))
# restrict to pane y=90..380
cm = candle_mask[90:380, :]
col_c = cm.sum(axis=0)
xs_c = np.where(col_c > 0)[0]
print(f"candle-colored pixels x range: {xs_c.min() if len(xs_c) else None} .. {xs_c.max() if len(xs_c) else None}, n_cols={len(xs_c)}")
# group columns into candles (gap >= 2 empty columns separates candles, or find centers)
# print histogram of columns with high candle pixel count (bodies are taller than wicks)
body_cols = np.where(col_c >= 8)[0]
bodies = []
for x in body_cols:
    if not bodies or x > bodies[-1][-1] + 1:
        bodies.append([int(x)])
    else:
        bodies[-1].append(int(x))
print(f"detected candle bodies (col_c>=8): n={len(bodies)}")
centers = [float(np.mean(bb)) for bb in bodies]
if len(centers) > 2:
    d = np.diff(centers)
    print("body center diffs median/min/max:", np.median(d), d.min(), d.max(), "first 30 centers:", [round(c,1) for c in centers[:30]])
    print("last 20 centers:", [round(c,1) for c in centers[-20:]])

# Vertical black lines using gray < 210 and morphological close vertically
dk = (gray < 210).astype(np.uint8)
dk_closed = cv2.morphologyEx(dk, cv2.MORPH_CLOSE, np.ones((7,1), np.uint8))
y0v, y1v = 86, 383
col_vc = dk_closed[y0v:y1v, :].sum(axis=0)
vxs = np.where(col_vc >= 0.85 * (y1v - y0v))[0]
vg = []
for x in vxs:
    if not vg or x > vg[-1][-1] + 2:
        vg.append([int(x)])
    else:
        vg[-1].append(int(x))
vbands = [(g[0], g[-1], round(float(np.mean(g)), 1), int(col_vc[np.array(g)].max())) for g in vg]
print("\nvertical bands (closed, >=85% of y=86..383):", vbands)

# Red strict color near #f23645: print columns with R-G > 80 and G < 120 and B < 130, excluding candle mask locations?
# Check if red V color (63,72,235) or (69,54,242) appears anywhere with vertical run > 50
red_all = ((r-g) > 100) & ((r-b) > 80) & (r > 150)
red_closed = cv2.morphologyEx(red_all.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7,1), np.uint8))
rcol = red_closed[42:383, :].sum(axis=0)
rxs = np.where(rcol > 100)[0]
print("columns with >100 red pixels in y=42..383:", [(int(x), int(rcol[x])) for x in rxs])

# Raw bars index check
print("\nraw bars first 5 and around 2026-11-25:")
for bb in raw["bars"][:3]:
    print(" ", bb)
for bb in raw["bars"]:
    if bb["time_utc"].startswith("2026-11-25T14") or bb["time_utc"].startswith("2026-12-15T02") or bb["time_utc"].startswith("2026-12-29"):
        print(" ", bb)

# Check V point index vs bars index/time
for d in raw["drawings"]:
    if d["tool"] == "LineToolVertLine":
        p = d["points"][0]
        # find ordinal of p.time_utc in raw bars
        ts = pd.Timestamp(p["time_utc"]).timestamp()
        t_arr = [pd.Timestamp(x["time_utc"]).timestamp() for x in raw["bars"]]
        pos_t = np.searchsorted(t_arr, ts)
        print(f"V id={d['id']} color={d['color']} point.index={p['index']} point.time={p['time_utc']} pos_in_bars_time={pos_t} bars[pos]time={raw['bars'][pos_t]['time_utc'] if pos_t < len(t_arr) else 'OUT'} bars[pos].index={raw['bars'][pos_t]['index'] if pos_t < len(t_arr) else 'OUT'}")

# Compare V predicted TV x using two known full-height V columns:
# Assume V lines visible in pane correspond to a subset of V points. Use RANSAC x_tv = s*pos + c over ALL pairs of (pos, vband_center)
pxb_zm = pxb
zm_vs = []
for v in zm["verticals"]:
    pos = (v["pixel_x"] - 80.0) / pxb_zm
    # exclude future extrapolated V whose time clamped (time ends with 17:00:00Z and original point time > csv end)
    orig = [d["points"][0]["time_utc"] for d in raw["drawings"] if d["id"] == v["tv_id"]][0]
    if orig > "2026-12-29T15:30":
        continue
    zm_vs.append((v["id"], orig, pos, v.get("color")))
vb_c = [b[2] for b in vbands if b[2] > 58 and b[2] < 838]
print("\ncandidate in-pane vertical x centers (excluding toolbar):", vb_c)
best = None
for i1 in range(len(zm_vs)):
    for i2 in range(i1+1, len(zm_vs)):
        id1, t1, p1, _ = zm_vs[i1]
        id2, t2, p2, _ = zm_vs[i2]
        for xa in vb_c:
            for xb in vb_c:
                if xb <= xa: continue
                s = (xb - xa) / (p2 - p1)
                if s <= 0.05 or s >= 10: continue
                c = xa - s*p1
                matched = 0
                errs = []
                for _id, _t, pi, _col in zm_vs:
                    pxp = s*pi + c
                    if 55 <= pxp <= 845:
                        nearest = min(vb_c, key=lambda x: abs(x-pxp))
                        if abs(nearest - pxp) <= 3.0:
                            matched += 1
                            errs.append(abs(nearest-pxp))
                score = (matched, -max(errs) if errs else 0)
                if best is None or score > best[0]:
                    best = (score, s, c)
if best:
    score, s, c = best
    print(f"BEST X FIT against V lines: matched={score[0]}, max_err_px={-score[1]:.2f}, x_tv = {s:.5f}*pos_csv + {c:.2f} ({s*8:.4f} px per H2 bar)")
    for _id, t, pi, colr in zm_vs:
        pxp = s*pi + c
        if 0 <= pxp <= 982:
            nearest = min(vb_c, key=lambda x: abs(x-pxp)) if vb_c else None
            print(f"  {_id} t_utc={t} pos={pi:.1f} color={colr} -> x_tv_pred={pxp:.2f}, nearest_vband={nearest}, err_px={None if nearest is None else round(nearest-pxp,2)}")
