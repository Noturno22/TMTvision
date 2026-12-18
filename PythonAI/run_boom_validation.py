"""Walk-forward validation of the BOOM engine (WD-GANN governance).

Mirrors `run_validation.py` (AURUM) but:
- gates entries on the post-boom window and scores each verdict;
- runs the cycle scan on the 45-minute hypothesis;
- writes the technique scoreboard;
- if no real MT5 dataset is present, runs on synthetic data and marks the
  report as PENDENTE-DADOS (never fabricates results).

See `William/boom-alinhamento-wdgann.md` sections 5-7.
"""

import argparse
from pathlib import Path

import pandas as pd

from strategies.aurum.clock import default_clock_path, load_marks
from strategies.boom.clock import server_marks_from_clock, tuple_marks, in_postboom_window_until_next_mark
from strategies.boom.cycle_scan import scan_cycles
from strategies.boom.engine import run_boom, verdict_rows, write_verdicts, _confluence_signals, _sma9_21_side, MIN_RR
from backtesting.backtester import BacktestConfig, run_backtest
from backtesting.data_loader import load_mt5_csv, synthetic_ohlc
from backtesting.report import annual_table, compute_metrics
from backtesting.walk_forward import oos_chunks
from validation.scoreboard import score_rows, write_scores

APPROVE_PF = 1.3
APPROVE_SHARPE = 1.2
CHUNK_DAYS = 60
WARMUP_DAYS = 30
SYNTHETIC_BARS = 30000
M5_MINUTES = 5
MOMENTUM_WINDOW = 10

DATASET_FILES = {"H1": "XAUUSD_H1.csv", "M15": "XAUUSD_M15.csv", "M5": "XAUUSD_M5.csv"}


