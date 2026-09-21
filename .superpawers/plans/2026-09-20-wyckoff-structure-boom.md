# StructureContext Wyckoff + LTB/LTA + Janela de Boom — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpawers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a Wyckoff phase gate (skip accumulation/distribution) with LTB/LTA trendline drawing and a bounded post-boom entry window to the BOOM strategy.

**Architecture:** New mirror pair `PythonAI/strategies/boom/structure_context.py` ⇄ `MQL5/Indicators/StructureContext.mqh`. Python is TDD driver; MQL5 ports it (M15 pivot 2-2, trendlines, Wyckoff events, phase machine, breakout hysteresis) and is wired as a new L2 gate inside `CBoomStrategyEngine::EvaluateInternal` plus a bounded post-boom window (4-arg `IsPostBoomWindowUntilNextMark`). Drawing uses raw `ObjectCreate` (project style, no ChartObjects libs). `STRUCTURE_BLOCK` rows go through FileLogger from the EA.

**Tech Stack:** Python 3.14 (`.venv`), pandas, pytest; MQL5 (MetaEditor CLI compile); MetaTrader 5 Tester (user runs GUI).

**Branch:** `feature/boom-strategy` (spec `c461be6`).

---

## File Map

- Create: `PythonAI/strategies/boom/structure_context.py` — phase machine mirror.
- Create: `PythonAI/tests/test_structure_context.py` — mirror unit tests.
- Create: `MQL5/Indicators/StructureContext.mqh` — MQL5 port + chart drawing.
- Modify: `MQL5/Config/RobotConfig.mqh` — new input group.
- Modify: `MQL5/Core/Types/Types.mqh` — `EVENT_STRUCTURE_BLOCK`.
- Modify: `MQL5/Logging/FileLogger.mqh` — event string + mapping.
- Modify: `MQL5/Engines/BoomStrategyEngine.mqh` — include, member, `SetStructureConfig`, L2 gate, bounded L1.
- Modify: `MQL5/Quan5.mq5` — wire inputs, setter calls, STRUCTURE_BLOCK log.
- (no change) `MQL5/Filters/BoomClock.mqh`, `PythonAI/strategies/boom/clock.py`.

**Physics/constants for both mirrors:**
- `STRUCTURE_LAG_BARS = 2` — pivots/range computed on the M15 tail **excluding the last 2 M15 bars** (breakout bar must not destroy the range verdict).
- `SLOPE_FLAT_ATR_MULT = 0.02`, `TOUCH_TOL_ATR_MULT = 0.25`, `RANGE_ATR_MULT = 1.5`, `EVENT_MIN_BARS = 24`, `SC_RANGE_MULT = 1.5`, `VOL_SPIKE_MULT = 1.5`, `BREAKOUT_ATR_MULT = 0.3`, `BREAKOUT_BARS = 2`.

---

## Task 1: Python mirror `structure_context.py` (TDD)

**Files:**
- Create: `PythonAI/strategies/boom/structure_context.py`
- Test: `PythonAI/tests/test_structure_context.py`

- [ ] **Step 1: Write the failing tests**

Create `PythonAI/tests/test_structure_context.py`:

```python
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


def _decline(n=8, start=100.0):
    rows = []
    o = start
    for i in range(n):
        c = start - (i + 1) * 1.0
        rows.append([o, max(o, c) + 0.3, min(o, c) - 0.3, c, 25])
        o = c
    return rows


def _accumulation_m15():
    rows = _decline()
    # SC (selling climax): deep bear bar, volume spike
    rows.append([93.0, 93.4, 90.2, 90.7, 120])
    # AR: rally off the low
    ar = [(90.7, 91.6, 90.4, 91.4, 30),
          (91.4, 92.8, 91.2, 92.6, 30),
          (92.6, 94.6, 92.4, 94.4, 32),
          (94.4, 95.0, 94.0, 94.6, 30)]
    rows.extend(ar)
    # ST: secondary test of the SC low, small range, no spike
    rows.append([94.6, 94.8, 90.4, 91.2, 26])
    # Range 91.2..94.2: pivot lows ~91.3/91.5, pivot highs ~94.0/94.1
    rows.append([91.2, 92.4, 91.3, 92.3, 28])   # low pivot 91.3
    rows.append([92.3, 94.0, 92.1, 93.9, 36])   # high pivot 94.0
    rows.append([93.9, 94.6, 91.5, 92.6, 30])   # low pivot 91.5
    rows.append([92.6, 94.1, 92.4, 93.9, 30])   # high pivot 94.1
    # SPRING: penetrates SC low (90.2), closes back inside
    rows.append([93.9, 94.2, 90.0, 91.6, 60])
    # back into the range
    rows.append([91.6, 93.2, 91.4, 93.0, 28])
    rows.append([93.0, 94.0, 92.8, 93.8, 30])
    return _make_m15(rows)


def _m5_close(value, n=6):
    rows = []
    o = value - 0.2
    for i in range(n):
        c = o if i < n - 1 else value
        rows.append([o, max(o, c) + 0.1, min(o, c) - 0.1, c, 10])
        o = value - 0.2
    return _make_m5(rows)


def _make_m5(rows):
    idx = pd.date_range("2026-01-01", periods=len(rows), freq="5min")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=idx)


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
    assert ev.ar_pos > ev.sc_pos
    assert ev.st_hit
    assert ev.spring_hit
    assert ev.sos_hit
    assert ev.bu_pos < 0


def test_accumulation_phase_blocks_then_markup_after_2_closes():
    m15 = _accumulation_m15()
    ctx = StructureContext()
    # 1st M5 close beyond LTA -> not enough (hysteresis: 2 closes)
    ctx.update(m15, _m5_close(95.2))
    assert ctx.phase == StructurePhase.ACCUMULATION
    assert ctx.blocked
    # 2nd M5 close still beyond LTA -> MARKUP (gate opens)
    ctx.update(m15, _m5_close(95.3))
    assert ctx.phase == StructurePhase.MARKUP
    assert not ctx.blocked


def test_hysteresis_single_close_does_not_flip():
    m15 = _accumulation_m15()
    ctx = StructureContext()
    ctx.update(m15, _m5_close(95.2))
    assert ctx.phase == StructurePhase.ACCUMULATION
    ctx.update(m15, _m5_close(94.0))  # pulls back inside
    assert ctx.phase == StructurePhase.ACCUMULATION
    assert ctx.blocked


def test_unknown_when_no_range_or_pivots():
    ctx = StructureContext()
    empty = _make_m15([[100.0, 100.5, 99.5, 100.0, 10]] * 40)
    ctx.update(empty, _m5_close(100.0))
    assert ctx.phase == StructurePhase.UNKNOWN
    assert not ctx.blocked
```

