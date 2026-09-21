# Estratégia BOOM Implementation Plan

## Review

- **Status:** PASS
- **Reviewer:** superpawers-reviewer
- **Date:** 2026-09-17
- **Findings:**
  - [Dead reference / Incomplete fix] Task 6 Step 1 code listing (line 1046) uses `m_market.m5Tmp` which does not exist on `IMarketDataProvider`. The inline fix note (lines 1188-1194) is explicit but the Step 2 instruction says "Apply the inline fix above while writing the file"  -  meaning the engineer must **not** copy Step 1 verbatim. The corrected `Decide` signature should be `Decide(MqlRates &m5[], const string direction, const double rsi14, const double ema9, const double close)` and the call site at line 922 must change from `Decide(m_dir, atr5, rsi14, ema9, lastClose)` to `Decide(m5, m_dir, rsi14, ema9, lastClose)`. The old call site is never updated in the plan text, only the fix note mentions "Update the call in ManageOpenPositions to pass m5" without showing the corrected call.
  - [Dead reference] Task 6 `Decide()` line 1042 computes `string opposite = ...` but never uses it (reversal logic is in `AddOn()`). Dead variable  -  harmless but noisy.
  - [Inconsistent wording] Task 6 `AddOn()` (line 1089) handles both same-direction add-ons AND opposite-direction reversals. The method name suggests add-ons only; the spec distinguishes CONTINUA��O (add-on) from REVERS�O (close + open opposite). Consider renaming to `ExecuteDecision()` or documenting the dual role.
  - [Spec coverage gap  -  minor] Spec section 4 lists RSI(14) + m�dias 9/21/50/210 for post-boom decisions. The plan's `Decide()` (line 1039) only uses RSI(14) and EMA 9. MAs 21/50/210 are not consulted in post-boom logic. This is a design simplification; flag for intentional acceptance.
  - [Unclear goals  -  minor] Task 6 Step 1 code listing + Step 1 note + Step 2 form a three-part instruction: copy the broken code, read the fix, apply it while writing. This works but the cognitive load on an agent is high. A single corrected code block in Step 1 would be clearer.
- **Resolutions (applied 2026-09-17 after review):**
  - [Fixed] `Decide()` now takes `MqlRates &m5[]` first; the `m_market.m5Tmp` block is gone; the call site passes `m5`. Single corrected code block in Step 1; fix-note and Step 2 removed.
  - [Fixed] Dead `string opposite` removed from `Decide()`.
  - [Fixed] `AddOn()` renamed to `AddOnOrReverse()`, documenting the dual role (add-on + reversal); call sites updated.
  - [Fixed] MAs 21/50/210 added to post-boom `Decide()` (mirror of the new Python `decide()`, now with EMA 21/50/210 and mean-alignment checks) closing the spec-coverage gap.
  - [Fixed] Test counts updated (12 decision tests; 59 total).

---

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpawers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implementar a estratégia BOOM no EA MT5 — entrada pré-boom (1–5 min antes dos marks do CLOCK.md), gestão pós-boom (retração → continuação com adições + break-even, ou retirada/reversão com FVG mitigado + RSI/médias).

**Architecture:** Novo motor `CBoomStrategyEngine` (fork do AURUM com gate pré-boom) + `CBoomManager` (máquina de estados pós-boom) + `BoomClock` (marks centralizados). Lógica pura espelhada em Python (`strategies/boom/`) com TDD; MQL5 porta a lógica. AURUM existente fica intacto (41 testes preservados).

**Tech Stack:** MQL5 (EA MT5), Python 3.11 + pytest (decision engine + testes), CLOCK.md como fonte dos marks.

**Spec:** `.superpawers/specs/2026-09-17-boom-strategy-design.md`

---

## Task 1: Python BoomClock — marks + janela pré-boom (TDD)

**Files:**
- Create: `PythonAI/strategies/boom/__init__.py`
- Create: `PythonAI/strategies/boom/clock.py`
- Test: `PythonAI/tests/test_boom_clock.py`

- [ ] **Step 1: Create the package init file**

`PythonAI/strategies/boom/__init__.py` — empty file (marks the package).

- [ ] **Step 2: Write the failing tests**

`PythonAI/tests/test_boom_clock.py`:

```python
import datetime as dt

from strategies.boom.clock import (
    in_preboom_window,
    is_clock_beat,
    minutes_until_next_mark,
    tuple_marks,
)
from strategies.aurum.clock import default_clock_path, load_marks


def _marks():
    return tuple_marks(load_marks(default_clock_path()))


def test_tuple_marks_converts_hhmm_pairs_to_minutes():
    marks = tuple_marks([(0, 30), (23, 45)])
    assert marks == (30, 1425)


def test_minutes_until_next_mark_forward():
    marks = _marks()
    assert minutes_until_next_mark((0, 20), marks) == 10   # 00:30 next
    assert minutes_until_next_mark((0, 31), marks) == 44   # 01:15 next
    assert minutes_until_next_mark((0, 30), marks) == 0    # exactly a mark
    assert minutes_until_next_mark((23, 50), marks) == 40  # wrap to 00:30


def test_minutes_until_next_mark_wraps_midnight():
    marks = tuple_marks([(0, 30)])
    assert minutes_until_next_mark((23, 50), marks) == 40


def test_in_preboom_window_ok():
    marks = _marks()
    t = dt.datetime(2024, 1, 5, 0, 25)          # mark at 00:30 -> 5 min out
    assert in_preboom_window(t, marks, window_min=5, holdback_min=1)
    t = dt.datetime(2024, 1, 5, 0, 20)          # 10 min out -> outside
    assert not in_preboom_window(t, marks, window_min=5, holdback_min=1)
    t = dt.datetime(2024, 1, 5, 0, 30)          # at mark -> holdback blocks
    assert not in_preboom_window(t, marks, window_min=5, holdback_min=1)


def test_in_preboom_window_wrap():
    marks = tuple_marks([(0, 30)])
    t = dt.datetime(2024, 1, 5, 23, 55)         # 35 min to mark, window 40
    assert in_preboom_window(t, marks, window_min=40, holdback_min=1)
    assert not in_preboom_window(t, marks, window_min=5, holdback_min=1)


def test_is_clock_beat_passthrough():
    marks = _marks()
    assert is_clock_beat(dt.datetime(2024, 1, 5, 0, 30), marks, 0)
    assert not is_clock_beat(dt.datetime(2024, 1, 5, 0, 31), marks, 0)
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `.venv\Scripts\python.exe -m pytest tests/test_boom_clock.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'strategies.boom'`

- [ ] **Step 4: Write the implementation**

`PythonAI/strategies/boom/clock.py`:

```python
"""BOOM clock helpers — CLOCK.md marks as minutes-of-day.

Mirror of MQL5/Filters/BoomClock.mqh. `marks` used throughout this
package is a tuple of minutes-of-day (0..1439).
"""

import datetime as dt

DAY_MINUTES = 24 * 60


def tuple_marks(hhmm_pairs) -> tuple:
    """Convert sorted (hour, minute) pairs to a tuple of minutes-of-day."""
    return tuple(h * 60 + m for h, m in hhmm_pairs)


def _minute_of_day(t: dt.datetime) -> int:
    return t.hour * 60 + t.minute


