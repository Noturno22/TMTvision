"""Labels REJECT/BREAK/NONE por zona×barra (D7 — fase1-walker-features.md §5).

Contrato:
- âncora na barra `i` (fechada); olha APENAS barras i+1 .. i+n_bars
- `tol = tol_mult * atr14(i)` define "toque" na zona
- BREAK: close cruza a zona para o outro lado e permanece >= break_atr_mult*atr
  do outro lado por >= 2 barras consecutivas
- REJECT: (antes do BREAK) o preço toca a zona e depois move
  reject_atr_mult*atr para longe de z na direção de onde veio
- NONE: nada disso no horizonte
- desempate: o primeiro evento (menor barra) conta

O label é ferramenta de TREINO (fase 1/2); em produção ele não existe.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

LABEL_REJECT = "REJECT"
LABEL_BREAK = "BREAK"
LABEL_NONE = "NONE"

N_LABEL_BARS = 40          # D7 ajustado na Fase 1 (gate de distribuição):
                           # N=20 dava NONE=88.9%/BREAK=3.3%; N=40 + filtro
                           # de distância (zone_walker.MAX_DIST_ATR) passa 5-80%
TOL_ATR_MULT = 0.0        # tolerancia de toque = 0: a VELA precisa
                          # realmente intersectar a linha (low <= z <= high).
                          # Antes 0.25*ATR: 15/39 "toques" ficavam a ate
                          # 0.25 ATR da linha sem chegar (marcador flutuando).
BREAK_ATR_MULT = 0.5       # permanência mínima do lado oposto p/ confirmar BREAK
REJECT_ATR_MULT = 0.5      # movimento de afastamento p/ confirmar REJECT


def _as_arrays(history):
    """Aceita DataFrame OU tupla pré-extraída (closes, highs, lows).

    A tupla evita 3 chamadas de `df[col]` por resolve_label (~50% do tempo
    do walker — ver perfil Etapa 1). O fallback atr14=None exige DataFrame.
    """
    if isinstance(history, tuple):
        return history
    return (
        history["close"].to_numpy(dtype=float),
        history["high"].to_numpy(dtype=float),
        history["low"].to_numpy(dtype=float),
    )


def _origin_side(close_i: float, close_prev: float, z: float) -> int:
    """Lado de onde o preço 'veio' em relação à zona na barra âncora i.

    +1 = preço acima da zona, -1 = abaixo; empate usa a barra anterior.
    """
    if close_i > z:
        return 1
    if close_i < z:
        return -1
    if close_prev > z:
        return 1
    if close_prev < z:
        return -1
    return 1


def resolve_label(
    zone_price: float,
    i: int,
    history: pd.DataFrame | tuple,
    *,
    n_bars: int = N_LABEL_BARS,
    atr14: float | None = None,
    tol_mult: float = TOL_ATR_MULT,
    break_atr_mult: float = BREAK_ATR_MULT,
    reject_atr_mult: float = REJECT_ATR_MULT,
) -> tuple[str, int]:
    """Resolve o desfecho da zona na barra `i` olhando apenas i+1..i+n_bars.

    `history` pode conter barras futuras — a função jamais indexa além de
    `min(i + n_bars, len(history) - 1)` (contrato no-look-ahead).
    Aceita DataFrame ou tupla `(closes, highs, lows)` já extraída (performance).

    Retorna `(label, event_bar)`; `event_bar = -1` quando label é NONE.
    """
    closes, highs, lows = _as_arrays(history)
    n = len(closes)
    z = float(zone_price)
    if not np.isfinite(z) or i < 0 or i >= n or n < 2:
        return LABEL_NONE, -1
    if atr14 is None:
        if isinstance(history, tuple):
            raise ValueError("atr14 é obrigatório quando history é tupla")
        from VisionMap.python.market_data import atr as _atr

        a = _atr(history.iloc[: i + 1], 14)
        atr14 = float(a.iloc[-1]) if len(a) > 0 else 0.0
    atr14 = float(atr14)
    if not (atr14 > 0.0):
        return LABEL_NONE, -1

    j_hi = min(i + n_bars, n - 1)
    if i + 1 > j_hi:
        return LABEL_NONE, -1

    tol = tol_mult * atr14
    far_break = break_atr_mult * atr14
    far_reject = reject_atr_mult * atr14

    side = _origin_side(closes[i], closes[i - 1] if i > 0 else closes[i], z)

    lo, hi = i + 1, j_hi
    c = closes[lo: hi + 1]
    h = highs[lo: hi + 1]
    l = lows[lo: hi + 1]

    #-- BREAK: par de closes consecutivos no lado oposto, >= far do outro lado
    if side > 0:          # origem acima -> break para baixo
        far_ok = c <= z - far_break
    else:                 # origem abaixo -> break para cima
        far_ok = c >= z + far_break
    if far_ok.size >= 2:
        pair = far_ok[1:] & far_ok[:-1]
        if pair.any():
            break_bar = lo + int(np.argmax(pair))   # primeira barra do par
        else:
            break_bar = -1
    else:
        break_bar = -1

    #-- REJECT: toque na janela e depois afastamento no lado da origem
    touch = (l <= z + tol) & (h >= z - tol)
    if side > 0:
        away = c >= z + far_reject
    else:
        away = c <= z - far_reject
    touched_upto = np.cumsum(touch) > 0
    reject_hits = away & touched_upto
    reject_bar = lo + int(np.argmax(reject_hits)) if reject_hits.any() else -1

    #-- desempate: primeiro evento conta
    if break_bar < 0 and reject_bar < 0:
        return LABEL_NONE, -1
    if reject_bar >= 0 and (break_bar < 0 or reject_bar < break_bar):
        return LABEL_REJECT, reject_bar
    return LABEL_BREAK, break_bar
