import json
from pathlib import Path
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
nonw = gray < 245

# Inspect columns 820..981: non-white pixel count per column in y=88..380 (pane area) and y=385..412 (time axis)
print("col profile x=830..981 (x: nonw_pane, nonw_timeaxis, mean_min):")
for x in range(830, 982):
    c1 = int(nonw[88:380, x].sum())
    c2 = int(nonw[385:412, x].sum())
    if c1 > 5 or c2 > 0:
        print(f"  x={x}: pane_nonw={c1:3d} axis_nonw={c2:2d}")

# Detect vertical lines with ANY linewidth (gray < 215 closed) in y=88..380, list all with >=150 px
dk = (gray < 215).astype(np.uint8)
dk_closed = cv2.morphologyEx(dk, cv2.MORPH_CLOSE, np.ones((9,1), np.uint8))
col_vc = dk_closed[88:380, :].sum(axis=0)
print("\nall columns with closed dark count >= 120 in y=88..380:")
for x in range(W):
    if col_vc[x] >= 120:
        print(f"  x={x}: {int(col_vc[x])}")

# Candle centers: candle wicks are vertical thin lines; find peaks in column non-white count excluding H line rows and V line columns
# H line rows (bands): [117], [179..182], [282..285], [337..340]
h_band_mask = np.ones(380, dtype=bool)
for a, b in [(117,117),(179,182),(282,285),(337,340)]:
    h_band_mask[max(0,a-1):min(380,b+2)] = False
pane_rows = np.arange(88, 380)
valid_rows = pane_rows[h_band_mask[88:380]]
# candle columns have dark pixels above/below H lines, but diagonal lines also contribute; use diagonal-insensitive metric:
# count dark pixels in column AND adjacent column (candles width >= 2-3 px -> both neighbors dark, diagonal also!)
# Instead use morphological opening with vertical kernel 12px to extract vertical wicks/bodies (diagonals shallow won't survive vertical opening of 12? A diagonal of slope 0.2 over 12px rises 2.4px -> with width 2 it survives partially; use kernel 25px!)
vopen = cv2.morphologyEx(dk, cv2.MORPH_OPEN, np.ones((25,1), np.uint8))
vopen[:88, :] = 0
vopen[380:, :] = 0
# remove full-height V lines (height > 250)
col_vo = vopen.sum(axis=0)
candle_cols = np.where((col_vo >= 15) & (col_vo < 240))[0]
# group into candle clusters separated by >=2 px gap? Let's find local maxima / clusters with gap >= 2
clusters = []
for x in candle_cols:
    if not clusters or x > clusters[-1][-1] + 2:
        clusters.append([int(x)])
    else:
        clusters[-1].append(int(x))
print(f"\ncandle vertical-segment clusters (height 15..240 after 25px open): n={len(clusters)}")
cents = [float(np.average(g, weights=col_vo[g])) for g in clusters]
if len(cents) > 3:
    print("first 20 centers:", [round(c,1) for c in cents[:20]])
    print("last 25 centers:", [round(c,1) for c in cents[-25:]])
    d = np.diff(cents)
    print("center diffs percentiles 10/25/50/75/90:", np.percentile(d, [10,25,50,75,90]).round(2).tolist())

# Now test hypothesis: x_tv of bar index k in raw['bars'] is linear in k? NO - timeScale skips non-trading gaps!
# We know V at index=186 (2026-12-15T02:00Z) and V at index=294 (2026-12-29T04:00Z) are candidates for x=344.5 and x=840.5 (or vice versa with other V's).
# Let's fit using x positions of V candidates and ALSO find which linear map bar_ordinal -> x_tv matches candle centers spacing!
# In TV, candles are equally spaced per bar ORDINAL in timeScale (TradingView time scale is index-based, breaks/weekends take 1 bar slot or 0 slot!)
# Check raw bars index vs ordinal: index is 0..299 contiguous (all indices present?).
idxs = [bb["index"] for bb in raw["bars"]]
print("\nraw bars indices contiguous 0..299?", idxs == list(range(300)))
# If TV x is linear in bar index (0..299), then V at index 186 and index 294 have dx = (294-186)*px_per_H2_bar.
# dx between x=344.5 and x=840.5 is 496 px -> px_per_H2_bar = 496/108 = 4.5926 px!
# Then bar index 299 (last bar) x = 840.5 + (299-294)*4.5926 = 863.46 px! Let's check if rightmost candle center is ~863.5!
px_per_h2 = 496.0 / 108.0
for k in [0, 26, 100, 186, 294, 299]:
    xt = 344.5 + (k - 186)*px_per_h2
    print(f"bar index {k:3d} -> predicted x_tv = {xt:.2f}")

