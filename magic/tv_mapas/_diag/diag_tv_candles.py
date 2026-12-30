import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import cv2

ws = Path(r"C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5")
sys.path.insert(0, str(ws / "VisionMap/python"))
import tv_drawings_to_zonemap as conv

root = ws / "magic/tv_mapas/teste_bigmap"
raw = json.loads((root / "tv_20261229_161603_teste_bigmap_drawings.json").read_text(encoding="utf-8"))
bars_csv, shift_min = conv._load_bars(None, symbol="XAUUSDm", mt5=True, mt5_count=50000)
chart = cv2.imread(str(root / "tv_20261229_161603_teste_bigmap_chart.png"))
gray = chart.astype(float).mean(axis=2)
H, W = gray.shape

# Price calibration from 4 H lines: y = m*price + c
m_y = -0.977449
c_y = 3843.43

# Price pill on axis (x=913..977): find rows with red background (r-g>100)
b, g, r = [chart[:, :, i].astype(int) for i in range(3)]
pill = (r-g > 100) & (r > 150)
pill_rows = np.where(pill[:, 915:975].sum(axis=1) > 15)[0]
print("price pill rows (x=915..975):", pill_rows.tolist(), "-> center:", float(np.mean(pill_rows)) if len(pill_rows) else None)
if len(pill_rows):
    yc = float(np.mean(pill_rows))
    p_pill = (yc - c_y) / m_y
    print(f"implied price at pill center using H calibration: {p_pill:.3f} (page.txt Sell=3573.514 Buy=3573.714)")

# Build H2 OHLC per TV bar k=0..299 from MT5 M15 in [t_tv + 60min, t_tv + 60min + 7200s)
t_arr = np.array([pd.Timestamp(bb["time_utc"]).timestamp() for bb in raw["bars"]], dtype=float)
m15_times = (bars_csv.index.view(np.int64) // 10**9).astype(np.float64)
# Note: bars_csv index is MT5 local clock (labelled naive UTC by pandas). We found t_tv+3600 matches MT5 timestamps with tz_offset_min=60.
# Verify offset sign from _align_tz_and_fit:
tv_tbl = conv._tv_bar_table(raw)
al = conv._align_tz_and_fit(tv_tbl, bars_csv.index)
print("tz_offset_min from _align_tz_and_fit:", al["tz_offset_min"], "alpha:", al["alpha"], "matched:", al["matched_bars"])
# Determine correct shift by testing both +60min and -60min H2 windows and seeing which gives non-empty matches for bar 299 (14:00Z today):
for sign in [+3600, -3600, 0]:
    t0 = t_arr[-1] + sign
    mask = (m15_times >= t0) & (m15_times < t0 + 7200)
    print(f"sign {sign:+d} -> bar299 window MT5 ts [{pd.Timestamp(t0, unit='s')}, ...): count={mask.sum()} rows; last 5 m15 index: {bars_csv.index[-5:].tolist()}")

# Use sign that gives matches: m15 index values are stored as naive timestamps. bars_csv.index[-1] is 2026-12-29 17:30 (MT5 server clock!).
# TV last bar time_utc is 2026-12-29T14:00Z. TV timeScale._points time is bar OPEN in UTC seconds -> bar 299 open = 14:00 UTC = 16:00 MT5 (if MT5=UTC+2)!
# Then MT5 index timestamps already include +2h vs UTC: so compare m15_times against t_arr (UTC epoch) + (MT5_clock - UTC)!
# Let's check actual bar positions: find where bars_csv has high volume today:
for i in range(-12, 0):
    ts = bars_csv.index[i]
    o,h,l,c = bars_csv.iloc[i][["open","high","low","close"]].tolist()
    print(f"  csv row {len(bars_csv)+i}: ts={ts} O={o} H={h} L={l} C={c}")

# TV bar 299 corresponds to UTC 14:00 -> local Brazil? meta said mt5_clock_shift_min=-60 and tz_offset_min=+60.
# In _align_tz_and_fit: let's read its source to be 100% sure what delta_sec it computed.
import inspect
print(inspect.getsource(conv._align_tz_and_fit))
