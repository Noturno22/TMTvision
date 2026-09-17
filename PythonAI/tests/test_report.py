import pandas as pd
import pytest

from backtesting.report import annual_table, compute_metrics, max_drawdown


class _Pos:
    def __init__(self, pnl, exit_time):
        self.pnl = pnl
        self.exit_time = pd.Timestamp(exit_time)


def test_max_drawdown_numeric():
    eq = pd.Series([10000.0, 11500.0, 9000.0, 9800.0])
    assert max_drawdown(eq) == pytest.approx(-0.21739, abs=1e-3)


def test_compute_metrics_deterministic():
    events = [_Pos(1000, "2024-01-02"), _Pos(-400, "2024-01-03"), _Pos(600, "2024-01-04")]
    idx = pd.DatetimeIndex(["2024-01-02", "2024-01-03", "2024-01-04"])
    m = compute_metrics(events, idx, initial_equity=10000)
    assert m["n_trades"] == 3
    assert m["win_rate"] == pytest.approx(2 / 3)
    assert m["profit_factor"] == pytest.approx(4.0)
    assert m["sharpe"] > 0


def test_compute_metrics_empty():
    m = compute_metrics([], pd.DatetimeIndex([]))
    assert m["n_trades"] == 0


def test_annual_table():
    events = [_Pos(100, "2024-01-02"), _Pos(200, "2024-05-06"), _Pos(-50, "2025-01-31")]
    t = annual_table(events)
    row2024 = t[t["year"] == 2024]["pnl"].iloc[0]
    row2025 = t[t["year"] == 2025]["pnl"].iloc[0]
    assert row2024 == pytest.approx(300.0)
    assert row2025 == pytest.approx(-50.0)