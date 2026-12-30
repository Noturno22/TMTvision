import json, sys
from pathlib import Path
import numpy as np
import pandas as pd

ws = Path(r"C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5")
sys.path.insert(0, str(ws))
from VisionMap.python import tv_drawings_to_zonemap as conv

root = ws / "magic/tv_mapas/teste_bigmap"
raw = json.loads((root / "tv_20261229_161603_teste_bigmap_drawings.json").read_text(encoding="utf-8"))
bars, shift_min = conv._load_bars(None, symbol="XAUUSDm", mt5=True, mt5_count=50000)
tv = conv._tv_bar_table(raw)
al = conv._align_tz_and_fit(tv, bars.index)
n = len(bars)

print("t_tv[0], t_tv[-1] UTC:", conv._ts_from_sec(tv["t_arr"][0]), conv._ts_from_sec(tv["t_arr"][-1]))
# Map visible window endpoints using exact bar positions:
p_vis0 = conv._point_pos({"time_utc": raw["bars"][0]["time_utc"]}, al, tv, bars.index)
p_vis1 = conv._point_pos({"time_utc": raw["bars"][-1]["time_utc"]}, al, tv, bars.index)
print(f"visible bars mapped pos: p_vis0={p_vis0} ({conv._pos_to_iso(bars.index, p_vis0)}), p_vis1={p_vis1} ({conv._pos_to_iso(bars.index, p_vis1)}), width={p_vis1-p_vis0:.1f} M15 bars")

# Local wall-time per M15 row near end:
sec_end = conv._index_epoch_sec(bars.index)
for j in range(n-2000, n-1):
    pass
slope_local = (bars.index[n-1] - bars.index[n-2001]).total_seconds() / 2000.0
print(f"local wall seconds per M15 row near end: {slope_local:.1f}s ({slope_local/60:.1f} min/row)")

for dr in raw["drawings"]:
    tstr = dr["tool"]
    if tstr in ("LineToolHorzLine",):
        continue
    info = []
    for p in dr["points"]:
        pos = conv._point_pos(p, al, tv, bars.index)
        t_utc = p.get("time_utc")
        # expected trading-time landing of pos via local wall slope from last bar (rough):
        if pos is not None and pos > n - 1:
            est_ts = bars.index[-1] + pd.Timedelta(seconds=(pos - (n - 1)) * slope_local)
            approx = est_ts.isoformat()[:16]
        elif pos is not None:
            approx = conv._pos_to_iso(bars.index, pos)[:16]
        else:
            approx = "None"
        info.append(f"t_utc={t_utc[:16] if t_utc else None} pr={p.get('price')} pos={pos:.1f} land={approx}")
    extra = {k: v for k, v in dr.items() if k not in ("tool", "points", "id", "color", "linewidth", "linestyle", "visible")}
    print(f"{tstr} id={dr['id']} ls={dr.get('linestyle')} lw={dr.get('linewidth')} col={dr.get('color')} extra={extra}")
    for s in info:
        print("   ", s)

# rect raw full object:
for dr in raw["drawings"]:
    if dr["tool"] == "LineToolRectangle":
        print("RECT full:", json.dumps(dr, ensure_ascii=False))