- [ ] **Step 2: Run tests, verify they fail**

Run (from repo root `Quan5\`, venv):
```
PythonAI\.venv\Scripts\python.exe -m pytest PythonAI/tests/test_structure_context.py -q
```
Expected: FAIL — `ModuleNotFoundError: No module named 'strategies.boom.structure_context'`.

- [ ] **Step 3: Implement the module**

Create `PythonAI/strategies/boom/structure_context.py`:

```python
"""Pure structure-phase mirror for the MQL5 StructureContext (BOOM).

Mirrors `MQL5/Indicators/StructureContext.mqh`. The Wyckoff phase machine
keeps boom entries away from accumulation/distribution ranges and exposes
the LTA (alta) / LTB (baixa) trendline levels. The authoritative
enforcement runs in MQL5 at the engine gate.
"""
from dataclasses import dataclass
from enum import Enum

from strategies.aurum.indicators import atr
from strategies.aurum.structure import _pivots

STRUCTURE_LAG_BARS = 2        # pivos/faixa computados em m15[:-2]
SLOPE_FLAT_ATR_MULT = 0.02    # |slope| <= 2% do ATR15 por barra -> faixa
TOUCH_TOL_ATR_MULT = 0.25     # tolerancia de toque = 25% do ATR15
RANGE_ATR_MULT = 1.5          # altura da faixa <= 1.5 x ATR15
EVENT_MIN_BARS = 24           # janela de eventos no M15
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
    base_pos: int      # indice da barra M15 ancora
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
    for (_, level, pos) in pivots[:-exclude_last]:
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
    if lta is None or ltb is None:
        return False
    if not _flat(lta.slope, atr15) or not _flat(ltb.slope, atr15):
        return False
    if lta.touches < min_touches or ltb.touches < min_touches:
        return False
    top = ltb.level_at(cur)
    bot = lta.level_at(cur)
    return 0.0 < (top - bot) <= range_atr_mult * atr15


def detect_events(m15, atr15, p_high=None, p_low=None):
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
        seg = vols[win_lo:i]
        if len(seg) == 0:
            return False
        return vols[i] >= VOL_SPIKE_MULT * float(seg.mean())

    best, best_rng = -1, 0.0
    for i in range(win_lo, n):
        rng = highs[i] - lows[i]
        if closes[i] < opens[i] and rng >= SC_RANGE_MULT * atr15 and spike(i):
            if rng > best_rng:
                best, best_rng = i, rng
    ev.sc_pos = best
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

    # distribucao: climax de compra no topo
    bu, bu_rng = -1, 0.0
    for i in range(win_lo, n):
        rng = highs[i] - lows[i]
        if closes[i] > opens[i] and rng >= SC_RANGE_MULT * atr15 and spike(i):
            if rng > bu_rng:
                bu, bu_rng = i, rng
    ev.bu_pos = bu

    ev.range_top = float(highs[win_lo:n].max())
    ev.range_bot = float(lows[win_lo:n].min())
    ev.sos_hit = any(closes[i] > ev.range_top for i in range(max(win_lo, ev.ar_pos + 1), n)) if ev.ar_pos >= 0 else False
    ev.utad_hit = any(highs[i] > ev.range_top and closes[i] <= ev.range_top for i in range(win_lo, n))
    ev.sow_hit = closes[-1] < ev.range_bot + 0.25 * atr15

    if p_low is not None:
        ev.lps_hit = any(level > ev.range_bot + 0.5 * atr15 for (_, level, pos) in p_low)
    if p_high is not None:
        ev.lpsy_hit = any(level < ev.range_top - 0.5 * atr15 for (_, level, pos) in p_high)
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
                 breakout_atr_mult=BREAKOUT_ATR_MULT, breakout_bars=BREAKOUT_BARS,
                 min_touches_structure=False):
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
```

- [ ] **Step 4: Run tests, verify they pass**

Run (from repo root `Quan5\`):
```
PythonAI\.venv\Scripts\python.exe -m pytest PythonAI/tests/test_structure_context.py -q
```
Expected: 5 passed (real: 6 passed — `test_markup_persists_on_direction_zero` adicionado).

**REVISION LOG (execucao da Task 1 — o modulo Python finalizado difere do rascunho do plano nos pontos abaixo; o port MQL5 devera espelhar o modulo REAL, nao o rascunho):**

1. `spike(i)` usa lookback de VOLUME das ultimas 10 barras (`vols[max(0,i-10):i]`); se vazio, `vols[i] > 0`. O rascunho anterior usava `vols[win_lo:i]`, que devolvia segmento vazio quando SC era a 1a barra da janela (SC nunca detectado).
2. `range_top/range_bot` = max high / min low do segmento **pos-SC** (`highs[sc_pos+1 : n-LAG]`); se `sc_pos<0`, fallback para a janela toda (excluindo as 2 ultimas barras). O rascunho usava a janela inteira e o pavio do proprio SC (95.8) estabilizava `range_top`, tornando `sos_hit` insatisfazivel (close>top impossivel pois top inclui o high do proprio bar).
3. `utad_hit` avaliado apenas em barras **apos `ar_pos`** (antes, a propria barra SC contava como upthrust).
4. `sos_hit` agora eh satisfazivel: exigido `closes[i] > range_top` (top exclui as 2 barras de rompimento).
5. Histerese confirmada: `prev = m_phase` capturado no inicio do update; dir==0 preserva MARKUP/MARKDOWN previo (teste `test_markup_persists_on_direction_zero`).

Fixture de teste `_accumulation_m15()` do plano foi SUBSTITUDA pela serie validada numericamente (decline->SC->AR->ST->SPRING->caixa A/mid/B com LTA=91.8 e LTB=93.8->2 closes SOS; 26 barras). O fixture antigo (SC rng 3.2 vs 1.5xATR15; ST rng 4.4 > 0.75*ATR15; SOS sem close acima do top; BU possivel) NAO passava os thresholds.

- [ ] **Step 5: Commit**

```bash
git add PythonAI/strategies/boom/structure_context.py PythonAI/tests/test_structure_context.py
git commit -m "feat(boom): Wyckoff structure context mirror + tests"
```

---

## Task 2: MQL5 port `StructureContext.mqh` (+chart drawing)

**Files:**
- Create: `MQL5/Indicators/StructureContext.mqh`
- Test: Task 1 mirror tests (port parity) + compile CLI

- [ ] **Step 1: Write the MQL5 module**

Create `MQL5/Indicators/StructureContext.mqh`:

```mql5
//+------------------------------------------------------------------+
//|                                      StructureContext.mqh        |
//|              Wyckoff phase gate + LTB/LTA trendlines (BOOM)       |
//| Mirror of PythonAI/strategies/boom/structure_context.py           |
//+------------------------------------------------------------------+
#property strict