# Check last candle cluster center vs predicted bar 299 x = 863.46!
if cents:
    print("last candle cluster center:", round(cents[-1], 2), "last 10:", [round(c,1) for c in cents[-10:]])

# Now compute mapped pos_csv for EVERY bar in raw['bars'] via the same logic as converter and compare with linear-in-index TV x!
# Load bars from converter's _load_bars to compute exact pos_csv
import sys
sys.path.insert(0, str(ws / "VisionMap/python"))
import tv_drawings_to_zonemap as conv
bars_csv, shift_min = conv._load_bars(None, symbol="XAUUSDm", mt5=True, mt5_count=50000)
print("reloaded bars_csv:", len(bars_csv), "shift_min:", shift_min, "range:", bars_csv.index[0], bars_csv.index[-1])
tv_tbl = conv._tv_bar_table(raw)
align = conv._align_tz_and_fit(tv_tbl, bars_csv.index)
print("align tz_offset_min:", align["tz_offset_min"], "matched:", align["matched_bars"], "alpha:", align["alpha"], "beta:", align["beta"], "max_resid:", align["max_resid_bars"])
# For each TV bar k=0..299, pos_csv mapped via _bar_position(t+60min):
pos_csv_arr = np.array([conv._bar_position(conv._ts_from_sec(t + align["delta_sec"]), bars_csv.index) for t in tv_tbl["t_arr"]])
u_ord = np.arange(len(pos_csv_arr), dtype=float)
# Fit pos_csv = a*k + b
aa, bb_fit = np.polyfit(u_ord, pos_csv_arr, 1)
resid = pos_csv_arr - (aa*u_ord + bb_fit)
print(f"pos_csv vs TV bar ordinal k fit: a={aa:.5f} (ideal 8.0), b={bb_fit:.2f}, max_resid={np.max(np.abs(resid)):.2f} M15 bars, rms={np.sqrt(np.mean(resid**2)):.2f}")
print("indices where |resid| > 2:", [(int(k), round(float(resid[k]),2)) for k in range(300) if abs(resid[k]) > 2][:30])

# Now predicted x_tv using our converter's mapped pos_csv vs linear-in-k TV x:
# If TV chart x is EXACTLY linear in k (timeScale index 0..299) and our pos_csv is NOT exactly linear in k (max_resid>2), then our pos_csv mapping has non-uniform bar spacing relative to TV!
# Measure x error in TV pixels: x_err = (pos_csv(k) - (aa*k+bb_fit)) * (s_px_per_M15)
s_px_m15 = px_per_h2 / aa  # approximate using 8 M15 per H2 -> px_per_h2 / (aa/8)? Wait: x_tv linear in k, our x is linear in pos_csv.
# Convert pos_csv(k) to x_tv using two anchors (k=186, k=294):
p186 = pos_csv_arr[186]
p294 = pos_csv_arr[294]
s_p = (840.5 - 344.5) / (p294 - p186)
print(f"\nIf we anchor on V186->x=344.5 and V294->x=840.5 using OUR pos_csv: dx_pos={p294-p186} M15 bars -> px_per_M15={s_p:.5f}, px_per_TV_bar(at k=186)={(px_per_h2):.4f}")
x_tv_from_pos = 344.5 + (pos_csv_arr - p186)*s_p
x_tv_linear_k = 344.5 + (np.arange(300) - 186)*px_per_h2
err_px = x_tv_from_pos - x_tv_linear_k
print(f"x error of our pos_csv mapping vs linear TV index x (in TV pixels): max_abs={np.max(np.abs(err_px)):.2f}px, rms={np.sqrt(np.mean(err_px**2)):.2f}px")
worst = np.argsort(np.abs(err_px))[::-1][:15]
print("worst bars (k, time_utc, err_px):", [(int(k), raw["bars"][int(k)]["time_utc"][:16], round(float(err_px[k]),2)) for k in worst])
