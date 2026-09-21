import pytest

from analytics.performance import profit_factor, sharpe_ratio, win_rate


def test_profit_factor():
    assert profit_factor([2.0, -1.0, 1.0]) == pytest.approx(3.0)
    assert profit_factor([1.0, 1.0]) == float("inf")
    assert profit_factor([-1.0, -2.0]) == 0.0
    assert profit_factor([]) == 0.0


def test_win_rate():
    assert win_rate(["hit", "hit", "miss", "na"]) == pytest.approx(2.0 / 3.0)
    assert win_rate([]) == 0.0
    assert win_rate(["na"]) == 0.0


def test_sharpe_ratio():
    assert sharpe_ratio([]) == 0.0
    assert sharpe_ratio([1.0]) == 0.0
    assert sharpe_ratio([1.0, 1.0]) == 0.0          # zero variance
    assert sharpe_ratio([2.0, 1.5, -1.0]) == pytest.approx(0.635, abs=0.001)