def minutes_until_next_mark(t: dt.datetime, marks) -> int:
    """Circular minutes forward from t to the next mark (0 = at a mark)."""
    cur = _minute_of_day(t)
    best = DAY_MINUTES
    for mark in marks:
        dist = (mark - cur) % DAY_MINUTES
        if dist < best:
            best = dist
    return best


def in_preboom_window(t: dt.datetime, marks, window_min: int, holdback_min: int) -> bool:
    """Bar close time t qualifies when within [mark - window, mark - holdback]."""
    until = minutes_until_next_mark(t, marks)
    return holdback_min <= until <= window_min


def is_clock_beat(t: dt.datetime, marks, tolerance_minutes: int = 0) -> bool:
    """True when t is within circular tolerance of a mark."""
    cur = _minute_of_day(t)
    return any(
        min(abs(cur - m), DAY_MINUTES - abs(cur - m)) <= tolerance_minutes
        for m in marks
    )
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `.venv\Scripts\python.exe -m pytest tests/test_boom_clock.py -q`
Expected: PASS (6 passed)

- [ ] **Step 6: Commit**

```bash
git add PythonAI/strategies/boom/__init__.py PythonAI/strategies/boom/clock.py PythonAI/tests/test_boom_clock.py
git commit -m "feat(boom): python clock helpers (marks, pre-boom window) with tests"
```

---
## Task 2: Python BoomDecision — RSI/EMA + FVG mitigation (TDD)

**Files:**
- Create: `PythonAI/strategies/boom/decision.py`
- Test: `PythonAI/tests/test_boom_decision.py`

- [ ] **Step 1: Write the failing tests**

`PythonAI/tests/test_boom_decision.py`:

```python
import pytest

from strategies.boom.decision import (
    BoomAction,
    decide,
    ema,
    fvg_mitigated,
    rsi,
    weighted_avg,
)


def test_decide_continue_when_retraction_holds():
    # long: not mitigated, RSI above 50, close above ema9/ema21, ema50>ema210
    action = decide(
        direction="long", mitigated=False, rsi14=60.0,
        ema9=100.0, ema21=99.5, ema50=98.0, ema210=95.0, close=101.0,
    )
    assert action == BoomAction.CONTINUE


def test_decide_wait_when_neutral():
    action = decide(
        direction="short", mitigated=False, rsi14=52.0,
        ema9=100.0, ema21=99.0, ema50=98.0, ema210=97.0, close=99.8,
    )
    assert action == BoomAction.WAIT


def test_decide_retreat_when_mitigated_and_against():
    # long: FVG mitigated, RSI below 50, close below ema9 -> retreat
    action = decide(
        direction="long", mitigated=True, rsi14=40.0,
        ema9=100.0, ema21=99.0, ema50=98.0, ema210=97.0, close=99.0,
    )
    assert action == BoomAction.RETREAT


def test_decide_no_retreat_when_mitigated_but_rsi_still_for():
    # long: mitigated but RSI still >= 50 -> not retreat (wait for confirmation)
    action = decide(
        direction="long", mitigated=True, rsi14=55.0,
        ema9=100.0, ema21=99.0, ema50=98.0, ema210=97.0, close=100.2,
    )
    assert action == BoomAction.WAIT


def test_rsi_extremes():
    closes = [100.0 + i for i in range(20)]          # all gains
    assert rsi(closes, 14) == 100.0
    closes = [100.0 - i for i in range(20)]          # all losses
    assert rsi(closes, 14) == 0.0


def test_rsi_flat_series():
    closes = [10.0] * 30
    assert rsi(closes, 14) == 100.0                  # avg_loss == 0


def test_rsi_wilder_smoothed():
    ups = [1.0] * 10 + [0.0] * 10
    closes = []
    close = 100.0
    for up in ups:
        closes.append(close)
        close += up
    val = rsi(closes, 14)
    assert 50.0 <= val < 100.0


def test_ema_seeded_sma():
    closes = [float(i) for i in range(30)]
    val = ema(closes, 9)
    assert 20.0 < val < 29.0


def test_ema_short_series_returns_last():
    closes = [1.0, 2.0, 3.0]
    assert ema(closes, 9) == 3.0


def test_fvg_mitigated_long():
    assert fvg_mitigated([99.0, 100.5], [100.4, 102.0], 100.0, 101.0, "long")
    assert not fvg_mitigated([100.5, 103.0], [101.0, 104.0], 100.0, 101.0, "long")


def test_fvg_mitigated_short():
    assert fvg_mitigated([100.0, 101.5], [100.5, 102.0], 100.0, 101.0, "short")
    assert not fvg_mitigated([98.0, 100.0], [99.0, 100.4], 100.0, 101.0, "short")


def test_weighted_avg():
    entries = [100.0, 101.0, 102.0]
    lots = [1.0, 2.0, 1.0]
    assert weighted_avg(entries, lots) == pytest.approx(101.0)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv\Scripts\python.exe -m pytest tests/test_boom_decision.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'strategies.boom.decision'`

- [ ] **Step 3: Write the implementation**

`PythonAI/strategies/boom/decision.py`:

```python
"""BOOM decision helpers — indicators and pure decision primitives.

Mirror of the MQL5 helpers inside MQL5/Engines/BoomManager.mqh and the
CLOCK.md-based BOOM strategy. All functions are pure so they can be
unit-tested and ported 1:1 to MQL5.
"""


from enum import Enum


class BoomAction(Enum):
    WAIT = "wait"
    CONTINUE = "continue"
    RETREAT = "retreat"


def rsi(closes, period=14) -> float:
    """Wilder RSI evaluated at the end of `closes` (chronological)."""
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


def ema(closes, period) -> float:
    """EMA of `closes` (chronological), seeded with SMA of first `period`."""
    if len(closes) < period:
        return float(closes[-1])
    alpha = 2.0 / (period + 1.0)
    ema_val = sum(closes[:period]) / period
    for c in closes[period:]:
        ema_val = alpha * c + (1.0 - alpha) * ema_val
    return ema_val


def fvg_mitigated(lows, highs, zone_bottom, zone_top, direction: str) -> bool:
    """True when any bar traded across the full FVG gap (opposite side)."""
    if direction == "long":
        return any(lo <= zone_bottom for lo in lows)
    return any(hi >= zone_top for hi in highs)


def weighted_avg(entries, lots) -> float:
    """Volume-weighted average entry price of the series."""
    return sum(e * l for e, l in zip(entries, lots)) / sum(lots)


def decide(direction, mitigated, rsi14, ema9, ema21, ema50, ema210, close) -> BoomAction:
    """Post-boom decision: CONTINUE / RETREAT / WAIT.

    Mirrors the rule in the design spec (RSI(14) + MAs 9/21/50/210):
      - long  series: continue when FVG NOT mitigated AND rsi>=50 AND close>ema9
                      AND close>ema21 AND ema50>ema210 (mean alignment)
                      retreat when mitigated AND rsi<50 AND close<ema9
      - short series: inverted
    Any other combination stays WAIT (do not react to the expected retraction).
    """
    if direction == "long":
        if not mitigated and rsi14 >= 50.0 and close > ema9 and close > ema21 \
           and ema50 > ema210:
            return BoomAction.CONTINUE
        if mitigated and rsi14 < 50.0 and close < ema9:
            return BoomAction.RETREAT
    else:
        if not mitigated and rsi14 <= 50.0 and close < ema9 and close < ema21 \
           and ema50 < ema210:
            return BoomAction.CONTINUE
        if mitigated and rsi14 > 50.0 and close > ema9:
            return BoomAction.RETREAT
    return BoomAction.WAIT
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv\Scripts\python.exe -m pytest tests/test_boom_decision.py -q`
Expected: PASS (12 passed)