#ifndef STRUCTURE_CONTEXT_MQH
#define STRUCTURE_CONTEXT_MQH

enum STRUCTURE_PHASE
{
   PHASE_UNKNOWN     = 0,
   PHASE_DECLINE,
   PHASE_ACCUMULATION,
   PHASE_DISTRIBUTION,
   PHASE_MARKUP,
   PHASE_MARKDOWN
};

#define STRUCTURE_LAG_BARS            2
#define STRUCTURE_SLOPE_FLAT_ATR_MULT 0.02
#define STRUCTURE_TOUCH_TOL_ATR_MULT  0.25
#define STRUCTURE_RANGE_ATR_MULT      1.5
#define STRUCTURE_EVENT_MIN_BARS      24
#define STRUCTURE_SC_RANGE_MULT       1.5
#define STRUCTURE_VOL_SPIKE_MULT      1.5
#define STRUCTURE_ATR14_PERIOD        14
#define STRUCTURE_ATR5_PERIOD         5

class CStructureContext
{
private:
   int      m_minTouches;
   double   m_rangeAtrMult;
   double   m_breakoutAtrMult;
   int      m_breakoutBars;

   int      m_phase;
   int      m_breakDir;
   int      m_breakCount;
   double   m_ltaBasePos, m_ltaBasePrice, m_ltaSlope, m_ltaTouches;
   double   m_ltbBasePos, m_ltbBasePrice, m_ltbSlope, m_ltbTouches;
   bool     m_linesValid;
   double   m_rangeTop, m_rangeBot;
   int      m_curBar;
   datetime m_curTime, m_baseTime;

   double AtrWilder(const MqlRates &rates[], const int n, const int period, const int rev)
   {
      if(n - rev < period)
         return 0.0;
      int i0 = n - 1 - rev;
      double sum = 0.0;
      for(int i = i0 - period + 1; i <= i0; i++)
      {
         double tr = MathMax(rates[i].high - rates[i].low,
                    MathMax(MathAbs(rates[i].high - rates[i-1].close),
                            MathAbs(rates[i].low  - rates[i-1].close)));
         sum += tr;
      }
      return sum / period;
   }

   double LevelAt(const double basePos, const double basePrice, const double slope, const int pos)
   {
      return basePrice + slope * (pos - basePos);
   }

