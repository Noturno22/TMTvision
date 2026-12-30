import json, sys
from pathlib import Path
import numpy as np
import pandas as pd

ws = Path(r"C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5")
sys.path.insert(0, str(ws))
from VisionMap.python import tv_drawings_to_zonemap as conv
from VisionMap.python.touch_audit import _bar_position

raw = json.loads((ws / "magic/tv_mapas/teste_bigmap/tv_20261229_161603_teste_bigmap_drawings.json").read_text(encoding="utf-8"))
t_arr = np.array([conv._epoch_utc(b["time_utc"]) for b in raw["bars"]], dtype=np.int64)
print("t_arr hours of day (UTC):", sorted(set(pd.Timestamp(t, unit='s').hour for t in t_arr)))
print("t_arr weekdays:", pd.Series([pd.Timestamp(t, unit='s').day_name() for t in t_arr]).value_counts().to_dict())

bars, shift_min = conv._load_bars(None, symbol="XAUUSDm", mt5=True, mt5_count=50000)
csv_sec = conv._index_epoch_sec(bars.index)
print("bars index dtype unit:", bars.index.unit, "csv_sec[0], [-1]:", csv_sec[0], csv_sec[-1])

for dm in range(-120, 121, 15):
    cand = t_arr + dm * 60
    pos = np.minimum(np.searchsorted(csv_sec, cand), len(csv_sec)-1)
    m = int(np.count_nonzero(csv_sec[pos] == cand))
    if m >= 250:
        print(f"delta_min={dm:+d}: matched={m}/300")

al = conv._align_tz_and_fit(conv._tv_bar_table(raw), bars.index)
print("align chosen:", {k: al[k] for k in ("tz_offset_min", "matched_bars", "alpha", "beta", "max_resid_bars", "n_overlap_bars")})

cand = t_arr + int(al["delta_sec"])
pos_r = np.searchsorted(csv_sec, cand, side="right") - 1
exact = csv_sec[pos_r] == cand
nonex = [(k, str(pd.Timestamp(cand[k], unit='s')), str(pd.Timestamp(csv_sec[pos_r[k]], unit='s'))) for k in range(len(cand)) if not exact[k]]
print("non-exact at chosen delta:", nonex)

# Use _bar_position as converter does:
p_vals = np.array([_bar_position(pd.Timestamp(c, unit='s'), bars.index) for c in cand])
dp = np.diff(p_vals)
vals, cnts = np.unique(np.round(dp, 4), return_counts=True)
print("diffs of _bar_position (val: count):", dict(zip(vals.tolist(), cnts.tolist())))

# Print around k=38..55 (Thanksgiving + first weekend) and k=110..113:
for k in list(range(38, 55)) + [110,111,112,113]:
    tv_t = pd.Timestamp(t_arr[k], unit="s")
    bar_i = p_vals[k]
    j = int(np.floor(bar_i))
    m_t = bars.index[j]
    print(f"  k={k:3d} t_tv={tv_t:%a %Y-%m-%d %H:%M} -> pos={bar_i:.4f} bars.index[{j}]={m_t:%a %Y-%m-%d %H:%M} dp={dp[k-1] if k>0 else '-'}")
