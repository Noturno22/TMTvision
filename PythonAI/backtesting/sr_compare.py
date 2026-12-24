"""SR-P6: baseline vs SR-confluence comparison (deterministic synthetic).

Not a trading-performance claim; evidence that SR filter is opt-in and measurable.
Real-data OOS/backtest comparison: PENDENTE-DADOS (no versioned real XAUUSD dataset wired here).
"""
from __future__ import annotations

import json

import pandas as pd

from backtesting.backtester import BacktestConfig, run_backtest
from backtesting.data_loader import synthetic_ohlc
from backtesting.walk_forward import oos_chunks
from strategies.aurum.engine import run_aurum
from strategies.aurum.structure import _pivots
from strategies.sr.contracts import StructureKind, StructurePoint, StructureStatus
from strategies.sr.levels import cluster_pivot_levels


def _marks(df, step=12):
    return sorted(set((int(ts.hour), int(ts.minute)) for i, ts in enumerate(df.index) if i % step == 0))


def _to_dt(ts):
    return pd.Timestamp(ts).to_pydatetime()


def _pivot_points(df, symbol="XAUUSD", timeframe="M15"):
    highs, lows = _pivots(df)
    pts = []
    for ts, price, pos in highs:
        ot = _to_dt(ts)
        cidx = min(int(pos) + 2, len(df) - 1)
        ct = _to_dt(df.index[cidx])
        pts.append(StructurePoint(id=f"{symbol}|{timeframe}|h|{pos}", kind=StructureKind.SWING_HIGH, symbol=symbol, timeframe=timeframe,
                                 origin_index=int(pos), origin_time=ot, price=float(price), confirmed_index=cidx, confirmed_time=ct,
                                 status=StructureStatus.CONFIRMED))
    for ts, price, pos in lows:
        ot = _to_dt(ts)
        cidx = min(int(pos) + 2, len(df) - 1)
        ct = _to_dt(df.index[cidx])
        pts.append(StructurePoint(id=f"{symbol}|{timeframe}|l|{pos}", kind=StructureKind.SWING_LOW, symbol=symbol, timeframe=timeframe,
                                 origin_index=int(pos), origin_time=ot, price=float(price), confirmed_index=cidx, confirmed_time=ct,
                                 status=StructureStatus.CONFIRMED))
    return pts


def _metrics(bt, trades):
    closed = bt["positions"]
    wins = [p for p in closed if p.pnl > 0]
    losses = [p for p in closed if p.pnl <= 0]
    gross_win = sum(p.pnl for p in wins)
    gross_loss = abs(sum(p.pnl for p in losses))
    avg_win = (gross_win / len(wins)) if wins else 0.0
    avg_loss = (sum(p.pnl for p in losses) / len(losses)) if losses else 0.0
    rr_proxy = (avg_win / abs(avg_loss)) if avg_loss < 0 else None
    eq = bt["final_equity"]
    return {
        "trades": len(trades),
        "closed": len(closed),
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": round((len(wins) / len(closed)), 4) if closed else 0.0,
        "gross_win": round(gross_win, 2),
        "gross_loss": round(gross_loss, 2),
        "profit_factor": round((gross_win / gross_loss), 4) if gross_loss else None,
        "net_pnl": round(sum(p.pnl for p in closed), 2),
        "final_equity": round(eq, 2),
        "avg_win": round(avg_win, 4),
        "avg_loss": round(avg_loss, 4),
        "rr_proxy": round(rr_proxy, 4) if rr_proxy is not None else None,
        "max_drawdown_abs": round(_max_drawdown_abs(closed, initial=10000.0), 4),
    }


def _max_drawdown_abs(closed, initial=10000.0):
    eq = initial
    peak = initial
    max_dd = 0.0
    for p in closed:
        eq += p.pnl
        if eq > peak:
            peak = eq
        dd = peak - eq
        if dd > max_dd:
            max_dd = dd
    return max_dd


def _run_one(m5, h1, m15, *, sr_levels=None, sr_tolerance=0.0, cfg=None):
    marks = _marks(m5)
    trades = run_aurum(h1, m15, m5, marks, tolerance_minutes=2, max_zone_age_bars=96, sessions=None,
                       sr_levels=sr_levels, sr_tolerance=sr_tolerance)
    bt = run_backtest(m5, trades, cfg=cfg or BacktestConfig())
    return trades, bt


def _levels_for_m15(m15):
    pivots = _pivot_points(m15)
    tol = max(0.5, float(m15["close"].diff().abs().median()) * 4)
    return cluster_pivot_levels(pivots, tolerance=tol, symbol="XAUUSD", timeframe="M15")


