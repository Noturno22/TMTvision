"""Sinal R1 ao vivo — a mesma regra do backtest, barra a barra.

A R1 vencedora do sweep 2 (`backtest_compare.gen_mode_heuristic`) é o sinal
que o EA passa a executar (Fase 3 de `PLAN-MASTER.md`). Este módulo expõe a
versão de UMA barra, reusando os mesmos primitivos do backtest
(`_reaction`, `_make_signal`, `HEUR_MAX_*`) — o backtest em si não é
alterado, então os streams de trabalho continuam separados.

Paridade é garantida por teste (`tests/test_signal_r1.py::test_parity_with_backtest`):
`heuristic_signal_at` barra a barra == `gen_mode_heuristic` (sem gates).
Se a R1 mudar num dos lados, a suite quebra.

Contrato de saída (`signal_payload`) é o que vira `ScoreResponse.signal`
e o que o `CVisionMapStrategyEngine` consome.
"""
from __future__ import annotations

from VisionMap.python.backtest_compare import (
    HEUR_MAX_BARS_SINCE,
    HEUR_MAX_DIST_ATR,
    Signal,
    _make_signal,
    _reaction,
)
from VisionMap.python.labels import TOL_ATR_MULT


def heuristic_signal_at(builder, source, atr, i: int) -> Signal | None:
    """Sinal R1 da barra FECHADA `i`; `None` se não há setup nesta barra.

    `builder`/`source`/`atr` são os mesmos objetos do backtest
    (`FeatureBuilder`, `ZoneMapSource`, `atr(m15, 14)`).
    """
    atr_i = float(atr[i])
    if not (atr_i > 0):
        return None
    zones = source.zones_at(i)
    if not zones:
        return None
    lines = [z.price_at(i) for z in zones]
    close = float(builder.close[i])
    tol = TOL_ATR_MULT * atr_i
    o = float(builder.open[i])
    h = float(builder.high[i])
    l = float(builder.low[i])

    # candidatos com d = (close-lv)/atr; filtra toque recente ANTES de
    # escolher; selecao por |d| (mais distante dentro da janela), fiel a R1
    cands = []
    for z, lv in zip(zones, lines):
        d = (close - lv) / atr_i
        if abs(d) > HEUR_MAX_DIST_ATR or d == 0.0:
            continue
        stats = builder.touch_stats(i, z, tol)
        if (stats["touch_count_50"] >= 1
                and stats["bars_since_touch"] <= HEUR_MAX_BARS_SINCE):
            cands.append((d, lv, z))

    sig = None
    below = [t for t in cands if t[0] > 0]
    if below:
        d, lv, z = max(below, key=lambda t: t[0])   # maior d = mais distante
        if _reaction(o, h, l, close, lv, +1, tol):
            sig = _make_signal(i, +1, lv, close, atr_i, lines, z.id)
            if sig is not None:
                sig.source = z.source
    if sig is None:
        above = [t for t in cands if t[0] < 0]
        if above:
            d, lv, z = min(above, key=lambda t: t[0])   # d mais negativo
            if _reaction(o, h, l, close, lv, -1, tol):
                sig = _make_signal(i, -1, lv, close, atr_i, lines, z.id)
                if sig is not None:
                    sig.source = z.source
    return sig


def signal_payload(sig: Signal | None) -> dict | None:
    """Contrato JSON do sinal (campo `signal` do ScoreResponse)."""
    if sig is None:
        return None
    return {
        "side": "buy" if sig.direction > 0 else "sell",
        "direction": 1 if sig.direction > 0 else -1,
        "entry": float(sig.entry),
        "sl": float(sig.sl),
        "tp": float(sig.tp),
        "rr": float(sig.rr),
        "level": float(sig.level),
        "zone_id": str(sig.zone_id),
        "source": str(sig.source),
        "entry_bar": int(sig.entry_bar),
    }
