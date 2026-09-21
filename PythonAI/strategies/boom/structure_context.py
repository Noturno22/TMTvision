"""Pure structure-phase mirror for the MQL5 StructureContext (BOOM).

Mirrors `MQL5/Indicators/StructureContext.mqh`. The Wyckoff phase machine
keeps boom entries away from accumulation/distribution ranges and exposes
the LTA (alta) / LTB (baixa) trendline levels. The authoritative
enforcement runs in MQL5 at the engine gate.
"""
from dataclasses import dataclass
from enum import Enum

import pandas as pd

from strategies.aurum.indicators import atr
from strategies.aurum.structure import _pivots

STRUCTURE_LAG_BARS = 2        # pontos/fx range computados em m15[:-2]
SLOPE_FLAT_ATR_MULT = 0.02    # |slope| <= 2% do ATR15 por barra
TOUCH_TOL_ATR_MULT = 0.25     # tolerancia de toque: 25% do ATR15
RANGE_ATR_MULT = 1.5          # altura da faixa <= 1.5 x ATR15
EVENT_MIN_BARS = 24           # janela de eventos (em M15)
SC_RANGE_MULT = 1.5           # climax: range >= 1.5 x ATR15
VOL_SPIKE_MULT = 1.5          # spike: volume >= 1.5 x media
BREAKOUT_ATR_MULT = 0.3       # distancia do close alem da linha (x ATR5)
BREAKOUT_BARS = 2             # closes M5 consecutivos p/ confirmar


class StructurePhase(Enum):
    UNKNOWN = "UNKNOWN"
    DECLINE = "DECLINE"
    ACCUMULATION = "ACCUMULATION"
    DISTRIBUTION = "DISTRIBUTION"
    MARKUP = "MARKUP"
    MARKDOWN = "MARKDOWN"


@dataclass
class TrendLine:
    base_pos: int      # (tail coords) barra M15 ancora
    base_price: float
    slope: float       # variacao de preco por barra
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


def _flat(slope, atr15):
    return abs(slope) <= SLOPE_FLAT_ATR_MULT * atr15


def range_valid(lta, ltb, atr15, cur, min_touches=2, range_atr_mult=RANGE_ATR_MULT):
    if lta is None or ltb is None or atr15 <= 0.0:
        return False
    if not _flat(lta.slope, atr15) or not _flat(ltb.slope, atr15):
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
    vols = m15["volume"].to_numpy() if "volume" in m15 else m15["tick_volume"].to_numpy()
    win_lo = max(0, n - EVENT_MIN_BARS)

    def spike(i):
        seg = vols[max(0, i - 10):i]
        if len(seg) == 0:
            return vols[i] > 0.0
        return vols[i] >= VOL_SPIKE_MULT * float(seg.mean())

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
            # climax on the newest bar: no post-climax segment yet
            ev.sc_pos = -1
            ev.ar_pos = -1
    if ev.sc_pos < 0:
        ev.range_top = float(highs[win_lo:max(win_lo + 1, n - STRUCTURE_LAG_BARS)].max())
        ev.range_bot = float(lows[win_lo:max(win_lo + 1, n - STRUCTURE_LAG_BARS)].min())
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


class StructureContext:
    def __init__(self, min_touches=2, range_atr_mult=RANGE_ATR_MULT,
                 breakout_atr_mult=BREAKOUT_ATR_MULT, breakout_bars=BREAKOUT_BARS):
        self.min_touches = min_touches
        self.range_atr_mult = range_atr_mult
        self.breakout_atr_mult = breakout_atr_mult
        self.breakout_bars = breakout_bars
        self._phase = StructurePhase.UNKNOWN
        self._lta = None
        self._ltb = None
        self._break_dir = 0
        self._break_count = 0

    @property
    def phase(self):
        return self._phase

    @property
    def lta(self):
        return self._lta

    @property
    def ltb(self):
        return self._ltb

    @property
    def blocked(self):
        return self._phase in (StructurePhase.ACCUMULATION, StructurePhase.DISTRIBUTION)

    def update(self, m15, m5):
        atr15 = float(atr(m15, 14).iloc[-1]) if len(m15) >= 15 else 0.0
        atr5 = float(atr(m5, 5).iloc[-1]) if len(m5) >= 6 else 0.0
        tail = m15.iloc[:-STRUCTURE_LAG_BARS] if len(m15) > STRUCTURE_LAG_BARS else m15
        p_high, p_low = _pivots(tail)
        lta, ltb = build_lines(p_high, p_low)
        compute_touches(lta, ltb, p_high, p_low, atr15)
        cur = len(tail) - 1            # tail coords (mirror MQL5 c15[])
        ev = detect_events(m15, atr15, p_high, p_low)
        close_m5 = float(m5["close"].iloc[-1])
        prev = self._phase

        if not range_valid(lta, ltb, atr15, cur, self.min_touches, self.range_atr_mult):
            if lta is not None and ltb is not None and ltb.slope <= 0 and lta.slope <= 0 \
                    and close_m5 < ltb.level_at(cur):
                self._phase = StructurePhase.DECLINE
            else:
                self._phase = StructurePhase.UNKNOWN
            self._break_dir = 0
            self._break_count = 0
            return

        mid = (ev.range_top + ev.range_bot) / 2.0
        kind = _classify_range(ev, lta, ltb, cur, mid)
        self._phase = StructurePhase.ACCUMULATION if kind == "acc" else StructurePhase.DISTRIBUTION
        self._lta = lta
        self._ltb = ltb

        up = ev.sos_hit and (close_m5 >= lta.level_at(cur) + self.breakout_atr_mult * atr5)
        down = ev.sow_hit and (close_m5 <= ltb.level_at(cur) - self.breakout_atr_mult * atr5)
        direction = 1 if up else (-1 if down else 0)
        if direction == self._break_dir:
            self._break_count += 1
        else:
            self._break_dir = direction
            self._break_count = 1 if direction else 0
        if direction == 1 and self._break_count >= self.breakout_bars:
            self._phase = StructurePhase.MARKUP
        elif direction == -1 and self._break_count >= self.breakout_bars:
            self._phase = StructurePhase.MARKDOWN
        elif direction == 0 and prev in (StructurePhase.MARKUP, StructurePhase.MARKDOWN):
            self._phase = prev