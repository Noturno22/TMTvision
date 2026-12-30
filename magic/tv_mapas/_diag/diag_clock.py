import json, sys
from pathlib import Path
import numpy as np
import pandas as pd

ws = Path(r"C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5")
sys.path.insert(0, str(ws / "VisionMap/python"))
import tv_drawings_to_zonemap as conv
from VisionMap.python.zone_walker import _load_ohlcv

raw = json.loads((ws / "magic/tv_mapas/teste_bigmap/tv_20261229_161603_teste_bigmap_drawings.json").read_text(encoding="utf-8"))
t_arr = np.array([pd.Timestamp(b["time_utc"]).value // 10**9 for b in raw["bars"]], dtype=np.int64)
print("unique diffs of t_arr (hours):", np.unique(np.diff(t_arr), return_counts=True))

local = _load_ohlcv(str(ws / "dataset/XAUUSD_M15.csv"))
print("local CSV range:", local.index[0], local.index[-1], "len:", len(local))
# count M15 bars per weekday in local CSV and per hour-of-day
hrs = pd.Series(1, index=local.index[-50000:])
counts_by_hour = hrs.groupby(hrs.index.hour).sum() / local.index[-50000:].normalize().nunique()
print("avg bars per calendar day by hour (local CSV):")
for h in range(24):
    c = hrs[hrs.index.hour == h].groupby(hrs[hrs.index.hour == h].index.date).size()
    print(f"  hour {h:02d}: mean {c.mean():.2f}, values {sorted(c.unique().tolist())[:8]}")

fresh = conv._fetch_mt5("XAUUSDm", 15, 100000)
print("fresh raw MT5 range:", fresh.index[0], fresh.index[-1], "len:", len(fresh))
aligned, shift_min = conv._align_mt5_clock(fresh.copy(), local)
print("aligned fresh shift_min:", shift_min, "last 5 idx:", aligned.index[-5:].tolist())
bars = pd.concat([local, aligned]).sort_index()
bars = bars[~bars.index.duplicated(keep="last")]

for shift_h in [0, 1, 2, 3, -1]:
    cand = t_arr + shift_h * 3600
    pos = np.searchsorted(bars.index.asi8 // 10**9, cand)
    clipped = np.minimum(pos, len(bars)-1)
    m = np.count_nonzero((bars.index.asi8 // 10**9)[clipped] == cand)
    print(f"shift +{shift_h}h: matched={m}/{len(t_arr)}")

# At +1h: inspect diffs in bar index for consecutive TV bars
cand = t_arr + 3600
csv_sec = bars.index.asi8 // 10**9
pos_r = np.searchsorted(csv_sec, cand, side="right") - 1
exact = csv_sec[pos_r] == cand
print("non-exact at +1h:", [(k, str(pd.Timestamp(cand[k], unit='s')), str(pd.Timestamp(csv_sec[pos_r[k]], unit='s'))) for k in range(len(cand)) if not exact[k]])
dp = np.diff(pos_r)
print("diffs in bar index at +1h (value: count):")
vals, cnts = np.unique(dp, return_counts=True)
for v, c in zip(vals, cnts):
    print(f"  {v}: {c}")

# Print first 60 TV bars with matched CSV index and dp
for k in range(0, 70):
    tv_t = pd.Timestamp(t_arr[k], unit="s")
    m_t = pd.Timestamp(csv_sec[pos_r[k]], unit="s")
    print(f"  k={k:3d} TV_utc={tv_t:%Y-%m-%d %H:%M} (%a) | MT5(+1h label)={m_t:%Y-%m-%d %H:%M} | bar_idx={pos_r[k]} dp={dp[k-1] if k>0 else '-'}")
