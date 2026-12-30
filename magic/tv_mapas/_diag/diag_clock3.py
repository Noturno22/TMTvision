import json, sys
from pathlib import Path
import numpy as np
import pandas as pd

ws = Path(r"C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5")
sys.path.insert(0, str(ws))
from VisionMap.python import tv_drawings_to_zonemap as conv

raw = json.loads((ws / "magic/tv_mapas/teste_bigmap/tv_20261229_161603_teste_bigmap_drawings.json").read_text(encoding="utf-8"))
t_arr = np.array([pd.Timestamp(b["time_utc"]).value // 10**9 for b in raw["bars"]], dtype=np.int64)
print("Non-2h gaps in t_arr:")
for k in range(1, len(t_arr)):
    dh = (t_arr[k] - t_arr[k-1]) / 3600.0
    if dh != 2.0:
        print(f"  k={k-1}->{k}: {pd.Timestamp(t_arr[k-1], unit='s')} -> {pd.Timestamp(t_arr[k], unit='s')} ({dh:.0f}h)")
print("hours of day in t_arr:", sorted(set(pd.Timestamp(t).hour for t in t_arr)))
print("weekdays in t_arr:", pd.Series([pd.Timestamp(t).day_name() for t in t_arr]).value_counts().to_dict())

bars, shift_min = conv._load_bars(None, symbol="XAUUSDm", mt5=True, mt5_count=50000)
print("bars merged range:", bars.index[0], bars.index[-1], "n=", len(bars), "shift_min=", shift_min)
# check bars per day in Nov-Dec 2026
sub = bars.loc["2026-11-01":]
d = sub.groupby(sub.index.date).size()
print("bars/day distribution Nov-Dec:", d.value_counts().head(10).to_dict())
for h in range(24):
    c = sub[sub.index.hour == h].groupby(sub[sub.index.hour == h].index.date).size().reindex(d.index, fill_value=0)
    if c.mean() < 0.95:
        print(f"  hour {h:02d}: present in {(c>0).mean():.2%} of days")

csv_sec = bars.index.asi8 // 10**9
for dm in range(-180, 181, 15):
    cand = t_arr + dm * 60
    pos = np.minimum(np.searchsorted(csv_sec, cand), len(csv_sec)-1)
    m = int(np.count_nonzero(csv_sec[pos] == cand))
    if m >= 280:
        print(f"  delta_min={dm:+d}: matched={m}")

dm = 60
cand = t_arr + dm * 60
pos_r = np.searchsorted(csv_sec, cand, side="right") - 1
exact = csv_sec[pos_r] == cand
print("non-exact at +60min:", [(k, str(pd.Timestamp(cand[k], unit='s')), str(pd.Timestamp(csv_sec[pos_r[k]], unit='s'))) for k in range(len(cand)) if not exact[k]])
dp = np.diff(pos_r)
vals, cnts = np.unique(dp, return_counts=True)
print("bar index diffs dp at +60min:", dict(zip(vals.tolist(), cnts.tolist())))

# For gaps in t_arr, show dp too:
for k in range(1, len(t_arr)):
    dh = (t_arr[k] - t_arr[k-1]) / 3600.0
    if dh != 2.0:
        print(f"  gap {pd.Timestamp(t_arr[k-1], unit='s'):%Y-%m-%d %H:%M} -> {pd.Timestamp(t_arr[k], unit='s'):%Y-%m-%d %H:%M} ({dh:.0f}h): dpos_csv={pos_r[k]-pos_r[k-1]} M15 bars, matched_pair=({exact[k-1]},{exact[k]})")

# Also check bar position fractional values at +60min:
from VisionMap.python.touch_audit import _bar_position
p_vals = np.array([_bar_position(pd.Timestamp(c, unit='s'), bars.index) for c in cand])
nonint = [(k, round(float(p_vals[k] - pos_r[k]), 3)) for k in range(len(cand)) if abs(p_vals[k] - pos_r[k]) > 1e-9]
print("positions not integer (k, frac_part):", nonint[:20], "total:", len(nonint))

# Compare price of TV bar? We don't have TV bar OHLC, only time. But we CAN check MT5 H2 bars on true UTC clock:
# Since bars.index labels are in UTC (break 22:00-23:00 UTC?), check what hour is missing in bars:
missing_h = [h for h in range(24) if len(sub[sub.index.hour == h]) < 0.8 * len(d)]
print("missing hours in merged bars:", missing_h)
