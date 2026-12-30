import json, sys
from pathlib import Path
import numpy as np
import pandas as pd
from datetime import datetime

ws = Path(r"C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5")
sys.path.insert(0, str(ws))
sys.path.insert(0, str(ws / "VisionMap/python"))
from VisionMap.python.zone_walker import _fetch_mt5, _load_ohlcv

local = _load_ohlcv(str(ws / "dataset/XAUUSD_M15.csv"))
fresh = _fetch_mt5("XAUUSDm", 15, 10000)  # last ~3 months only, single MT5 session
print("NOW local naive:", datetime.now(), "UTC:", datetime.utcnow())
print("local range:", local.index[0], local.index[-1], len(local))
print("fresh raw range:", fresh.index[0], fresh.index[-1], len(fresh))
print("fresh last 10 index:", fresh.index[-10:].tolist())

def hour_profile(df, name):
    sub = df.loc["2026-11-01":"2026-12-19"]
    d = sub.groupby(sub.index.date).size()
    print(f"{name}: days={len(d)}, bars/day value_counts (top5)={d.value_counts().head(5).to_dict()}, weekdays mean={sub[sub.index.dayofweek<5].groupby(sub[sub.index.dayofweek<5].index.date).size().mean():.2f}")
    for h in range(24):
        frac = (sub.index.hour == h).sum() / max(1, len(d))
        if frac < 0.95:
            print(f"   hour {h:02d} present in {frac:.2%} of active days")
    # sample one Wednesday timestamps
    wed = sub.loc["2026-12-16":"2026-12-16"]
    print(f"   Wed 2026-12-16 first/last ts: {wed.index[0] if len(wed) else None} .. {wed.index[-1] if len(wed) else None} n={len(wed)}")

hour_profile(local, "LOCAL CSV")
hour_profile(fresh, "FRESH MT5 (fromtimestamp local)")

# align fresh to local via _align_mt5_clock (only shifts -16..16 * 15min)
from VisionMap.python.tv_drawings_to_zonemap import _align_mt5_clock, _align_tz_and_fit, _tv_bar_table
fresh_al, shift_min = _align_mt5_clock(fresh, local)
print("fresh aligned shift_min:", shift_min, "fresh_al range:", fresh_al.index[0], fresh_al.index[-1])
idx_overlap = fresh_al.index.intersection(local.index)
print("overlap count of fresh_al with local over", fresh_al.index[0], ":", len(idx_overlap))
# Compare close prices on overlap
close_err = (local.loc[idx_overlap, "close"] - fresh_al.loc[idx_overlap, "close"]).abs()
print("close abs diff on overlap: median=", close_err.median(), "p95=", close_err.quantile(0.95), "max=", close_err.max(), "pct_exact=", (close_err < 1e-6).mean())
# Also try shift -120, -180 without restriction to see price exact match:
for s_min in [-180, -120, -60, 0, 60]:
    sh = fresh.copy()
    sh.index = sh.index + pd.Timedelta(minutes=s_min)
    ov = sh.index.intersection(local.index)
    if len(ov) > 10:
        ce = (local.loc[ov, "close"] - sh.loc[ov, "close"]).abs()
        print(f"  shift {s_min:+d}min: overlap={len(ov)}, median_err={ce.median():.4f}, exact_frac={(ce<1e-6).mean():.3f}")
