import json, re
from pathlib import Path
from itertools import combinations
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
white = np.all(chart == 255, axis=2)
wrows = np.where(white.sum(axis=1) > 300)[0]
print("rows with >300 pure white px: min/max =", (int(wrows.min()), int(wrows.max())) if len(wrows) else None)
# group consecutive rows
groups = []
for y in wrows:
    if not groups or y > groups[-1][-1] + 1:
        groups.append([int(y)])
    else:
        groups[-1].append(int(y))
print("white row bands:", [(g[0], g[-1]) for g in groups if len(g) > 5])

y0, y1 = 95, 375
sub_white = white[y0:y1]
wcols = np.where(sub_white.sum(axis=0) > 50)[0]
cgroups = []
for x in wcols:
    if not cgroups or x > cgroups[-1][-1] + 1:
        cgroups.append([int(x)])
    else:
        cgroups[-1].append(int(x))
print("white col bands (>50 white px in y=95..375):", [(g[0], g[-1]) for g in cgroups if len(g) > 5])
x0, x1 = 58, 905
pw = x1 - x0

b, g, r = [chart[:, :, i].astype(int) for i in range(3)]
dark = (b + g + r) < 220

# Horizontal bands in pane: count dark pixels per row, group rows with >=0.7*pw dark
row_dark = dark[y0:y1, x0:x1].sum(axis=1)
hys = np.where(row_dark >= 0.65 * pw)[0] + y0
hgroups = []
for y in hys:
    if not hgroups or y > hgroups[-1][-1] + 2:
        hgroups.append([int(y)])
    else:
        hgroups[-1].append(int(y))
hbands = [(g[0], g[-1], float(np.mean(g)), int(row_dark[np.array(g)-y0].max())) for g in hgroups]
print("horizontal line bands in pane (start, end, center, max_dark):", hbands)

black_h = sorted([d["points"][0]["price"] for d in raw["drawings"] if d["tool"] == "LineToolHorzLine" and "0, 0, 0" in str(d.get("color"))], reverse=True)
print("black H prices:", [round(p,2) for p in black_h])

# RANSAC with centers of bands
centers = np.array([h[2] for h in hbands])
best = None
for i, j in combinations(range(len(centers)), 2):
    y_a, y_b = centers[i], centers[j]
    for i1 in range(len(black_h)):
        for i2 in range(i1+1, len(black_h)):
            p_a, p_b = black_h[i1], black_h[i2]
            m = (y_b - y_a) / (p_b - p_a)
            if m >= -0.01 or m <= -3.0:
                continue
            c = y_a - m * p_a
            preds = m * np.array(black_h) + c
            matched = 0
            errs = []
            for py in preds:
                if y0 - 5 <= py <= y1 + 5:
                    k = int(np.argmin(np.abs(centers - py)))
                    if abs(centers[k] - py) <= 2.5:
                        matched += 1
                        errs.append(abs(centers[k] - py))
            if matched >= 3:
                score = (matched, -max(errs))
                if best is None or score > best[0]:
                    best = (score, m, c, errs)
if best:
    score, m, c, errs = best
    print(f"BEST BLACK H FIT: matched={score[0]}, max_err_px={-score[1]:.2f}, y_tv = {m:.6f}*price + {c:.2f}")
    for p in black_h:
        py = m*p + c
        if y0-10 <= py <= y1+10:
            k = int(np.argmin(np.abs(centers - py)))
            print(f"  H {p:.2f} -> y={py:.2f} vs band {hbands[k][:2]} (err={centers[k]-py:+.2f}px)")
    print(f"visible price range: y={y0} -> {(y0-c)/m:.2f}, y={y1} -> {(y1-c)/m:.2f}")
else:
    m = c = None
    print("NO H FIT")

