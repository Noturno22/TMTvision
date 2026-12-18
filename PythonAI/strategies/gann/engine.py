"""GANN strategy evaluation mirror for MQL5 GannStrategyEngine.

Entry: reacao (piercing + fecho de volta) numa linha do mapa — compra em
suporte tocado, venda em resistencia tocada. SL alem da linha + buffer
ATR; TP na primeira linha do mapa alem do risco x min RR. Sem reacao,
sem sinal. Espelho de `MQL5/Engines/GannStrategyEngine.mqh`.
"""
from __future__ import annotations

from strategies.gann.map import (
    GANN_MIN_RR,
    GANN_SL_ATR_MULT,
    GANN_TOUCH_TOL_ATR_MULT,
    GannMap,
    GannSignal,
)
from strategies.aurum.indicators import atr

_EPS = 1e-9


def _target(gmap: GannMap, pos, entry, risk, min_rr, direction):
    """TP: primeira linha do mapa alem de entry + min_rr*risk."""
    need = entry + direction * min_rr * risk
    _name, lv, _d = gmap.line_beyond(need, pos, direction)
    return lv


def evaluate(gmap: GannMap, m15, i, min_rr=GANN_MIN_RR,
             sl_atr_mult=GANN_SL_ATR_MULT,
             tol_mult=GANN_TOUCH_TOL_ATR_MULT) -> GannSignal:
    """Avalia a barra fechada `i` sem look-ahead.

    Contrato: `gmap` deve ter sido atualizado com `m15.iloc[:i+1]`
    (guarda `gmap.last_pos == i`), garantindo zero dados futuros.
    """
    none = GannSignal()
    if not gmap.valid or i < 1 or i >= len(m15):
        return none
    if gmap.last_pos != i:
        return none

    bar = m15.iloc[i]
    win = m15.iloc[: i + 1]
    atrv = atr(win, 14)
    atr15 = float(atrv.iloc[-1]) if len(atrv) > 0 else 0.0
    if not (atr15 > 0.0):
        return none
    tol = tol_mult * atr15
    close = float(bar["close"])
    low = float(bar["low"])
    high = float(bar["high"])

    #-- LONG: suporte tocado + reacao de alta ------------------------------
    best_name, best_lv = None, None
    for name, lv in gmap.lines_at(i):
        if lv >= close - _EPS:
            continue
        if not (lv >= low - tol and low <= lv + tol):
            continue
        if best_lv is None or lv > best_lv:
            best_name, best_lv = name, lv
    if best_lv is not None and GannMap.reaction(bar, best_lv, +1, tol):
        _, _, d_up = gmap.nearest_line(close, i, +1)
        if d_up > tol:
            sl = best_lv - sl_atr_mult * atr15
            risk = close - sl
            if risk > 0:
                tp = _target(gmap, i, close, risk, min_rr, +1)
                if tp is not None and tp > close:
                    return GannSignal(+1, close, sl, tp, (tp - close) / risk,
                                      best_lv, best_name)

    #-- SHORT: resistencia tocada + reacao de baixa ------------------------
    best_name, best_lv = None, None
    for name, lv in gmap.lines_at(i):
        if lv <= close + _EPS:
            continue
        if not (lv <= high + tol and high >= lv - tol):
            continue
        if best_lv is None or lv < best_lv:
            best_name, best_lv = name, lv
    if best_lv is not None and GannMap.reaction(bar, best_lv, -1, tol):
        _, _, d_dn = gmap.nearest_line(close, i, -1)
        if d_dn > tol:
            sl = best_lv + sl_atr_mult * atr15
            risk = sl - close
            if risk > 0:
                tp = _target(gmap, i, close, risk, min_rr, -1)
                if tp is not None and tp < close:
                    return GannSignal(-1, close, sl, tp, (close - tp) / risk,
                                      best_lv, best_name)

    return none
