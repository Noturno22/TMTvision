from pathlib import Path

import pandas as pd
import pytest

from backtesting.data_loader import load_mt5_csv
from strategies.gann.engine import evaluate
from strategies.gann.map import GannMap, GannSignal, TouchState

DATA = Path(__file__).resolve().parents[2] / "dataset" / "XAUUSD_M15.csv"

# niveis rotulados no mapa de referencia (magic/mapa ate 21 dez.png)
REF_LEVELS = [
    3854.275, 3839.676, 3826.315, 3800.340, 3782.555, 3768.453,
    3747.545, 3729.477, 3712.269, 3696.367, 3676.381, 3667.243,
    3641.010, 3622.692, 3613.750, 3597.699, 3580.000, 3560.000,
    3547.943, 3534.595, 3513.555, 3498.300, 3481.199, 3463.323,
    3440.000, 3426.918,
]


REFERENCE_END = "2026-12-09 21:00:00"


def _reference_window_m15():
    return load_mt5_csv(DATA).loc[:REFERENCE_END]


def _make_m15(rows):
    idx = pd.date_range("2026-01-01", periods=len(rows), freq="15min")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=idx)


def _flat_bars(n=40, base=124.0, rng=1.0):
    rows = []
    for _ in range(n):
        rows.append([base, base + rng, base - rng, base, 10])
    return rows


def _map(top=140.0, bot=100.0, n_cells=4, step=0.0, atr15=1.0, time_step=10):
    g = GannMap(n_cells=n_cells, time_step_bars=time_step)
    assert g.set_anchors(0, top, 0, bot, step, atr15)
    return g


#-- ancoragem / alinhamento com a referencia -------------------------------

def test_update_finds_reference_anchor_on_real_m15():
    m15 = _reference_window_m15()
    g = GannMap()
    assert g.update(m15)
    # topo e fundo do mapa desenhado a mao (25 nov - 9 dez 2026)
    assert g.top_price == pytest.approx(3854.346, abs=0.5)
    assert g.bot_price == pytest.approx(3426.481, abs=0.5)
    assert g.times[g.top_pos] == pd.Timestamp("2026-12-09 21:00:00")
    assert g.times[g.bot_pos] == pd.Timestamp("2026-11-25 15:15:00")


def test_grid_covers_reference_levels_within_half_step():
    m15 = _reference_window_m15()
    g = GannMap()
    assert g.update(m15)
    step = g.price_step
    grid = g.levels()
    # cada nivel rotulado na referencia cai dentro de metade de passo
    # de ALGUMA linha da grade auto-ancorada
    for ref in REF_LEVELS:
        dist = min(abs(ref - lv) for lv in grid)
        assert dist <= step / 2.0 + 1e-9, f"ref {ref} fora da grade (dist={dist:.2f})"


def test_levels_span_anchor_range_uniformly():
    g = _map(top=140.0, bot=100.0, n_cells=4, step=10.0)
    lv = g.levels()
    assert len(lv) == 5
    assert lv[0] == pytest.approx(100.0)
    assert lv[-1] == pytest.approx(140.0)
    assert all(b - a == pytest.approx(10.0) for a, b in zip(lv, lv[1:]))


def test_nearest_level_direction():
    g = _map(step=10.0)
    lv, d = g.nearest_level(115.0, +1)
    assert lv == pytest.approx(120.0) and d == pytest.approx(5.0)
    lv, d = g.nearest_level(115.0, -1)
    assert lv == pytest.approx(110.0) and d == pytest.approx(5.0)


#-- diagonais ---------------------------------------------------------------

def test_diagonal_anchor_and_slope():
    g = _map(step=10.0)
    # 1x1 desce a partir do topo: 10 de preco por 10 barras
    assert g.diagonal_price(0, "top", 1.0) == pytest.approx(140.0)
    assert g.diagonal_price(10, "top", 1.0) == pytest.approx(130.0)
    # 2x1 dobra a inclinacao; 4x1 quadruplica
    assert g.diagonal_price(10, "top", 2.0) == pytest.approx(120.0)
    assert g.diagonal_price(10, "top", 4.0) == pytest.approx(100.0)
    # fan inferior sobe a partir do fundo
    assert g.diagonal_price(10, "bottom", 1.0) == pytest.approx(110.0)


def test_diagonals_at_returns_both_fans_for_each_angle():
    g = _map(step=10.0)
    lines = g.diagonals_at(0)
    assert len(lines) == 2 * len(g.angles)
    prices = dict(lines)
    assert prices["D1x1T"] == pytest.approx(140.0)
    assert prices["D1x1B"] == pytest.approx(100.0)


#-- toque / confluence / bloqueio -------------------------------------------