   //--- splays do mirror python (pivos 2-2, chronological arrays)
   void BuildLines(const int pHiPos[], const double pHiLvl[], const int nHi,
                   const int pLoPos[], const double pLoLvl[], const int nLo,
                   double &ltaBP, double &ltaPr, double &ltaSl, double &ltbBP,
                   double &ltbPr, double &ltbSl, bool &okLta, bool &okLtb)
   {
      okLta = okLtb = false;
      if(nLo >= 2)
      {
         if(pLoPos[nLo-1] > pLoPos[nLo-2] && pLoLvl[nLo-1] >= pLoLvl[nLo-2])
         {
            ltaBP = pLoPos[nLo-2]; ltaPr = pLoLvl[nLo-2];
            ltaSl = (pLoLvl[nLo-1] - pLoLvl[nLo-2]) / (pLoPos[nLo-1] - pLoPos[nLo-2]);
            okLta = true;
         }
      }
      if(nHi >= 2)
      {
         if(pHiPos[nHi-1] > pHiPos[nHi-2] && pHiLvl[nHi-1] <= pHiLvl[nHi-2])
         {
            ltbBP = pHiPos[nHi-2]; ltbPr = pHiLvl[nHi-2];
            ltbSl = (pHiLvl[nHi-1] - pHiLvl[nHi-2]) / (pHiPos[nHi-1] - pHiPos[nHi-2]);
            okLtb = true;
         }
      }
   }

   int TouchCount(const int pPos[], const double pLvl[], const int nP,
                  const double basePos, const double basePrice, const double slope,
                  const double tol)
   {
      int cnt = 0;
      for(int i = 0; i < nP - 2; i++)
      {
         double target = LevelAt(basePos, basePrice, slope, pPos[i]);
         if(MathAbs(pLvl[i] - target) <= tol)
            cnt++;
      }
      return cnt;
   }

   long   m_chartId;
   string m_prefix;

public:
   CStructureContext(void)
   {
      m_minTouches      = 2;
      m_rangeAtrMult    = STRUCTURE_RANGE_ATR_MULT;
      m_breakoutAtrMult = 0.3;
      m_breakoutBars    = 2;
      m_phase           = PHASE_UNKNOWN;
      m_breakDir        = 0;
      m_breakCount      = 0;
      m_linesValid      = false;
      m_rangeTop        = 0.0;
      m_rangeBot        = 0.0;
      m_curBar          = 0;
      m_curTime         = 0;
      m_baseTime        = 0;
      m_chartId         = 0;
      m_prefix          = "Q5_";
   }

   void Configure(const int minTouches = 2, const double rangeAtrMult = STRUCTURE_RANGE_ATR_MULT,
                  const double breakoutAtrMult = 0.3, const int breakoutBars = 2,
                  const long chartId = 0, const string prefix = "Q5_")
   {
      m_minTouches      = minTouches;
      m_rangeAtrMult    = rangeAtrMult;
      m_breakoutAtrMult = breakoutAtrMult;
      m_breakoutBars    = breakoutBars;
      m_chartId         = chartId;
      m_prefix          = prefix;
   }

   void SetChart(const long chartId, const string prefix) { m_chartId = chartId; m_prefix = prefix; }

   int  Phase(void)              const { return m_phase; }
   bool IsEntryBlocked(void)     const { return (m_phase == PHASE_ACCUMULATION || m_phase == PHASE_DISTRIBUTION); }
   bool LinesValid(void)         const { return m_linesValid; }
   double LtaLevel(const int pos) const
   {
      return m_linesValid ? LevelAt(m_ltaBasePos, m_ltaBasePrice, m_ltaSlope, pos) : 0.0;
   }
   double LtbLevel(const int pos) const
   {
      return m_linesValid ? LevelAt(m_ltbBasePos, m_ltbBasePrice, m_ltbSlope, pos) : 0.0;
   }

   void Update(const MqlRates &m15[], const MqlRates &m5[], const int n15, const int n5);
   void DrawObjects(void);
};

