import pandas as pd
from dataclasses import dataclass, field

M5_MINUTES = 5


def _round_tick(price: float, point: float) -> float:
    return round(price / point) * point


@dataclass
class Position:
    entry_time: pd.Timestamp
    direction: str
    entry_price: float
    sl: float
    tp: float
    size: float
    exit_time: pd.Timestamp | None = None
    exit_price: float | None = None
    pnl: float = 0.0


@dataclass
class BacktestConfig:
    spread_ticks: int = 5
    slippage_ticks: int = 1
    point: float = 0.01
    gold_oz: float = 100.0
    risk_percent: float = 0.005
    initial_equity: float = 10000.0
    breakeven_at_r: float = 0.0


def run_backtest(m5: pd.DataFrame, trades: list, cfg: BacktestConfig | None = None) -> dict:
    cfg = cfg or BacktestConfig()
    spread = cfg.spread_ticks * cfg.point
    slip = cfg.slippage_ticks * cfg.point
    equity = cfg.initial_equity
    open_pos = None
    closed = []
    tx_index = 0

    for bar_open, row in m5.iterrows():
        bar_close = bar_open + pd.Timedelta(minutes=M5_MINUTES)
        while tx_index < len(trades) and trades[tx_index].entry_time < bar_open:
            tx_index += 1
        if open_pos is None and tx_index < len(trades):
            tr = trades[tx_index]
            if bar_open <= tr.entry_time < bar_close:
                risk = abs(tr.entry_price - tr.sl)
                risk_dollars = equity * cfg.risk_percent
                size = risk_dollars / risk if risk > 0 else 0.0
                open_pos = Position(
                    entry_time=tr.entry_time,
                    direction=tr.direction,
                    entry_price=tr.entry_price,
                    sl=tr.sl,
                    tp=tr.tp,
                    size=size,
                )

        if open_pos is None:
            continue

        if cfg.breakeven_at_r > 0:
            risk = abs(open_pos.entry_price - open_pos.sl)
            if risk > 0:
                if open_pos.direction == "long":
                    be_level = open_pos.entry_price + cfg.breakeven_at_r * risk
                    if row["high"] >= be_level and open_pos.sl < open_pos.entry_price:
                        open_pos.sl = open_pos.entry_price
                else:
                    be_level = open_pos.entry_price - cfg.breakeven_at_r * risk
                    if row["low"] <= be_level and open_pos.sl > open_pos.entry_price:
                        open_pos.sl = open_pos.entry_price

        exit_price = None
        if open_pos.direction == "long":
            if row["low"] <= open_pos.sl:
                exit_price = _round_tick(open_pos.sl - slip, cfg.point)
            elif row["high"] >= open_pos.tp:
                exit_price = _round_tick(open_pos.tp, cfg.point)
        else:
            if row["high"] >= open_pos.sl:
                exit_price = _round_tick(open_pos.sl + slip, cfg.point)
            elif row["low"] <= open_pos.tp:
                exit_price = _round_tick(open_pos.tp, cfg.point)

        if exit_price is not None:
            raw_pnl = (exit_price - open_pos.entry_price) * open_pos.size if open_pos.direction == "long" else (open_pos.entry_price - exit_price) * open_pos.size
            raw_pnl -= open_pos.size * spread
            open_pos.exit_time = bar_close
            open_pos.exit_price = exit_price
            open_pos.pnl = round(raw_pnl, 2)
            equity += raw_pnl
            closed.append(open_pos)
            open_pos = None

    if open_pos is not None:
        last = m5.iloc[-1]
        last_close = _round_tick(float(last["close"]), cfg.point)
        raw_pnl = (last_close - open_pos.entry_price) * open_pos.size if open_pos.direction == "long" else (open_pos.entry_price - last_close) * open_pos.size
        raw_pnl -= open_pos.size * spread
        open_pos.exit_time = m5.index[-1]
        open_pos.exit_price = last_close
        open_pos.pnl = round(raw_pnl, 2)
        closed.append(open_pos)

    return {"positions": closed, "final_equity": equity}