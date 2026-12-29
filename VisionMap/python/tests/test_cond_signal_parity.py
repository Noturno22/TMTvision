"""Fase 4 — paridade `gen_mode_heuristic` ↔ `heuristic_signal_at` e contrato `cond`."""
from __future__ import annotations

import inspect
import math

import numpy as np
import pandas as pd
import pytest

from VisionMap.python import diag_exit
from VisionMap.python.backtest_compare import (
    DEFAULT_EXIT_MODE,
    DEFAULT_EXIT_VARIANT,
    EXIT_MODES,
    MIN_RR,
    SL_ATR_MULT,
    _dist_exit,
    _make_signal,
    _resolve_exit_atr,
    gen_mode_heuristic,
)
from VisionMap.python.diag_exit import CondExitSpec
from VisionMap.python.feature_builder import FeatureBuilder
from VisionMap.python.heur_gates import DEFAULT_HEUR_GATES, build_gate_contexts
from VisionMap.python.market_data import atr as atr_series
from VisionMap.python.signal_r1 import heuristic_signal_at
from VisionMap.python.zone_walker import DEFAULT_WARMUP

LEVEL = 3605.0
TARGET = 3635.0


class _Zone:
    def __init__(self, zid: str, price: float, kind: str = "horizontal",
                 source: str = "zonemap", angle_deg: float | None = None):
        self.id = zid
        self.kind = kind
        self.source = source
        self._price = float(price)
        self.ratio = None
        self.angle_deg = angle_deg

    def price_at(self, i: int) -> float:
        return self._price

    def prices_at(self, idx) -> np.ndarray:
        return np.full(len(np.atleast_1d(idx)), self._price, dtype=float)


class _Source:
    def __init__(self, zones):
        self._zones = zones

    def zones_at(self, i):
        return self._zones

    def step_at(self, i):
        return 10.0

    def active(self, i):
        return True


def _touch_bar(open_, high, low, close, i: int, level: float = LEVEL) -> None:
    low[i] = level - 0.4
    close[i] = level + 1.0
    open_[i] = close[i] - 0.4
    high[i] = max(high[i], close[i] + 0.3)


def _m15_touch(n: int = 920) -> pd.DataFrame:
    assert n > DEFAULT_WARMUP + 5
    rng = np.random.default_rng(11)
    close = LEVEL + 8.0 + np.cumsum(rng.normal(0.0, 0.35, n))
    open_ = np.roll(close, 1)
    open_[0] = close[0]
    high = np.maximum(open_, close) + rng.uniform(0.5, 1.8, n)
    low = np.minimum(open_, close) - rng.uniform(0.5, 1.8, n)
    for i in range(DEFAULT_WARMUP + 5, n - 1, 17):
        _touch_bar(open_, high, low, close, i)
    _touch_bar(open_, high, low, close, n - 1)
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close,
         "volume": np.full(n, 1000.0)},
        index=pd.date_range("2026-01-01", periods=n, freq="15min"),
    )