//+------------------------------------------------------------------+
//| Resolve the blueprint for a single closed-bar update              |
//+------------------------------------------------------------------+
void CStructureContext::Update(const MqlRates &m15[], const MqlRates &m5[], const int n15, const int n5)
{
   int prev = m_phase;               // guarda fase anterior (histerese)
   m_phase = PHASE_UNKNOWN;
   m_linesValid = false;
   if(n15 < 20 || n5 < 6)
      return;

   //--- chronological closed bars (series order: index0 = forming)
   MqlRates c15[]; MqlRates c5[];
   int v15 = n15 - 1; ArrayResize(c15, v15);
   for(int i = 0; i < v15; i++)
      c15[i] = m15[(n15 - 1) - i];   // closed bars only (skip series idx 0)
   int v5 = n5 - 1; ArrayResize(c5, v5);
   for(int i = 0; i < v5; i++)
      c5[i] = m5[(n5 - 1) - i];

   double atr15 = AtrWilder(c15, v15, STRUCTURE_ATR14_PERIOD, 0);
   double atr5  = AtrWilder(c5,  v5,  STRUCTURE_ATR5_PERIOD, 0);
   if(atr15 <= 0.0)
      return;

   //--- tail for pivots: exclude last LAG closed bars
   int tl = v15 - STRUCTURE_LAG_BARS;
   if(tl < 6)
      return;

   int pHiPos[]; double pHiLvl[]; int pLoPos[]; double pLoLvl[];
   for(int i = 2; i < tl - 2; i++)
   {
      double hi = c15[i].high;
      double lo = c15[i].low;
      bool isHi = (hi >= c15[i-2].high && hi >= c15[i-1].high
                && hi >= c15[i+1].high && hi >= c15[i+2].high
                && c15[i-1].high < hi && c15[i+1].high < hi);
      bool isLo = (lo <= c15[i-2].low && lo <= c15[i-1].low
                && lo <= c15[i+1].low && lo <= c15[i+2].low
                && c15[i-1].low > lo && c15[i+1].low > lo);
      if(isHi) { int c = ArraySize(pHiPos); ArrayResize(pHiPos, c+1); ArrayResize(pHiLvl, c+1); pHiPos[c] = i; pHiLvl[c] = hi; }
      if(isLo) { int c = ArraySize(pLoPos); ArrayResize(pLoPos, c+1); ArrayResize(pLoLvl, c+1); pLoPos[c] = i; pLoLvl[c] = lo; }
   }

   bool okLta, okLtb;
   double ltaBP, ltaPr, ltaSl, ltbBP, ltbPr, ltbSl;
   BuildLines(pHiPos, pHiLvl, ArraySize(pHiPos), pLoPos, pLoLvl, ArraySize(pLoPos),
              ltaBP, ltaPr, ltaSl, ltbBP, ltbPr, ltbSl, okLta, okLtb);

   double tol = STRUCTURE_TOUCH_TOL_ATR_MULT * atr15;
   int ltaT = okLta ? TouchCount(pLoPos, pLoLvl, ArraySize(pLoPos), ltaBP, ltaPr, ltaSl, tol) : 0;
   int ltbT = okLtb ? TouchCount(pHiPos, pHiLvl, ArraySize(pHiPos), ltbBP, ltbPr, ltbSl, tol) : 0;

   //--- events (ACUMULACAO / DISTRIBUICAO) over the full closed tail
   double rangeTop = -DBL_MAX, rangeBot = DBL_MAX;
   double sumVol = 0.0; int win_lo = MathMax(0, v15 - STRUCTURE_EVENT_MIN_BARS);
   for(int i = win_lo; i < v15; i++) { if(c15[i].high > rangeTop) rangeTop = c15[i].high; if(c15[i].low < rangeBot) rangeBot = c15[i].low; sumVol += c15[i].tick_volume; }
   double meanVol = (v15 - win_lo > 0) ? sumVol / (v15 - win_lo) : 1.0;

   int scPos = -1, arPos = -1; double bestRng = 0.0;
   int buPos = -1; double buRng = 0.0;
   for(int i = win_lo; i < v15; i++)
   {
      double hi = c15[i].high, lo = c15[i].low, op = c15[i].open, cl = c15[i].close;
      double rng = hi - lo;
      if(cl < op && rng >= STRUCTURE_SC_RANGE_MULT * atr15 && c15[i].tick_volume >= STRUCTURE_VOL_SPIKE_MULT * meanVol && rng > bestRng)
      { scPos = i; bestRng = rng; }
      if(cl > op && rng >= STRUCTURE_SC_RANGE_MULT * atr15 && c15[i].tick_volume >= STRUCTURE_VOL_SPIKE_MULT * meanVol && rng > buRng)
      { buPos = i; buRng = rng; }
   }
   if(scPos >= 0)
   {
      int e = MathMin(v15, scPos + 11); double mh = c15[scPos].high; arPos = scPos;
      for(int i = scPos; i < e; i++) if(c15[i].high > mh) { mh = c15[i].high; arPos = i; }
   }
   bool stHit = false, spring = false;
   for(int i = MathMax(win_lo, arPos + 1); i < v15; i++)
   {
      double hi = c15[i].high, lo = c15[i].low, cl = c15[i].close;
      double rng = hi - lo;
      if(scPos >= 0 && !stHit && MathAbs(lo - c15[scPos].low) <= 0.5 * atr15 && rng <= 0.75 * atr15 && c15[i].tick_volume < STRUCTURE_VOL_SPIKE_MULT * meanVol)
         stHit = true;
      if(scPos >= 0 && lo < c15[scPos].low && cl > c15[scPos].low + 0.1 * atr15)
         spring = true;
   }
   bool sos = false;
   if(arPos >= 0)
      for(int i = MathMax(win_lo, arPos + 1); i < v15; i++)
         if(c15[i].close > rangeTop) { sos = true; break; }
   bool utad = false, sow = false;
   for(int i = win_lo; i < v15; i++)
      if(c15[i].high > rangeTop && c15[i].close <= rangeTop) utad = true;
   sow = (c15[v15-1].close < rangeBot + 0.25 * atr15);

   int cur = v15 - 1;
   double closeM5 = c5[v5 - 1].close;

   //--- valid range?
   double topNow = LevelAt(ltbBP, ltbPr, ltbSl, cur);
   double botNow = LevelAt(ltaBP, ltaPr, ltaSl, cur);
   bool rvalid = okLta && okLtb
              && MathAbs(ltaSl) <= STRUCTURE_SLOPE_FLAT_ATR_MULT * atr15
              && MathAbs(ltbSl) <= STRUCTURE_SLOPE_FLAT_ATR_MULT * atr15
              && ltaT >= m_minTouches && ltbT >= m_minTouches
              && (topNow - botNow) > 0.0 && (topNow - botNow) <= m_rangeAtrMult * atr15;

   bool upIntent = sos && (closeM5 >= botNow + m_breakoutAtrMult * atr5);
   bool downIntent = sow && (closeM5 <= topNow - m_breakoutAtrMult * atr5);
   int dir = upIntent ? 1 : (downIntent ? -1 : 0);

   if(!rvalid)
   {
      bool declining = (okLta && okLtb && ltbSl <= 0.0 && ltaSl <= 0.0 && closeM5 < topNow);
      m_phase = declining ? PHASE_DECLINE : PHASE_UNKNOWN;
      m_breakDir = 0; m_breakCount = 0;
      return;
   }

   //--- classify ACC vs DIST (eventos + regra de posicao)
   double mid = (rangeTop + rangeBot) / 2.0;
   bool acc;
   if(scPos >= 0 && buPos < 0)      acc = true;
   else if(buPos >= 0 && scPos < 0) acc = false;
   else if(scPos >= 0 && buPos >= 0) acc = (scPos >= buPos);
   else acc = ((topNow + botNow) / 2.0 <= mid);

   m_phase = acc ? PHASE_ACCUMULATION : PHASE_DISTRIBUTION;
   m_linesValid = true;
   m_ltaBasePos = ltaBP; m_ltaBasePrice = ltaPr; m_ltaSlope = ltaSl; m_ltaTouches = ltaT;
   m_ltbBasePos = ltbBP; m_ltbBasePrice = ltbPr; m_ltbSlope = ltbSl; m_ltbTouches = ltbT;
   m_rangeTop = topNow; m_rangeBot = botNow;
   m_curBar = cur;
   m_curTime = c15[cur].time;
   m_baseTime = c15[(int)m_ltbBasePos].time;

   //--- histerese: N closes M5 alem da linha + evento
   if(dir == m_breakDir)
      m_breakCount++;
   else
   { m_breakDir = dir; m_breakCount = (dir != 0 ? 1 : 0); }
   if(dir == 1 && m_breakCount >= m_breakoutBars)
      m_phase = PHASE_MARKUP;
   else if(dir == -1 && m_breakCount >= m_breakoutBars)
      m_phase = PHASE_MARKDOWN;
   else if(dir == 0 && (prev == PHASE_MARKUP || prev == PHASE_MARKDOWN))
      m_phase = prev;
}

