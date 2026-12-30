"""Testes do gate D55 causal (AND sobre R1) — protocolo D24."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

_ROOT = Path(__file__).resolve().parents[3]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from VisionMap.python.backtest_compare import MODE_B_HEUR, Signal, simulate
from VisionMap.python.d55_causal_gate import (
    D55GateCtx,
    d24_criteria,
    d55_decision,
    d55_gate_at,
    filter_gate,
    metrics_from_trades,
    poc_at,
    price_rising_at,
)
from VisionMap.python.zone_sources import ZoneMapSource


class _Zone:
    def __init__(self, zid="z1", angle_deg=-45.0, price=100.0):
        self.id = zid
        self.kind = "diagonal"
        self.source = "test"
        self.angle_deg = angle_deg
        self._price = price

    def price_at(self, i):
        return self._price


class _Source:
    def __init__(self, zone):
        self._zone = zone

    def zones_at(self, i):
        return [self._zone] if i >= 0 else []


def _m15(n=260, base=100.0, drift=0.02, vol=10.0):
    idx = pd.date_range("2026-01-01", periods=n, freq="15min")
    close = np.array(
        [base + drift * k + (0.15 if k % 2 else -0.10) for k in range(n)],
        dtype=float)
    high = close + 1.0
    low = close - 1.0
    opn = close - 0.2
    return pd.DataFrame(
        {"open": opn, "high": high, "low": low, "close": close,
         "volume": np.full(n, vol, dtype=float)}, index=idx)


def test_quadrant_rule_lta_ltb():
    ctx = D55GateCtx(_m15())
    i = 220
    rising = _Zone(angle_deg=-30.0)
    falling = _Zone(angle_deg=30.0)
    # LTA + vindo de cima (direction=+1) => buy
    assert d55_decision(ctx, i, +1, 100.0, rising).quadrant == "buy"
    # LTB + vindo de baixo (direction=-1) => sell
    assert d55_decision(ctx, i, -1, 100.0, falling).quadrant == "sell"
    # fora do quadrante => sem entrada direta
    assert d55_decision(ctx, i, -1, 100.0, rising).quadrant is None
    assert d55_decision(ctx, i, +1, 100.0, falling).quadrant is None


def test_breakout_requires_rsi_and_poc():
    ctx = D55GateCtx(_m15())
    i = 220
    falling = _Zone(angle_deg=30.0)  # fora do quadrante p/ buy
    c = float(ctx.close[i])
    # breakout buy exige close > level: level=c-5, rsi>=50 e poc<c
    dec = d55_decision(ctx, i, +1, c - 5.0, falling)
    assert dec.breakout == "buy"
    assert dec.quadrant is None
    assert dec.rsi_ok is True
    assert dec.poc_ok is True
    assert dec.breakout_filtered == "buy"
    assert dec.direction == "buy"
    # se close <= level não há breakout buy
    dec2 = d55_decision(ctx, i, +1, c + 5.0, falling)
    assert dec2.breakout == "sell"
    assert dec2.breakout_filtered is None


def test_gate_and_never_flips_side_and_subset():
    m15 = _m15()
    ctx = D55GateCtx(m15)
    src = _Source(_Zone(angle_deg=-30.0))
    sigs = [
        Signal(entry_bar=220, direction=+1, level=100.0, zone_id="z1",
               entry=101.0, sl=99.0, tp=105.0),
        Signal(entry_bar=220, direction=-1, level=100.0, zone_id="z1",
               entry=99.0, sl=101.0, tp=95.0),
    ]
    for rule in ("B0", "naive", "quadrant", "breakout_filtered", "combined"):
        gated = filter_gate(sigs, ctx, src, rule)
        assert all(s in sigs for s in gated)
        assert [(s.entry_bar, s.direction) for s in gated] == [
            (s.entry_bar, s.direction) for s in gated]
    assert d55_gate_at(ctx, 220, +1, 100.0, _Zone(-30.0)) is True
    assert d55_gate_at(ctx, 220, -1, 100.0, _Zone(-30.0)) is False
    assert len(filter_gate(sigs, ctx, src, "B0")) == 2


def test_no_lookahead_future_bars_do_not_change_gate():
    m15 = _m15()
    i = 200
    z = _Zone(angle_deg=-30.0)
    ctx = D55GateCtx(m15)
    before = d55_decision(ctx, i, +1, 99.0, z)
    poc_before = poc_at(ctx.close, ctx.high, ctx.low, ctx.volume, i)
    altered = m15.copy()
    altered.iloc[i + 1:, :] = 9999.0
    ctx2 = D55GateCtx(altered)
    after = d55_decision(ctx2, i, +1, 99.0, z)
    assert after.quadrant == before.quadrant
    assert after.breakout == before.breakout
    assert after.breakout_filtered == before.breakout_filtered
    assert after.rsi_v == pytest.approx(before.rsi_v)
    assert after.poc_v == pytest.approx(before.poc_v)
    assert poc_at(ctx2.close, ctx2.high, ctx2.low, ctx2.volume, i) == pytest.approx(poc_before)


def test_price_rising_fallback_from_zone_prices():
    class _Sloped:
        angle_deg = None
        def price_at(self, i):
            return 100.0 + i

    assert price_rising_at(_Sloped(), 100) is True
    assert price_rising_at(_Zone(angle_deg=0.0), 100) is False


def test_d24_criteria_congelado():
    base = {"netR": 40.0, "profit_factor": 1.5, "maxDD": 13.0}
    good = {"netR": 45.0, "profit_factor": 1.6, "maxDD": 12.0, "n_trades": 60}
    c = d24_criteria(good, base)
    assert all(c["checks"].values()) and c["strict_no_n_drop"]
    assert c["verdict"] == "PASS"
    few = dict(good, n_trades=49)
    assert d24_criteria(few, base)["verdict"] == "INCONCLUSIVO"
    bad_dd = dict(good, maxDD=15.7)
    assert d24_criteria(bad_dd, base)["verdict"] == "FAIL"
    same = dict(good, netR=40.0, n_trades=55)
    assert d24_criteria(same, base)["strict_no_n_drop"] is False


def test_metrics_match_simulate():
    m15 = _m15()
    sigs = [
        Signal(entry_bar=220, direction=+1, level=99.0, zone_id="z1",
               entry=100.0, sl=98.0, tp=104.0),
        Signal(entry_bar=230, direction=-1, level=101.0, zone_id="z2",
               entry=100.0, sl=102.0, tp=96.0),
    ]
    sim = simulate(MODE_B_HEUR, sigs, m15, spread=0.20, max_open=1)
    m = metrics_from_trades(sim.trades)
    assert m["n_trades"] == sim.n_trades
    assert m["netR"] == pytest.approx(sim.total_r)
    assert m["profit_factor"] == pytest.approx(sim.profit_factor)
    assert m["maxDD"] == pytest.approx(sim.max_drawdown_r)