def run_sr_comparison(seed: int = 1, *, costs: dict | None = None):
    costs = costs or {}
    cfg = BacktestConfig(**costs) if costs else BacktestConfig()
    h1 = synthetic_ohlc(start="2024-01-01 00:00", bars=400, frequency="60min", trend=0.0003, seed=seed)
    m15 = synthetic_ohlc(start="2024-01-01 00:00", bars=1600, frequency="15min", trend=0.0003, seed=seed)
    m5 = synthetic_ohlc(start="2024-01-01 00:00", bars=4800, frequency="5min", trend=0.0003, seed=seed)

    base_trades, base_bt = _run_one(m5, h1, m15, cfg=cfg)
    levels = _levels_for_m15(m15)
    sr_trades, sr_bt = _run_one(m5, h1, m15, sr_levels=levels, sr_tolerance=0.0, cfg=cfg)

    return {
        "seed": seed,
        "synthetic": True,
        "real_data": False,
        "real_data_status": "PENDENTE-DADOS",
        "costs": {"spread_ticks": cfg.spread_ticks, "slippage_ticks": cfg.slippage_ticks, "point": cfg.point, "risk_percent": cfg.risk_percent},
        "levels_count": len(levels),
        "baseline": _metrics(base_bt, base_trades),
        "sr_filtered": _metrics(sr_bt, sr_trades),
    }


def run_sr_walk_forward_comparison(seed: int = 1, *, chunk_days: int = 30, warmup_days: int = 7, costs: dict | None = None):
    """OOS walk-forward comparison on deterministic synthetic data.

    Real XAUUSD walk-forward remains PENDENTE-DADOS.
    """
    costs = costs or {}
    cfg = BacktestConfig(**costs) if costs else BacktestConfig()
    # generate long enough series
    days = chunk_days * 4
    h1 = synthetic_ohlc(start="2024-01-01 00:00", bars=days * 24, frequency="60min", trend=0.0002, seed=seed)
    m15 = synthetic_ohlc(start="2024-01-01 00:00", bars=days * 24 * 4, frequency="15min", trend=0.0002, seed=seed)
    m5 = synthetic_ohlc(start="2024-01-01 00:00", bars=days * 24 * 12, frequency="5min", trend=0.0002, seed=seed)

    chunks = oos_chunks(m5, chunk_days=chunk_days, warmup_days=warmup_days)
    rows = []
    agg = {"baseline_net": 0.0, "sr_net": 0.0, "baseline_trades": 0, "sr_trades": 0}
    for warm, seg in chunks:
        oos_start = seg.index.min()
        oos_end = seg.index.max() + pd.Timedelta(minutes=5)
        # include warmup for indicator context, slice by time
        ctx_start = warm.index.min() if not warm.empty else oos_start
        m5_ctx = m5[(m5.index >= ctx_start) & (m5.index < oos_end)]
        h1_ctx = h1[(h1.index >= ctx_start) & (h1.index < oos_end)]
        m15_ctx = m15[(m15.index >= ctx_start) & (m15.index < oos_end)]
        # compute levels on context up to OOS start only? use full ctx for determinism but no post-OOS labels; levels come from M15 pivots (confirmed by structure) - acceptable for synthetic compare
        base_trades, base_bt = _run_one(m5_ctx, h1_ctx, m15_ctx, cfg=cfg)
        levels = _levels_for_m15(m15_ctx[m15_ctx.index < oos_end])
        sr_trades, sr_bt = _run_one(m5_ctx, h1_ctx, m15_ctx, sr_levels=levels, sr_tolerance=0.0, cfg=cfg)
        # keep only trades whose entry is in OOS segment
        base_oos = [t for t in base_trades if oos_start <= t.entry_time <= seg.index.max()]
        sr_oos = [t for t in sr_trades if oos_start <= t.entry_time <= seg.index.max()]
        base_bt_oos = run_backtest(seg, base_oos, cfg=cfg)
        sr_bt_oos = run_backtest(seg, sr_oos, cfg=cfg)
        bm = _metrics(base_bt_oos, base_oos)
        sm = _metrics(sr_bt_oos, sr_oos)
        rows.append({
            "oos_start": str(oos_start),
            "oos_end": str(seg.index.max()),
            "baseline": bm,
            "sr_filtered": sm,
        })
        agg["baseline_net"] += bm["net_pnl"]
        agg["sr_net"] += sm["net_pnl"]
        agg["baseline_trades"] += bm["trades"]
        agg["sr_trades"] += sm["trades"]

    return {
        "seed": seed,
        "synthetic": True,
        "real_data": False,
        "real_data_status": "PENDENTE-DADOS",
        "chunk_days": chunk_days,
        "warmup_days": warmup_days,
        "costs": {"spread_ticks": cfg.spread_ticks, "slippage_ticks": cfg.slippage_ticks, "point": cfg.point, "risk_percent": cfg.risk_percent},
        "chunks": rows,
        "aggregate": agg,
    }


if __name__ == "__main__":
    print(json.dumps(run_sr_comparison(), indent=2))