void CStructureContext::DrawObjects(void)
{
   const long chart = (m_chartId == 0 ? 0 : m_chartId);
   if(m_phase == PHASE_ACCUMULATION || m_phase == PHASE_DISTRIBUTION)
   {
      double botNow  = LtaLevel(m_curBar);
      double topNow  = LtbLevel(m_curBar);
      double botBase = LtaLevel((int)m_ltaBasePos);
      double topBase = LtbLevel((int)m_ltbBasePos);

      // LTA (linha ascendente, azul)
      ObjectCreate(chart, m_prefix + "STR_LTA", OBJ_TREND, 0, m_baseTime, botBase, m_curTime, botNow);
      ObjectSetInteger(chart, m_prefix + "STR_LTA", OBJPROP_COLOR, clrSteelBlue);
      ObjectSetInteger(chart, m_prefix + "STR_LTA", OBJPROP_STYLE, STYLE_DOT);
      ObjectSetInteger(chart, m_prefix + "STR_LTA", OBJPROP_WIDTH, 1);
      ObjectSetInteger(chart, m_prefix + "STR_LTA", OBJPROP_RAY_RIGHT, false);

      // LTB (linha descendente, vermelha)
      ObjectCreate(chart, m_prefix + "STR_LTB", OBJ_TREND, 0, m_baseTime, topBase, m_curTime, topNow);
      ObjectSetInteger(chart, m_prefix + "STR_LTB", OBJPROP_COLOR, clrTomato);
      ObjectSetInteger(chart, m_prefix + "STR_LTB", OBJPROP_STYLE, STYLE_DOT);
      ObjectSetInteger(chart, m_prefix + "STR_LTB", OBJPROP_WIDTH, 1);
      ObjectSetInteger(chart, m_prefix + "STR_LTB", OBJPROP_RAY_RIGHT, false);

      // ZONA de acumulacao/distribuicao
      ObjectCreate(chart, m_prefix + "STR_ZONE", OBJ_RECTANGLE, 0, m_baseTime, topBase, m_curTime, botNow);
      ObjectSetInteger(chart, m_prefix + "STR_ZONE", OBJPROP_COLOR, clrGray);
      ObjectSetInteger(chart, m_prefix + "STR_ZONE", OBJPROP_STYLE, STYLE_SOLID);
      ObjectSetInteger(chart, m_prefix + "STR_ZONE", OBJPROP_BACK, true);
      ObjectSetInteger(chart, m_prefix + "STR_ZONE", OBJPROP_FILL, true);

      // label de fase (canto superior esquerdo)
      string lbl = m_prefix + "STR_LBL";
      ObjectCreate(chart, lbl, OBJ_LABEL, 0, 0, 0);
      ObjectSetInteger(chart, lbl, OBJPROP_CORNER, CORNER_LEFT_UPPER);
      ObjectSetInteger(chart, lbl, OBJPROP_XDISTANCE, 15);
      ObjectSetInteger(chart, lbl, OBJPROP_YDISTANCE, 40);
      ObjectSetString(chart, lbl, OBJPROP_TEXT,
                      "STRUCTURE: " + (m_phase == PHASE_ACCUMULATION ? "ACCUMULATION" : "DISTRIBUTION"));
      ObjectSetInteger(chart, lbl, OBJPROP_COLOR, clrYellow);
      ObjectSetInteger(chart, lbl, OBJPROP_FONTSIZE, 9);
      ObjectSetString(chart, lbl, OBJPROP_FONT, "Arial");
   }
   else
   {
      ObjectDelete(chart, m_prefix + "STR_LTA");
      ObjectDelete(chart, m_prefix + "STR_LTB");
      ObjectDelete(chart, m_prefix + "STR_ZONE");
      ObjectDelete(chart, m_prefix + "STR_LBL");
   }
}

