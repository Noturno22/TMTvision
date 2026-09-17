import pandas as pd

from strategies.aurum.engine import Trade
from backtesting.backtester import BacktestConfig, run_backtest


def _m5_uptrend(bars=48):
    index = pd.date_range("2024-01-01 00:00", periods=bars, freq="5min")
    rows = []
    for k in range(bars):
        o = 100.0 + k * 0.05
        rows.append([o, o + 0.3, o - 0.3, o + 0.05, 100.0])
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=index)


def test_backtest_stop_loss_intrabar():
    m5 = _m5_uptrend()
    trades = [Trade(entry_time=pd.Timestamp("2024-01-01 00:35"), direction="long", entry_price=100.35, sl=100.1, tp=105.0, rr=2.5)]
    result = run_backtest(m5, trades)
    pos = result["positions"][0]
    assert len(result["positions"]) == 1
    assert pos.exit_price == 100.09  # sl - 1 tick slippage
    assert pos.pnl == -62.0


def test_backtest_market_close_at_end():
    m5 = _m5_uptrend()
    trades = [Trade(entry_time=pd.Timestamp("2024-01-01 00:35"), direction="long", entry_price=100.35, sl=95.0, tp=105.0, rr=2.5)]
    result = run_backtest(m5, trades)
    pos = result["positions"][0]
    assert pos.exit_price == 102.40  # last M5 close
    assert pos.pnl > 0