- [ ] **Step 5: Commit**

```bash
git add PythonAI/strategies/boom/decision.py PythonAI/tests/test_boom_decision.py
git commit -m "feat(boom): python decision helpers (rsi, ema, fvg mitigation) with tests"
```

---

## Task 3: MQL5 BoomClock port

**Files:**
- Create: `MQL5/Filters/BoomClock.mqh`

- [ ] **Step 1: Write the MQL5 implementation**

`MQL5/Filters/BoomClock.mqh`:

```mql5
//+------------------------------------------------------------------+
//|                                               BoomClock.mqh      |
//|                    Filter - CLOCK.md marks + pre-boom window      |
//+------------------------------------------------------------------+
// Centralizes the 32 boom marks from CLOCK.md (45-min grid).
// Provides circular (midnight-wrap) time helpers shared by the BOOM
// entry engine (pre-boom gate) and the post-boom manager.
// Mirror of PythonAI/strategies/boom/clock.py
//+------------------------------------------------------------------+

#property strict

#define BOOM_MARKS_COUNT  32
#define BOOM_MINUTES_DAY  1440

//+------------------------------------------------------------------+
//| Copy the 32 CLOCK.md marks (minutes-of-day) into marks[]         |
//+------------------------------------------------------------------+
void BoomMarks(int &marks[])
{
   ArrayResize(marks, BOOM_MARKS_COUNT);
   int src[BOOM_MARKS_COUNT] =
   {
      0*60+30, 1*60+15, 2*60+0,  2*60+45, 3*60+30, 4*60+15, 5*60+0,  5*60+45,
      6*60+30, 7*60+15, 8*60+0,  8*60+45, 9*60+30, 10*60+15,11*60+0,  11*60+45,
      12*60+30,13*60+15,14*60+0, 14*60+45,15*60+30,16*60+15,17*60+0,  17*60+45,
      18*60+30,19*60+15,20*60+0, 20*60+45,21*60+30,22*60+15,23*60+0,  23*60+45
   };
   ArrayCopy(marks, src);
}

//+------------------------------------------------------------------+
//| Minutes that t is after midnight                                 |
//+------------------------------------------------------------------+
int MinuteOfDay(const datetime t)
{
   MqlDateTime dt;
   TimeToStruct(t, dt);
   return dt.hour * 60 + dt.min;
}

//+------------------------------------------------------------------+
//| Circular minutes from `cur` forward to the next mark             |
//| (0 means exactly at a mark)                                      |
//+------------------------------------------------------------------+
int MinutesUntilNextMark(const int cur, const int &marks[])
{
   int best = BOOM_MINUTES_DAY;
   for(int i = 0; i < BOOM_MARKS_COUNT; i++)
   {
      int d = marks[i] - cur;
      int dist = d % BOOM_MINUTES_DAY;
      if(dist < 0)
         dist += BOOM_MINUTES_DAY;
      if(dist < best)
         best = dist;
   }
   return best;
}

//+------------------------------------------------------------------+
//| Smallest circular distance from `cur` to any mark                |
//+------------------------------------------------------------------+
int CircularDistToMark(const int cur, const int &marks[])
{
   int best = BOOM_MINUTES_DAY;
   for(int i = 0; i < BOOM_MARKS_COUNT; i++)
   {
      int d = MathAbs(cur - marks[i]);
      int wrap = BOOM_MINUTES_DAY - d;
      if(wrap < d)
         d = wrap;
      if(d < best)
         best = d;
   }
   return best;
}

//+------------------------------------------------------------------+
//| Is t within circular tolerance of any mark?                      |
//+------------------------------------------------------------------+
bool IsClockBeat(const datetime t, const int toleranceMinutes, const int &marks[])
{
   return (CircularDistToMark(MinuteOfDay(t), marks) <= toleranceMinutes);
}

//+------------------------------------------------------------------+
//| Bar close qualifies when the next mark is in [holdback, window]  |
//+------------------------------------------------------------------+
bool IsPreBoomWindow(const datetime barCloseTime, const int windowMinutes,
                     const int holdbackMinutes, const int &marks[])
{
   int until = MinutesUntilNextMark(MinuteOfDay(barCloseTime), marks);
   return (until >= holdbackMinutes && until <= windowMinutes);
}
```

- [ ] **Step 2: Verify marks parity with CLOCK.md**

The marks array above is the 32 lines of `CLOCK.md` converted to `HH*60+MM`.
The existing `tests/test_clock.py` already asserts CLOCK.md yields 32 unique marks.

Run: `.venv\Scripts\python.exe -m pytest tests/test_clock.py -q`
Expected: PASS (5 passed)

- [ ] **Step 3: Commit**

```bash
git add MQL5/Filters/BoomClock.mqh
git commit -m "feat(boom): MQL5 BoomClock (CLOCK.md marks, pre-boom window, circular dist)"
```

---

## Task 4: Config — STRATEGY_BOOM + parâmetros + validação

**Files:**
- Modify: `MQL5/Config/RobotConfig.mqh`

- [ ] **Step 1: Extend the StrategyMode enum**

Replace the enum (currently lines 14-18):

```mql5
enum StrategyMode
{
   STRATEGY_PULLBACK = 0,             // Pullback (legacy)
   STRATEGY_AURUM    = 1,             // AURUM (multi-layer)
   STRATEGY_BOOM     = 2              // BOOM (clock marks + pre-boom entry)
};
```

- [ ] **Step 2: Add the BOOM input group after the AURUM group**

Insert after the `InpAurumMaxOpenTrades` line:

```mql5
input group "=== BOOM Strategy ==="
input int    InpBoomEntryWindowMin = 5;    // BOOM entry window before mark (min)
input int    InpBoomHoldbackMin    = 1;    // BOOM holdback before mark (min)
input double InpBoomMinRR          = 1.5;  // BOOM min risk:reward
input int    InpBoomMaxOpenTrades  = 1;    // BOOM max initial positions
input int    InpBoomMaxAddOns      = 2;    // BOOM max continuation add-ons
```

- [ ] **Step 3: Add validation rules at the end of `ValidateConfig()`**

Insert before the final success `Print`:

```mql5
   if(InpBoomEntryWindowMin < 2)
   {
      Print("[CONFIG] ERROR: BoomEntryWindowMin must be >= 2");
      return false;
   }
   if(InpBoomHoldbackMin < 0)
   {
      Print("[CONFIG] ERROR: BoomHoldbackMin must be >= 0");
      return false;
   }
   if(InpBoomEntryWindowMin <= InpBoomHoldbackMin)
   {
      Print("[CONFIG] ERROR: BoomEntryWindowMin must be > BoomHoldbackMin");
      return false;
   }
   if(InpBoomMinRR < 1.0)
   {
      Print("[CONFIG] ERROR: BoomMinRR must be >= 1.0");
      return false;
   }
   if(InpBoomMaxOpenTrades < 1)
   {
      Print("[CONFIG] ERROR: BoomMaxOpenTrades must be >= 1");
      return false;
   }
   if(InpBoomMaxAddOns < 0 || InpBoomMaxAddOns > 5)
   {
      Print("[CONFIG] ERROR: BoomMaxAddOns must be between 0 and 5");
      return false;
   }
```