#endif
```

- [ ] **Step 2: Compile the MQL5 project**

Compile give CLI (do repo root `Quan5\`):
```powershell
Start-Process "C:\Program Files\MetaTrader 5 EXNESS\MetaEditor64.exe" `
  -ArgumentList "/compile:`"C:\Users\Luar Studio Angola\Desktop\DEV\Quan5\MQL5\Quan5.mq5`",`"/log:`"$env:TEMP\\q5_compile.log`"`" `
  -NoNewWindow -Wait
Get-Content $env:TEMP\q5_compile.log
```
Expected: 0 errors (16 pre-existing InfoPanel RGB warnings aceitos).
Um atalho: implementar primeiro apenas o port (sem desenho) e compilar cedo, depois adicionar o bloco de desenho — assim erros de sintaxe do port aparecem isolados.

- [ ] **Step 3: Sync `.ex5` to the Terminal Experts folder + commit**

Copy `MQL5/Quan5.ex5` to the Terminal Experts mirror (→ hash-igual, mesmo `.ex5` dos testes), commit:
```bash
git add MQL5/Indicators/StructureContext.mqh
# (ex5 gerado fica fora do git / gitignored)
git commit -m "feat(boom): MQL5 StructureContext port (Wyckoff phases + LTB/LTA)"
```

**EXECUTION LOG (Task 2 — real):**
- Port concluído espelhando o módulo Python REAL (rascunho do plano tinha `range_top/range_bot` sobre a janela cheia e média de volume global).
- `SpikeAt` usa lookback `vols[max(0, i-10):i]` → `STRUCTURE_VOL_LOOKBACK 10` adicionado aos defines.
- **Correção de coords:** `cur = tl - 1` (tail coords, mirror do Python `len(tail)-1`), não `v15-1` — linhas LTA/LTB avaliadas dentro da janela de pivots.
- `DetectEvents` em `c15[0..v15)` (closed bars cronológicas); pivots em `c15[2..tl-2)`, `tl = v15 - LAG`.
- DrawObjects: `Q5_STR_LTA` (clrSteelBlue, DOT), `Q5_STR_LTB` (clrTomato, DOT), `Q5_STR_ZONE` (OBJ_RECTANGLE fill), `Q5_STR_LBL` label; cleanup no else.
- Compile CLI: **0 errors, 16 warnings** (InfoPanel pré-existentes) — `Quan5.ex5` sync hash-igual p/ Terminal mirror.
- Commit: `181a117`.

---

## Task 3: Wiring do gate L2 + logging STRUCTURE_BLOCK

**Files (modify):** `MQL5/Config/RobotConfig.mqh`, `MQL5/Core/Types/Types.mqh`, `MQL5/Logging/FileLogger.mqh`, `MQL5/Engines/BoomStrategyEngine.mqh`, `MQL5/Quan5.mq5`.

> **Nota importante:** a janela de boom limitada jÁ está implementada — `InpBoomWindowMaxMin = 15` (RobotConfig:39), `m_boomWindowMax`/cap pré-existente no engine (constructor=20, `SetParameters` clamp) e validações em RobotConfig:236. **NÃO mexa na lógica de janela** neste feature; apenas o gate Wyckoff é adicionado.

- [ ] **Step 1: Inputs no RobotConfig.mqh** — inserir após o grupo "BOOM Confluence Filter" (linha ~51):

```mql5
input group "=== BOOM Structure (Wyckoff) ==="
input bool   InpStructureGate             = true;  // skip ACC/DIST zones (hard gate)
input int    InpStructureMinTouches       = 2;     // touches minimos em LTA/LTB
input double InpStructureRangeAtrMult     = 1.5;   // altura maxima da faixa (x ATR15)
input double InpStructureBreakoutAtrMult  = 0.3;   // distancia de rompimento (x ATR5)
input int    InpStructureBreakoutBars     = 2;     // closes M5 p/ confirmar rompimento
```

- [ ] **Step 2: Evento de log — Types.mqh** (após `EVENT_FILTER_BLOCK,` linha 43):

```mql5
   EVENT_FILTER_BLOCK,
   EVENT_STRUCTURE_BLOCK,
```

- [ ] **Step 3: Mapeamento — FileLogger.mqh** (após o `case EVENT_FILTER_BLOCK: return "FILTER_BLOCK";` linha 171):

```mql5
          case EVENT_STRUCTURE_BLOCK:    return "STRUCTURE_BLOCK";
```

- [ ] **Step 4: Engine — BoomStrategyEngine.mqh**

4a. Include (após `#include "..\Indicators\OrderBlock.mqh"` linha 26):
```mql5
#include "..\Indicators\StructureContext.mqh"
```

4b. Members (após `COrderBlock m_orderBlock;` linha 96 + ctor init):
```mql5
   CStructureContext m_structure;
   bool              m_structureGate;
   bool              m_structureBlockedLast;
   string            m_structureBlockReason;
```
```mql5
      m_structureGate        = false;
      m_structureBlockedLast = false;
      m_structureBlockReason = "";
```

4c. Setter (após `SetConfluence`, linha ~173):
```mql5
   void SetStructureConfig(const int minTouches, const double rangeAtrMult,
                           const double breakoutAtrMult, const int breakoutBars,
                           const bool gate)
   {
      m_structure.Configure(minTouches, rangeAtrMult, breakoutAtrMult,
                            breakoutBars, 0, "Q5_");
      m_structureGate        = gate;
      m_structureBlockedLast = false;
   }

   bool   IsStructureBlockedLast(void) const { return m_structureBlockedLast; }
   string StructureBlockReason(void)   const { return m_structureBlockReason; }
```

