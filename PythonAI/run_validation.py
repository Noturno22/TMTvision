import argparse
from pathlib import Path

import pandas as pd

from strategies.aurum.clock import default_clock_path, load_marks
from strategies.aurum.engine import run_aurum
from backtesting.backtester import BacktestConfig, run_backtest
from backtesting.report import annual_table, compute_metrics
from backtesting.data_loader import load_mt5_csv
from backtesting.walk_forward import oos_chunks

APPROVE_PF = 1.3
APPROVE_SHARPE = 1.2
CHUNK_DAYS = 60
WARMUP_DAYS = 30


def load_datasets(data_dir: str) -> dict:
    data_dir = Path(data_dir)
    out = {}
    for name in ("XAUUSD_H1.csv", "XAUUSD_M15.csv", "XAUUSD_M5.csv"):
        p = data_dir / name
        if not p.exists():
            raise SystemExit(f"missing {p}; run build_dataset.py first")
        out[name.split("_")[1].split(".")[0]] = load_mt5_csv(p)
    return out


def run_month_chunks(h1, m15, m5, marks, chunk_days, warmup_days, aurum_kw=None, be_r=0.0):
    aurum_kw = aurum_kw or {}
    all_positions = []
    meta = []
    for warm, seg in oos_chunks(m5, chunk_days, warmup_days):
        if warm.empty:
            continue
        h1_w = h1[h1.index <= seg.index.max()]
        m15_w = m15[m15.index <= seg.index.max()]
        trades = run_aurum(h1_w, m15_w, seg, marks, tolerance_minutes=0, **aurum_kw)
        cfg = BacktestConfig(breakeven_at_r=be_r)
        result = run_backtest(seg, trades, cfg)
        all_positions.extend(result["positions"])
        metrics = compute_metrics(result["positions"], seg.index, cfg.initial_equity)
        meta.append({"oos_start": seg.index.min(), "oos_end": seg.index.max(), "n_trades": metrics["n_trades"], "pf": metrics["profit_factor"]})
    return all_positions, meta


V2_KW = {"sessions": [(21, 4)], "min_rr": 2.0}
V3_KW = {"sessions": [(22, 3)], "min_rr": 2.0, "min_gap_atr": 0.3}
V3_BE = 1.5


def main() -> int:
    ap = argparse.ArgumentParser(description="Walk-forward validation of AURUM Engine (XAUUSD)")
    ap.add_argument("--data-dir", default="dataset")
    ap.add_argument("--chunk-days", type=int, default=CHUNK_DAYS)
    ap.add_argument("--warmup-days", type=int, default=WARMUP_DAYS)
    ap.add_argument("--report", default="Backtests/Reports/aurum-validation.md")
    ap.add_argument("--v2", action="store_true", help="session 21-04 + min_rr 2.0")
    ap.add_argument("--v2-gap", action="store_true", help="v2 + FVG gap >= 0.3 ATR")
    ap.add_argument("--v3", action="store_true", help="session 22-03 + gap 0.3 + RR 2.0 + BE 1.5R")
    args = ap.parse_args()

    aurum_kw = {}
    be_r = 0.0
    label = "baseline"
    if args.v3:
        aurum_kw = dict(V3_KW)
        be_r = V3_BE
        label = "v3"
    elif args.v2_gap:
        aurum_kw = {**V2_KW, "min_gap_atr": 0.3}
        label = "v2-gap"
    elif args.v2:
        aurum_kw = dict(V2_KW)
        label = "v2"

    datasets = load_datasets(args.data_dir)
    marks = load_marks(default_clock_path())
    positions, chunks = run_month_chunks(
        datasets["H1"], datasets["M15"], datasets["M5"], marks, args.chunk_days, args.warmup_days, aurum_kw, be_r
    )
    metrics = compute_metrics(positions, datasets["M5"].index)
    decision = "APPROVED" if metrics["profit_factor"] > APPROVE_PF and metrics["sharpe"] > APPROVE_SHARPE else "REJECTED"

    report = Path(args.report)
    report.parent.mkdir(parents=True, exist_ok=True)
    body = [
        "# AURUM Engine — Walk-Forward Validation",
        "",
        f"- **Config:** {label}",
        f"- **Verdict:** {decision}",
        f"- **Trades:** {metrics['n_trades']} | **Win rate:** {metrics['win_rate']:.3f}",
        f"- **Profit factor:** {metrics['profit_factor']:.3f} (aprovado > {APPROVE_PF})",
        f"- **Sharpe:** {metrics['sharpe']:.3f} (aprovado > {APPROVE_SHARPE})",
        f"- **Max drawdown:** {metrics['max_drawdown']:.3%}",
        f"- **Chunks (OOS contínuo):** {len(chunks)}",
        "",
        "| OOS início | OOS fim | trades | PF |",
        "|---|---|---|---|",
    ]
    for c in chunks:
        body.append(f"| {c['oos_start'].date()} | {c['oos_end'].date()} | {c['n_trades']} | {c['pf']:.3f} |")
    body.append("")
    body.append("## Por ano")
    at = annual_table(positions)
    for _, r in at.iterrows():
        body.append(f"- {int(r['year'])}: {r['pnl']:.2f}")
    report.write_text("\n".join(body) + "\n", encoding="utf-8")
    print(f"Verdict: {decision} | PF={metrics['profit_factor']:.3f} Sharpe={metrics['sharpe']:.3f} trades={metrics['n_trades']}")
    print(f"Relatório: {report}")
    return 0 if decision == "APPROVED" else 1


if __name__ == "__main__":
    raise SystemExit(main())