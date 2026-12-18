import sys

sys.path.insert(0, "PythonAI")

from pathlib import Path

import pandas as pd

from backtesting.data_loader import load_mt5_csv
from backtesting.backtester import run_backtest, BacktestConfig
from backtesting.walk_forward import oos_chunks
from strategies.aurum.clock import default_clock_path, load_marks
from strategies.aurum.engine import run_aurum

data = Path("dataset")
m5 = load_mt5_csv(data / "XAUUSD_M5.csv")
m15 = load_mt5_csv(data / "XAUUSD_M15.csv")
h1 = load_mt5_csv(data / "XAUUSD_H1.csv")
marks = load_marks(default_clock_path())

configs = {
    "baseline": {},
    "sess_AF": {"sessions": [(21, 4)]},
    "sess_AF_rr2": {"sessions": [(21, 4)], "min_rr": 2.0},
    "sess_AF_rr2_mom50": {"sessions": [(21, 4)], "min_rr": 2.0, "mom_ratio": 0.5},
    "sess_AF_rr2_mom40": {"sessions": [(21, 4)], "min_rr": 2.0, "mom_ratio": 0.4},
    "sess_AF_rr2_age24": {"sessions": [(21, 4)], "min_rr": 2.0, "max_zone_age_bars": 24},
    "sess_AF_rr2_gap": {"sessions": [(21, 4)], "min_rr": 2.0, "min_gap_atr": 0.3},
    "sess_notBC": {"sessions": [(12, 4)]},
    "sess_notBCD_rr2": {"sessions": [(16, 4)], "min_rr": 2.0},
    "sess_AF_rr2_tol5": {"sessions": [(21, 4)], "min_rr": 2.0, "tolerance_minutes": 5},
    "sess_AF_rr2_gap_mom50": {
        "sessions": [(21, 4)],
        "min_rr": 2.0,
        "min_gap_atr": 0.3,
        "mom_ratio": 0.5,
    },
    "sess_AF_rr25": {"sessions": [(21, 4)], "min_rr": 2.5},
}

results = []
for name, kw in configs.items():
    all_pos = []
    chunk_pnl = []
    for warm, seg in oos_chunks(m5, 60, 30):
        if warm.empty:
            continue
        h1_w = h1[h1.index <= seg.index.max()]
        m15_w = m15[m15.index <= seg.index.max()]
        trades = run_aurum(h1_w, m15_w, seg, marks, **kw)
        cfg = BacktestConfig()
        res = run_backtest(seg, trades, cfg)
        all_pos.extend(res["positions"])
        chunk_pnl.append(sum(p.pnl for p in res["positions"]))
    if not all_pos:
        results.append((name, 0, 0.0, 0.0, 0, 0.0))
        continue
    pnls = [p.pnl for p in all_pos]
    wr = sum(1 for x in pnls if x > 0) / len(pnls)
    pos_chunks = sum(1 for x in chunk_pnl if x > 0)
    results.append(
        (
            name,
            len(all_pos),
            round(wr, 3),
            round(sum(pnls), 1),
            pos_chunks,
            round(sum(chunk_pnl) / max(len(chunk_pnl), 1), 1),
        )
    )

header = "{:<24} {:>4} {:>5} {:>8} {:>4} {:>7}".format("config", "n", "wr", "pnl", "ch+", "avg/ch")
print(header)
for r in results:
    print("{:<24} {:>4} {:>5} {:>8} {:>4} {:>7}".format(*r))