4d. Gate L2 em `EvaluateInternal` — inserir APÓS o warmup M5 (linha ~303) e ANTES do branch confluence (linha ~305):
```mql5
      //--- L2' WYCKOFF STRUCTURE GATE: skip accumulation/distribution zones.
      //    Só rodado quando L1 post-boom já passou (janela de boom garantida).
      m_structureBlockedLast = false;
      m_structureBlockReason = "";
      if(m_structureGate)
      {
         m_structure.Update(m15, m5, ArraySize(m15), ArraySize(m5));
         if(m_structure.IsEntryBlocked())
         {
            m_structureBlockedLast = true;
            m_structureBlockReason = (m_structure.Phase() == PHASE_ACCUMULATION)
                                   ? "ACCUMULATION" : "DISTRIBUTION";
            SetDiag(StringFormat("L2' structure %s (SKIP zone)", m_structureBlockReason));
            return false;
         }
         m_structure.DrawObjects();
      }
```

- [ ] **Step 5: EA — Quan5.mq5**

5a. OnInit (após `boom.SetConfluence(...)` linha 273-274):
```mql5
      boom.SetStructureConfig(InpStructureMinTouches, InpStructureRangeAtrMult,
                              InpStructureBreakoutAtrMult, InpStructureBreakoutBars,
                              InpStructureGate);
```

5b. OnTick (linha 437-439) — loga o bloqueio antes do `return;` do `SIGNAL_NONE`:
```mql5
   TradeSignal signal = g_entry.Evaluate();
   if(signal.type == SIGNAL_NONE)
   {
      if(g_boomEntry != NULL && g_boomEntry.IsStructureBlockedLast())
         g_fileLog.Log(EVENT_STRUCTURE_BLOCK, _Symbol,
                       g_boomEntry.StructureBlockReason());
      return;
   }
```

- [ ] **Step 6: Compile CLI (`0 errors`) + sync `.ex5` Experts + commit**
```powershell
Start-Process "C:\Program Files\MetaTrader 5 EXNESS\MetaEditor64.exe" `
  -ArgumentList "/compile:`"C:\Users\Luar Studio Angola\Desktop\DEV\Quan5\MQL5\Quan5.mq5`",`"/log:`"$env:TEMP\\q5_compile.log`"`" `
  -NoNewWindow -Wait
```
```bash
git add MQL5/Config/RobotConfig.mqh MQL5/Core/Types/Types.mqh MQL5/Logging/FileLogger.mqh MQL5/Engines/BoomStrategyEngine.mqh MQL5/Quan5.mq5
```
Commit msg: `feat(boom): Wyckoff structure gate L2 (skip ACC/DIST) + STRUCTURE_BLOCK log`

---

## Task 4: Validação (mirror + compile + backtests)

- [ ] **Step 1: Suíte Python completa (venv)** — repo root `Quan5\`:
```
PythonAI\.venv\Scripts\python.exe -m pytest PythonAI/tests -q
```
Expected: **138 passed** (133 + 5 novos). Nenhuma regressão.

- [ ] **Step 2: Compile CLI** — `0 errors`, 16 warnings pré-existentes aceitos; `.ex5` regerado e espelhado no Terminal Experts (hash igual).

- [ ] **Step 3: Backtest junior (usuário roda GUI)** — as duas janelas do problema:
   - **2025.01.01 → 2025.12.20** (`$100`) — onde os losses de acumulação ocorreram; e
   - **2026.01.01 → 2026.09.20** (`$100`).
   Critérios:
   - linhas `STRUCTURE_BLOCK` no diário dentro das zonas ACC/DIST;
   - **entradas ≈ 0 dentro das zonas** (marcador BLOCK abatendo na zona);
   - não há piora material fora da zona vs baseline ($77.43 em 2025, 116.39 em 2026 pré-EMERGENCY);
   - nenhuma entrada com delay > 15 min após o mark (cap `InpBoomWindowMaxMin=15` já ativo).

- [ ] **Step 4: Relatório final** — tabela de resultados por janela, contagem de STRUCTURE_BLOCK, comparação vs. baseline, e próxima ação (ajuste de inputs Wyckoff se houver over/under-blocking).

---

## Acceptance gates (all must hold)

1. `PythonAI/.venv/Scripts/python.exe -m pytest PythonAI/tests -q` → 138 passed.
2. MetaEditor CLI compile → 0 errors (16 warnings pré-existentes ok).
3. `.ex5` espelhado no Terminal Experts (hash igual ao workspace).
4. Backtests 2025 + 2026: STRUCTURE_BLOCK presente nas zonas, entradas ≈ 0 na zona, sem piora fora da zona, janela cap 15 min respeitada.
5. Commits only on `feature/boom-strategy`; apenas arquivos do feature stageados (`git add` escopado).

---

## STATUS (execução)

- [x] Tasks 1–3 — código implementado e verificado em 2026-09-20/21:
  - Python mirror + testes: `0d5c62a` (5/6 testes); parity final + MQL5 refinamentos commitados em série.
  - MQL5 port: `181a117`; gate L2 + STRUCTURE_BLOCK log: `e254c10`; refinamentos posteriores no working tree commitados com o lote MQL5.
  - Suíte `pytest` → **146 passed**; compile CLI → **0 errors / 16 warnings** (pre-existentes).
- [ ] Task 4 — backtests 2025 + 2026 (manual, GUI MT5) e relatório de bloqueio ACC/DIST ainda pendentes.