def _h1_rising(m15: pd.DataFrame) -> pd.DataFrame:
    span_h = int((m15.index[-1] - m15.index[0]).total_seconds() // 3600) + 3
    n = max(span_h, 240)
    close = 3600.0 + np.arange(n) * 1.0
    return pd.DataFrame(
        {"open": close - 1.0, "high": close + 0.5, "low": close - 1.5,
         "close": close, "volume": np.full(n, 5000.0)},
        index=pd.date_range(m15.index[0], periods=n, freq="h"),
    )


def _m5_series(m15: pd.DataFrame) -> pd.DataFrame:
    n = len(m15) * 3
    idx = pd.date_range(m15.index[0], periods=n, freq="5min")
    close = 100.0 + 2.0 * np.sin(np.arange(n) * 0.35 / 3.0)
    open_ = np.roll(close, 1)
    open_[0] = close[0]
    return pd.DataFrame(
        {"open": open_, "high": np.maximum(open_, close) + 1.0,
         "low": np.minimum(open_, close) - 1.0, "close": close,
         "volume": np.full(n, 100.0)},
        index=idx,
    )


def _key(sig) -> tuple:
    return (sig.entry_bar, sig.direction, sig.entry, sig.sl, sig.tp, sig.tp2,
            sig.zone_id, sig.source)


def _test_table() -> dict:
    return {
        (): {"n": 300, "mfe_p50": 4.0, "mae_p50": 0.6},
        ("buy", "low"): {"n": 80, "mfe_p50": 5.0, "mae_p50": 0.5},
        ("buy", "low", "n/a", "horizontal"): {"n": 60, "mfe_p50": 4.5, "mae_p50": 0.5},
    }


# ---------------------------------------------------------------------------
# _make_signal com exit_mode="cond"
# ---------------------------------------------------------------------------
def test_make_signal_cond_geometria_buy_e_sell():
    lines = [100.0, 130.0, 70.0]
    sig_b = _make_signal(10, 1, 100.0, 101.0, 10.0, lines, "H0",
                         exit_atr=(3.0, 0.8), exit_mode="cond")
    # risk_linha = 101 - (100 - 5) = 6 -> linha tp 130 passa MIN_RR (need = 110)
    assert sig_b is not None
    assert math.isclose(sig_b.sl, 101.0 - 8.0)
    assert math.isclose(sig_b.tp, 101.0 + 30.0)
    assert sig_b.tp2 == 0.0
    assert math.isclose(sig_b.rr, 30.0 / 8.0)

    sig_s = _make_signal(10, -1, 101.0, 100.0, 10.0, [100.0, 70.0, 130.0], "H0",
                         exit_atr=(3.0, 0.8), exit_mode="cond")
    assert sig_s is not None
    assert math.isclose(sig_s.sl, 100.0 + 8.0)
    assert math.isclose(sig_s.tp, 100.0 - 30.0)
    assert sig_s.tp2 == 0.0


def test_make_signal_cond_guarda_min_rr_sem_epsilon_e_fallbacks():
    lines = [100.0, 130.0]
    # stop 2 ATR -> min target = 3.0 ATR; atr=8, close=101, level=100 -> risk_linha=5
    base_linha = _make_signal(10, 1, 100.0, 101.0, 8.0, lines, "H0", exit_mode="linha")
    assert base_linha is not None

    ok = _make_signal(10, 1, 100.0, 101.0, 8.0, lines, "H0",
                      exit_atr=(3.0, 2.0), exit_mode="cond")
    assert ok is not None and math.isclose(ok.rr, 1.5) and math.isclose(ok.tp, 125.0)

    # target 1 ULP abaixo do limiar cai no fallback linha (SL/TP iguais a linha)
    below = _make_signal(10, 1, 100.0, 101.0, 8.0, lines, "H0",
                         exit_atr=(math.nextafter(3.0, 0.0), 2.0),
                         exit_mode="cond", cond_fallback="linha")
    assert below is not None and below.sl == base_linha.sl and below.tp == base_linha.tp

    # fallback hmin quando spec None: igual a exit_mode="hmin" com fallback_atr
    hmin_ref = _make_signal(10, 1, 100.0, 101.0, 8.0, lines, "H0",
                            exit_atr=(1.8, 1.0), exit_mode="hmin")
    fb_hmin = _make_signal(10, 1, 100.0, 101.0, 8.0, lines, "H0",
                           exit_atr=None, exit_mode="cond", cond_fallback="hmin",
                           fallback_atr=(1.8, 1.0))
    assert fb_hmin == hmin_ref

    # fallback hmin NAO reusa exit_atr condicional quando target falha na guarda
    fb_after_bad = _make_signal(10, 1, 100.0, 101.0, 8.0, lines, "H0",
                                exit_atr=(1.0, 2.0), exit_mode="cond",
                                cond_fallback="hmin", fallback_atr=(1.8, 1.0))
    assert fb_after_bad == hmin_ref

    # fallback hmin respeita MIN_RR: se fallback_atr falhar na guarda fica na linha
    fb_weak = _make_signal(10, 1, 100.0, 101.0, 8.0, lines, "H0",
                           exit_atr=None, exit_mode="cond", cond_fallback="hmin",
                           fallback_atr=(0.5, 1.0))
    assert fb_weak == base_linha


def test_make_signal_cond_drop_de_populacao_igual_linha_e_value_errors():
    # sem linha alem de MIN_RR*risk -> None mesmo com exit_atr valido
    none_linha = _make_signal(10, 1, 100.0, 101.0, 10.0, [100.0, 105.0], "H0",
                              exit_mode="linha")
    assert none_linha is None
    assert _make_signal(10, 1, 100.0, 101.0, 10.0, [100.0, 105.0], "H0",
                        exit_atr=(5.0, 1.0), exit_mode="cond") is None

    with pytest.raises(ValueError):
        _make_signal(10, 1, 100.0, 101.0, 10.0, [100.0, 130.0], "H0",
                     exit_mode="cond", cond_fallback="foo")
    with pytest.raises(ValueError):
        _make_signal(10, 1, 100.0, 101.0, 10.0, [100.0, 130.0], "H0",
                     exit_mode="foo")


# ---------------------------------------------------------------------------
# _resolve_exit_atr
# ---------------------------------------------------------------------------
def test_resolve_exit_atr_pass_through_legado_e_cond_table(monkeypatch):
    m15 = _m15_touch()
    h1 = _h1_rising(m15)
    builder = FeatureBuilder(m15, h1)
    atr = atr_series(m15, 14).to_numpy(float)
    zones = [_Zone("H0", LEVEL), _Zone("H1", TARGET)]
    lines = [z.price_at(0) for z in zones]
    z = zones[0]
    i = DEFAULT_WARMUP + 10
    close = float(m15["close"].iloc[i])
    lv = LEVEL
    atr_i = float(atr[i])

    monkeypatch.setattr(diag_exit, "EXIT_COND_TABLE", _test_table())
    # legado nunca usa tabela condicional (mesmo com cond_table invalido)
    for v in (None, "p50", "tgt75", "p75"):
        expected = _dist_exit(v, 1, z, None)
        assert _resolve_exit_atr(v, 1, z, zones, lines, i, close, lv, atr_i,
                                 builder, atr, cond_table={"lixo": 1}) == expected

    # {} -> None (nunca cai na embutida)
    assert _resolve_exit_atr("cond", 1, z, zones, lines, i, close, lv, atr_i,
                             builder, atr, cond_table={}) is None
    # None -> usa EXIT_COND_TABLE embutida (monkeypatched)
    got_emb = _resolve_exit_atr("cond", 1, z, zones, lines, i, close, lv, atr_i,
                                builder, atr, cond_table=None)
    # callable -> usa o retorno; retorno {} nunca cai na embutida
    assert _resolve_exit_atr("cond", 1, z, zones, lines, i, close, lv, atr_i,
                             builder, atr, cond_table=lambda k: {}) is None
    assert _resolve_exit_atr("cond", 1, z, zones, lines, i, close, lv, atr_i,
                             builder, atr, cond_table=lambda k: None) is None

    # callable por mes diferente: devolve tabelas diferentes em barras diferentes
    calls = []

    def resolver(k):
        calls.append(k)
        return {} if k < 10 else _test_table()

    assert _resolve_exit_atr("cond", 1, z, zones, lines, 5, close, lv, atr_i,
                             builder, atr, cond_table=resolver) is None
    assert _resolve_exit_atr("cond", 1, z, zones, lines, 20, close, lv, atr_i,
                             builder, atr, cond_table=resolver) is not None
    assert calls == [5, 20]
    assert got_emb is None or isinstance(got_emb, tuple)


# ---------------------------------------------------------------------------
# Paridade heuristic_signal_at <-> gen_mode_heuristic no modo cond
# ---------------------------------------------------------------------------
def _default_m15_with_touches_for_cond():
    m15 = _m15_touch(920)
    h1 = _h1_rising(m15)
    zones = [_Zone("H0", LEVEL), _Zone("H1", TARGET),
             _Zone("H2", LEVEL - 25.0), _Zone("H3", TARGET + 25.0)]
    return m15, h1, zones


@pytest.mark.parametrize("gates", [(), DEFAULT_HEUR_GATES])
@pytest.mark.parametrize("table_mode", ["dict", "callable", "embedded", "empty"])
def test_parity_cond_modos_e_fallbacks(gates, table_mode, monkeypatch):
    m15, h1, zones = _default_m15_with_touches_for_cond()
    source = _Source(zones)
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, h1)
    m5 = _m5_series(m15)
    ctxs = build_gate_contexts(m15, atr, gates, builder=builder, m5=m5) if gates else None
    tbl = _test_table()
    if table_mode == "dict":
        c_table = tbl
    elif table_mode == "callable":
        c_table = lambda i: tbl if i % 2 == 0 else {}  # noqa: E731
    elif table_mode == "embedded":
        monkeypatch.setattr(diag_exit, "EXIT_COND_TABLE", tbl)
        c_table = None
    else:
        c_table = {}

    assert "cond" in EXIT_MODES
    for exit_variant in ("cond", "cond_line"):
        for cond_fallback in ("linha", "hmin"):
            expected = gen_mode_heuristic(
                m15, source, atr, builder, gates=gates, gate_ctxs=ctxs,
                exit_variant=exit_variant, exit_mode="cond",
                cond_table=c_table, cond_fallback=cond_fallback)
            got = []
            for i in range(DEFAULT_WARMUP, len(m15)):
                s = heuristic_signal_at(
                    builder, source, atr, i, gates=gates, gate_ctxs=ctxs,
                    exit_variant=exit_variant, exit_mode="cond",
                    cond_table=c_table, cond_fallback=cond_fallback)
                if s is not None:
                    got.append(s)
            assert [_key(s) for s in got] == [_key(s) for s in expected]


