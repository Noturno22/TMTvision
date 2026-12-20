"""Testes de _leg_metrics (diag_leg_study) - extremos por lado buy/sell."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

_ROOT = Path(__file__).resolve().parents[3]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from VisionMap.python.diag_leg_study import _leg_metrics


def _arrays():
    # barra 0 = ancora (close 100); barras 1-2 = perna
    close = np.array([100.0, 104.0, 96.0])
    high = np.array([101.0, 106.0, 103.0])
    low = np.array([99.0, 97.0, 95.0])
    atr = np.array([1.0, 1.0, 1.0])
    return close, high, low, atr


def test_buy_uses_high_as_fav_and_low_as_adv():
    close, high, low, atr = _arrays()
    m = _leg_metrics(close, high, low, atr, 0, direction=1, horizon=2)
    assert m["mfe_atr"] == 6.0          # max(high) - close = 106 - 100
    assert m["mfe_bar"] == 1
    assert m["mae_atr"] == 5.0          # max(close - low) = 100 - 95
    assert m["mae_bar"] == 2
    assert m["ret_atr"] == -4.0         # 96 - 100


def test_sell_uses_low_as_fav_and_high_as_adv():
    close, high, low, atr = _arrays()
    m = _leg_metrics(close, high, low, atr, 0, direction=-1, horizon=2)
    # regressao: antes do fix fav usava high (daria -3) e adv usava low
    # (daria -5, sinal errado de MAE para venda)
    assert m["mfe_atr"] == 5.0          # max(close - low) = 100 - 95
    assert m["mae_atr"] == 6.0          # max(high - close) = 106 - 100
    assert m["ret_atr"] == 4.0          # -(96 - 100)


def test_none_direction_returns_nan():
    close, high, low, atr = _arrays()
    m = _leg_metrics(close, high, low, atr, 0, direction=0, horizon=2)
    assert np.isnan(m["mfe_atr"]) and np.isnan(m["mae_atr"])