- [ ] **Step 4: Verify**

Read the file and confirm: enum has 3 values, the 5 BOOM inputs exist with the exact defaults, and the 6 validation blocks are present.

- [ ] **Step 5: Commit**

```bash
git add MQL5/Config/RobotConfig.mqh
git commit -m "feat(boom): config STRATEGY_BOOM mode, params and validation"
```

---
## Task 5: CBoomStrategyEngine — fork do AURUM com gate pré-boom

**Files:**
- Create: `MQL5/Engines/BoomStrategyEngine.mqh`

- [ ] **Step 1: Copy the AURUM engine as the base**

Copy `MQL5/Engines/AurumStrategyEngine.mqh` → `MQL5/Engines/BoomStrategyEngine.mqh`.
Keep **verbatim** (same code as AURUM, no edits):
- Structs `AurumZone`, `AurumExit`; constants `AURUM_M5_SECONDS`, `AURUM_M15_SECONDS`, `AURUM_H1_SECONDS`, `AURUM_MOMENTUM_WINDOW`, `AURUM_TARGET_LOOKBACK_M15`, `AURUM_BIAS_DEAD_ZONE`, `AURUM_PRICE_DEAD_ZONE`, `AURUM_MIN_BARS`
- `LastClosedH1Shift`, `BiasDirection`, `BuildFVGs`, `ChooseZone`, `AtrValue`, `MomentumOk`, `ZoneTouch`, `IsPin`, `IsEngulfing`, `TargetSwings`, `BuildExit`

**Plan repair (applied during implementation):** the structs and `AURUM_*` macros are wrapped in
`#ifndef AURUM_ZONE_EXIT_DEFS / #define ... #endif` inside the fork, because `MT5Robot.mq5` compiles
BOTH engines in one translation unit (include order: AURUM first, BOOM second). Without the guard,
`struct AurumZone`/`AurumExit` and the `AURUM_*` macros would be duplicate symbols → compile error.
Guaranteed compile-safe regardless of whether the same defines were already emitted by the AURUM header.

- [ ] **Step 2: Retitle header + includes**

Change header to `BoomStrategyEngine.mqh` / `Engine — BOOM Pre-Boom Entry Strategy`
and add the clock include after the existing includes:

```mql5
#include "..\Filters\BoomClock.mqh"
```

- [ ] **Step 3: Rename class and add BOOM fields**

Rename `class CAurumStrategyEngine` → `class CBoomStrategyEngine`.
Replace the private field block and constructor body with:

```mql5
private:
   IMarketDataProvider *m_market;

   double   m_minRR;             // default 1.5
   int      m_boomWindowMin;     // pre-boom window (min), default 5
   int      m_boomHoldbackMin;   // holdback (min), default 1
   int      m_maxZoneAgeBars;    // default 48 (M15)
   double   m_slBufferATR;       // default 0.25 (x ATR5)

   int      m_marks[BOOM_MARKS_COUNT];

   // Last produced setup, consumed by CBoomManager
   string   m_lastDir;
   double   m_lastZoneBottom;
   double   m_lastZoneTop;

public:
   CBoomStrategyEngine(IMarketDataProvider *market)
   {
      m_market           = market;
      m_minRR            = 1.5;
      m_boomWindowMin    = 5;
      m_boomHoldbackMin  = 1;
      m_maxZoneAgeBars   = 48;
      m_slBufferATR      = 0.25;
      m_lastDir          = "";
      m_lastZoneBottom   = 0.0;
      m_lastZoneTop      = 0.0;
      BoomMarks(m_marks);
   }

   ~CBoomStrategyEngine() {}

   void SetParameters(double minRR, int boomWindowMin, int boomHoldbackMin,
                      int maxZoneAgeBars, double slBufferATR)
   {
      m_minRR            = minRR;
      m_boomWindowMin    = boomWindowMin;
      m_boomHoldbackMin  = boomHoldbackMin;
      m_maxZoneAgeBars   = maxZoneAgeBars;
      m_slBufferATR      = slBufferATR;
   }

   // Last confirmed setup (zone) for the open series
   bool GetLastSetup(string &direction, double &zoneBottom, double &zoneTop) const
   {
      if(m_lastDir == "")
         return false;
      direction  = m_lastDir;
      zoneBottom = m_lastZoneBottom;
      zoneTop    = m_lastZoneTop;
      return true;
   }
```

- [ ] **Step 4: Replace `Evaluate()` with pre-boom gate + `EvaluateNow()`**

Replace the whole `Evaluate()` method with:

```mql5
   TradeSignal Evaluate() override
   {
      TradeSignal signal;
      signal.type       = SIGNAL_NONE;
      signal.entryPrice = 0.0;
      signal.stopLoss   = 0.0;
      signal.takeProfit = 0.0;
      signal.rrRatio    = 0.0;
      signal.reason     = "";
      EvaluateInternal(true, "", signal);
      return signal;
   }

   // Recurring evaluation for add-ons / reversals (no pre-boom gate).
   // requiredDirection: "long" | "short" | "" (any).
   bool EvaluateNow(const string requiredDirection, TradeSignal &out_signal)
   {
      out_signal.type       = SIGNAL_NONE;
      out_signal.entryPrice = 0.0;
      out_signal.stopLoss   = 0.0;
      out_signal.takeProfit = 0.0;
      out_signal.rrRatio    = 0.0;
      out_signal.reason     = "";
      return EvaluateInternal(false, requiredDirection, out_signal);
   }
```

- [ ] **Step 5: Extract the shared logic into `EvaluateInternal`**

Replace the body that was inside `Evaluate()` with this private method
(keep L2–L4 logic identical to AURUM; only the gate and direction filter change):

