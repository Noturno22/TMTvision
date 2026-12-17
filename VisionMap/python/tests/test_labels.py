"""Testes sintéticos dos labels REJECT/BREAK/NONE (fase1 §9)."""
from __future__ import annotations

import pandas as pd
import pytest

from VisionMap.python.labels import (
    LABEL_BREAK,
    LABEL_NONE,
    LABEL_REJECT,
    resolve_label,
)

Z = 100.0
ATR = 2.0  # tol=0.5, far=1.0 nos defaults


def _bars(rows, start="2026-01-01", freq="15min"):
    idx = pd.date_range(start, periods=len(rows), freq=freq)
    return pd.DataFrame(
        rows, columns=["open", "high", "low", "close", "volume"], index=idx
    )


def _flat(close, n, spread=0.4):
    return [[close, close + spread, close - spread, close, 10.0] for _ in range(n)]


def test_label_reject_synthetic():
    # barra i abaixo da zona; sobe, toca e volta >= 1.0*atr para baixo
    rows = (
        _flat(99.0, 5)
        + [[99.0, 100.2, 98.9, 100.0, 10]]       # i+1: toque (high na banda)
        + [[100.0, 100.1, 98.5, 98.8, 10]]       # i+2: afasta p/ baixo -> REJECT
        + _flat(98.0, 5)
    )
    h = _bars(rows)
    i = 4
    label, ev = resolve_label(Z, i, h, atr14=ATR)
    assert label == LABEL_REJECT
    assert ev == i + 2


def test_label_break_synthetic():
    # preço atravessa e fica >= 1.0*atr do outro lado por 2 barras
    rows = (
        _flat(99.0, 5)
        + [[99.0, 101.5, 98.9, 101.2, 10]]       # i+1: fecha longe do outro lado
        + [[101.2, 101.6, 101.0, 101.4, 10]]     # i+2: 2ª barra -> BREAK em i+1
        + _flat(101.5, 5)
    )
    h = _bars(rows)
    i = 4
    label, ev = resolve_label(Z, i, h, atr14=ATR)
    assert label == LABEL_BREAK
    assert ev == i + 1


def test_label_none_synthetic():
    rows = _flat(95.0, 30)  # longe da zona, sem cruzamento
    h = _bars(rows)
    label, ev = resolve_label(Z, 10, h, atr14=ATR)
    assert label == LABEL_NONE
    assert ev == -1


def test_label_break_requires_two_consecutive_bars():
    # 1 barra longe do outro lado, depois volta para a origem (sem afastar
    # 0.5*atr) -> não há BREAK nem REJECT
    rows = (
        _flat(99.0, 5)
        + [[99.0, 101.5, 98.9, 101.2, 10]]       # só 1 barra longe do outro lado
        + [[101.2, 101.3, 99.4, 99.5, 10]]       # volta p/ origem sem chegar a -1*atr
        + _flat(99.5, 10)
    )
    h = _bars(rows)
    label, _ = resolve_label(Z, 4, h, atr14=ATR)
    assert label == LABEL_NONE


def test_label_desempate_reject_antes_de_break():
    # REJECT em i+2 e BREAK confirmado em i+3 -> vale o primeiro (REJECT)
    rows = (
        _flat(99.0, 5)
        + [[99.0, 100.2, 98.9, 99.8, 10]]        # i+1: toque, ainda sem afastar
        + [[99.8, 100.0, 98.5, 98.9, 10]]        # i+2: REJECT
        + [[98.9, 101.6, 98.8, 101.5, 10]]       # i+3: 1ª barra do par de BREAK
        + [[101.5, 101.8, 101.2, 101.6, 10]]     # i+4: confirma BREAK
        + _flat(101.5, 5)
    )
    h = _bars(rows)
    label, ev = resolve_label(Z, 4, h, atr14=ATR)
    assert label == LABEL_REJECT
    assert ev == 6


def test_label_desempate_break_antes_de_reject():
    # BREAK confirmado antes de qualquer REJECT -> vale o BREAK
    rows = (
        _flat(99.0, 5)
        + [[99.0, 101.5, 101.0, 101.5, 10]]      # i+1: sem toque (low acima da banda)
        + [[101.5, 101.7, 101.1, 101.6, 10]]     # i+2: BREAK em i+1
        + [[101.6, 101.7, 98.5, 98.8, 10]]       # i+3: toque+afastaria, mas tarde
        + _flat(98.5, 5)
    )
    h = _bars(rows)
    label, ev = resolve_label(Z, 4, h, atr14=ATR)
    assert label == LABEL_BREAK
    assert ev == 5


def test_label_window_is_hard_limit():
    # evento só acontece depois de i+n_bars -> NONE (janela é limite duro)
    rows = _flat(99.0, 5) + _flat(99.0, 20) + [
        [99.0, 101.5, 98.9, 101.2, 10],
        [101.2, 101.6, 101.0, 101.4, 10],
    ]
    h = _bars(rows)
    label, _ = resolve_label(Z, 4, h, n_bars=10, atr14=ATR)
    assert label == LABEL_NONE
    # ...mas com janela maior pega o BREAK
    label2, ev2 = resolve_label(Z, 4, h, n_bars=25, atr14=ATR)
    assert label2 == LABEL_BREAK
    assert ev2 == 25


def test_label_atr_computed_causally_when_omitted():
    # atr14 ausente -> calculado só com history[:i+1]; não quebra com dados futuros
    rows = _flat(99.0, 40)
    h = _bars(rows)
    label, _ = resolve_label(Z, 10, h)
    assert label == LABEL_NONE


def test_label_reject_touch_required():
    # afastamento sem toque prévio na janela NÃO é REJECT
    rows = (
        _flat(99.0, 5)
        + [[99.0, 99.3, 98.4, 98.6, 10]]         # afasta p/ baixo sem tocar [99.5,100.5]
        + _flat(98.0, 10)
    )
    h = _bars(rows)
    label, _ = resolve_label(Z, 4, h, atr14=ATR)
    assert label == LABEL_NONE