def _resample(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    g = df.resample(rule)
    out = g.agg({
        "open": "first", "high": "max", "low": "min",
        "close": "last", "volume": "sum",
    })
    return out.dropna(subset=["open", "high", "low", "close"])


def load_datasets(data_dir, synthetic_bars: int = SYNTHETIC_BARS):
    """Return (datasets, source). Source is 'REAL' or 'SYNTHETIC'."""
    data_dir = Path(data_dir)
    if all((data_dir / name).exists() for name in DATASET_FILES.values()):
        datasets = {key: load_mt5_csv(data_dir / name) for key, name in DATASET_FILES.items()}
        return datasets, "REAL"

    m5 = synthetic_ohlc(
        start="2024-01-01 00:00", bars=synthetic_bars, frequency="5min",
        trend=0.0, vol=0.0009, seed=11,
    )
    return {
        "M5": m5,
        "M15": _resample(m5, "15min"),
        "H1": _resample(m5, "60min"),
    }, "SYNTHETIC"


def run_chunks(h1, m15, m5, marks, chunk_days, warmup_days, ema_cross=False, confluence=False,
               min_confluence=1, min_sl_atr_mult=0.0, min_rr=MIN_RR,
               ob_mitigated=True, ma_touch=True, ma_cross=True, m1_hh=True):
    positions = []
    rows = []
    meta = []
    for warm, seg in oos_chunks(m5, chunk_days, warmup_days):
        if warm.empty:
            continue
        h1_w = h1[h1.index <= seg.index.max()]
        m15_w = m15[m15.index <= seg.index.max()]
        trades = run_boom(h1_w, m15_w, seg, marks, wait_min=5, ema_cross=ema_cross,
                          confluence=confluence, min_confluence=min_confluence,
                          min_sl_atr_mult=min_sl_atr_mult, min_rr=min_rr,
                          ob_mitigated=ob_mitigated, ma_touch=ma_touch, ma_cross=ma_cross,
                          m1_hh=m1_hh)
        cfg = BacktestConfig()
        result = run_backtest(seg, trades, cfg)
        positions.extend(result["positions"])
        rows.extend(verdict_rows(trades))
        metrics = compute_metrics(result["positions"], seg.index, cfg.initial_equity)
        meta.append({
            "oos_start": seg.index.min(),
            "oos_end": seg.index.max(),
            "n_trades": metrics["n_trades"],
            "pf": metrics["profit_factor"],
        })
    return positions, rows, meta


def replicate_confluence_signals(m5, m15, marks, wait_min=5):
    """Per M5 decision bar in the full-cycle post-boom window, emit the set of
    valid confluence signals and the SMA9/21 side. Cross-checks against the
    MQL5 logs (same bar -> same signal set, modulo closed-bar edge)."""
    out = []
    for i in range(len(m5)):
        open_t = m5.index[i]
        close_t = open_t + pd.Timedelta(minutes=M5_MINUTES)
        if not in_postboom_window_until_next_mark(close_t.to_pydatetime(), marks, wait_min):
            continue
        window = m5.iloc[max(0, i - MOMENTUM_WINDOW): i + 1]
        if window.shape[0] < 7:
            continue
        side = _sma9_21_side(m5["close"].iloc[max(0, i - 60): i + 1])
        signals = _confluence_signals(m15, close_t)
        out.append({
            "close": close_t,
            "side": side,
            "signals": ",".join(signals) if signals else "-",
            "n": len(signals),
        })
    return out


def validate(data_dir="dataset", chunk_days=CHUNK_DAYS, warmup_days=WARMUP_DAYS,
             synthetic_bars=SYNTHETIC_BARS,
             report_path="Backtests/Reports/boom-validation.md",
             scores_dir="Backtests/Reports",
             verdicts_path="Backtests/Data/verdicts.csv",
             confluence=False,
             min_confluence=1,
             min_sl_atr_mult=0.0,
             signals_path=None,
             min_rr: float = MIN_RR,
             ob_mitigated: bool = True,
             ma_touch: bool = True,
             ma_cross: bool = True,
             m1_hh: bool = True) -> dict:
    datasets, source = load_datasets(data_dir, synthetic_bars)
    marks = server_marks_from_clock(load_marks(default_clock_path()))

    positions, rows, chunks = run_chunks(
        datasets["H1"], datasets["M15"], datasets["M5"], marks, chunk_days, warmup_days,
        confluence=confluence, min_confluence=min_confluence, min_sl_atr_mult=min_sl_atr_mult,
        min_rr=min_rr, ob_mitigated=ob_mitigated, ma_touch=ma_touch, ma_cross=ma_cross,
        m1_hh=m1_hh,
    )
    cfg = BacktestConfig()
    metrics = compute_metrics(positions, datasets["M5"].index, cfg.initial_equity)
    cycle = scan_cycles(datasets["M5"])
    scores = score_rows(rows)

    if confluence and signals_path:
        sig = replicate_confluence_signals(datasets["M5"], datasets["M15"], marks)
        sigdf = pd.DataFrame(sig)
        sigdf["close"] = pd.to_datetime(sigdf["close"])
        Path(signals_path).parent.mkdir(parents=True, exist_ok=True)
        sigdf.to_csv(signals_path, index=False)
        print(f"Signals replicator: {len(sigdf)} bars written -> {signals_path}")

    write_verdicts(rows, verdicts_path)
    write_scores(scores, Path(scores_dir) / "technique_scores.json",
                 Path(scores_dir) / "technique_scores.csv")

    approve = metrics["profit_factor"] > APPROVE_PF and metrics["sharpe"] > APPROVE_SHARPE
    decision = "APPROVED" if approve else "REJECTED"

    report = Path(report_path)
    report.parent.mkdir(parents=True, exist_ok=True)
    data_note = ("REAL (MT5 export)" if source == "REAL"
                 else "SYNTHETIC — PENDENTE-DADOS (export Backtests/Data/XAUUSD_M5.csv from MT5)")
    body = [
        "# BOOM — Walk-Forward Validation (WD-GANN governance)",
        "",
        f"- **Verdict:** {decision}",
        f"- **Data:** {data_note}",
        f"- **Trades:** {metrics['n_trades']} | **Win rate:** {metrics['win_rate']:.3f}",
        f"- **Profit factor:** {metrics['profit_factor']:.3f} (aprovado > {APPROVE_PF})",
        f"- **Sharpe:** {metrics['sharpe']:.3f} (aprovado > {APPROVE_SHARPE})",
        f"- **Max drawdown:** {metrics['max_drawdown']:.3%}",
        f"- **Chunks (OOS contínuo):** {len(chunks)}",
        "",
        "## 45-min hypothesis (CLOCK.md)",
        f"- **Dominant periods (min):** {[round(p, 1) for p, _ in cycle.dominant_periods]}",
        f"- **Hypothesis energy ratio:** {cycle.hypothesis_energy_ratio:.2f}",
        f"- **Verdict:** {cycle.verdict}",
        "",
        "## technique_scores",
        "| technique | asset | timeframe | n | hit_rate | PF | sharpe |",
        "|---|---|---|---|---|---|---|",
    ]
    for s in scores:
        pf = "n/a" if s["profit_factor"] is None else f"{s['profit_factor']:.3f}"
        body.append(
            f"| {s['technique']} | {s['asset']} | {s['timeframe']} | {s['n']} "
            f"| {s['hit_rate']:.3f} | {pf} | {s['sharpe']:.3f} |"
        )
    body += ["", "| OOS início | OOS fim | trades | PF |", "|---|---|---|---|"]
    for c in chunks:
        pf = "n/a" if c["pf"] == float("inf") else f"{c['pf']:.3f}"
        body.append(f"| {c['oos_start'].date()} | {c['oos_end'].date()} | {c['n_trades']} | {pf} |")
    body += ["", "## Por ano"]
    for _, row in annual_table(positions).iterrows():
        body.append(f"- {int(row['year'])}: {row['pnl']:.2f}")
    report.write_text("\n".join(body) + "\n", encoding="utf-8")

    print(f"Verdict: {decision} | source={source} | PF={metrics['profit_factor']:.3f} "
          f"Sharpe={metrics['sharpe']:.3f} trades={metrics['n_trades']}")
    print(f"Cycle: {cycle.verdict} (ratio={cycle.hypothesis_energy_ratio:.2f})")
    print(f"Report: {report}")
    return {"decision": decision, "source": source, "metrics": metrics,
            "cycle": cycle, "scores": scores, "chunks": chunks}


def main() -> int:
    ap = argparse.ArgumentParser(description="Walk-forward validation of the BOOM Engine (XAUUSD)")
    ap.add_argument("--data-dir", default="dataset")
    ap.add_argument("--chunk-days", type=int, default=CHUNK_DAYS)
    ap.add_argument("--warmup-days", type=int, default=WARMUP_DAYS)
    ap.add_argument("--synthetic-bars", type=int, default=SYNTHETIC_BARS)
    ap.add_argument("--report", default="Backtests/Reports/boom-validation.md")
    ap.add_argument("--scores-dir", default="Backtests/Reports")
    ap.add_argument("--verdicts", default="Backtests/Data/verdicts.csv")
    ap.add_argument("--confluence", action="store_true",
                    help="run the confluence OR-gate path (sweep/poc/vol/ob)")
    ap.add_argument("--min-confluence", type=int, default=1,
                    help="minimum valid confluence signals required (EA default 2)")
    ap.add_argument("--min-sl-atr-mult", type=float, default=0.0,
                    help="minimum stop distance as a multiple of the ATR (EA default 1.0)")
    ap.add_argument("--min-rr", type=float, default=MIN_RR,
                    help="minimum reward/risk for an accepted trade (EA default 1.5)")
    ap.add_argument("--signals", default=None,
                    help="write per-bar confluence signals CSV for MQL5 cross-check")
    ap.add_argument("--no-ob-mitigated", action="store_true",
                    help="disable the OB-mitigated-and-side gate (EA InpBoomObMitigatedGate)")
    ap.add_argument("--no-ma-touch", action="store_true",
                    help="disable the SMA 50/210 touch trigger (EA InpBoomMaTouchGate)")
    ap.add_argument("--no-ma-cross", action="store_true",
                    help="disable the SMA21x9/21x3 cross trigger (EA InpBoomMaCrossGate)")
    ap.add_argument("--no-m1-hh", action="store_true",
                    help="disable the final M1 HH/LL structure gate (EA InpBoomM1HhGate)")
    args = ap.parse_args()

    result = validate(
        data_dir=args.data_dir, chunk_days=args.chunk_days, warmup_days=args.warmup_days,
        synthetic_bars=args.synthetic_bars, report_path=args.report,
        scores_dir=args.scores_dir, verdicts_path=args.verdicts,
        confluence=args.confluence, signals_path=args.signals,
        min_confluence=args.min_confluence, min_sl_atr_mult=args.min_sl_atr_mult,
        min_rr=args.min_rr,
        ob_mitigated=not args.no_ob_mitigated, ma_touch=not args.no_ma_touch,
        ma_cross=not args.no_ma_cross, m1_hh=not args.no_m1_hh,
    )
    return 0 if result["decision"] == "APPROVED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