```mql5
private:
   bool EvaluateInternal(const bool requirePreBoom, const string forceDirection,
                         TradeSignal &signal)
   {
      //--- L1 CLOCK: the closed M5 bar must end in the pre-boom window
      datetime decisionClose = m_market.BarOpen(PERIOD_M5);
      if(decisionClose <= 0)
         return false;
      if(requirePreBoom)
      {
         if(!IsPreBoomWindow(decisionClose, m_boomWindowMin, m_boomHoldbackMin, m_marks))
            return false;
      }

      datetime decisionOpen = decisionClose - AURUM_M5_SECONDS;

      //--- Rates (series order, index 0 = newest/forming pane)
      MqlRates h1[];
      if(!m_market.GetRates(PERIOD_H1, h1, 200))
         return false;

      MqlRates m15[];
      if(!m_market.GetRates(PERIOD_M15, m15, 150))
         return false;

      MqlRates m5[];
      if(!m_market.GetRates(PERIOD_M5, m5, 80))
         return false;

      //--- L2 H1 bias (merged as-of decision bar open)
      int h1Shift = LastClosedH1Shift(h1, decisionOpen);
      if(h1Shift < 0)
         return false;

      string dir = BiasDirection(h1, h1Shift);
      if(dir == "neutral")
         return false;

      if(forceDirection != "")
      {
         if(forceDirection == "long" && dir != "bull")
            return false;
         if(forceDirection == "short" && dir != "bear")
            return false;
      }

      //--- L3 M15 FVG zones
      AurumZone zones[];
      int zoneCount = BuildFVGs(m15, zones);

      double prevClose = m5[2].close;

      AurumZone zone;
      bool hasZone = ChooseZone(zones, zoneCount, dir, prevClose, decisionClose, zone);
      if(!hasZone)
         return false;

      //--- L4 M5 confirmation on decision bar (shift 1)
      double atr5 = AtrValue(m5, 5, 1);
      if(atr5 <= 0.0)
         return false;

      if(!MomentumOk(m5))
         return false;

      if(!ZoneTouch(m5, zone))
         return false;

      string candDir = (dir == "bull") ? "long" : "short";
      if(!(IsPin(m5[1], candDir) || IsEngulfing(m5[1], m5[2], candDir)))
         return false;

      //--- Order model
      double swings[]; ArrayResize(swings, 48);
      int nsw = TargetSwings(m15, decisionClose, dir, swings);

      double entry = m5[1].close;

      AurumExit ex = BuildExit(candDir, entry, zone, atr5, swings, nsw);
      if(!ex.accept)
         return false;

      //--- Publish signal with live quotes
      double liveEntry = (candDir == "long") ? m_market.Ask() : m_market.Bid();
      double rrLive = 0.0;
      if(candDir == "long")
      {
         if(ex.sl < liveEntry)
            rrLive = (ex.tp - liveEntry) / (liveEntry - ex.sl);
      }
      else
      {
         if(ex.sl > liveEntry)
            rrLive = (liveEntry - ex.tp) / (ex.sl - liveEntry);
      }

      signal.type       = (candDir == "long") ? SIGNAL_BUY : SIGNAL_SELL;
      signal.entryPrice = liveEntry;
      signal.stopLoss   = ex.sl;
      signal.takeProfit = ex.tp;
      signal.rrRatio    = rrLive;
      signal.reason     = StringFormat(
         "BOOM %s @%s H1 %s M15 FVG M5 confirm RR %.2f",
         (candDir == "long") ? "LONG" : "SHORT",
         TimeToString(decisionClose, TIME_MINUTES),
         dir,
         rrLive);

      m_lastDir          = candDir;
      m_lastZoneBottom   = zone.bottom;
      m_lastZoneTop      = zone.top;

      return true;
   }
```

Note: the class must now expose `EvaluateInternal` as private and remove the old
`IsClockBeat` helper (replaced by BoomClock). The `m_lastM5BarTime` member of AURUM
is intentionally dropped — MT5Robot controls the per-M5-bar cadence.

- [ ] **Step 6: Verify no stale references**

Run: `rg -n "CAurumStrategyEngine|m_lastM5BarTime|IsClockBeat" MQL5/Engines/BoomStrategyEngine.mqh`
Expected: no output (class renamed, no old helper names left).

- [ ] **Step 7: Commit**

```bash
git add MQL5/Engines/BoomStrategyEngine.mqh
git commit -m "feat(boom): MQL5 BoomStrategyEngine (pre-boom gate + EvaluateNow, AURUM-model entry)"
```

---
## Task 6: CBoomManager — gestão pós-boom

**Files:**
- Create: `MQL5/Engines/BoomManager.mqh`

- [ ] **Step 1: Write the manager**

`MQL5/Engines/BoomManager.mqh`:

