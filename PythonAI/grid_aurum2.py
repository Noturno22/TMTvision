import sys

sys.path.insert(0, "PythonAI")

from pathlib import Path

from backtesting.data_loader import load_mt5_csv
from backtesting.backtester import run_backtest, BacktestConfig
from backtesting.report import compute_metrics
from backtesting.walk_forward import oos_chunks
from strategies.aurum.clock import default_clock_path, load_marks
from strategies.aurum.engine import run_aurum

data = Path("dataset")
m5 = load_mt5_csv(data / "XAUUSD_M5.csv")
m15 = load_mt5_csv(data / "XAUUSD_M15.csv")
h1 = load_mt5_csv(data / "XAUUSD_H1.csv")
marks = load_marks(default_clock_path())

GAP = {"min_gap_atr": 0.3}
RR2 = {"min_rr": 2.0}

configs = {
    "v2gap": {**RR2, **GAP, "sessions": [(21, 4)]},
    "sess_00_03": {**RR2, **GAP, "sessions": [(0, 3)]},
    "sess_00_04": {**RR2, **GAP, "sessions": [(0, 4)]},
    "sess_22_03": {**RR2, **GAP, "sessions": [(22, 3)]},
    "sess_21_03": {**RR2, **GAP, "sessions": [(21, 3)]},
    "sess_00_03_gap40": {**RR2, "min_gap_atr": 0.4, "sessions": [(0, 4)]},
    "sess_00_03_mom50": {**RR2, **GAP, "mom_ratio": 0.5, "sessions": [(0, 4)]},
    "sess_00_03_age24": {**RR2, **GAP, "max_zone_age_bars": 24, "sessions": [(0, 4)]},
    "sess_00_03_rr25": {"min_rr": 2.5, **GAP, "sessions": [(0, 4)]},
    "sess_00_03_rr30": {"min_rr": 3.0, **GAP, "sessions": [(0, 4)]},
    "sess_00_03_gap50": {**RR2, "min_gap_atr": 0.5, "sessions": [(0, 4)]},
    "sess_00_03_tol5": {**RR2, **GAP, "tolerance_minutes": 5, "sessions": [(0, 4)]},
}

print("{:<24} {:>4} {:>5} {:>8} {:>6} {:>7} {:>7}".format("config", "n", "wr", "pnl", "PF", "Sharpe", "ch+"))
for name, kw in configs.items():
    pos_all = []
    chunk_pnl = []
    for warm, seg in oos_chunks(m5, 60, 30):
        if warm.empty:
            continue
        h1_w = h1[h1.index <= seg.index.max()]
        m15_w = m15[m15.index <= seg.index.max()]
        trades = run_aurum(h1_w, m15_w, seg, marks, **kw)
        res = run_backtest(seg, trades, BacktestConfig())
        pos_all.extend(res["positions"])
        chunk_pnl.append(sum(p.pnl for p in res["positions"]))
    if not pos_all:
        print("{:<24} {:>4}".format(name, 0))
        continue
    m = compute_metrics(pos_all, m5.index, 10000.0)
    pos_chunks = sum(1 for x in chunk_pnl if x > 0)
    print(
        "{:<24} {:>4} {:>5} {:>8} {:>6} {:>7} {:>7}".format(
            name,
            m["n_trades"],
            round(m["win_rate"], 3),
            round(sum(p.pnl for p in pos_all), 1),
            round(m["profit_factor"], 3),
            round(m["sharpe"], 3),
            f"{pos_chunks}/9",
        )
    )
