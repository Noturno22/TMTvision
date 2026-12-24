"""Wyckoff phase context (VisionMap) - vendorado/causal.

Fonte da logica: `PythonAI/strategies/boom/structure_context.py` (espelho do
MQL5 StructureContext). Portado para o VisionMap como fonte unica para gates
(D15: sem import de PythonAI/strategies.*). Uso: bloquear operacao em zona de
acumulacao/distribuicao (fase ACC/DIST).

Causalidade: `phase_at(i)` usa apenas M15[0:i+1] e M5 fechado <= fecho da M15 i.
Replay sequencial preserva a histerese de breakout do contexto original.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import numpy as np
import pandas as pd

from VisionMap.python.market_data import atr as atr_series

STRUCTURE_LAG_BARS = 2
SLOPE_FLAT_ATR_MULT = 0.02
TOUCH_TOL_ATR_MULT = 0.25
RANGE_ATR_MULT = 1.5
EVENT_MIN_BARS = 24
SC_RANGE_MULT = 1.5
VOL_SPIKE_MULT = 1.5
BREAKOUT_ATR_MULT = 0.3
BREAKOUT_BARS = 2


class WyckoffPhase(str, Enum):
    UNKNOWN = "UNKNOWN"
    DECLINE = "DECLINE"
    ACCUMULATION = "ACCUMULATION"
    DISTRIBUTION = "DISTRIBUTION"
    MARKUP = "MARKUP"
    MARKDOWN = "MARKDOWN"


@dataclass
class TrendLine:
    base_pos: int
    base_price: float
    slope: float
    touches: int = 0

    def level_at(self, pos):
        return self.base_price + self.slope * (pos - self.base_pos)


@dataclass
class WyckoffEvents:
    sc_pos: int = -1
    ar_pos: int = -1
    st_hit: bool = False
    spring_hit: bool = False
    sos_hit: bool = False
    lps_hit: bool = False
    bu_pos: int = -1
    utad_hit: bool = False
    sow_hit: bool = False
    lpsy_hit: bool = False
    range_top: float = 0.0
    range_bot: float = 0.0


def _pivots(m15: pd.DataFrame):
    """Pivos 2-2 (espelho de aurum.structure._pivots)."""
    highs = m15["high"].to_numpy()
    lows = m15["low"].to_numpy()
    times = m15.index
    p_high, p_low = [], []
    for i in range(2, len(m15) - 2):
        if (highs[i] >= highs[i - 2] and highs[i] >= highs[i - 1]
                and highs[i] >= highs[i + 1] and highs[i] >= highs[i + 2]
                and highs[i - 1] < highs[i] and highs[i + 1] < highs[i]):
            p_high.append((times[i], float(highs[i]), i))
        if (lows[i] <= lows[i - 2] and lows[i] <= lows[i - 1]
                and lows[i] <= lows[i + 1] and lows[i] <= lows[i + 2]
                and lows[i - 1] > lows[i] and lows[i + 1] > lows[i]):
            p_low.append((times[i], float(lows[i]), i))
    return p_high, p_low


def build_lines(p_high, p_low):
    lta = ltb = None
    if len(p_low) >= 2:
        (_, q0, i0), (_, q1, i1) = p_low[-2:]
        if i1 > i0 and q1 >= q0:
            lta = TrendLine(i0, q0, (q1 - q0) / (i1 - i0))
    if len(p_high) >= 2:
        (_, h0, j0), (_, h1, j1) = p_high[-2:]
        if j1 > j0 and h1 <= h0:
            ltb = TrendLine(j0, h0, (h1 - h0) / (j1 - j0))
    return lta, ltb


def _touch_count(pivots, line, tolerance, exclude_last=2):
    if line is None:
        return 0
    count = 0
    for (_t, level, pos) in pivots[:-exclude_last]:
        if abs(level - line.level_at(pos)) <= tolerance:
            count += 1
    return count


def compute_touches(lta, ltb, p_high, p_low, atr15, tol_mult=TOUCH_TOL_ATR_MULT):
    tol = tol_mult * atr15
    if lta is not None:
        lta.touches = _touch_count(p_low, lta, tol)
    if ltb is not None:
        ltb.touches = _touch_count(p_high, ltb, tol)


def _flat(slope, atr15, mult=SLOPE_FLAT_ATR_MULT):
    return abs(slope) <= mult * atr15


def range_valid(lta, ltb, atr15, cur, min_touches=2, range_atr_mult=RANGE_ATR_MULT,
                flat_atr_mult=SLOPE_FLAT_ATR_MULT):
    if lta is None or ltb is None or atr15 <= 0.0:
        return False
    if (not _flat(lta.slope, atr15, flat_atr_mult)
            or not _flat(ltb.slope, atr15, flat_atr_mult)):
        return False
    if lta.touches < min_touches or ltb.touches < min_touches:
        return False
    top = ltb.level_at(cur)
    bot = lta.level_at(cur)
    return 0.0 < (top - bot) <= range_atr_mult * atr15


def detect_events(m15: pd.DataFrame, atr15: float, p_high=None, p_low=None) -> WyckoffEvents:
    n = len(m15)
    ev = WyckoffEvents()
    if atr15 <= 0 or n < 6:
        return ev
    opens = m15["open"].to_numpy()
    highs = m15["high"].to_numpy()
    lows = m15["low"].to_numpy()
    closes = m15["close"].to_numpy()
    vol_col = "volume" if "volume" in m15 else "tick_volume"
    vols = m15[vol_col].to_numpy() if vol_col in m15 else np.ones(n)
    win_lo = max(0, n - EVENT_MIN_BARS)

    def spike(i):
        seg = vols[max(0, i - 10):i]
        if len(seg) == 0:
            return vols[i] > 0.0
        m = float(seg.mean())
        return vols[i] >= VOL_SPIKE_MULT * m if m > 0 else vols[i] > 0.0

    best, best_rng = -1, 0.0
    bu, bu_rng = -1, 0.0
    for i in range(win_lo, n):
        rng = highs[i] - lows[i]
        if closes[i] < opens[i] and rng >= SC_RANGE_MULT * atr15 and spike(i):
            if rng > best_rng:
                best, best_rng = i, rng
        if closes[i] > opens[i] and rng >= SC_RANGE_MULT * atr15 and spike(i):
            if rng > bu_rng:
                bu, bu_rng = i, rng
    ev.sc_pos = best
    ev.bu_pos = bu
    if best >= 0:
        seg = highs[best:min(n, best + 11)]
        ev.ar_pos = best + int(seg.argmax())

    st_found = spring_found = False
    for i in range(max(win_lo, ev.ar_pos + 1), n):
        rng = highs[i] - lows[i]
        near_sc = ev.sc_pos >= 0 and abs(lows[i] - lows[ev.sc_pos]) <= 0.5 * atr15
        if not st_found and near_sc and rng <= 0.75 * atr15 and not spike(i):
            st_found = True
        if ev.sc_pos >= 0 and lows[i] < lows[ev.sc_pos] and closes[i] > lows[ev.sc_pos] + 0.1 * atr15:
            spring_found = True
    ev.st_hit = st_found
    ev.spring_hit = spring_found

    if ev.sc_pos >= 0:
        stop = min(n, max(ev.sc_pos + 2, n - STRUCTURE_LAG_BARS))
        top_seg = highs[ev.sc_pos + 1:stop]
        bot_seg = lows[ev.sc_pos + 1:stop]
        if top_seg.size:
            ev.range_top = float(top_seg.max())
            ev.range_bot = float(bot_seg.min())
        else:
            ev.sc_pos = -1
            ev.ar_pos = -1
    if ev.sc_pos < 0:
        win_hi = max(win_lo + 1, n - STRUCTURE_LAG_BARS)
        ev.range_top = float(highs[win_lo:win_hi].max())
        ev.range_bot = float(lows[win_lo:win_hi].min())
    if ev.ar_pos >= 0:
        ev.sos_hit = any(closes[i] > ev.range_top for i in range(max(win_lo, ev.ar_pos + 1), n))
    ev.utad_hit = any(highs[i] > ev.range_top and closes[i] <= ev.range_top
                      for i in range(max(win_lo, ev.ar_pos + 1) if ev.ar_pos >= 0 else win_lo, n))
    ev.sow_hit = closes[-1] < ev.range_bot + 0.25 * atr15

    if p_low is not None:
        ev.lps_hit = any(level > ev.range_bot + 0.5 * atr15 for (_t, level, _p) in p_low)
    if p_high is not None:
        ev.lpsy_hit = any(level < ev.range_top - 0.5 * atr15 for (_t, level, _p) in p_high)
    return ev


def _classify_range(ev, lta, ltb, cur, mid):
    if ev.sc_pos >= 0 and ev.bu_pos < 0:
        return "acc"
    if ev.bu_pos >= 0 and ev.sc_pos < 0:
        return "dist"
    if ev.sc_pos >= 0 and ev.bu_pos >= 0:
        return "acc" if ev.sc_pos >= ev.bu_pos else "dist"
    top = ltb.level_at(cur)
    bot = lta.level_at(cur)
    return "acc" if (top + bot) / 2.0 <= mid else "dist"


class WyckoffContext:
    """Estado Wyckoff replayavel barra-a-barra (causal)."""

    def __init__(self, min_touches=2, range_atr_mult=RANGE_ATR_MULT,
                 breakout_atr_mult=BREAKOUT_ATR_MULT, breakout_bars=BREAKOUT_BARS,
                 flat_atr_mult=SLOPE_FLAT_ATR_MULT, tol_atr_mult=TOUCH_TOL_ATR_MULT):
        self.min_touches = min_touches
        self.range_atr_mult = range_atr_mult
        self.breakout_atr_mult = breakout_atr_mult
        self.breakout_bars = breakout_bars
        self.flat_atr_mult = flat_atr_mult
        self.tol_atr_mult = tol_atr_mult
        self.phase = WyckoffPhase.UNKNOWN
        self._break_dir = 0
        self._break_count = 0

    def update(self, m15: pd.DataFrame, m5_close: float, atr15: float, atr5: float):
        if len(m15) < 6 or atr15 <= 0 or atr5 <= 0:
            self.phase = WyckoffPhase.UNKNOWN
            self._break_dir = 0
            self._break_count = 0
            return self.phase
        tail = m15.iloc[:-STRUCTURE_LAG_BARS] if len(m15) > STRUCTURE_LAG_BARS else m15
        p_high, p_low = _pivots(tail)
        lta, ltb = build_lines(p_high, p_low)
        compute_touches(lta, ltb, p_high, p_low, atr15, tol_mult=self.tol_atr_mult)
        cur = len(tail) - 1
        ev = detect_events(m15, atr15, p_high, p_low)
        prev = self.phase

        if not range_valid(lta, ltb, atr15, cur, self.min_touches,
                           self.range_atr_mult, self.flat_atr_mult):
            if (lta is not None and ltb is not None and ltb.slope <= 0
                    and lta.slope <= 0 and m5_close < ltb.level_at(cur)):
                self.phase = WyckoffPhase.DECLINE
            else:
                self.phase = WyckoffPhase.UNKNOWN
            self._break_dir = 0
            self._break_count = 0
            return self.phase

        mid = (ev.range_top + ev.range_bot) / 2.0
        kind = _classify_range(ev, lta, ltb, cur, mid)
        self.phase = WyckoffPhase.ACCUMULATION if kind == "acc" else WyckoffPhase.DISTRIBUTION

        up = ev.sos_hit and (m5_close >= lta.level_at(cur) + self.breakout_atr_mult * atr5)
        down = ev.sow_hit and (m5_close <= ltb.level_at(cur) - self.breakout_atr_mult * atr5)
        direction = 1 if up else (-1 if down else 0)
        if direction == self._break_dir:
            self._break_count += 1
        else:
            self._break_dir = direction
            self._break_count = 1 if direction else 0
        if direction == 1 and self._break_count >= self.breakout_bars:
            self.phase = WyckoffPhase.MARKUP
        elif direction == -1 and self._break_count >= self.breakout_bars:
            self.phase = WyckoffPhase.MARKDOWN
        elif direction == 0 and prev in (WyckoffPhase.MARKUP, WyckoffPhase.MARKDOWN):
            self.phase = prev
        return self.phase


def precompute_phases(m15: pd.DataFrame, m5: pd.DataFrame | None, *,
                      window: int = 400,
                      min_touches: int = 2,
                      range_atr_mult: float = RANGE_ATR_MULT,
                      flat_atr_mult: float = SLOPE_FLAT_ATR_MULT,
                      tol_atr_mult: float = TOUCH_TOL_ATR_MULT) -> np.ndarray:
    """Fase Wyckoff por barra M15 (causal, replay sequencial).

    Para cada barra i usa M15[max(0,i+1-window):i+1] (janela causal) e o
    ultimo M5 fechado <= fecho da M15 i. Sem M5 => UNKNOWN (fail-closed).
    `window` limita custo para O(n*W) mantendo contexto estrutural suficiente.

    `min_touches`/`range_atr_mult`/`flat_atr_mult`/`tol_atr_mult` = thresholds
    do detector (defaults = constantes do modulo). Expostos para calibracao
    via sweep (diagnostico 2026-12-23: default 0.02/0.25/2 nunca confirmou no
    dado real — ver HANDOFF-WYCKOFF-VISIONMAP-20261223 §2.1).
    """
    n = len(m15)
    phases = np.full(n, WyckoffPhase.UNKNOWN.value, dtype=object)
    if n < 20 or m5 is None or len(m5) == 0:
        return phases
    closes_m15 = (m15.index + pd.Timedelta(minutes=15)).asi8
    m5_close_ns = (m5.index + pd.Timedelta(minutes=5)).asi8
    m5_idx = np.searchsorted(m5_close_ns, closes_m15, side="right").astype(np.int64) - 1
    m5_close = m5["close"].to_numpy(dtype=float)
    atr15 = atr_series(m15, 14).to_numpy(dtype=float)
    atr5 = atr_series(m5, 5).to_numpy(dtype=float)
    ctx = WyckoffContext(min_touches=min_touches,
                         range_atr_mult=range_atr_mult,
                         flat_atr_mult=flat_atr_mult,
                         tol_atr_mult=tol_atr_mult)
    for i in range(n):
        k = int(m5_idx[i])
        if k < 0:
            phases[i] = WyckoffPhase.UNKNOWN.value
            ctx = WyckoffContext(min_touches=min_touches,
                                 range_atr_mult=range_atr_mult,
                                 flat_atr_mult=flat_atr_mult,
                                 tol_atr_mult=tol_atr_mult)  # sem ancora M5; mantem estado limpo
            continue
        a15 = float(atr15[i]) if i < len(atr15) and np.isfinite(atr15[i]) else 0.0
        a5 = float(atr5[k]) if k < len(atr5) and np.isfinite(atr5[k]) else 0.0
        lo = max(0, i + 1 - window)
        phases[i] = ctx.update(m15.iloc[lo: i + 1], float(m5_close[k]), a15, a5).value
    return phases