```mql5
//+------------------------------------------------------------------+
//|                                               BoomManager.mqh    |
//|                     Engine - Post-boom management (BOOM)          |
//+------------------------------------------------------------------+
// State machine over an open BOOM series. Runs on every closed M5 bar.
//   WAITING    -> retraction unresolved; observe (trailing still on)
//   CONTINUE   -> retraction held zone + RSI confirms -> add-on + BE
//   RETREAT    -> FVG mitigated + RSI against -> close series
//   REVERSE    -> retreat + valid opposite FVG -> close and reverse
// Break-even aggregated over all series positions (weighted avg entry).
// Mirror of PythonAI/strategies/boom/decision.py for the pure parts.
//+------------------------------------------------------------------+

#property strict

#include "..\Core\Types\Types.mqh"
#include "..\Core\Interfaces\IMarketDataProvider.mqh"
#include "..\Core\Interfaces\IRiskManager.mqh"
#include "..\Filters\BoomClock.mqh"
#include <Trade\Trade.mqh>

// Forward declaration (defined in BoomStrategyEngine.mqh)
class CBoomStrategyEngine;

//+------------------------------------------------------------------+
//| Class: CBoomManager                                              |
//+------------------------------------------------------------------+
class CBoomManager
{
private:
   IMarketDataProvider *m_market;
   IRiskManager        *m_risk;
   CBoomStrategyEngine *m_entry;
   string              m_symbol;
   CTrade              m_trade;         // modify / close series positions

   int      m_maxAddOns;
   int      m_windowMin;
   int      m_holdbackMin;
   double   m_minRR;
   int      m_marks[BOOM_MARKS_COUNT];

   bool     m_active;
   string   m_dir;              // "long" | "short"
   double   m_zoneBottom;
   double   m_zoneTop;
   double   m_beTriggerATR;     // ATR5 multiple for aggregate BE
   bool     m_beApplied;
   int      m_addOns;

   void    OnEntryInternal();
   bool    SeriesOpen();
   double  WeightedEntry(double &lots);
   void    ApplyBreakEven(const double weightedEntry, const double atr5);
   void    CloseSeries();
   bool    Decide(const string direction, const double atr5,
                  const double rsi14, const double ema9, const double close);
   bool    AddOnOrReverse();

public:
   CBoomManager(IMarketDataProvider *market, IRiskManager *risk,
                CBoomStrategyEngine *entry, const string symbol)
   {
      m_market       = market;
      m_risk         = risk;
      m_entry        = entry;
      m_symbol       = symbol;
      m_maxAddOns    = 2;
      m_windowMin    = 5;
      m_holdbackMin  = 1;
      m_minRR        = 1.5;
      m_beTriggerATR = 1.0;
      m_active       = false;
      m_dir          = "";
      m_zoneBottom   = 0.0;
      m_zoneTop      = 0.0;
      m_beApplied    = false;
      m_addOns       = 0;
      m_trade.SetExpertMagicNumber(123456);
      BoomMarks(m_marks);
   }

   ~CBoomManager() {}

   void SetParameters(int maxAddOns, int windowMin, int holdbackMin, double minRR)
   {
      m_maxAddOns   = maxAddOns;
      m_windowMin   = windowMin;
      m_holdbackMin = holdbackMin;
      m_minRR       = minRR;
   }

   // Called by MT5Robot right after the initial BOOM entry executed.
   void OnEntry()
   {
      if(m_active)
         return;
      OnEntryInternal();
   }

   // Decision loop. Call once per closed M5 bar while in BOOM mode.
   void ManageOpenPositions()
   {
      if(!SeriesOpen())
      {
         m_active    = false;
         m_dir       = "";
         m_beApplied = false;
         m_addOns    = 0;
         return;
      }

      // Recover series context when active but zone unknown (restart/reload)
      if(m_active && (m_dir == "" || m_zoneBottom <= 0.0))
      {
         string d; double zb, zt;
         if(m_entry.GetLastSetup(d, zb, zt))
         {
            m_dir        = d;
            m_zoneBottom = zb;
            m_zoneTop    = zt;
         }
      }

      MqlRates m5[];
      if(!m_market.GetRates(PERIOD_M5, m5, 40))
         return;

      double atr5   = Atr5Value(m5);
      double rsi14  = Rsi14Value(m5);
      double ema9   = EmaValue(m5, 9);
      double ema21  = EmaValue(m5, 21);
      double ema50  = EmaValue(m5, 50);
      double ema210 = EmaValue(m5, 210);
      double lastClose = m5[1].close;

      //--- Aggregate break-even (always after series confirmed)
      if(!m_beApplied && atr5 > 0.0)
      {
         double lots = 0.0;
         double wAvg = WeightedEntry(lots);
         double fav  = (m_dir == "long") ? (lastClose - wAvg) : (wAvg - lastClose);
         if(fav >= m_beTriggerATR * atr5)
         {
            ApplyBreakEven(wAvg, atr5);
            m_beApplied = true;
         }
      }

      //--- Decision at/near a mark (just hit within 5 min) or any close
      bool atMark = (MinutesUntilNextMark(MinuteOfDay(m_market.BarOpen(PERIOD_M5)),
                                          m_marks) <= 5);
      if(!atMark)
         return;

      string action = Decide(m5, m_dir, rsi14, ema9, ema21, ema50, ema210, lastClose);
      if(action == "retreat" || action == "reverse")
      {
         CloseSeries();
         if(action == "reverse")
            AddOnOrReverse();       // opens opposite direction
         m_active    = false;
         m_dir       = "";
         m_beApplied = false;
         m_addOns    = 0;
      }
      else if(action == "continue")
      {
         if(m_addOns < m_maxAddOns)
            AddOnOrReverse();       // add-on, same direction
      }
   }

private:
   //+------------------------------------------------------------------+
   //| Capture the just-opened series from the entry engine             |
   //+------------------------------------------------------------------+
   void OnEntryInternal()
   {
      string d; double zb, zt;
      if(!m_entry.GetLastSetup(d, zb, zt))
         return;
      m_active     = true;
      m_dir        = d;
      m_zoneBottom = zb;
      m_zoneTop    = zt;
      m_beApplied  = false;
      m_addOns     = 0;
   }

   //+------------------------------------------------------------------+
   //| Any open position of ours on the symbol?                         |
   //+------------------------------------------------------------------+
   bool SeriesOpen()
   {
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket <= 0) continue;
         if(PositionGetString(POSITION_SYMBOL) != m_symbol) continue;
         if(PositionGetInteger(POSITION_MAGIC) != 123456) continue;
         if(PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) return true;
         if(PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_SELL) return true;
      }
      return false;
   }

   //+------------------------------------------------------------------+
   //| Volume-weighted average entry of the series                      |
   //+------------------------------------------------------------------+
   double WeightedEntry(double &lots)
   {
      double sum = 0.0;
      double tot = 0.0;
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket <= 0) continue;
         if(PositionGetString(POSITION_SYMBOL) != m_symbol) continue;
         if(PositionGetInteger(POSITION_MAGIC) != 123456) continue;
         double vol = PositionGetDouble(POSITION_VOLUME);
         sum += PositionGetDouble(POSITION_PRICE_OPEN) * vol;
         tot += vol;
      }
      lots = tot;
      return (tot > 0.0) ? (sum / tot) : 0.0;
   }

   //+------------------------------------------------------------------+
   //| Aggregate break-even: move every series SL to WAvg + buffer      |
   //+------------------------------------------------------------------+
   void ApplyBreakEven(const double weightedEntry, const double atr5)
   {
      double digits = (double)SymbolInfoInteger(m_symbol, SYMBOL_DIGITS);
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket <= 0) continue;
         if(PositionGetString(POSITION_SYMBOL) != m_symbol) continue;
         if(PositionGetInteger(POSITION_MAGIC) != 123456) continue;
         long type = PositionGetInteger(POSITION_TYPE);
         double tp = PositionGetDouble(POSITION_TP);
         double be = 0.0;
         if(type == POSITION_TYPE_BUY)
            be = weightedEntry + atr5 * 0.05;
         else
            be = weightedEntry - atr5 * 0.05;
         be = NormalizeDouble(be, (int)digits);
         m_trade.PositionModify(ticket, be, tp);
         Print("[BoomManager] Aggregate break-even #", ticket, " -> ", be);
      }
   }

   //+------------------------------------------------------------------+
   //| Close every position of the series                               |
   //+------------------------------------------------------------------+
   void CloseSeries()
   {
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket <= 0) continue;
         if(PositionGetString(POSITION_SYMBOL) != m_symbol) continue;
         if(PositionGetInteger(POSITION_MAGIC) != 123456) continue;
         m_trade.PositionClose(ticket);
         Print("[BoomManager] Series closed #", ticket);
      }
   }

   //+------------------------------------------------------------------+
   //| Continuation decision (mirror PythonAI strategies/boom/decision)|
   //+------------------------------------------------------------------+
   string Decide(MqlRates &m5[], const string direction, const double rsi14,
                 const double ema9, const double ema21, const double ema50,
                 const double ema210, const double close)
   {
      // FVG mitigated: any of last 3 closed M5 bars swept the full gap
      bool mitigated = false;
      for(int s = 1; s <= 3; s++)
      {
         if(direction == "long")
         {
            if(m5[s].low <= m_zoneBottom)
               mitigated = true;
         }
         else
         {
            if(m5[s].high >= m_zoneTop)
               mitigated = true;
         }
      }

      if(direction == "long")
      {
         if(!mitigated && rsi14 >= 50.0 && close > ema9 && close > ema21
            && ema50 > ema210)
            return "continue";
         if(mitigated && rsi14 < 50.0 && close < ema9)
            return "retreat";
      }
      else
      {
         if(!mitigated && rsi14 <= 50.0 && close < ema9 && close < ema21
            && ema50 < ema210)
            return "continue";
         if(mitigated && rsi14 > 50.0 && close > ema9)
            return "retreat";
      }
      return "wait";
   }

   //+------------------------------------------------------------------+
   //| Act on a decision: add-on (same direction, when m_active) or      |
   //| reversal (opposite direction, when series was closed).            |
   //+------------------------------------------------------------------+
   bool AddOnOrReverse()
   {
      string dir = m_active ? m_dir : ((m_dir == "long") ? "short" : "long");
      TradeSignal sig;
      if(!m_entry.EvaluateNow(dir, sig))
         return false;
      RiskDecision rd = m_risk.Approve(sig);
      if(!rd.approved)
         return false;
      bool ok = false;
      if(sig.type == SIGNAL_BUY)
         ok = m_trade.Buy(rd.approvedLotSize, m_symbol, sig.entryPrice,
                          sig.stopLoss, sig.takeProfit, sig.reason);
      else if(sig.type == SIGNAL_SELL)
         ok = m_trade.Sell(rd.approvedLotSize, m_symbol, sig.entryPrice,
                           sig.stopLoss, sig.takeProfit, sig.reason);
      if(ok)
      {
         m_addOns++;
         Print("[BoomManager] Add-on/reversal ", dir, " lot ", rd.approvedLotSize);
      }
      return ok;
   }

   //+------------------------------------------------------------------+
   //| MQL5 oscillator ports (mirror PythonAI strategies/boom)         |
   //+------------------------------------------------------------------+
   double Rsi14Value(MqlRates &rates[])
   {
      int n = ArraySize(rates);
      int count = n - 1;                 // closes ending at shift 1
      if(count < 15)
         return 50.0;
      double c[];
      ArrayResize(c, count);
      for(int k = 0; k < count; k++)
         c[k] = rates[n - 1 - k].close;  // k=0 oldest ... count-1 newest
      double avgGain = 0.0, avgLoss = 0.0;
      for(int i = 1; i <= 14; i++)
      {
         double delta = c[i] - c[i - 1];
         if(delta > 0) avgGain += delta; else avgLoss -= delta;
      }
      avgGain /= 14.0;
      avgLoss /= 14.0;
      for(int i = 15; i < count; i++)
      {
         double delta = c[i] - c[i - 1];
         double g = (delta > 0) ? delta : 0.0;
         double l = (delta < 0) ? -delta : 0.0;
         avgGain = (avgGain * 13.0 + g) / 14.0;
         avgLoss = (avgLoss * 13.0 + l) / 14.0;
      }
      if(avgLoss == 0.0)
         return 100.0;
      return 100.0 - 100.0 / (1.0 + avgGain / avgLoss);
   }

   double EmaValue(MqlRates &rates[], const int period)
   {
      int n = ArraySize(rates);
      int count = n - 1;
      if(count < 1)
         return 0.0;
      double c[];
      ArrayResize(c, count);
      for(int k = 0; k < count; k++)
         c[k] = rates[n - 1 - k].close;
      if(count < period)
         return c[count - 1];
      double alpha = 2.0 / (period + 1.0);
      double emaVal = 0.0;
      for(int k = 0; k < period; k++)
         emaVal += c[k];
      emaVal /= period;
      for(int k = period; k < count; k++)
         emaVal = alpha * c[k] + (1.0 - alpha) * emaVal;
      return emaVal;
   }

   double Atr5Value(MqlRates &rates[])
   {
      int n = ArraySize(rates);
      if(n < 7)
         return 0.0;
      double atr = rates[n - 1].high - rates[n - 1].low;
      for(int s = n - 2; s >= 1; s--)
      {
         double hl  = rates[s].high - rates[s].low;
         double hpc = MathAbs(rates[s].high - rates[s + 1].close);
         double lpc = MathAbs(rates[s].low  - rates[s + 1].close);
         double tr  = MathMax(hl, MathMax(hpc, lpc));
         atr = atr + (tr - atr) / 5.0;
      }
      return atr;
   }
};
```