def test_cond_table_callable_por_mes_respeita_folds_e_populacao_preservada():
    m15, h1, zones = _default_m15_with_touches_for_cond()
    # usa duas linhas proximas do toque para permitir tp_linha valido e populacao clara
    zones = [_Zone("H0", LEVEL), _Zone("H1", TARGET)]
    source = _Source(zones)
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, h1)

    b0 = gen_mode_heuristic(m15, source, atr, builder, exit_variant="p50",
                            exit_mode="linha")
    cond_linha = gen_mode_heuristic(
        m15, source, atr, builder, exit_variant="cond", exit_mode="cond",
        cond_table=lambda i: {}, cond_fallback="linha")
    assert [_key(s) for s in cond_linha] == [_key(s) for s in b0]

    # populacao identica a linha para cond_line com tabela populada
    c_line = gen_mode_heuristic(
        m15, source, atr, builder, exit_variant="cond_line", exit_mode="cond",
        cond_table=_test_table(), cond_fallback="linha")
    assert [(s.entry_bar, s.direction, s.zone_id) for s in c_line] == [
        (s.entry_bar, s.direction, s.zone_id) for s in b0]
    # SL de cond_line == SL de linha
    for a, b in zip(c_line, b0):
        assert math.isclose(a.sl, b.sl)


