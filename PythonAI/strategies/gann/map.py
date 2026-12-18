"""Pure Gann price/time map mirror for the MQL5 GannMap (GANN strategy).

Mirrors `MQL5/Indicators/GannMap.mqh`. Anchors a price/time grid on the
M15 major range (lookback high/low), builds horizontal levels, vertical
time marks and diagonal angle fans, and exposes touch/reaction/confluence
queries so the bot can "see" support/resistance lines like the hand-drawn
reference (`magic/mapa ate 21 dez.png`). The authoritative enforcement
runs in MQL5 at the engine gate.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import pandas as pd

from strategies.aurum.indicators import atr

GANN_LOOKBACK_BARS = 1440       # ~15 dias de M15 p/ ancora (range da referencia:
                                # 25 nov - 9 dez 2026; 1920 apanhava o pico 3891 de 17 nov)
GANN_TIME_STEP_BARS = 192       # 2 dias de M15 por linha vertical
GANN_N_CELLS = 24               # celulas entre ancora low->high (ref: 25 niveis)
GANN_TOUCH_TOL_ATR_MULT = 0.25  # tolerancia de toque (x ATR15)
GANN_SL_ATR_MULT = 0.5          # SL alem da linha tocada (x ATR15)
GANN_MIN_RR = 1.5
GANN_ANGLES = (("4x1", 0.25), ("2x1", 0.5), ("1x1", 1.0), ("1x2", 2.0), ("1x4", 4.0))

_EPS = 1e-9


class TouchState(Enum):
    NONE = "NONE"
    APPROACH = "APPROACH"
    TOUCH = "TOUCH"
    REJECT = "REJECT"
    BREAK = "BREAK"


@dataclass
class GannSignal:
    direction: int = 0     # +1 long, -1 short, 0 none
    entry: float = 0.0
    sl: float = 0.0
    tp: float = 0.0
    rr: float = 0.0
    level: float = 0.0     # linha tocada
    source: str = ""       # "H" (horizontal) ou nome da diagonal


class GannMap:
    def __init__(self, lookback=GANN_LOOKBACK_BARS, time_step_bars=GANN_TIME_STEP_BARS,
                 n_cells=GANN_N_CELLS, price_step=0.0,
                 touch_tol_atr_mult=GANN_TOUCH_TOL_ATR_MULT, angles=GANN_ANGLES):
        self.lookback = max(30, int(lookback))
        self.time_step = max(2, int(time_step_bars))
        self.n_cells = max(4, int(n_cells))
        self.price_step_input = float(price_step)
        self.touch_tol_atr_mult = float(touch_tol_atr_mult)
        self.angles = tuple(angles)
        self.valid = False
        self.top_pos = 0
        self.top_price = 0.0
        self.bot_pos = 0
        self.bot_price = 0.0
        self.base_pos = 0
        self.price_step = 0.0
        self.atr15 = 0.0
        self.last_pos = -1
        self.last_close = 0.0
        self.times: pd.DatetimeIndex | None = None

    #-- construction ----------------------------------------------------------
    def set_anchors(self, top_pos, top_price, bot_pos, bot_price,
                    price_step=0.0, atr15=0.0, times=None):
        top_price = float(top_price)
        bot_price = float(bot_price)
        step = float(price_step) if price_step and price_step > 0 else \
            (top_price - bot_price) / self.n_cells
        if top_price <= bot_price or step <= 0:
            self.valid = False
            return False
        self.top_pos = int(top_pos)
        self.top_price = top_price
        self.bot_pos = int(bot_pos)
        self.bot_price = bot_price
        self.base_pos = min(self.top_pos, self.bot_pos)
        self.price_step = step
        self.atr15 = float(atr15)
        self.valid = True
        if times is not None:
            self.times = pd.DatetimeIndex(times)
        return True

    def update(self, m15: pd.DataFrame, atr15: float | None = None) -> bool:
        """Reancora o mapa na janela (sem look-ahead: dados ate a ultima barra).

        `atr15` opcional: ATR causal pre-computado (ewm de mao unica) para o
        caller evitar recalcular O(n) por barra no walk-forward. Formula
        identica a de `atr(m15, 14)` quando nao informado.
        """
        n = len(m15)
        if n < 60:
            self.valid = False
            return False
        if atr15 is None:
            atrv = atr(m15, 14)
            atr15 = float(atrv.iloc[-1]) if len(atrv) > 0 else 0.0
        else:
            atr15 = float(atr15)
        if not (atr15 > 0.0):
            self.valid = False
            return False
        start = max(0, n - self.lookback)
        tail = m15.iloc[start:]
        hi_off = int(tail["high"].values.argmax())
        lo_off = int(tail["low"].values.argmin())
        top_pos = start + hi_off
        bot_pos = start + lo_off
        top_price = float(tail["high"].iloc[hi_off])
        bot_price = float(tail["low"].iloc[lo_off])
        ok = self.set_anchors(top_pos, top_price, bot_pos, bot_price,
                              self.price_step_input, atr15, times=m15.index)
        if not ok:
            return False
        self.last_pos = n - 1
        self.last_close = float(m15["close"].iloc[-1])
        return True

    #-- queries ---------------------------------------------------------------
    def level(self, k: int) -> float:
        return self.bot_price + k * self.price_step

    def levels(self) -> list:
        return [self.level(k) for k in range(self.n_cells + 1)]

    def nearest_level(self, price, direction):
        """Nivel horizontal mais proximo acima (+1) ou abaixo (-1)."""
        best = None
        for lv in self.levels():
            if direction > 0 and lv > price + _EPS:
                if best is None or lv < best:
                    best = lv
            elif direction < 0 and lv < price - _EPS:
                if best is None or lv > best:
                    best = lv
        if best is None:
            return None, float("inf")
        return best, abs(best - price)

    def diagonal_price(self, pos, side, ratio) -> float:
        """Preco da diagonal na barra `pos` ('top' desce, 'bottom' sobe)."""
        if side == "top":
            return self.top_price - ratio * self.price_step * (pos - self.top_pos) / self.time_step
        return self.bot_price + ratio * self.price_step * (pos - self.bot_pos) / self.time_step

    def diagonals_at(self, pos) -> list:
        out = []
        for name, ratio in self.angles:
            out.append((f"D{name}T", self.diagonal_price(pos, "top", ratio)))
            out.append((f"D{name}B", self.diagonal_price(pos, "bottom", ratio)))
        return out

    def lines_at(self, pos) -> list:
        """Todas as linhas do mapa (horizontais + diagonais) na barra `pos`."""
        horiz = [(f"H{k}", lv) for k, lv in enumerate(self.levels())]
        return horiz + self.diagonals_at(pos)

    def nearest_line(self, price, pos, direction):
        """Linha mais proxima acima (+1) ou abaixo (-1) de `price` em `pos`."""
        best_name, best_lv, best_d = None, None, float("inf")
        for name, lv in self.lines_at(pos):
            if direction > 0 and lv > price + _EPS:
                d = lv - price
            elif direction < 0 and lv < price - _EPS:
                d = price - lv
            else:
                continue
            if d < best_d:
                best_name, best_lv, best_d = name, lv, d
        return best_name, best_lv, best_d

    def line_beyond(self, price, pos, direction):
        """Primeira linha alem de `price` na direcao `direction` (alvo min RR)."""
        best_name, best_lv, best_d = None, None, float("inf")
        for name, lv in self.lines_at(pos):
            if direction > 0 and lv >= price - _EPS:
                d = lv - price
            elif direction < 0 and lv <= price + _EPS:
                d = price - lv
            else:
                continue
            if d < best_d:
                best_name, best_lv, best_d = name, lv, d
        return best_name, best_lv, best_d

    def confluence(self, price, pos, tol=None) -> int:
        if tol is None:
            tol = self.touch_tol_atr_mult * self.atr15
        return sum(1 for _, lv in self.lines_at(pos) if abs(lv - price) <= tol)

    def touch_state(self, price, pos, tol=None) -> TouchState:
        if not self.valid:
            return TouchState.NONE
        if tol is None:
            tol = self.touch_tol_atr_mult * self.atr15
        dist = min(abs(lv - price) for _, lv in self.lines_at(pos))
        if dist <= tol:
            return TouchState.TOUCH
        if dist <= 2.0 * tol:
            return TouchState.APPROACH
        return TouchState.NONE

    def blocked(self, direction, price, pos, tol=None) -> bool:
        """True se ha linha do mapa contra a direcao do trade dentro da tolerancia."""
        if not self.valid:
            return False
        if tol is None:
            tol = self.touch_tol_atr_mult * self.atr15
        _, _, d = self.nearest_line(price, pos, direction)
        return d <= tol

    def time_marks(self, back=8, forward=32) -> list:
        """Indices de barra das linhas verticais de tempo."""
        if not self.valid:
            return []
        return [self.base_pos + k * self.time_step for k in range(-back, forward + 1)]

    def pos_of(self, ts) -> int:
        """Indice (coords cronologicas) de um tempo; -1 se fora da janela."""
        if self.times is None:
            return -1
        idx = self.times.searchsorted(pd.Timestamp(ts))
        if idx >= len(self.times) or self.times[idx] != pd.Timestamp(ts):
            return -1
        return int(idx)

    #-- reactions -------------------------------------------------------------
    @staticmethod
    def reaction(bar, level, direction, tol=0.0) -> bool:
        """Vela de reacao na linha: piercing + fecho de volta (espelha MQL5)."""
        if direction > 0:
            return (float(bar["low"]) <= level + tol
                    and float(bar["close"]) > level
                    and float(bar["close"]) >= float(bar["open"]))
        return (float(bar["high"]) >= level - tol
                and float(bar["close"]) < level
                and float(bar["close"]) <= float(bar["open"]))