# Red pixels: find actual red line color by looking for pixels with R-G > 120
redmask = (r - g > 120) & (r - b > 100) & (r > 150)
redmask_pane = redmask.copy()
redmask_pane[:y0, :] = False
redmask_pane[y1:, :] = False
redmask_pane[:, :x0] = False
redmask_pane[:, x1:] = False
print("\nred mask (R-G>120) px in pane:", int(redmask_pane.sum()))
rc = redmask_pane[:, x0:x1].sum(axis=1)
print("top red rows:", sorted([(int(y+y0), int(rc[y])) for y in np.argsort(rc)[-10:]], key=lambda z:-z[1]))
cc = redmask_pane[y0:y1, :].sum(axis=0)
print("top red cols:", sorted([(int(x), int(cc[x])) for x in np.argsort(cc)[-10:]], key=lambda z:-z[1]))
# color values at top red col/row
if cc.max() > 20:
    xr = int(np.argmax(cc))
    ys_at_xr = np.where(redmask_pane[:, xr])[0]
    print(f"red vertical line candidate x={xr}, y span={ys_at_xr.min()}..{ys_at_xr.max()}, n_px={len(ys_at_xr)}, sample colors:", [chart[y, xr].tolist() for y in ys_at_xr[::max(1,len(ys_at_xr)//5)]])

# Check red V expected: find its exact time_utc from drawing with red color
red_vs = [d for d in raw["drawings"] if d["tool"] == "LineToolVertLine" and "242" in str(d.get("color"))]
red_hs = [d for d in raw["drawings"] if d["tool"] == "LineToolHorzLine" and "242" in str(d.get("color"))]
print("red V drawings:", [(d["id"], d["points"][0]["time_utc"]) for d in red_vs])
print("red H drawings:", [(d["id"], d["points"][0]["price"]) for d in red_hs])
if red_hs and m is not None:
    rp = red_hs[0]["points"][0]["price"]
    print(f"red H price {rp:.2f} -> predicted y_tv = {m*rp + c:.2f} (in pane? {y0 <= m*rp+c <= y1})")

# Vertical black lines in pane: column dark count over y0..y1 (lines drawn on top of candles? check)
col_dark = dark[y0:y1, x0:x1].sum(axis=0)
vxs = np.where(col_dark >= 0.75 * (y1 - y0))[0] + x0
vgroups = []
for x in vxs:
    if not vgroups or x > vgroups[-1][-1] + 2:
        vgroups.append([int(x)])
    else:
        vgroups[-1].append(int(x))
vcenters = [float(np.mean(g)) for g in vgroups]
print("\nfull-height black vertical bands in pane:", [(g[0], g[-1], round(float(np.mean(g)),1), int(col_dark[np.array(g)-x0].max())) for g in vgroups])

# Map all zm verticals pos -> their timestamps and see which should be in visible x range
print("\nAll V from zm (id, time, pos):")
v_list = []
for v in zm["verticals"]:
    pos = (v["pixel_x"] - 80.0)/pxb
    v_list.append((v["id"], v["time"], pos, v.get("color")))
for v in sorted(v_list, key=lambda z: z[2]):
    print(" ", v)

# Fit x_tv = s*pos + c using red V (known pos) + candidate black V centers by RANSAC on V times
v_sorted = sorted(v_list, key=lambda z: z[2])
# Expected x_tv must be increasing with pos (s > 0). Red V gives one anchor if we find its column.
# Try pairing red V column (top red col with largest vertical span) with each candidate vcenter
best_x = None
if cc.max() > 20:
    xr_col = float(np.mean(np.where(cc >= 0.5*cc.max())[0]))
    red_pos = [p for _id, t, p, col in v_list if col and "242" in str(col) or (col == "rgba(242, 54, 69, 1)")][0]
    # find pos of red V directly by matching color string
    red_pos = [(v["pixel_x"]-80.0)/pxb for v in zm["verticals"] if "242, 54, 69" in str(v.get("color"))][0]
    print(f"\nRed V x_tv={xr_col:.1f}, mapped pos={red_pos:.2f}")
    all_x_cands = vcenters + [xr_col]
    for xc in vcenters:
        for pos_i, (_id, _t, pi, _c) in enumerate(v_sorted):
            if abs(pi - red_pos) < 10: continue
            s = (xc - xr_col) / (pi - red_pos)
            if s <= 0.5 or s >= 20: continue  # M15 px per bar in TV H2: TV px per H2 bar ~ 2-5 -> M15 bar ~0.5-1.3 px!
            cc_fit = xr_col - s * red_pos
            matched = 0
            in_range = 0
            for _id, _t, pi, _c in v_sorted:
                pxp = s*pi + cc_fit
                if x0 <= pxp <= x1:
                    in_range += 1
                    if min(abs(pxp - vc) for vc in vcenters) <= 2.5:
                        matched += 1
            score = (matched, -abs(in_range - matched))
            if best_x is None or score > best_x[0]:
                best_x = (score, s, cc_fit, matched, in_range)
    if best_x:
        score, s, cc_fit, matched, in_range = best_x
        print(f"BEST X FIT (x_tv = s*pos_csv + c): matched={matched}, in_range_pred={in_range}, s={s:.5f} px/M15bar ({s*8:.3f} px/TV_H2bar), c={cc_fit:.2f}")
        for _id, t, pi, colr in v_sorted:
            pxp = s*pi + cc_fit
            if x0-20 <= pxp <= x1+20:
                nearest = min(vcenters, key=lambda vc: abs(vc-pxp)) if vcenters else None
                print(f"  V {_id} t={t[:16]} pos={pi:.1f} -> x_pred={pxp:.2f}, nearest_vband={nearest} (err_bars={(nearest-pxp)/s if nearest is not None else None})")
        # also compute TV bar ordinal u for V and compare with pos_csv residuals!
        t_arr = np.array([pd.Timestamp(bb["time_utc"]).timestamp() for bb in raw["bars"]])
        print("  Compare pos_csv mapping vs pure TV ordinal u_tv (linear in TV bars):")
        u_red = np.searchsorted(t_arr, pd.Timestamp([d["points"][0]["time_utc"] for d in red_vs][0]).timestamp())
        # linear fit pos_csv ~ alpha*u_tv+beta from V points that are exact in CSV? Let's compute residuals of pos_csv vs u_tv
        us, ps = [], []
        for _id, t, pi, _c in v_sorted:
            ts = pd.Timestamp(t[:19] + "Z")  # careful: t is already MT5 wall +1h with Z! Need original point time_utc from raw
        # use raw V points directly
        raw_vs = [(pd.Timestamp(d["points"][0]["time_utc"]).timestamp(), (v["pixel_x"]-80.0)/pxb) for d, v in zip(sorted([d for d in raw["drawings"] if d["tool"]=="LineToolVertLine"], key=lambda d: d["points"][0]["time_utc"]), v_sorted)]