def test_validacao_erros_e_defaults_intocados():
    m15, h1, zones = _default_m15_with_touches_for_cond()
    source = _Source(zones)
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, h1)
    i = DEFAULT_WARMUP + 10

    for bad_call in (
        lambda: gen_mode_heuristic(m15, source, atr, builder, exit_variant="bad"),
        lambda: gen_mode_heuristic(m15, source, atr, builder, exit_mode="bad"),
        lambda: gen_mode_heuristic(m15, source, atr, builder, exit_mode="cond",
                                   cond_fallback="bad"),
        lambda: heuristic_signal_at(builder, source, atr, i, exit_variant="bad"),
        lambda: heuristic_signal_at(builder, source, atr, i, exit_mode="bad"),
        lambda: heuristic_signal_at(builder, source, atr, i, exit_mode="cond",
                                    cond_fallback="bad"),
    ):
        with pytest.raises(ValueError):
            bad_call()

    assert DEFAULT_EXIT_MODE == "hmin"
    assert DEFAULT_EXIT_VARIANT == "p50"
    sig_g = inspect.signature(gen_mode_heuristic)
    assert sig_g.parameters["exit_mode"].default == "hmin"
    assert sig_g.parameters["exit_variant"].default == "p50"
    assert sig_g.parameters["cond_fallback"].default == "linha"
    assert sig_g.parameters["cond_table"].default is None
    sig_l = inspect.signature(heuristic_signal_at)
    assert sig_l.parameters["exit_mode"].default == DEFAULT_EXIT_MODE
    assert sig_l.parameters["exit_variant"].default == DEFAULT_EXIT_VARIANT
