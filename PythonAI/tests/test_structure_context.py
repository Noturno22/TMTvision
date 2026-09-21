import pandas as pd
import pytest

from strategies.boom.structure_context import (
    StructureContext,
    StructurePhase,
    build_lines,
    detect_events,
)
from strategies.aurum.indicators import atr


def _make_m15(rows):
    idx = pd.date_range("2026-01-01", periods=len(rows), freq="15min")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=idx)


def _make_m5(rows):
    idx = pd.date_range("2026-01-01", periods=len(rows), freq="5min")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=idx)


def _m5_close(value, n=6):
    rows = []
    o = value - 0.2
    for i in range(n):
        c = o if i < n - 1 else value
        rows.append([o, max(o, c) + 0.1, min(o, c) - 0.1, c, 10])
    return _make_m5(rows)


def _accumulation_m15():
    """Serie sintetica validada numericamente:

    decline -> SC (Pico de Venda) -> AR -> ST -> SPRING -> caixa de
    colaboracao (pivots LTA em 91.8, LTB em 93.8) -> 2 closes SOS acima
    do teto da faixa (ultimas 2 barras, fora dos pivots por lag).
    """
    rows = []
    for c in (96.4, 96.2, 95.4):
        rows.append([c, c + 0.4, c - 0.4, c, 25])
    # SC: bearish climax, low 91.0, volume spike
    rows.append([95.4, 95.8, 91.0, 92.2, 90])
    # AR: rally, teto 94.0
    rows.append([92.2, 93.6, 92.0, 93.4, 30])
    rows.append([93.4, 94.0, 93.0, 93.8, 30])
    # ST: re-teste do low do SC, range pequeno, sem spike
    rows.append([91.2, 91.4, 90.9, 91.3, 26])
    # SPRING: penetra o low do SC (90.6), fecha de volta pra dentro
    rows.append([91.3, 91.6, 90.6, 91.4, 60])
    # barras de aproximacao
    rows.append([91.4, 92.8, 92.0, 92.6, 26])
    rows.append([92.6, 93.2, 92.0, 93.0, 26])
    # caixa (7 barras, 5 ciclos): A(piso 91.8) / mid / B(teto 93.8)
    a = [91.6, 93.4, 91.8, 92.35, 28]
    mid = [92.35, 93.1, 92.7, 93.2, 28]
    b = [92.2, 93.8, 92.4, 93.6, 30]
    for _ in range(5):
        rows += [a, mid, b]
    # SOS bars (ultimas 2 - excluidas dos pivots pelo lag)
    rows.append([93.8, 95.2, 93.2, 94.8, 40])
    rows.append([94.8, 96.6, 94.6, 96.0, 40])
    return _make_m15(rows)


def test_build_lines_finds_ascending_lta_and_descending_ltb():
    p_high = [("t", 95.0, 0), ("t", 93.0, 4), ("t", 91.0, 9)]
    p_low = [("t", 89.0, 1), ("t", 90.0, 5), ("t", 92.0, 10)]
    lta, ltb = build_lines(p_high, p_low)
    assert lta is not None and lta.slope > 0
    assert ltb is not None and ltb.slope < 0
    assert lta.level_at(10) == pytest.approx(92.0)
    assert ltb.level_at(9) == pytest.approx(91.0)


def test_detect_events_accumulation():
    m15 = _accumulation_m15()
    atr15 = float(atr(m15, 14).iloc[-1])
    ev = detect_events(m15, atr15, None, None)
    assert ev.sc_pos >= 0
    assert ev.ar_pos >= ev.sc_pos
    assert ev.st_hit
    assert ev.spring_hit
    assert ev.sos_hit
    assert ev.bu_pos < 0


def test_climax_on_last_bar_does_not_raise():
    m15 = _accumulation_m15()
    rows = m15.values.tolist()
    rows.append([95.0, 95.2, 89.5, 90.0, 400])
    m15b = _make_m15(rows)
    atr15 = float(atr(m15b, 14).iloc[-1])
    ev = detect_events(m15b, atr15, None, None)
    assert ev.sc_pos == -1
    assert ev.range_top > ev.range_bot


def test_accumulation_phase_blocks_then_markup_after_2_closes():
    m15 = _accumulation_m15()
    ctx = StructureContext()
    ctx.update(m15, _m5_close(95.2))
    assert ctx.phase == StructurePhase.ACCUMULATION
    assert ctx.blocked
    ctx.update(m15, _m5_close(95.3))
    assert ctx.phase == StructurePhase.MARKUP
    assert not ctx.blocked


def test_single_pullback_inside_range_stays_blocked():
    m15 = _accumulation_m15()
    ctx = StructureContext()
    ctx.update(m15, _m5_close(95.2))
    assert ctx.phase == StructurePhase.ACCUMULATION
    ctx.update(m15, _m5_close(91.4))
    assert ctx.phase == StructurePhase.ACCUMULATION
    assert ctx.blocked


def test_markup_persists_on_direction_zero():
    m15 = _accumulation_m15()
    ctx = StructureContext()
    ctx.update(m15, _m5_close(95.2))
    ctx.update(m15, _m5_close(95.3))
    assert ctx.phase == StructurePhase.MARKUP
    assert not ctx.blocked
    ctx.update(m15, _m5_close(88.0))
    assert ctx.phase == StructurePhase.MARKUP
    assert not ctx.blocked


def test_unknown_when_no_range_or_pivots():
    ctx = StructureContext()
    empty = _make_m15([[100.0, 100.5, 99.5, 100.0, 10]] * 40)
    ctx.update(empty, _m5_close(100.0))
    assert ctx.phase == StructurePhase.UNKNOWN
    assert not ctx.blocked