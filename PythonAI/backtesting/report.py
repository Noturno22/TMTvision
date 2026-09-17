import numpy as np
import pandas as pd


def daily_returns(equity_index: pd.DatetimeIndex, pnl_events) -> pd.Series:
    events = pd.DataFrame(
        {"pnl": [e.pnl for e in pnl_events], "time": [e.exit_time for e in pnl_events]},
    )
    if events.empty:
        return pd.Series(dtype=float)
    daily = events.set_index("time")["pnl"].resample("D").sum()
    return daily.fillna(0.0)


def equity_curve(equity_index: pd.DatetimeIndex, pnl_events, initial: float = 10000.0) -> pd.Series:
    daily = daily_returns(equity_index, pnl_events)
    return daily.cumsum() + initial


def max_drawdown(equity: pd.Series) -> float:
    if equity.empty:
        return 0.0
    peak = equity.cummax()
    dd = (equity - peak) / peak.replace(0, np.nan)
    return float(dd.min())


def compute_metrics(pnl_events, equity_index: pd.DatetimeIndex | None = None, initial_equity: float = 10000.0) -> dict:
    pnls = [e.pnl for e in pnl_events]
    n = len(pnls)
    if n == 0:
        return {"n_trades": 0, "win_rate": 0.0, "profit_factor": 0.0, "sharpe": 0.0, "max_drawdown": 0.0}
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]
    gross_win = float(sum(wins))
    gross_loss = float(abs(sum(losses)))
    pf = gross_win / gross_loss if gross_loss > 0 else (float("inf") if gross_win > 0 else 0.0)
    win_rate = len(wins) / n
    if equity_index is None:
        equity_index = pd.DatetimeIndex([e.exit_time for e in pnl_events])
    daily = daily_returns(equity_index, pnl_events)
    if daily.std() == 0 or daily.mean() == 0:
        sharpe = 0.0
    else:
        sharpe = float(daily.mean() / daily.std() * np.sqrt(365))
    eq = equity_curve(equity_index, pnl_events, initial_equity)
    return {
        "n_trades": n,
        "win_rate": win_rate,
        "profit_factor": pf,
        "sharpe": sharpe,
        "max_drawdown": max_drawdown(eq),
    }


def annual_table(pnl_events) -> pd.DataFrame:
    events = pd.DataFrame(
        {"pnl": [e.pnl for e in pnl_events], "time": [e.exit_time for e in pnl_events]},
    )
    if events.empty:
        return pd.DataFrame(columns=["year", "pnl"])
    events["year"] = events["time"].dt.year
    return events.groupby("year")["pnl"].sum().reset_index()