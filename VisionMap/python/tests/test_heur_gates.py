"""Gates de confluência da B-heur — contrato do gate mestre `liq_sweep`.

Cobertura exigida pelo checklist (HANDOFF-HEUR-GATES-2026-12-17 §7):
- unit: sintético positivo/negativo, BOS ≠ sweep, janela, lado, relevância,
  separação, invariante pos+2 <= j;
- causalidade: spike futuro não muda o gate (espelho em test_no_lookahead);
- integração: R1+gate ⊆ R1 pura (AND — nunca troca de lado).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from VisionMap.python.backtest_compare import (
    DEFAULT_WARMUP,
    gen_mode_heuristic,
)
from VisionMap.python.feature_builder import FeatureBuilder
from VisionMap.python.heur_gates import (
    ANGLE_MIN_DEG,
    DEFAULT_HEUR_GATES,
    DIAG_REJECT_MIN,
    GATES,
    TOP_DOWN_FAST,
    TOP_DOWN_SLOW,
    DiagAngleCtx,
    DiagRejectCtx,
    LiqSweepCtx,
    LtfCtx,
    MaCrossCtx,
    ObFvgCtx,
    OteCtx,
    RsiDivCtx,
    SrStrengthCtx,
    TopDownCtx,
    apply_gates,
    build_gate_contexts,
    find_sweep_events,
    pivots_2_2,
    rsi_series,
)
from VisionMap.python.market_data import atr as atr_series
from VisionMap.python.zone_sources import Zone, _const_zone


def _frame(rows) -> pd.DataFrame:
    idx = pd.date_range("2026-01-01", periods=len(rows), freq="15min")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"],
                        index=idx)


def _ctx(rows, atr_val=4.0, **kw) -> LiqSweepCtx:
    df = _frame(rows)
    atr = np.full(len(df), float(atr_val))
    return LiqSweepCtx(df, atr, **kw)


#-- cenas sintéticas ----------------------------------------------------------
# Cena A: pivô low 95 (pos=2) varrido na barra 7 (wick 94, fecho 101 de volta).
#         Sem outro pivot low; pivot high pos=8 nunca é varrido.
_A = [
    (100, 101,  99, 100),
    (100, 101,  98,  99),
    ( 99, 100,  95,  96),
    ( 96,  99,  96,  98),
    ( 98, 101,  97, 100),
    (100, 103,  99, 102),
    (102, 104, 101, 103),
    (103, 105,  94, 101),   # j=7: sweep fake do low 95
    (101, 106,  94, 101),
    (101, 104, 100, 101),
    (101, 103, 102, 102),
    (102, 104, 101, 101),
]

# Cena A-BOS: mesma barra 7 com fecho ABAIXO do pivô (94 < 95) -> BOS, não
# sweep; barras seguintes também fecham do lado de fora (nunca há sweep fake).
_A_BOS = list(_A)
_A_BOS[7] = (103, 105,  94,  94)
_A_BOS[8] = ( 94, 100,  94,  94)
_A_BOS[9] = ( 94,  98,  93,  94)
_A_BOS[10] = (94,  99,  93,  94)
_A_BOS[11] = (94, 100,  93,  94)

# Cena C: espelho — pivô high 105 (pos=2) varrido na barra 7 -> fuel de baixa.
_C = [
    (100, 101,  99, 100),
    (100, 102,  99, 101),
    (101, 105, 100, 104),
    (104, 104, 101, 103),
    (103, 103, 101, 102),
    (102, 104, 100, 103),
    (103, 104, 101, 102),
    (102, 110, 101,  98),   # j=7: sweep fake do high 105
    ( 98, 100,  97,  99),
    ( 99, 101,  98, 100),
    (100, 102,  99, 101),
    (101, 103, 100, 102),
]

# Cena Sep: pivôs low 95 (pos=2) e 96 (pos=5) — varridos juntos na barra 11;
# separação |96-95|=1 testada contra 0.5*ATR.
_SEP = [
    (100, 101,  99, 100),
    (100, 101,  98,  99),
    ( 99, 100,  95,  96),
    ( 96,  99,  96,  98),
    ( 98, 101,  97, 100),
    (100, 103,  96, 102),
    (102, 104,  97, 103),
    (103, 105,  97, 104),
    (104, 106, 101, 105),
    (105, 107, 100, 106),
    (106, 108, 102, 107),
    (107, 109,  94, 101),   # j=11: wick 94 < 95 e < 96, fecho 101 de volta
    (101, 103, 100, 102),
]

# Cena Rel: pivô low 95 varrido na barra 8, mas o pivô low mais recente (96,
# pos=5) NÃO é varrido (fecho 95.5 fica entre os dois níveis) -> relevância.
_REL = [
    (100, 101,  99, 100),
    (100, 101,  98,  99),
    ( 99, 100,  95,  96),
    ( 96,  99,  96,  98),
    ( 98, 101,  97, 100),
    (100, 103,  96, 102),
    (102, 104,  97, 103),
    (103, 105,  98, 104),
    (104, 106,  94, 95.5),  # varre 95 (ok), não varre 96 (fecho < 96)
    ( 95.5, 104, 95, 101),
    (101, 103, 100, 102),
]


#-- pivôs / eventos -----------------------------------------------------------
def test_pivots_2_2_detects_strict_pivot_low():
    df = _frame(_A)
    pos_h, lvl_h, pos_l, lvl_l = pivots_2_2(
        df["high"].to_numpy(float), df["low"].to_numpy(float))
    assert pos_l.tolist() == [2]
    assert lvl_l.tolist() == [95.0]
    # high pos=8 (106) é o único pivot high da cena
    assert pos_h.tolist() == [8]
    assert lvl_h.tolist() == [106.0]


def test_find_sweep_events_first_event_and_bos_excluded():
    df = _frame(_A)
    h = df["high"].to_numpy(float)
    l = df["low"].to_numpy(float)
    c = df["close"].to_numpy(float)
    pos_h, lvl_h, pos_l, lvl_l = pivots_2_2(h, l)
    evt_l = find_sweep_events(h, l, c, pos_l, lvl_l, "low")
    evt_h = find_sweep_events(h, l, c, pos_h, lvl_h, "high")
    assert evt_l.tolist() == [7]          # primeiro (e único) sweep: barra 7
    assert evt_h.tolist() == [-1]         # high nunca varrido
    # invariante causal: evento só com pivô já confirmado (pos+2 <= j)
    for pos, evt in ((pos_l, evt_l), (pos_h, evt_h)):
        for p, j in zip(pos, evt):
            if j >= 0:
                assert j >= int(p) + 2


def test_find_sweep_events_bos_is_not_sweep():
    df = _frame(_A_BOS)
    h = df["high"].to_numpy(float)
    l = df["low"].to_numpy(float)
    c = df["close"].to_numpy(float)
    pos_h, lvl_h, pos_l, lvl_l = pivots_2_2(h, l)
    evt_l = find_sweep_events(h, l, c, pos_l, lvl_l, "low")
    assert (evt_l == -1).all()            # fecho atravessou e ficou = BOS


#-- gate liq_sweep ------------------------------------------------------------
def test_liq_sweep_positive_low_sweep_favors_long():
    ctx = _ctx(_A)
    assert ctx.ok(7, +1) is True          # evento na janela, pivô recente
    assert ctx.ok(8, +1) is True
    assert ctx.ok(9, +1) is True
    assert ctx.ok(6, +1) is False         # evento ainda não aconteceu
    assert ctx.ok(10, +1) is False        # janela (3 barras) expirou
    assert ctx.ok(7, -1) is False         # lado errado: sem sweep de high
    assert ctx.ok(7, 0) is False          # direção inválida


def test_liq_sweep_high_sweep_favors_short():
    ctx = _ctx(_C)
    assert ctx.ok(7, -1) is True
    assert ctx.ok(8, -1) is True
    assert ctx.ok(6, -1) is False
    assert ctx.ok(9, -1) is False         # pivot high mais recente (110) não varrido
    assert ctx.ok(7, +1) is False         # sem sweep de low -> LONG bloqueado


def test_liq_sweep_bos_never_passes():
    ctx = _ctx(_A_BOS)
    for i in range(len(_A_BOS)):
        assert ctx.ok(i, +1) is False


def test_liq_sweep_relevance_requires_latest_pivot_swept():
    """Sweep do pivô ANTIGO não vale se o pivô mais recente não foi varrido."""
    df = _frame(_REL)
    h = df["high"].to_numpy(float)
    l = df["low"].to_numpy(float)
    c = df["close"].to_numpy(float)
    pos_l, lvl_l = pivots_2_2(h, l)[2:]
    evt_l = find_sweep_events(h, l, c, pos_l, lvl_l, "low")
    assert evt_l[0] == 8                  # o sweep do pivô 95 EXISTE (não vazio)
    ctx = _ctx(_REL)
    assert ctx.ok(8, +1) is False         # pivô mais recente (96) não varrido
    assert ctx.ok(9, +1) is False
    assert ctx.ok(10, +1) is False


def test_liq_sweep_separation_from_neighbor_pivot():
    """Separação < 0.5*ATR do vizinho = ruído de range -> gate fechado."""
    tight = _ctx(_SEP, atr_val=4.0)       # sep_min = 2.0 > |96-95| = 1
    loose = _ctx(_SEP, atr_val=1.5)       # sep_min = 0.75 <= 1
    assert tight.ok(11, +1) is False
    assert loose.ok(11, +1) is True


def test_liq_sweep_window_calibrable():
    ctx = _ctx(_A, window=1)              # só a própria barra conta
    assert ctx.ok(7, +1) is True
    assert ctx.ok(8, +1) is False         # evento em j=7 saiu da janela
    wide = _ctx(_A, window=6)
    assert wide.ok(10, +1) is True        # j=7 ainda coberto por 6 barras


def test_liq_sweep_rejects_bad_atr_and_index():
    df = _frame(_A)
    ctx = LiqSweepCtx(df, np.full(len(df), np.nan))
    assert ctx.ok(7, +1) is False         # ATR inválido
    assert ctx.ok(-1, +1) is False
    assert ctx.ok(len(df), +1) is False


#-- registry / apply ----------------------------------------------------------
def test_gates_registry_and_unknown_gate():
    assert "liq_sweep" in GATES
    df = _frame(_A)
    atr = np.full(len(df), 4.0)
    assert build_gate_contexts(df, atr, ()) == {}
    with pytest.raises(KeyError):
        build_gate_contexts(df, atr, ("nope",))


def test_default_heur_gates_are_registered_keeps():
    """D36: DEFAULT_HEUR_GATES = o par KEEP do sweep conjunto (D28+D29)."""
    assert DEFAULT_HEUR_GATES == ("ma_cross", "ltf")
    assert all(name in GATES for name in DEFAULT_HEUR_GATES)


def test_apply_gates_and_semantics():
    ctxs = {"liq_sweep": _ctx(_A)}
    assert apply_gates(("liq_sweep",), ctxs, 7, +1) is True
    assert apply_gates(("liq_sweep",), ctxs, 7, -1) is False
    assert apply_gates((), ctxs, 7, -1) is True   # sem gate = R1 pura


def test_apply_gates_combined_and_is_intersection():
    """Fase 2: dois gates = AND (só restringe; subconjunto dos isolados)."""
    both = {"ma_cross": _StubCtx(True), "ltf": _StubCtx(True)}
    assert apply_gates(("ma_cross", "ltf"), both, 7, +1) is True
    both["ltf"] = _StubCtx(False)
    assert apply_gates(("ma_cross", "ltf"), both, 7, +1) is False  # um falha
    both["ma_cross"] = _StubCtx(False)
    both["ltf"] = _StubCtx(True)
    assert apply_gates(("ma_cross", "ltf"), both, 7, +1) is False
    assert apply_gates(("ma_cross",), {"ma_cross": _StubCtx(True)},
                       7, +1) is True


#-- integração: R1 + gate ⊆ R1 pura -------------------------------------------
class _StaticSource:
    def __init__(self, zones):
        self._zones = zones

    def zones_at(self, i):
        return self._zones

    def step_at(self, i):
        return 10.0


class _StubCtx:
    """Ctx de teste: força o veredito do gate (sem depender dos dados)."""

    def __init__(self, result: bool):
        self._r = result

    def ok(self, i, direction, *args):
        return self._r


def _r1_setup():
    n = 960
    t = np.arange(n)
    close = 100.0 + 2.0 * np.sin(t * 0.35)
    open_ = np.roll(close, 1)
    open_[0] = close[0]
    high = np.maximum(open_, close) + 1.5
    low = np.minimum(open_, close) - 1.5
    idx = pd.date_range("2026-01-01", periods=n, freq="15min")
    m15 = pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close,
         "volume": np.full(n, 100.0)},
        index=idx,
    )
    source = _StaticSource([
        _const_zone("z_lo", 100.0, "zonemap"),
        _const_zone("z_hi", 110.0, "zonemap"),
    ])
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, None)
    return m15, source, atr, builder


def _r1_signals(gates=(), gate_ctxs=None):
    m15, source, atr, builder = _r1_setup()
    return gen_mode_heuristic(m15, source, atr, builder,
                              gates=gates, gate_ctxs=gate_ctxs)


def _keys(sigs):
    return [(s.entry_bar, s.zone_id, s.direction) for s in sigs]


def test_integration_r1_fires_on_synthetic_frame():
    pure = _r1_signals()
    assert len(pure) > 0                  # cenário não-vazio p/ teste de subconjunto
    assert all(s.direction == +1 for s in pure)


def test_integration_gated_is_subset_of_pure():
    pure = _r1_signals()
    gated = _r1_signals(gates=("liq_sweep",))
    assert set(_keys(gated)) <= set(_keys(pure))
    assert len(gated) <= len(pure)


def test_integration_gate_never_adds_or_swaps_side():
    pure = _r1_signals()
    # gate sempre True: idêntico à R1 pura (só restringe, nunca troca)
    keep = _r1_signals(gates=("liq_sweep",),
                       gate_ctxs={"liq_sweep": _StubCtx(True)})
    assert _keys(keep) == _keys(pure)
    # gate sempre False: elimina tudo (não tenta o outro lado)
    drop = _r1_signals(gates=("liq_sweep",),
                       gate_ctxs={"liq_sweep": _StubCtx(False)})
    assert drop == []


#-- gate sr_strength ----------------------------------------------------------
class _FakeBuilder:
    """Duck-type do FeatureBuilder p/ isolar SrStrengthCtx."""

    def __init__(self, stats, fracs, atr_val=4.0, n=100):
        self._stats = stats
        self._fracs = fracs
        self.atr14 = np.full(n, float(atr_val))
        self.n = n

    def touch_stats(self, i, zone, tol):
        return dict(self._stats)

    def touch_fractions(self, i, zone, tol, touch_bars, cache):
        return self._fracs


def _sr_ctx(touch_count_200=5, fracs=(0.6, 0.2), atr_val=4.0, n=100):
    stats = {"touch_count_200": touch_count_200, "touch_count_50": 2,
             "bars_since_touch": 1, "_touch_bars": np.array([10, 20])}
    return SrStrengthCtx(_FakeBuilder(stats, fracs, atr_val, n))


def test_sr_strength_passes_strong_zone():
    ctx = _sr_ctx()
    assert ctx.ok(50, +1, zone=object()) is True
    assert ctx.ok(50, -1, zone=object()) is True   # propriedade da zona


def test_sr_strength_rejects_weak_zone():
    assert _sr_ctx(touch_count_200=2).ok(50, +1, zone=object()) is False
    assert _sr_ctx(fracs=(0.4, 0.4)).ok(50, +1, zone=object()) is False
    assert _sr_ctx(fracs=(0.6, 0.3)).ok(50, +1, zone=object()) is False


def test_sr_strength_rejects_missing_zone_or_bad_atr():
    assert _sr_ctx().ok(50, +1, zone=None) is False
    assert _sr_ctx(atr_val=float("nan")).ok(50, +1, zone=object()) is False
    assert _sr_ctx().ok(999, +1, zone=object()) is False   # i fora de faixa


def test_sr_strength_requires_builder_in_context_factory():
    df = _frame(_A)
    atr = np.full(len(df), 4.0)
    with pytest.raises(ValueError):
        build_gate_contexts(df, atr, ("sr_strength",))
    # com builder (duck-type aceito pelo factory via FeatureBuilder real)
    from VisionMap.python.feature_builder import FeatureBuilder as FB
    m15, _src, a2, builder = _r1_setup()
    ctxs = build_gate_contexts(m15, a2, ("sr_strength",), builder=builder)
    assert isinstance(ctxs["sr_strength"], SrStrengthCtx)
    assert isinstance(builder, FB)


def test_integration_sr_strength_subset():
    m15, source, atr, builder = _r1_setup()
    pure = gen_mode_heuristic(m15, source, atr, builder)
    assert len(pure) > 0
    ctxs = build_gate_contexts(m15, atr, ("sr_strength",), builder=builder)
    gated = gen_mode_heuristic(m15, source, atr, builder,
                               gates=("sr_strength",), gate_ctxs=ctxs)
    assert set(_keys(gated)) <= set(_keys(pure))
    assert len(gated) <= len(pure)


#-- gate ote ------------------------------------------------------------------
# Cena LONG: pivot low 95 (pos 2) -> pivot high 105 (pos 8); perna de alta
# confirmada em 10 (8+2). leg = 10, ATR=4 (min 4). Banda OTE LONG:
# level in [105 - 0.79*10, 105 - 0.618*10] = [97.1, 98.82].
_OTE_UP = [
    (100, 101,  99, 100),
    (100, 101,  98,  99),
    ( 99, 100,  95,  96),   # pivot low 95 (pos 2)
    ( 96,  99,  96,  98),
    ( 98, 101,  97, 100),
    (100, 103,  99, 102),
    (102, 104, 101, 103),
    (103, 104, 101, 104),
    (104, 105, 103, 104),   # pivot high 105 (pos 8)
    (104, 104, 102, 103),
    (103, 104, 102, 103),   # confirm (8+2=10)
    (103, 104, 102, 103),
]

# Cena SHORT: espelho — pivot high 105 (pos 2) -> pivot low 95 (pos 8);
# perna de baixa confirmada em 10. Banda OTE SHORT:
# level in [95 + 0.618*10, 95 + 0.79*10] = [101.18, 102.9].
_OTE_DOWN = [
    (100, 101,  99, 100),
    (100, 102,  99, 101),
    (101, 105, 100, 104),   # pivot high 105 (pos 2)
    (104, 104, 101, 103),
    (103, 103, 101, 102),
    (102, 103, 100, 101),
    (101, 102,  99, 100),
    (100, 101,  97,  98),
    ( 98,  99,  95,  96),   # pivot low 95 (pos 8)
    ( 96,  97,  96,  96),
    ( 96,  97,  96,  96),   # confirm (8+2=10)
    ( 96,  97,  96,  96),
]


def _ote_ctx(rows, atr_val=4.0, **kw) -> OteCtx:
    df = _frame(rows)
    atr = np.full(len(df), float(atr_val))
    return OteCtx(df, atr, **kw)


def test_ote_long_zone_in_ote_band_passes():
    ctx = _ote_ctx(_OTE_UP)
    assert ctx.ok(10, +1, None, 98.0) is True    # r = 0.7 na banda
    assert ctx.ok(11, +1, None, 98.0) is True    # leg continua válida
    assert ctx.ok(10, +1, None, 97.5) is True    # r = 0.75 na banda
    assert ctx.ok(10, +1, None, 98.8) is True    # r = 0.62 na banda (limite)


def test_ote_long_zone_outside_band_fails():
    ctx = _ote_ctx(_OTE_UP)
    assert ctx.ok(10, +1, None, 100.0) is False  # r = 0.5 < 0.618
    assert ctx.ok(10, +1, None,  96.0) is False  # r = 0.9 > 0.79
    assert ctx.ok(10, +1, None, 105.0) is False  # r = 0 (na perna, fora)


def test_ote_requires_leg_confirmed_before_i():
    ctx = _ote_ctx(_OTE_UP)
    assert ctx.ok(9, +1, None, 98.0) is False    # pivô high ainda não confirmado
    assert ctx.ok(8, +1, None, 98.0) is False
    assert ctx.ok(10, +1, None, 98.0) is True    # pos+2 = 10 <= i


def test_ote_wrong_direction_or_missing_leg_fails():
    up = _ote_ctx(_OTE_UP)
    assert up.ok(10, -1, None, 102.0) is False   # sem perna de baixa na cena
    assert up.ok(10, 0, None, 98.0) is False     # direção inválida
    down = _ote_ctx(_OTE_DOWN)
    assert down.ok(10, +1, None, 98.0) is False  # sem perna de alta na cena
    assert down.ok(10, -1, None, 102.0) is True  # espelho: r = 0.7
    assert down.ok(10, -1, None, 100.0) is False # r = 0.5 fora da banda


def test_ote_min_leg_size_in_atr():
    # leg = 10; ATR=11 -> min 11 > 10 -> perna pequena demais
    assert _ote_ctx(_OTE_UP, atr_val=11.0).ok(10, +1, None, 98.0) is False
    assert _ote_ctx(_OTE_UP, atr_val=10.0).ok(10, +1, None, 98.0) is True
    # calibrável: perna mínima menor aceita leg curta
    loose = _ote_ctx(_OTE_UP, atr_val=11.0, min_leg_atr=0.5)
    assert loose.ok(10, +1, None, 98.0) is True


def test_ote_rejects_missing_level_bad_atr_and_index():
    df = _frame(_OTE_UP)
    ctx = OteCtx(df, np.full(len(df), 4.0))
    assert ctx.ok(10, +1, None, None) is False       # sem nível
    assert ctx.ok(10, +1, None, float("nan")) is False
    bad = OteCtx(df, np.full(len(df), np.nan))
    assert bad.ok(10, +1, None, 98.0) is False       # ATR inválido
    assert ctx.ok(-1, +1, None, 98.0) is False
    assert ctx.ok(len(df), +1, None, 98.0) is False


def test_ote_factory_does_not_require_builder():
    df = _frame(_OTE_UP)
    atr = np.full(len(df), 4.0)
    ctxs = build_gate_contexts(df, atr, ("ote",))
    assert isinstance(ctxs["ote"], OteCtx)
    # registry expõe o gate
    assert "ote" in GATES
    assert apply_gates(("ote",), ctxs, 10, +1, None, 98.0) is True
    assert apply_gates(("ote",), ctxs, 10, +1, None, 100.0) is False


def test_ote_factory_exposes_grade_d45_params():
    # D45: banda/perna do OteCtx expostas p/ o sweep; ausentes = default D25
    df = _frame(_OTE_UP)
    atr4 = np.full(len(df), 4.0)
    ctxs = build_gate_contexts(df, atr4, ("ote",))
    assert (ctxs["ote"].min_retr, ctxs["ote"].max_retr,
            ctxs["ote"].min_leg_atr) == (0.618, 0.79, 1.0)
    ctxs_wide = build_gate_contexts(df, atr4, ("ote",),
                                    ote_min_retr=0.5, ote_max_retr=0.886,
                                    ote_min_leg_atr=0.75)
    # level 100 -> r=0.5: fora da banda D25, dentro da grade D45
    assert apply_gates(("ote",), ctxs, 10, +1, None, 100.0) is False
    assert apply_gates(("ote",), ctxs_wide, 10, +1, None, 100.0) is True
    # perna 10 < 1.0*ATR(11): default bloqueia, leg 0.75 passa
    atr11 = np.full(len(df), 11.0)
    d_default = build_gate_contexts(df, atr11, ("ote",))
    d_leg = build_gate_contexts(df, atr11, ("ote",), ote_min_leg_atr=0.75)
    assert apply_gates(("ote",), d_default, 10, +1, None, 98.0) is False
    assert apply_gates(("ote",), d_leg, 10, +1, None, 98.0) is True


def test_integration_ote_subset():
    m15, source, atr, builder = _r1_setup()
    pure = gen_mode_heuristic(m15, source, atr, builder)
    assert len(pure) > 0
    ctxs = build_gate_contexts(m15, atr, ("ote",), builder=builder)
    gated = gen_mode_heuristic(m15, source, atr, builder,
                               gates=("ote",), gate_ctxs=ctxs)
    assert set(_keys(gated)) <= set(_keys(pure))
    assert len(gated) <= len(pure)


#-- gate ob_fvg ---------------------------------------------------------------
# Cena FVG: gap bull de 3 barras (lows[2]=101 > highs[0]=100) -> zona
# [100, 101] conhecida na 3ª barra (confirm=2). Sem pivôs -> sem OB.
_FVG = [
    (99, 100, 98, 99),
    (99.5, 102, 99.5, 101),
    (101, 102, 101, 101.5),
    (101.5, 103, 100, 102),
    (100, 101, 99.5, 100.5),
]

# Cena FVG + idade: mesmo gap (confirm=2) seguido de barras neutras
# (sem FVG/pivô) — testa a janela de 48 barras do default.
_FVG_AGE = [
    (99, 100, 98, 99),
    (99.5, 102, 99.5, 101),
    (101, 102, 101, 101.5),
] + [(100, 101, 99, 100)] * 52          # n=55, indices 0..54

# Cena OB: pivot low 99.6 (pos 2, confirm 4), sem pivot high e sem FVG
# (todas as barras se sobrepõem). Envelope do OB bull = [99.6, 100.9]
# (bars 1..3). Impulso + retrace: close[6]=100.6 > 99.6.
_OB_UP = [
    (100.5, 101.0, 100.2, 100.8),
    (100.8, 100.9, 100.0, 100.2),
    (100.2, 100.4,  99.6,  99.8),
    ( 99.8, 100.3,  99.7, 100.1),
    (100.1, 100.5,  99.9, 100.2),
    (100.2, 101.5, 100.1, 101.3),
    (101.3, 101.4, 100.4, 100.6),
]

# Mesma cena com fecho ABAIXO do pivô (99.0 < 99.6) -> sem OB bull.
_OB_UP_NOCLS = list(_OB_UP)
_OB_UP_NOCLS[6] = (101.3, 101.4, 99.0, 99.0)


def _ob_fvg_ctx(rows, atr_val=4.0, **kw) -> ObFvgCtx:
    df = _frame(rows)
    atr = np.full(len(df), float(atr_val))
    return ObFvgCtx(df, atr, **kw)


def test_ob_fvg_fvg_passes_in_band_and_direction():
    ctx = _ob_fvg_ctx(_FVG)                # ATR=4 -> tol=1.0
    assert ctx.ok(2, +1, None, 100.5) is True    # dentro do FVG bull
    assert ctx.ok(3, +1, None, 100.5) is True    # 3ª barra <= i
    assert ctx.ok(2, +1, None, 101.8) is True    # a 0.8 do topo <= tol
    assert ctx.ok(2, +1, None, 103.0) is False   # 2.0 de distancia > tol
    assert ctx.ok(2, -1, None, 100.5) is False   # sem FVG bear
    assert ctx.ok(2, 0, None, 100.5) is False    # direcao invalida


def test_ob_fvg_third_bar_causality():
    ctx = _ob_fvg_ctx(_FVG)
    assert ctx.ok(1, +1, None, 100.5) is False   # gap ainda nao existe
    assert ctx.ok(0, +1, None, 100.5) is False


def test_ob_fvg_fvg_max_age_48():
    ctx = _ob_fvg_ctx(_FVG_AGE)            # confirm=2
    assert ctx.ok(50, +1, None, 100.5) is True    # i-confirm = 48 (limite)
    assert ctx.ok(51, +1, None, 100.5) is False   # 49 > 48 -> velho
    # calibravel: idade maior mantem o FVG vivo
    wide = _ob_fvg_ctx(_FVG_AGE, max_age_bars=60)
    assert wide.ok(51, +1, None, 100.5) is True


def test_ob_fvg_ob_envelope_passes_when_close_back_above_pivot():
    ctx = _ob_fvg_ctx(_OB_UP)
    assert ctx.ok(6, +1, None, 100.0) is True     # dentro do envelope
    assert ctx.ok(5, +1, None, 100.0) is True     # confirm=4 <= 5
    assert ctx.ok(4, +1, None, 100.0) is True     # pos+2 = 4 <= i
    assert ctx.ok(3, +1, None, 100.0) is False    # pivô ainda nao confirmado
    assert ctx.ok(6, -1, None, 100.0) is False    # sem estrutura bear
    assert ctx.ok(6, +1, None, 102.0) is False    # 1.1 do topo > tol


def test_ob_fvg_ob_requires_close_back_above_pivot_low():
    ctx = _ob_fvg_ctx(_OB_UP_NOCLS)
    assert ctx.ok(6, +1, None, 100.0) is False    # fecho 99.0 < 99.6


def test_ob_fvg_distance_scaled_by_atr():
    assert _ob_fvg_ctx(_OB_UP, atr_val=2.0).ok(6, +1, None, 101.0) is True
    assert _ob_fvg_ctx(_OB_UP, atr_val=2.0).ok(6, +1, None, 101.5) is False
    # calibravel: tolerancia maior (0.5*4=2.0) aceita zona mais longe
    wide = _ob_fvg_ctx(_OB_UP, atr_val=4.0, max_dist_atr=0.5)
    assert wide.ok(6, +1, None, 102.0) is True


def test_ob_fvg_rejects_missing_level_bad_atr_and_index():
    df = _frame(_OB_UP)
    ctx = ObFvgCtx(df, np.full(len(df), 4.0))
    assert ctx.ok(6, +1, None, None) is False
    assert ctx.ok(6, +1, None, float("nan")) is False
    bad = ObFvgCtx(df, np.full(len(df), np.nan))
    assert bad.ok(6, +1, None, 100.0) is False
    assert ctx.ok(-1, +1, None, 100.0) is False
    assert ctx.ok(len(df), +1, None, 100.0) is False


def test_ob_fvg_factory_and_registry():
    df = _frame(_OB_UP)
    atr = np.full(len(df), 4.0)
    ctxs = build_gate_contexts(df, atr, ("ob_fvg",))
    assert isinstance(ctxs["ob_fvg"], ObFvgCtx)
    assert "ob_fvg" in GATES
    assert apply_gates(("ob_fvg",), ctxs, 6, +1, None, 100.0) is True
    assert apply_gates(("ob_fvg",), ctxs, 6, +1, None, 102.0) is False


def test_integration_ob_fvg_subset():
    m15, source, atr, builder = _r1_setup()
    pure = gen_mode_heuristic(m15, source, atr, builder)
    assert len(pure) > 0
    ctxs = build_gate_contexts(m15, atr, ("ob_fvg",), builder=builder)
    gated = gen_mode_heuristic(m15, source, atr, builder,
                               gates=("ob_fvg",), gate_ctxs=ctxs)
    assert set(_keys(gated)) <= set(_keys(pure))
    assert len(gated) <= len(pure)


#-- gate rsi_div ---------------------------------------------------------------
def _bars(closes, wicks, wick_up=0.6):
    """OHLC com opens = close anterior; low = min(o,c) - wick (wick abaixo)."""
    opens = [closes[0]] + list(closes[:-1])
    rows = []
    for o, c, w in zip(opens, closes, wicks):
        rows.append((o, max(o, c) + wick_up, min(o, c) - w, c))
    return rows


def _mirror(rows):
    """Espelho price' = -price (low'=-high, high'=-low; RSI' = 100-RSI)."""
    return [(-o, -l, -h, -c) for (o, h, l, c) in rows]


# BULL: queda forte -> p1=14 (L1=86.1, RSI 0), rally, retrace raso ->
# p2=29 (L2=85.8 < L1, RSI 27.4) = div de alta. n=32, confirm p2 = 31.
_BULL_CLOSES = [
    100.0, 98.8, 97.6, 96.4, 95.2, 94.0, 92.8, 91.6, 90.5, 89.5,
    88.6, 87.9, 87.3, 86.9, 86.6,
    88.2, 89.8, 91.4, 93.0, 94.4, 95.6, 96.5, 97.1,
    96.4, 95.4, 94.2, 92.8, 91.2, 89.4,
    87.6,
    88.4, 89.0,
]
_BULL_WICKS = [0.3] * len(_BULL_CLOSES)
_BULL_WICKS[14] = 0.5          # L1 = 86.6 - 0.5 = 86.1
_BULL_WICKS[29] = 1.8          # L2 = 87.6 - 1.8 = 85.8 < L1
_BULL = _bars(_BULL_CLOSES, _BULL_WICKS)

# NODIV: rally -> p1=14 (RSI 41.2), bounce -> crash 21..29 (RSI 10.8) ->
# preco LL mas RSI LL -> sem div. Mesma estrutura de pivos.
_NODIV_CLOSES = [
    100.0, 101.0, 102.0, 103.0, 104.0, 104.8, 105.4,
    104.4, 103.4, 102.4, 101.4, 100.4, 99.4, 98.5, 97.7,
    98.5, 99.3, 100.0, 100.6, 101.0, 101.3,
    99.5, 97.3, 94.7, 91.7, 88.3, 84.5, 80.3, 75.7, 70.7,
    72.0, 73.2,
]
_NODIV_WICKS = [0.3] * len(_NODIV_CLOSES)
_NODIV_WICKS[14] = 0.8
_NODIV_WICKS[29] = 0.8
_NODIV = _bars(_NODIV_CLOSES, _NODIV_WICKS)

_BEAR = _mirror(_BULL)         # div de baixa p/ SHORT (RSI' = 100-RSI)
_BEAR_NODIV = _mirror(_NODIV)

# GUARD: p1=10 com RSI placeholder 50.0 (pos < 14), p2=20 com RSI 89.5 >
# 50 e L2=94.1 < L1=94.6 — sem o guard de `pos >= 14` a div passaria.
_GUARD_CLOSES = ([100.0] * 11
                 + [101.0, 102.0, 103.0, 104.0, 104.5, 104.8, 105.0,
                    105.0, 104.8, 104.6]
                 + [104.7, 104.9])
_GUARD_WICKS = [0.3] * len(_GUARD_CLOSES)
_GUARD_WICKS[10] = 5.4         # L1 = 100 - 5.4 = 94.6
_GUARD_WICKS[20] = 10.5        # L2 = 104.6 - 10.5 = 94.1 < L1
_GUARD = _bars(_GUARD_CLOSES, _GUARD_WICKS)

# MONO: monotone -> sem pivos de nenhum lado.
_MONO = _bars([100.0 + 0.5 * k for k in range(30)], [0.3] * 30)


def _rsi_ctx(rows) -> RsiDivCtx:
    return RsiDivCtx(_frame(rows))


def _ref_rsi(closes, period=14):
    """Copia fiel de boom/decision.py::rsi:18-41 (paridade do port; D15
    proibe importar strategies — a referencia vive aqui)."""
    if len(closes) < period + 1:
        return 50.0
    avg_gain = 0.0
    avg_loss = 0.0
    for i in range(1, period + 1):
        delta = closes[i] - closes[i - 1]
        if delta > 0:
            avg_gain += delta
        else:
            avg_loss -= delta
    avg_gain /= period
    avg_loss /= period
    for i in range(period + 1, len(closes)):
        delta = closes[i] - closes[i - 1]
        gain = delta if delta > 0 else 0.0
        loss = -delta if delta < 0 else 0.0
        avg_gain = (avg_gain * (period - 1) + gain) / period
        avg_loss = (avg_loss * (period - 1) + loss) / period
    if avg_loss == 0.0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)


def test_rsi_series_parity_with_decision_rsi():
    """Port fiel: rsi_series[t] == decision.rsi(closes[:t+1]) em todo t."""
    rng = np.random.default_rng(7)
    walk = 100.0 + np.cumsum(rng.normal(0, 1.0, 400))
    for closes in (walk, np.asarray(_BULL_CLOSES, dtype=float)):
        got = rsi_series(closes)
        for t in range(len(closes)):
            assert abs(got[t] - _ref_rsi(closes[: t + 1])) < 1e-9, t


def test_rsi_div_bull_divergence_passes_long_only():
    ctx = _rsi_ctx(_BULL)                 # p1=14 (RSI 0), p2=29 (RSI 27.4)
    assert ctx.ok(31, +1) is True         # confirm p2 = 29+2
    assert ctx.ok(31, -1) is False        # lado errado (sem pivot high)
    assert ctx.ok(31, 0) is False         # direcao invalida


def test_rsi_div_requires_pair_confirmed():
    ctx = _rsi_ctx(_BULL)
    assert ctx.ok(30, +1) is False        # p2+1: p2 ainda nao confirmado
    assert ctx.ok(16, +1) is False        # so p1 confirmado (c < 1)
    assert ctx.ok(15, +1) is False        # nem p1 confirmado ainda


def test_rsi_div_price_ll_but_rsi_ll_rejected():
    ctx = _rsi_ctx(_NODIV)                # L2 < L1 mas RSI 10.8 < 41.2
    assert ctx.ok(31, +1) is False


def test_rsi_div_bear_mirrors_bull():
    ctx = _rsi_ctx(_BEAR)                 # HH + RSI LH (RSI' = 100-RSI)
    assert ctx.ok(31, -1) is True
    assert ctx.ok(31, +1) is False
    nodiv = _rsi_ctx(_BEAR_NODIV)         # HH + RSI HH -> sem div
    assert nodiv.ok(31, -1) is False


def test_rsi_div_requires_real_rsi_on_previous_pivot():
    """p1=10 < 14: RSI da origem seria o placeholder 50.0 -> gate fechado."""
    ctx = _rsi_ctx(_GUARD)
    df = _frame(_GUARD)
    pos_l, lvl_l = pivots_2_2(df["high"].to_numpy(float),
                              df["low"].to_numpy(float))[2:]
    assert int(pos_l[0]) == 10            # cenario: p1 fora do RSI real
    assert ctx.rsi[int(pos_l[0])] == 50.0  # placeholder da origem
    # as relacoes de div EXISTIRIAM sem o guard: L2 < L1 e RSI[p2] > 50
    assert float(lvl_l[-1]) < float(lvl_l[0])
    assert ctx.rsi[int(pos_l[-1])] > 50.0
    assert ctx.ok(22, +1) is False


def test_rsi_div_rejects_no_pivots_and_bad_index():
    ctx = _rsi_ctx(_MONO)
    assert ctx.ok(29, +1) is False
    assert ctx.ok(29, -1) is False
    bull = _rsi_ctx(_BULL)
    assert bull.ok(-1, +1) is False
    assert bull.ok(32, +1) is False       # n = 32


def test_rsi_div_factory_and_registry():
    df = _frame(_BULL)
    atr = np.full(len(df), 4.0)
    ctxs = build_gate_contexts(df, atr, ("rsi_div",))
    assert isinstance(ctxs["rsi_div"], RsiDivCtx)
    assert "rsi_div" in GATES
    assert apply_gates(("rsi_div",), ctxs, 31, +1) is True
    assert apply_gates(("rsi_div",), ctxs, 31, -1) is False


def test_integration_rsi_div_subset():
    m15, source, atr, builder = _r1_setup()
    pure = gen_mode_heuristic(m15, source, atr, builder)
    assert len(pure) > 0
    ctxs = build_gate_contexts(m15, atr, ("rsi_div",), builder=builder)
    gated = gen_mode_heuristic(m15, source, atr, builder,
                               gates=("rsi_div",), gate_ctxs=ctxs)
    assert set(_keys(gated)) <= set(_keys(pure))
    assert len(gated) <= len(pure)


#-- grade D48 (amend D27: janela de idade do par) ----------------------------
# AGE: 3 fundos - p1=14 (L1=86.1, RSI 0), p2=29 (L2=85.8 < L1,
# RSI 27.4) = par (14,29) DIVERGE; p3=41 (L3=86.1 > L2 = sem LL) = par
# (29,41) NAO diverge. p3 confirmado em i=43; idade do par 1 ate i=43: 14.
_AGE_CLOSES = _BULL_CLOSES + [
    90.5, 92.0, 93.2, 94.0, 93.4, 92.0,      # 32..37 rally
    90.6, 89.4, 88.6,                        # 38..40 queda
    87.6,                                    # 41 bottom (wick 1.5)
    88.4, 89.4, 90.4, 91.2, 91.6,            # 42..46 rally
]
_AGE_WICKS = [0.3] * len(_AGE_CLOSES)
_AGE_WICKS[14] = 0.5
_AGE_WICKS[29] = 1.8
_AGE_WICKS[41] = 1.5
_AGE = _bars(_AGE_CLOSES, _AGE_WICKS)


def test_rsi_div_age_window_takes_recent_divergent_pair():
    """D48: o par mais recente (29,41) nao diverge; o anterior (14,29)
    diverge e cabe na janela -> com age passa, no default D27 nao."""
    df = _frame(_AGE)
    pos_l = pivots_2_2(df["high"].to_numpy(float),
                       df["low"].to_numpy(float))[2]
    assert [int(p) for p in pos_l] == [14, 29, 41]   # cenario travado
    ctx = RsiDivCtx(df)                     # default D27 (sem janela)
    assert ctx.ok(43, +1) is False          # so (29,41): L3 > L2, sem div
    aged = RsiDivCtx(df, age_bars=14)       # janela alcana p2=29 (43-29)
    assert aged.ok(43, +1) is True          # acha (14,29): L2<L1 + div
    young = RsiDivCtx(df, age_bars=13)      # nenhum par com idade <= 13
    assert young.ok(43, +1) is False
    assert aged.ok(43, -1) is False         # lado errado (sem pivot high)
    old = RsiDivCtx(df, age_bars=48)        # monotonico: >= que age=14
    assert old.ok(43, +1) is True


def test_rsi_div_age_window_default_parity_d27():
    """age_bars=None (default) continua identico ao D27: so o par mais
    recente; com janela generosa no fixture de 1 par, mesmo resultado."""
    default = _rsi_ctx(_BULL)
    aged = RsiDivCtx(_frame(_BULL), age_bars=48)
    assert aged.age_bars == 48
    for i in range(len(_BULL)):
        for d in (+1, -1):
            assert default.ok(i, d) == aged.ok(i, d), (i, d)


def test_rsi_div_factory_exposes_age_param_d48():
    df = _frame(_BULL)
    atr = np.full(len(df), 4.0)
    ctxs = build_gate_contexts(df, atr, ("rsi_div",))
    assert isinstance(ctxs["rsi_div"], RsiDivCtx)
    assert ctxs["rsi_div"].age_bars is None          # default D27
    ctxs2 = build_gate_contexts(df, atr, ("rsi_div",), rsi_age_bars=48)
    assert ctxs2["rsi_div"].age_bars == 48           # grade D48
    assert apply_gates(("rsi_div",), ctxs2, 31, +1) is True
    with pytest.raises(ValueError):                 # guarda D48 (>= 2)
        RsiDivCtx(df, age_bars=1)


#-- gate ma_cross --------------------------------------------------------------
class _FakeMaBuilder:
    """Duck-type do FeatureBuilder p/ isolar MaCrossCtx (D28)."""

    def __init__(self, state, h1_bias=None):
        self.ema9_21_state = np.asarray(state, dtype=np.int64)
        n = int(self.ema9_21_state.size)
        self.h1_bias = (np.zeros(n, dtype=np.int64) if h1_bias is None
                        else np.asarray(h1_bias, dtype=np.int64))
        self.n = n


def _ma_ctx(state, h1_bias=None) -> MaCrossCtx:
    return MaCrossCtx(_FakeMaBuilder(state, h1_bias))


def _state_arr(n=40, ones_from=None, ones_to=None, fill=0):
    """Vetor de estado com `fill` e +1 (ou -1 via fill) em [from, to)."""
    arr = np.full(n, fill, dtype=np.int64)
    if ones_from is not None:
        arr[ones_from: n if ones_to is None else ones_to] = 1
    return arr


def test_ma_cross_fresh_cross_passes_long():
    # troca 0 -> +1 na barra 30; fresco em i=30..35 (K=6, j >= i-5)
    ctx = _ma_ctx(_state_arr(ones_from=30))
    assert ctx.ok(30, +1) is True        # cruzou na própria barra fechada
    assert ctx.ok(35, +1) is True        # i-j = 5 = K-1 (borda fresca)
    assert ctx.ok(36, +1) is False       # i-j = 6 > K-1
    assert ctx.ok(30, -1) is False       # lado errado
    assert ctx.ok(30, 0) is False        # direcao invalida


def test_ma_cross_stale_cross_fails():
    # state +1 desde a barra 10: sem h1_bias, K=6 não cobre i=30
    ctx = _ma_ctx(_state_arr(ones_from=10))
    assert ctx.ok(30, +1) is False


def test_ma_cross_fresh_window_boundary():
    # troca na barra 25: i=30 passa (5 <= K-1), i=31 falha (6 > K-1)
    ctx = _ma_ctx(_state_arr(ones_from=25))
    assert ctx.ok(30, +1) is True
    assert ctx.ok(31, +1) is False


def test_ma_cross_h1_bias_passes_alone():
    """Ramo B do D28: h1_bias alinhado passa SEM o state M15."""
    # state oposto (-1) o tempo todo -> ramo A fecha; ramo B decide
    opp = np.full(40, -1, dtype=np.int64)
    h1 = np.zeros(40, dtype=np.int64)
    h1[30] = +1
    ctx = _ma_ctx(opp, h1)
    assert ctx.ok(30, +1) is True        # h1 alinhado, state oposto
    # state em zona morta (0) -> mesmo resultado
    dead = np.zeros(40, dtype=np.int64)
    assert _ma_ctx(dead, h1).ok(30, +1) is True
    # h1 do lado errado nao ajuda
    assert ctx.ok(30, -1) is False


def test_ma_cross_neutral_or_opposite_state_fails_without_h1():
    # state 0 (morta) e h1 neutro -> ramo A e B fechados
    assert _ma_ctx(np.zeros(40, dtype=np.int64)).ok(30, +1) is False
    # state oposto e h1 neutro -> fechado
    opp = np.full(40, -1, dtype=np.int64)
    assert _ma_ctx(opp).ok(30, +1) is False
    assert _ma_ctx(opp).ok(30, -1) is False  # state -1 mas sem frescor


def test_ma_cross_dead_zone_is_not_a_favor():
    # troca fresca 1 -> 0 na barra 30: zona morta nao e direcao (D28)
    state = np.ones(40, dtype=np.int64)
    state[30:] = 0
    ctx = _ma_ctx(state)
    assert ctx.ok(30, +1) is False


def test_ma_cross_bear_mirrors_bull():
    # troca 0 -> -1 na barra 30 -> SHORT fresco
    state = np.zeros(40, dtype=np.int64)
    state[30:] = -1
    bear = _ma_ctx(state)
    assert bear.ok(30, -1) is True
    assert bear.ok(30, +1) is False
    # h1 espelhado (state oposto o tempo todo, so o h1 decide)
    h1 = np.zeros(40, dtype=np.int64)
    h1[30] = -1
    assert _ma_ctx(np.full(40, 1, dtype=np.int64), h1).ok(30, -1) is True


def test_ma_cross_rejects_bad_direction_and_index():
    ctx = _ma_ctx(_state_arr(ones_from=30))
    assert ctx.ok(30, 0) is False
    assert ctx.ok(-1, +1) is False
    assert ctx.ok(40, +1) is False        # n = 40


def test_ma_cross_factory_and_registry():
    m15, _src, atr, builder = _r1_setup()
    with pytest.raises(ValueError):        # builder obrigatorio (D28)
        build_gate_contexts(m15, atr, ("ma_cross",))
    ctxs = build_gate_contexts(m15, atr, ("ma_cross",), builder=builder)
    assert isinstance(ctxs["ma_cross"], MaCrossCtx)
    assert "ma_cross" in GATES
    # apply_gates com contexto deterministico
    c = {"ma_cross": _ma_ctx(_state_arr(ones_from=30))}
    assert apply_gates(("ma_cross",), c, 30, +1) is True
    assert apply_gates(("ma_cross",), c, 30, -1) is False


def test_integration_ma_cross_subset():
    m15, source, atr, builder = _r1_setup()
    pure = gen_mode_heuristic(m15, source, atr, builder)
    assert len(pure) > 0
    ctxs = build_gate_contexts(m15, atr, ("ma_cross",), builder=builder)
    gated = gen_mode_heuristic(m15, source, atr, builder,
                               gates=("ma_cross",), gate_ctxs=ctxs)
    assert set(_keys(gated)) <= set(_keys(pure))
    assert len(gated) <= len(pure)


#-- gate ltf -------------------------------------------------------------------
def _m5(rows) -> pd.DataFrame:
    idx = pd.date_range("2026-01-01 00:00", periods=len(rows), freq="5min")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"],
                        index=idx)


def _flat_m5_rows(n=15, close=100.0):
    """n barras M5 (00:00..) com OHLC planas em `close`."""
    return [(close, close + 0.5, close - 0.5, close)] * n


def _ltf_ctx(m5_rows, atr_val=4.0, n_m15=3,
             m15_start="2026-01-01 01:00") -> LtfCtx:
    """LtfCtx sintético: m15 começa às 01:00 (18 barras M5 de história).

    m5 com 15 barras (00:00..01:10) fecha em 00:05..01:15 — a barra m15
    i=0 (fecha 01:15) mapeia o último M5 (índice 14); i=1,2 (fechos
    01:30/01:45) reusam o idx 14 (ffill do último fechado — dataset
    terminou). Para testar "sem M5 mapeado", usar m15_start anterior ao
    primeiro fecho M5 (ver test_ltf_mapping_only_by_close_time).
    """
    m5 = m5_rows if isinstance(m5_rows, pd.DataFrame) else _m5(m5_rows)
    idx = pd.date_range(m15_start, periods=n_m15, freq="15min")
    m15 = pd.DataFrame(
        {"open": np.full(n_m15, 100.0), "high": np.full(n_m15, 100.5),
         "low": np.full(n_m15, 99.5), "close": np.full(n_m15, 100.0)},
        index=idx)
    atr = np.full(n_m15, float(atr_val))
    return LtfCtx(m15, m5, atr)


def test_ltf_mapping_only_by_close_time():
    """D29: último M5 FECHADO (time+5min) <= fecho da M15; nada além."""
    ctx = _ltf_ctx(_flat_m5_rows(), n_m15=4,
                   m15_start="2025-12-31 23:45")
    # i=0 fecha 00:00 -> antes do 1º fecho M5 (00:05) -> -1;
    # i=1 fecha 00:15 -> idx 2 (abre 00:10); i=2 -> 5; i=3 -> 8
    assert ctx.m5_idx.tolist() == [-1, 2, 5, 8]
    assert ctx.ok(0, +1) is False            # sem M5 fechado -> fechado
    assert ctx.ok(1, +1) in (True, False)    # mapeado, avaliado
    # dataset "curto": depois do último fecho M5 o idx faz ffill (14)
    ff = _ltf_ctx(_flat_m5_rows())
    assert ff.m5_idx.tolist() == [14, 14, 14]


def test_ltf_ema_branch_passes_long():
    # closes planas 100 (ema=100) e ultimo M5 fecha 101 -> c > ema
    rows = _flat_m5_rows()
    rows[14] = (100.0, 101.5, 99.8, 101.0)
    ctx = _ltf_ctx(rows)
    assert ctx.ok(0, +1) is True
    assert ctx.ok(0, -1) is False            # c > ema nao e a favor SHORT
    assert ctx.ok(0, 0) is False             # direcao invalida


def test_ltf_ema_branch_bear_mirrors():
    rows = _flat_m5_rows()
    rows[14] = (100.0, 100.2, 99.0, 99.0)    # fecha abaixo da ema
    ctx = _ltf_ctx(rows)
    assert ctx.ok(0, -1) is True
    assert ctx.ok(0, +1) is False


def test_ltf_ema_equality_is_not_a_favor():
    # closes 100 o tempo todo -> close == ema nos dois lados (estrito)
    ctx = _ltf_ctx(_flat_m5_rows())
    assert ctx.ok(0, +1) is False
    assert ctx.ok(0, -1) is False


def test_ltf_reaction_branch_passes_long():
    """Ramo B do D29: piercing + fecho de volta em level (espelho _reaction).

    História em 110 -> ema alta, ramo A LONG fechado; com level a vela
    M5 de reação decide; sem level o gate fecha (prova que foi o ramo B).
    """
    rows = _flat_m5_rows(close=110.0)
    rows[14] = (100.5, 101.5, 99.0, 101.0)   # low <= 100+1, fecha > 100
    ctx = _ltf_ctx(rows)
    assert ctx.ok(0, +1, None, 100.0) is True
    assert ctx.ok(0, +1, None, None) is False   # ramo A sozinho nao passa


def test_ltf_reaction_branch_bear_mirrors():
    rows = _flat_m5_rows(close=90.0)
    rows[14] = (99.5, 101.0, 98.5, 98.0)     # high >= 99-1, fecha < 99
    ctx = _ltf_ctx(rows)
    assert ctx.ok(0, -1, None, 99.0) is True
    assert ctx.ok(0, -1, None, None) is False   # ramo A sozinho nao passa


def test_ltf_reaction_requires_piercing_within_tol():
    # tol = 0.25*ATR[4.0] = 1.0; low 101.1 > 100+1 nao penetra a linha
    rows = _flat_m5_rows(close=110.0)
    rows[14] = (101.5, 102.5, 101.1, 102.0)
    ctx = _ltf_ctx(rows, atr_val=4.0)
    assert ctx.ok(0, +1, None, 100.0) is False


def test_ltf_no_dataset_closes_gate():
    rows = _flat_m5_rows()
    m5 = _m5(rows)
    idx = pd.date_range("2026-01-01 01:00", periods=3, freq="15min")
    m15 = pd.DataFrame(
        {"open": np.full(3, 100.0), "high": np.full(3, 100.5),
         "low": np.full(3, 99.5), "close": np.full(3, 100.0)}, index=idx)
    atr = np.full(3, 4.0)
    ctx = LtfCtx(m15, None, atr)             # sem dataset m5 (D29/D28)
    assert ctx.has_m5 is False
    assert ctx.ok(0, +1, None, 100.0) is False
    assert ctx.ok(0, -1, None, 100.0) is False


def test_ltf_rejects_bad_direction_index_atr():
    ctx = _ltf_ctx(_flat_m5_rows())
    assert ctx.ok(0, 0) is False
    assert ctx.ok(-1, +1) is False
    assert ctx.ok(3, +1) is False             # n_m15 = 3
    bad = _ltf_ctx(_flat_m5_rows())
    bad.atr = np.full(3, np.nan)
    assert bad.ok(0, +1, None, 100.0) is False


def test_ltf_factory_and_registry():
    m15, _src, atr, _builder = _r1_setup()
    with pytest.raises(ValueError):           # m5 obrigatorio (D29)
        build_gate_contexts(m15, atr, ("ltf",))
    n5 = len(m15) * 3
    idx = pd.date_range(m15.index[0], periods=n5, freq="5min")
    t = np.arange(n5)
    close = 100.0 + 2.0 * np.sin(t * 0.35 / 3.0)
    open_ = np.roll(close, 1)
    open_[0] = close[0]
    m5 = pd.DataFrame(
        {"open": open_, "high": np.maximum(open_, close) + 1.0,
         "low": np.minimum(open_, close) - 1.0, "close": close,
         "volume": np.full(n5, 100.0)}, index=idx)
    ctxs = build_gate_contexts(m15, atr, ("ltf",), m5=m5)
    assert isinstance(ctxs["ltf"], LtfCtx)
    assert "ltf" in GATES
    # apply_gates com contexto deterministico (igualdade fecha; alta passa)
    closed = {"ltf": _ltf_ctx(_flat_m5_rows())}
    assert apply_gates(("ltf",), closed, 0, +1) is False
    rows = _flat_m5_rows()
    rows[14] = (100.0, 101.5, 99.8, 101.0)
    open_ctx = {"ltf": _ltf_ctx(rows)}
    assert apply_gates(("ltf",), open_ctx, 0, +1) is True
    assert apply_gates(("ltf",), open_ctx, 0, -1) is False


def test_integration_ltf_subset():
    m15, source, atr, builder = _r1_setup()
    pure = gen_mode_heuristic(m15, source, atr, builder)
    assert len(pure) > 0
    n5 = len(m15) * 3
    idx = pd.date_range(m15.index[0], periods=n5, freq="5min")
    t = np.arange(n5)
    close = 100.0 + 2.0 * np.sin(t * 0.35 / 3.0)
    open_ = np.roll(close, 1)
    open_[0] = close[0]
    m5 = pd.DataFrame(
        {"open": open_, "high": np.maximum(open_, close) + 1.0,
         "low": np.minimum(open_, close) - 1.0, "close": close,
         "volume": np.full(n5, 100.0)}, index=idx)
    ctxs = build_gate_contexts(m15, atr, ("ltf",), m5=m5)
    gated = gen_mode_heuristic(m15, source, atr, builder,
                               gates=("ltf",), gate_ctxs=ctxs)
    assert set(_keys(gated)) <= set(_keys(pure))
    assert len(gated) <= len(pure)
    # gate nao e vazio neste cenario (EMA9 M5 alterna o lado)
    assert any(ctxs["ltf"].ok(s.entry_bar, s.direction, None, s.level)
               for s in pure)


#-- gate diag_angle (ANALISE-INCLINACAO-PERNAS §2.4) --------------------------
def _zone(zid="D0", kind="diagonal", angle=None, price=100.0):
    """Zone sintetica p/ o gate (price_fn constante)."""
    return Zone(id=zid, kind=kind, source="zonemap",
                _price_fn=lambda idx, _p=price: np.full(
                    np.asarray(idx).shape, _p, dtype=float),
                angle_deg=angle)


def test_diag_angle_steep_passes_and_shallow_fails():
    ctx = DiagAngleCtx()                       # default 30 graus
    assert ctx.ok(10, +1, _zone(angle=-45.0)) is True    # steep rising
    assert ctx.ok(10, -1, _zone(angle=63.43)) is True    # steep falling
    assert ctx.ok(10, +1, _zone(angle=26.57)) is False   # rasa (Gann 0.5)
    assert ctx.ok(10, +1, _zone(angle=-14.04)) is False  # rasa
    # horizontais e angulo desconhecido PASSAM (estudo so mediu diagonais)
    assert ctx.ok(10, +1, _zone(kind="horizontal", angle=None)) is True
    assert ctx.ok(10, +1, _zone(angle=None)) is True
    assert ctx.ok(10, +1, None) is True


def test_diag_angle_exclude_ids_and_min_calibravel():
    ctx = DiagAngleCtx(exclude=("D2",))
    assert ctx.ok(10, +1, _zone(zid="D2", angle=-45.0)) is False
    assert ctx.ok(10, +1, _zone(zid="D3", angle=-45.0)) is True
    # exclusao so afeta diagonais (ids de horizontais nao sao alvo do estudo)
    assert ctx.ok(10, +1, _zone(zid="D2", kind="horizontal")) is True
    # limiar calibravel (default do estudo = 30)
    assert ANGLE_MIN_DEG == 30.0
    strict = DiagAngleCtx(min_angle_deg=45.0)
    assert strict.ok(10, +1, _zone(angle=44.0)) is False
    assert strict.ok(10, +1, _zone(angle=45.0)) is True


def test_diag_angle_factory_and_registry():
    m15, _src, atr, builder = _r1_setup()
    ctxs = build_gate_contexts(m15, atr, ("diag_angle",))   # sem builder/m5
    assert isinstance(ctxs["diag_angle"], DiagAngleCtx)
    assert "diag_angle" in GATES
    # exclude/min passam pela fabrica
    ctxs2 = build_gate_contexts(m15, atr, ("diag_angle",),
                                diag_angle_min=45.0, diag_exclude=("D2",))
    assert ctxs2["diag_angle"].min_angle_deg == 45.0
    assert ctxs2["diag_angle"].exclude == frozenset({"D2"})


def _r1_setup_diag(angle, zid="D0"):
    """Cenario R1: diagonal em 100 (alvo do gate) + linha 110 de TP.

    A linha extra e obrigatoria: `_tp_beyond` precisa de uma linha alem
    de `MIN_RR*risk` senao `_make_signal` devolve None (populacao vazia).
    Sinais de compra caem na diagonal; a horizontal em 110 fica longe do
    preco (~100) e nao gera sinal.
    """
    m15, _src, atr, builder = _r1_setup()
    source = _StaticSource([
        _zone(zid=zid, angle=angle, price=100.0),
        _const_zone("H1", 110.0, "zonemap"),
    ])
    return m15, source, atr, builder


def test_integration_diag_angle_subset():
    # steep: gate passa em tudo -> identico a R1 pura
    m15, source, atr, builder = _r1_setup_diag(angle=-45.0)
    pure = gen_mode_heuristic(m15, source, atr, builder)
    assert len(pure) > 0 and all(s.zone_id == "D0" for s in pure)
    ctxs = build_gate_contexts(m15, atr, ("diag_angle",))
    gated = gen_mode_heuristic(m15, source, atr, builder,
                               gates=("diag_angle",), gate_ctxs=ctxs)
    assert _keys(gated) == _keys(pure)
    # rasa: elimina todos os sinais da diagonal (nunca troca de lado)
    m15b, sourceb, atrb, builderb = _r1_setup_diag(angle=-10.0)
    pureb = gen_mode_heuristic(m15b, sourceb, atrb, builderb)
    ctxsb = build_gate_contexts(m15b, atrb, ("diag_angle",))
    gatedb = gen_mode_heuristic(m15b, sourceb, atrb, builderb,
                                gates=("diag_angle",), gate_ctxs=ctxsb)
    assert len(pureb) > 0 and gatedb == []
    # id excluido (D2 do estudo): steep nao salva
    m15c, sourcec, atrc, builderc = _r1_setup_diag(angle=-45.0, zid="D2")
    purec = gen_mode_heuristic(m15c, sourcec, atrc, builderc)
    ctxsc = build_gate_contexts(m15c, atrc, ("diag_angle",),
                                diag_exclude=("D2",))
    gatedc = gen_mode_heuristic(m15c, sourcec, atrc, builderc,
                                gates=("diag_angle",), gate_ctxs=ctxsc)
    assert len(purec) > 0 and gatedc == []


#-- gate diag_reject (D42: P(REJECT) do zone_model_v2, injetado) --------------
def test_diag_reject_pass_block_and_horizontal():
    """Semantica D42: diagonal exige p >= min; horizontal passa sempre."""
    ctx = DiagRejectCtx({(10, "D0"): 0.8})          # default 0.5
    assert DIAG_REJECT_MIN == 0.5
    assert ctx.ok(10, +1, _zone(zid="D0")) is True   # p >= min
    assert ctx.ok(10, -1, _zone(zid="D0")) is True   # direcao irrelevante
    # horizontais e zone ausente PASSAM sempre (convencao D41)
    assert ctx.ok(10, +1, _zone(zid="H0", kind="horizontal")) is True
    assert ctx.ok(10, +1, None) is True
    # diagonal SEM score = bloqueada (fail-closed, precedente D29)
    assert ctx.ok(11, +1, _zone(zid="D0")) is False
    assert DiagRejectCtx({}).ok(10, +1, _zone(zid="D0")) is False
    # limiar exato (>=) na fronteira e grade calibravel {0.5,0.65,0.8}
    assert DiagRejectCtx({(10, "D0"): 0.5}).ok(10, +1, _zone(zid="D0")) is True
    assert DiagRejectCtx({(10, "D0"): 0.65},
                         min_score=0.8).ok(10, +1, _zone(zid="D0")) is False
    assert DiagRejectCtx({(10, "D0"): 0.8},
                         min_score=0.8).ok(10, +1, _zone(zid="D0")) is True
    # score nao-finito bloqueia (nunca NaN-passa)
    assert DiagRejectCtx({(10, "D0"): float("nan")}
                         ).ok(10, +1, _zone(zid="D0")) is False


def test_diag_reject_factory_and_registry():
    m15, _src, atr, _builder = _r1_setup()
    assert "diag_reject" in GATES
    # sem scores -> ValueError (espelho do ltf/m5; D15: injecao obrigatoria)
    with pytest.raises(ValueError, match="scores"):
        build_gate_contexts(m15, atr, ("diag_reject",))
    ctxs = build_gate_contexts(m15, atr, ("diag_reject",),
                               diag_reject_scores={(0, "D0"): 0.9},
                               diag_reject_min=0.8)
    ctx = ctxs["diag_reject"]
    assert isinstance(ctx, DiagRejectCtx)
    assert ctx.min_score == 0.8
    assert ctx.scores[(0, "D0")] == 0.9


def test_diag_reject_no_lookahead_spike_futuro():
    """Mandamento no-look-ahead: veredito em i usa SO a chave (i, zone_id)."""
    z = _zone(zid="D0")
    spiked = {(10, "D0"): 0.4, (11, "D0"): 0.99}   # score so no futuro
    ctx = DiagRejectCtx(spiked)
    assert ctx.ok(10, +1, z) is False              # spike futuro nao resgata
    assert DiagRejectCtx({(11, "D0"): 0.99}).ok(10, +1, z) is False
    assert ctx.ok(11, +1, z) is True               # a propria barra: passa


def _scores_for(sigs, p, zid=None):
    return {(s.entry_bar, zid or s.zone_id): p for s in sigs}


def test_integration_diag_reject_subset():
    # horizontais (z_lo/z_hi, _const_zone kind=horizontal): passam ate
    # com scores VAZIOS -> gated idêntico a R1 pura
    m15, source, atr, builder = _r1_setup()
    pure = gen_mode_heuristic(m15, source, atr, builder)
    assert len(pure) > 0
    assert set(s.zone_id for s in pure) <= {"z_lo", "z_hi"}
    ctxs = build_gate_contexts(m15, atr, ("diag_reject",),
                               diag_reject_scores={})
    gated = gen_mode_heuristic(m15, source, atr, builder,
                               gates=("diag_reject",), gate_ctxs=ctxs)
    assert _keys(gated) == _keys(pure)

    # diagonais (D0): p alto mantem tudo; sem score corta tudo (fail-closed)
    m15d, sourced, atrd, builderd = _r1_setup_diag(angle=-45.0)
    pured = gen_mode_heuristic(m15d, sourced, atrd, builderd)
    assert len(pured) > 0 and all(s.zone_id == "D0" for s in pured)
    ctxs_hi = build_gate_contexts(
        m15d, atrd, ("diag_reject",),
        diag_reject_scores=_scores_for(pured, 0.9))
    gated_hi = gen_mode_heuristic(m15d, sourced, atrd, builderd,
                                  gates=("diag_reject",), gate_ctxs=ctxs_hi)
    assert _keys(gated_hi) == _keys(pured)
    ctxs_lo = build_gate_contexts(m15d, atrd, ("diag_reject",),
                                  diag_reject_scores={})
    gated_lo = gen_mode_heuristic(m15d, sourced, atrd, builderd,
                                  gates=("diag_reject",), gate_ctxs=ctxs_lo)
    assert gated_lo == []

    # filtro seletivo: so a 1a metade dos sinais com p alto -> subconjunto
    half = len(pured) // 2
    ctxs_half = build_gate_contexts(
        m15d, atrd, ("diag_reject",),
        diag_reject_scores=_scores_for(pured[:half], 0.9))
    gated_half = gen_mode_heuristic(m15d, sourced, atrd, builderd,
                                    gates=("diag_reject",),
                                    gate_ctxs=ctxs_half)
    assert _keys(gated_half) == _keys(pured)[:half]


#-- gate top_down (D58: viés D1 causal) ---------------------------------------
def _top_down_frame(days=60, trend=1.0, crash_last_day=False):
    """m15 sintético com `days` dias; close com inclinacao `trend`/barra.

    trend>0 = alta (viés D1 bull), trend<0 = baixa (bear), 0 = plano
    (neutro). crash_last_day: ultimo dia desaba (volta o ganho do dia
    e mais) p/ testar que o dia so entra depois do fecho.
    """
    n = days * 96
    t = np.arange(n, dtype=float)
    close = 100.0 + trend * 0.01 * t
    if crash_last_day:
        last = float(close[-97])
        close[-96:] = last - 5.0 * np.arange(1, 97)
    open_ = np.roll(close, 1)
    open_[0] = close[0]
    high = np.maximum(open_, close) + 1.5
    low = np.minimum(open_, close) - 1.5
    idx = pd.date_range("2026-01-01", periods=n, freq="15min")
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close,
         "volume": np.full(n, 100.0)},
        index=idx,
    )


def _td_ctx(m15, fast=TOP_DOWN_FAST, slow=TOP_DOWN_SLOW) -> TopDownCtx:
    return TopDownCtx(m15, fast=fast, slow=slow)


def test_top_down_bull_bias_passes_long_blocks_short():
    m15 = _top_down_frame(days=60, trend=1.0)
    ctx = _td_ctx(m15)
    last = len(m15) - 1
    assert ctx.bias[last] == 1              # alta -> viés D1 bull
    assert ctx.ok(last, +1) is True         # alinhado passa
    assert ctx.ok(last, -1) is False        # contra-tendência bloqueada
    assert ctx.ok(last, 0) is False         # direção inválida


def test_top_down_bear_bias_mirrors():
    m15 = _top_down_frame(days=60, trend=-1.0)
    ctx = _td_ctx(m15)
    last = len(m15) - 1
    assert ctx.bias[last] == -1
    assert ctx.ok(last, -1) is True
    assert ctx.ok(last, +1) is False


def test_top_down_neutral_flat_blocks_both_sides():
    m15 = _top_down_frame(days=60, trend=0.0)
    ctx = _td_ctx(m15)
    last = len(m15) - 1
    assert ctx.bias[last] == 0              # dead-zone D1 = neutro
    assert ctx.ok(last, +1) is False
    assert ctx.ok(last, -1) is False


def test_top_down_insufficient_history_blocks():
    m15 = _top_down_frame(days=20)          # 20 dias < slow=30
    ctx = _td_ctx(m15)
    assert (ctx.bias == 0).all()            # sem história D1 -> fechado
    assert ctx.ok(len(m15) - 1, +1) is False
    assert ctx.ok(len(m15) - 1, -1) is False


def test_top_down_truncation_invariance_causal():
    """Veredito em i nao muda se cortar o frame em i (só dias fechados)."""
    m15 = _top_down_frame(days=45)
    full = _td_ctx(m15)
    assert (full.bias != 0).any()           # cenário não-vazio
    for i in (500, 1500, 2500, len(m15) - 1):
        trunc = TopDownCtx(m15.iloc[: i + 1])
        assert trunc.bias[-1] == full.bias[i], i
        for d in (1, -1, 0):
            assert trunc.ok(i, d) == full.ok(i, d), (i, d)


def test_top_down_crash_day_only_visible_after_its_close():
    """Dia crashado só entra no viés a partir do fecho da virada (D+1)."""
    m15 = _top_down_frame(days=45, trend=1.0, crash_last_day=True)
    ctx = _td_ctx(m15)
    n = len(m15)
    # durante TODO o ultimo dia o viés é o de ONTEM (fechado) = alta
    assert (ctx.bias[-96:-1] == 1).all()
    # a última barra (fecha 00:00 de D+1) já vê o dia crashado: NÃO alta
    assert ctx.bias[-1] != 1
    assert ctx.ok(n - 2, +1) is True         # durante o dia: LONG passa
    assert ctx.ok(n - 2, -1) is False
    assert ctx.ok(n - 1, +1) is False        # após o fecho: contra cortada
    # estrutural: barras do mesmo dia compartilham o mesmo viés fechado
    day = ctx.bias[-192:-96]
    assert (day == day[0]).all()


def test_top_down_rejects_bad_direction_and_index():
    ctx = _td_ctx(_top_down_frame(days=40))
    assert ctx.ok(100, 0) is False
    assert ctx.ok(-1, +1) is False
    assert ctx.ok(ctx.n, +1) is False        # n = 3840


def test_top_down_factory_and_registry():
    m15 = _top_down_frame(days=40)
    atr = atr_series(m15, 14).to_numpy(float)
    ctxs = build_gate_contexts(m15, atr, ("top_down",))   # sem builder/m5
    assert isinstance(ctxs["top_down"], TopDownCtx)
    assert "top_down" in GATES
    # defaults D58 expostos p/ o sweep (10/30 dias)
    assert (ctxs["top_down"].fast, ctxs["top_down"].slow) == (10, 30)
    assert (TOP_DOWN_FAST, TOP_DOWN_SLOW) == (10, 30)
    ctxs2 = build_gate_contexts(m15, atr, ("top_down",),
                                top_down_fast=5, top_down_slow=20)
    assert (ctxs2["top_down"].fast, ctxs2["top_down"].slow) == (5, 20)
    # apply_gates com viés bull: só LONG passa
    last = len(m15) - 1
    assert apply_gates(("top_down",), ctxs, last, +1) is True
    assert apply_gates(("top_down",), ctxs, last, -1) is False


def test_integration_top_down_subset():
    m15, source, atr, builder = _r1_setup()
    pure = gen_mode_heuristic(m15, source, atr, builder)
    assert len(pure) > 0
    # default D58 (slow=30): 960 barras = 10 dias < 30 -> viés 0 -> tudo
    ctxs = build_gate_contexts(m15, atr, ("top_down",))
    gated = gen_mode_heuristic(m15, source, atr, builder,
                               gates=("top_down",), gate_ctxs=ctxs)
    assert set(_keys(gated)) <= set(_keys(pure))
    assert gated == []
    # grade curta (2/5): 10 dias >= 5 -> viés definido, subconjunto
    ctxs_fast = build_gate_contexts(m15, atr, ("top_down",),
                                    top_down_fast=2, top_down_slow=5)
    gated_f = gen_mode_heuristic(m15, source, atr, builder,
                                 gates=("top_down",), gate_ctxs=ctxs_fast)
    assert set(_keys(gated_f)) <= set(_keys(pure))
    assert len(gated_f) <= len(pure)