def test_touch_state_and_confluence():
    g = _map(step=10.0, atr15=2.0)          # tol = 0.25 * 2 = 0.5
    assert g.touch_state(120.0, 0) == TouchState.TOUCH
    assert g.touch_state(120.4, 0) == TouchState.TOUCH
    assert g.touch_state(121.0, 0) == TouchState.APPROACH   # 1.0 = 2*tol
    assert g.touch_state(150.0, 0) == TouchState.NONE
    # 120.0 na barra 20 coincide com H120 e as diagonais 1x1
    # (D1x1T desce 140->120 em 20 barras; D1x1B sobe 100->120)
    assert g.confluence(120.0, 20, tol=0.5) >= 2


def test_blocked_when_line_against_trade_direction():
    g = _map(step=10.0, atr15=2.0)
    # comprador logo abaixo da resistencia 130 (dist 1.0 > tol 0.5 -> livre)
    assert not g.blocked(+1, 129.0, 0)
    # comprador colado na resistencia (dist 0.4 <= tol) -> bloqueado
    assert g.blocked(+1, 129.6, 0)
    # vendedor colado no suporte 120 -> bloqueado
    assert g.blocked(-1, 120.4, 0)


#-- reacoes -----------------------------------------------------------------

def test_reaction_bounce_and_reject():
    bounce = {"open": 119.0, "high": 124.0, "low": 118.5, "close": 123.0}
    assert GannMap.reaction(bounce, 120.0, +1, tol=0.5)
    assert not GannMap.reaction(bounce, 120.0, -1, tol=0.5)
    reject = {"open": 131.0, "high": 131.5, "low": 126.0, "close": 127.0}
    assert GannMap.reaction(reject, 130.0, -1, tol=0.5)
    assert not GannMap.reaction(reject, 130.0, +1, tol=0.5)
    # tocou mas fechou do lado errado -> sem reacao
    no_bounce = {"open": 122.0, "high": 122.5, "low": 119.5, "close": 119.8}
    assert not GannMap.reaction(no_bounce, 120.0, +1, tol=0.5)


#-- estrategia evaluate -----------------------------------------------------

def _long_setup():
    rows = _flat_bars(39)
    rows.append([122.0, 125.5, 119.6, 123.5, 30])   # piercing em 120 + volta
    return _make_m15(rows)


def _short_setup():
    rows = _flat_bars(39)
    rows.append([126.0, 130.4, 124.0, 124.5, 30])   # piercing em 130 + volta
    return _make_m15(rows)


def test_evaluate_long_bounce_at_support():
    m15 = _long_setup()
    g = _map(step=10.0, atr15=1.0)
    g.last_pos = len(m15) - 1
    sig = evaluate(g, m15, len(m15) - 1, min_rr=1.5, sl_atr_mult=0.5)
    assert sig.direction == +1
    assert sig.entry == pytest.approx(123.5)
    assert sig.sl < sig.entry < sig.tp
    assert sig.rr >= 1.5
    assert sig.source.startswith("D") or sig.source.startswith("H")


def test_evaluate_short_reject_at_resistance():
    m15 = _short_setup()
    g = _map(step=10.0, atr15=1.0)
    g.last_pos = len(m15) - 1
    sig = evaluate(g, m15, len(m15) - 1, min_rr=1.5, sl_atr_mult=0.5)
    assert sig.direction == -1
    assert sig.entry == pytest.approx(124.5)
    assert sig.tp < sig.entry < sig.sl
    assert sig.rr >= 1.5


def test_evaluate_no_signal_without_reaction():
    # barra simples sem toque em nenhuma linha (range estreito no meio)
    rows = _flat_bars(40, base=124.0, rng=1.0)
    m15 = _make_m15(rows)
    g = _map(step=10.0, atr15=1.0)
    g.last_pos = len(m15) - 1
    sig = evaluate(g, m15, len(m15) - 1)
    assert sig.direction == 0


def test_evaluate_refuses_stale_or_future_map():
    m15 = _long_setup()
    g = _map(step=10.0, atr15=1.0)
    i = len(m15) - 1
    # mapa desatualizado (last_pos = -1) -> sem sinal (contrato sem look-ahead)
    assert evaluate(g, m15, i).direction == 0
    # mapa com dados alem de i -> tambem recusa
    g.last_pos = i + 1
    assert evaluate(g, m15, i).direction == 0


def test_evaluate_needs_enough_bars_for_atr():
    m15 = _make_m15(_flat_bars(10))
    g = _map(step=10.0, atr15=1.0)
    g.last_pos = len(m15) - 1
    sig = evaluate(g, m15, len(m15) - 1)
    assert sig.direction == 0