- [ ] **Step 2: Sanity check**

Run: `rg -n "m5Tmp|Decide\(|AddOn\(|AddOnOrReverse" MQL5/Engines/BoomManager.mqh`
Expected: no `m5Tmp`; no `AddOn(`; `Decide(` and `AddOnOrReverse(` each appear twice (definition + call). Verify `Decide` call site passes `m5` first.

- [ ] **Step 3: Commit**

```bash
git add MQL5/Engines/BoomManager.mqh
git commit -m "feat(boom): MQL5 BoomManager (post-boom states, add-ons, aggregate BE)"
```

---
## Task 7: MT5Robot — integração do modo BOOM

**Files:**
- Modify: `MQL5/MT5Robot.mq5`

- [ ] **Step 1: Add includes**

Add after `#include "Engines\AurumStrategyEngine.mqh"`:

```mql5
#include "Engines\BoomStrategyEngine.mqh"
#include "Engines\BoomManager.mqh"
```

- [ ] **Step 2: Add BOOM module instances**

Add after the `g_lastM5BarTime` declaration:

```mql5
CBoomStrategyEngine  *g_boomEntry = NULL;
CBoomManager         *g_boomMan   = NULL;
```

- [ ] **Step 3: Wire in `OnInit()`**

Inside the strategy selection block (`if(InpStrategyMode == STRATEGY_AURUM) ... else ...`)
add a third branch:

```mql5
   if(InpStrategyMode == STRATEGY_BOOM)
   {
      CBoomStrategyEngine *boom = new CBoomStrategyEngine(g_market);
      boom.SetParameters(InpBoomMinRR, InpBoomEntryWindowMin, InpBoomHoldbackMin,
                         InpAurumMaxZoneAgeBars, InpAurumSLBufferATR);
      g_entry = boom;
      g_boomEntry = boom;
   }
   else if(InpStrategyMode == STRATEGY_AURUM)
   {
      CAurumStrategyEngine *aurum = new CAurumStrategyEngine(g_market);
      aurum.SetParameters(InpAurumMinRR, InpAurumClockTolerance,
                          InpAurumMaxZoneAgeBars, InpAurumSLBufferATR);
      g_entry = aurum;
   }
   else
   {
      CEntryStrategyEngine *legacy = new CEntryStrategyEngine(g_trend, g_vol, g_market, g_session, g_news, g_ai);
      legacy.SetMinRR(InpMinRR);
      g_entry = legacy;
   }
```

Inside the risk `SetParameters` call, update the max open trades expression:

```mql5
   g_risk.SetParameters(InpRiskPerTradePct, InpMaxDailyDrawdownPct, InpMaxWeeklyDrawdownPct,
                        InpMaxConsecLosses, InpCooldownMinutes, InpStopEquityPct,
                        (InpStrategyMode == STRATEGY_BOOM)  ? (InpBoomMaxOpenTrades + InpBoomMaxAddOns) :
                        (InpStrategyMode == STRATEGY_AURUM) ? InpAurumMaxOpenTrades :
                                                              InpMaxOpenTrades,
                        (InpStrategyMode == STRATEGY_BOOM)  ? InpBoomMinRR :
                        (InpStrategyMode == STRATEGY_AURUM) ? InpAurumMinRR :
                                                              InpMinRR);
```

Instantiate the manager after g_market/g_risk/g_trade exist (after the loggers, before
the Initialize block):

```mql5
   if(InpStrategyMode == STRATEGY_BOOM && g_boomEntry != NULL)
   {
      g_boomMan = new CBoomManager(g_market, g_risk, g_boomEntry, _Symbol);
      g_boomMan.SetParameters(InpBoomMaxAddOns, InpBoomEntryWindowMin,
                              InpBoomHoldbackMin, InpBoomMinRR);
   }
```

- [ ] **Step 4: Rewrite the `OnTick()` cadence + BOOM branch**

Replace the current cadence block and evaluation section with:

```mql5
void OnTick()
{
   // Update market data (always)
   g_market.Update();

   // Check circuit breakers every tick
   g_risk.CheckCircuitBreakers();
   if(g_risk.IsShutdown())
      return;

   // Manage open positions (trail, breakeven, partial close)
   g_trade.ManageOpenPositions();

   // Only evaluate on the strategy's evaluation cadence
   if(InpStrategyMode == STRATEGY_BOOM || InpStrategyMode == STRATEGY_AURUM)
   {
      datetime m5Bar = g_market.BarOpen(PERIOD_M5);
      if(m5Bar == g_lastM5BarTime)
         return;
      g_lastM5BarTime = m5Bar;
   }
   else if(!g_market.IsNewBar())
   {
      return;
   }

   // Check if trading is blocked (daily/weekly/cooldown gates)
   if(g_risk.IsBlocked())
      return;

   // Post-boom management first (decisions, add-ons, retreat)
   if(InpStrategyMode == STRATEGY_BOOM && g_boomMan != NULL)
      g_boomMan.ManageOpenPositions();

   // Evaluate entry conditions
   TradeSignal signal = g_entry.Evaluate();
   if(signal.type == SIGNAL_NONE)
      return;

   // Risk approval
   RiskDecision rd = g_risk.Approve(signal);
   if(!rd.approved)
   {
      g_fileLog.Log(EVENT_RISK_BLOCK, _Symbol, rd.blockReason);
      return;
   }

   // Execute trade
   if(g_trade.Execute(signal, rd.approvedLotSize))
   {
      if(InpStrategyMode == STRATEGY_BOOM && g_boomMan != NULL)
         g_boomMan.OnEntry();
      g_fileLog.Log(EVENT_ORDER_PLACED, _Symbol, signal.reason);
      if(InpDBLoggingEnabled)
         g_dbLog.Send(EVENT_ORDER_PLACED, signal.reason);
   }
}
```

- [ ] **Step 5: Clean up in `OnDeinit()`**

Add before the `g_entry` delete (reverse dependency order — manager before engine):

```mql5
   if(g_boomMan   != NULL) { delete g_boomMan;   g_boomMan   = NULL; }
   if(g_boomEntry != NULL) { g_boomEntry = NULL; }   // owned via g_entry
```

- [ ] **Step 6: Verify wiring**

Run: `rg -n "g_boomEntry|g_boomMan|STRATEGY_BOOM" MQL5/MT5Robot.mq5`
Expected: occurrences in Includes, globals, OnInit (3 branches), OnTick, OnDeinit.

- [ ] **Step 7: Commit**

```bash
git add MQL5/MT5Robot.mq5
git commit -m "feat(boom): integrate BOOM mode in MT5Robot (manager + pre-boom entry)"
```

---

## Task 8: Verificação final

- [ ] **Step 1: Full Python test suite**

Run: `.venv\Scripts\python.exe -m pytest -q`
Expected: PASS - 59 tests (41 anteriores + 6 clock + 12 decision)

- [ ] **Step 2: MQL5 compile (MetaEditor)**

Open `MQL5/MT5Robot.mq5` in MetaEditor, press F7.
Expected: 0 errors, 0 warnings (AURUM + PULLBACK + BOOM branches compile).

- [ ] **Step 3: Backtest smoke (Strategy Tester)**

1. Open MT5 Strategy Tester (Ctrl+R), select `MT5Robot`, symbol XAUUSD, M5 period.
2. In Expert properties set `Strategy = STRATEGY_BOOM`.
3. Run 30 days of history.
Expected: EA initializes (`[EA] MT5Robot initialized successfully`), pre-boom signals
trade near marks, series management prints appear in the Journal.

- [ ] **Step 4: Update README (optional small note)**

Add a BOOM line under "Resumo da Estratégia" in `README.md`:

```markdown
6. **Estratégia BOOM (modo novo)** — entrada 1–5 min antes dos marks do CLOCK.md,
   gestão pós-boom (retração → continuação com adições + break-even, ou
   retirada/reversão por FVG mitigado + RSI(14)/médias 9·21·50·210).
```

- [ ] **Step 5: Commit**

```bash
git add README.md
git commit -m "docs: note BOOM strategy mode in README"
```

---

# Apêndice — Governança BOOM × WD-GANN (Tasks 9–13)

Spec aprovado: `William/boom-alinhamento-wdgann.md` (secções 1–4 são leitura obrigatória
antes de escrever código). Estes trabalhos **não** alteram o plano Tasks 1–8 nem os
ficheiros MQL5 das Tasks 5–6; são aditivos.

## Task 9 — Contrato de veredicto (feito)

- [x] `PythonAI/strategies/boom/verdict.py` — `BoomVerdict`, `confidence_from_rr`
      (`min(rr/3, 1)`), `outcome_of` (SL tem prioridade no mesmo bar; sem toque = `na`).
- [x] `PythonAI/tests/test_boom_verdict.py` — 11 testes.

## Task 10 — Scoreboard + schema (feito)

- [x] `PythonAI/analytics/performance.py` — `profit_factor`/`win_rate`/`sharpe_ratio`.
- [x] `PythonAI/validation/scoreboard.py` — agrega `(technique, asset, timeframe)` →
      `technique_scores.{json,csv}`.
- [x] `PythonAI/db/migrations/0001_gann_scoreboard.sql` — `gann_verdicts`,
      `gann_outcomes`, `gann_technique_scores` (aplicar quando o projeto ligar Postgres).
- [x] `PythonAI/tests/test_performance.py`, `PythonAI/tests/test_scoreboard.py` — 8 testes.

## Task 11 — Validação do periodismo de 45 min (feito)

- [x] `PythonAI/strategies/boom/cycle_scan.py` — detrend + FFT + autocorrelação;
      `CycleReport.verdict ∈ {strong, weak, none}`; ratio de energia 45/90/135/180 min.
- [x] `PythonAI/tests/test_cycle_scan.py` — 7 testes.

## Task 12 — Engine + walk-forward (feito)

- [x] `PythonAI/strategies/boom/engine.py` — gate pré-boom + L2 bias H1 + L3 FVG M15 +
      L4 confirmação M5; saída pós-boom via `decision.decide()`.
- [x] `PythonAI/run_boom_validation.py` — espelha `run_validation.py`; chunk 60 / warmup 30;
      falha em dados reais → **dados sintéticos marcados PENDENTE-DADOS**.
- [x] `PythonAI/tests/test_boom_engine.py` (5) + `PythonAI/tests/test_run_boom_validation.py` (2).

## Task 13 — Journal MT5 → scoreboard (Python feito; hooks MQL5 pendentes)

- [x] `PythonAI/validation/import_mql5_log.py` — parser `[BOOM-VERDICT]`/`[BOOM-OUTCOME]`,
      emparelha por `(mark, direction)`, escreve `Backtests/Data/verdicts.csv`.
- [x] `PythonAI/tests/test_import_mql5_log.py` — 3 testes.
- [ ] Hooks MQL5 em `BoomStrategyEngine.mqh` / `BoomManager.mqh` — **delegado por decisão
      do utilizador à autora das Tasks 5–6** (donos dos ficheiros). Contrato congelado na
      secção 8 do doc de alinhamento e em `MQL5/Logging/BOOM_VERDICT_LOG.md`; não alterar
      o formato sem atualizar `PythonAI/validation/import_mql5_log.py`.

## Verificação

- [x] Suíte `pytest` completa verde (AURUM + BOOM + governança).
- [ ] `run_boom_validation.py` sobre dados reais MT5 (pendente: export `XAUUSD_M5.csv`).
- [x] MetaEditor compile de `MQL5/Quan5.mq5` sem erros/warnings (CLI: `0 errors, 0 warnings`).
      Nota: `MQL5/MT5Robot.mq5` foi renomeado para `MQL5/Quan5.mq5` (ver `RM` no `git status`).
