# BOOM "Respect all booms" + SMA 9/21/210 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpawers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the BOOM engine respect every CLOCK.md mark (full post-boom cycle coverage until the next mark), select the classic FVG confirmation path as the active trigger, and replace every EMA in the BOOM pipeline with SMA periods 9/21/210 — synchronously in MQL5 and Python.

**Architecture:** L1 gate switches from `IsPostBoomWindow` (capped `[mark+5, mark+15]`, 22% of the cycle) to `IsPostBoomWindowUntilNextMark` (≈89% coverage). EMA everywhere in the BOOM pipeline becomes SMA: H1 bias SMA21/210, M5 cross/confirm SMA9/21, BoomManager cycle/decide SMA9/21/210 (the old 50 is dropped; 21 becomes the mid). `strategies.aurum.bias.py` stays frozen for AURUM via a parametrized `compute_bias_series(ma="ema")`; only BOOM requests `ma="sma"`. Trade→mark attribution becomes "most recent mark" (the boom whose cycle the bar belongs to) so the WD-GANN scoreboard scores each boom correctly.

**Decisions approved by user (2026-09-20):**
- L1 = full coverage until the next mark (avalia cada mark).
- L3 = classic FVG path (`InpBoomUseEmaCross=false`).
- MAs = SMA 9/21/210 (Option A, whole BOOM engine; AURUM untouched).

**Tech Stack:** Python 3.14 (`numpy`, `pandas`, `pytest`) in `PythonAI/.venv`; MQL5 5 (`BoomStrategyEngine.mqh`, `BoomManager.mqh`, `BoomClock.mqh`, `RobotConfig.mqh`).

---

## File Map

| File | Change |
|---|---|
| `PythonAI/strategies/boom/clock.py` | Add `in_postboom_window_until_next_mark` |
| `PythonAI/strategies/boom/engine.py` | `_sma`/`_sma_cross`; `run_boom` gate + signature; `_mark_for` most-recent; default `ema_cross=False` |
| `PythonAI/strategies/aurum/bias.py` | Parametrize `compute_bias_series(ma, fast, slow)` — default EMA (AURUM frozen) |
| `PythonAI/strategies/boom/decision.py` | `sma()`; `decide(..., sma9, sma21, sma210, ...)` |
| `PythonAI/run_boom_validation.py:73` | Drop `window_end_min` |
| `PythonAI/tests/test_boom_clock.py` | + until-next-mark tests; keep old functions |
| `PythonAI/tests/test_boom_engine.py` | Rename `_ema*`→`_sma*`; until-next-mark counts; `_mark_for` most-recent |
| `PythonAI/tests/test_boom_decision.py` | `sma()` + new `decide` signature |
| `PythonAI/tests/test_bias.py` | + SMA-mode test |
| `MQL5/Engines/BoomStrategyEngine.mqh` | L1 gate until-next-mark; `BiasDirection` SMA21/210; `EmaValue`→`SmaValue`; `EvaluateEmaCross` SMA9/21; H1 fetch 200→260 |
| `MQL5/Engines/BoomManager.mqh` | `EmaValue`→`SmaValue`; sma9/21/210; M5 fetch 40→260; `ManageCycle`/`Decide` SMA |
| `MQL5/Config/RobotConfig.mqh:44` | `InpBoomUseEmaCross=false` default + NOTE text |
| Tester `.ini` | `InpBoomUseEmaCross=false` |

---

## Task 1: Python clock — until-next-mark helper

**Files:**
- Modify: `PythonAI/strategies/boom/clock.py` (after `in_postboom_window`)
- Test: `PythonAI/tests/test_boom_clock.py`

- [ ] **Step 1: Write the failing test**

Append to `PythonAI/tests/test_boom_clock.py`:

```python
def test_in_postboom_window_until_next_mark_ok():
    marks = tuple_marks([(0, 30), (1, 15)])
    # 00:35 -> since 5, until 40 -> qualifies
    t = dt.datetime(2024, 1, 5, 0, 35)
    assert in_postboom_window_until_next_mark(t, marks, wait_min=5)
    # 01:10 -> since 40, until 5 -> still qualifies
    t = dt.datetime(2024, 1, 5, 1, 10)
    assert in_postboom_window_until_next_mark(t, marks, wait_min=5)
    # 00:32 -> still inside wait phase after the boom -> blocked
    t = dt.datetime(2024, 1, 5, 0, 32)
    assert not in_postboom_window_until_next_mark(t, marks, wait_min=5)
    # exactly at the next mark -> window closes
    t = dt.datetime(2024, 1, 5, 1, 15)
    assert not in_postboom_window_until_next_mark(t, marks, wait_min=5)
```

Also add the import in the test module's import block:

```python
from strategies.boom.clock import (
    in_postboom_window,
    in_postboom_window_until_next_mark,
    in_preboom_window,
    is_clock_beat,
    minutes_since_last_mark,
    minutes_until_next_mark,
    server_marks_from_clock,
    tuple_marks,
)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `& PythonAI/.venv/Scripts/python.exe -m pytest PythonAI/tests/test_boom_clock.py::test_in_postboom_window_until_next_mark_ok -v`
Expected: FAIL — `ImportError: cannot import name 'in_postboom_window_until_next_mark'`

- [ ] **Step 3: Write minimal implementation**

Append to `PythonAI/strategies/boom/clock.py`:

```python
def in_postboom_window_until_next_mark(t: dt.datetime, marks, wait_min: int) -> bool:
    """Bar close time t qualifies when the boom fired, we waited `wait_min`,
    and the next mark has not arrived yet (full cycle coverage). Mirrors
    MQL5 `IsPostBoomWindowUntilNextMark` (BoomClock.mqh)."""
    since = minutes_since_last_mark(t, marks)
    until = minutes_until_next_mark(t, marks)
    return since >= wait_min and until > 0
```

- [ ] **Step 4: Run test to verify it passes**

Run: `& PythonAI/.venv/Scripts/python.exe -m pytest PythonAI/tests/test_boom_clock.py -q`
Expected: PASS (all clock tests, including the new one)

- [ ] **Step 5: Commit**

```bash
git add PythonAI/strategies/boom/clock.py PythonAI/tests/test_boom_clock.py
git commit -m "feat(boom): full-cycle post-boom window until next mark (py)"
```

---

## Task 2: Python engine — SMA + full-cycle gate + most-recent mark

**Files:**
- Modify: `PythonAI/strategies/boom/engine.py`
- Test: `PythonAI/tests/test_boom_engine.py`

- [ ] **Step 1: Write/adjust the failing tests**

Replace `test_run_boom_emits_in_postboom_window` (lines 49-66) with:

```python
def test_run_boom_emits_in_full_postboom_cycle(monkeypatch):
    # 14 bars closing 00:05..01:10, marks 00:30/01:15: the full [00:30+5,
    # 01:15) cycle covers closes 00:35..01:10 = exactly 8 bars. With the
    # until-next-mark gate the count is deterministic ONLY with this bounded
    # fixture (a 40-bar 23:00 `_frames()` would make ~every bar qualify).
    h1, m15, m5 = _frames(14)
    m5.index = pd.date_range("2024-01-05 00:00", periods=len(m5), freq="5min")
    _patch(monkeypatch, m5)
    marks = tuple_marks([(0, 30), (1, 15)])

    trades = eng.run_boom(h1, m15, m5, marks, wait_min=5, ema_cross=False)

    assert len(trades) == 8
    trade = trades[0]
    assert trade.entry_time == pd.Timestamp("2024-01-05 00:35")
    assert trade.direction == "long"
    assert trade.outcome == "hit"          # highs reach tp 102 before sl 99
    assert trade.pnl_r == 2.0
    assert trade.verdict.technique == "boom_clock_marks"
    assert trade.verdict.postboom is True
    assert trade.verdict.mark == 30        # most recent mark = the boom we react to
    assert trade.verdict.signal == "bullish"
    assert abs(trade.verdict.confidence - (2.0 / 3.0)) < 1e-9
```

Replace `test_run_boom_skips_outside_window` (lines 117-122) with:

```python
def test_run_boom_waits_after_mark(monkeypatch):
    # 10 bars closing 00:05..00:50. `_frames(6)` would be too short: the
    # engine requires window.shape[0] >= 7, so the first eligible bar is the
    # one closing 00:35 (i=6). Closes 00:35..00:50 qualify; 00:30 is inside
    # the +5 wait phase after the mark.
    h1, m15, m5 = _frames(10)
    m5.index = pd.date_range("2024-01-05 00:00", periods=len(m5), freq="5min")
    _patch(monkeypatch, m5)
    marks = tuple_marks([(0, 30)])

    trades = eng.run_boom(h1, m15, m5, marks, wait_min=5, ema_cross=False)

    assert [t.entry_time for t in trades] == [
        pd.Timestamp("2024-01-05 00:35"),
        pd.Timestamp("2024-01-05 00:40"),
        pd.Timestamp("2024-01-05 00:45"),
        pd.Timestamp("2024-01-05 00:50"),
    ]
```

Replace `_mark_for` test (lines 142-146) with:

```python
def test_mark_for_picks_most_recent_mark():
    marks = tuple_marks([(0, 30), (1, 15)])
    assert eng._mark_for(pd.Timestamp("2024-01-05 00:35"), marks) == 30
    assert eng._mark_for(pd.Timestamp("2024-01-05 01:00"), marks) == 30
    assert eng._mark_for(pd.Timestamp("2024-01-05 01:15"), marks) == 75
    assert eng._mark_for(pd.Timestamp("2024-01-05 00:30"), marks) == 30
```

Rename EMA-cross tests (functions + monkeypatch targets):
- `test_run_boom_ema_cross_emits_in_postboom_window` → `test_run_boom_sma_cross_emits_in_postboom_window`; monkeypatch `eng._ema_cross`→`eng._sma_cross`, `eng._ema`→`eng._sma`.
- `test_run_boom_ema_cross_skips_when_not_aligned` → `test_run_boom_sma_cross_skips_when_not_aligned`; `eng._ema`→`eng._sma`.
- `test_ema_cross_requires_fresh_crossover` → `test_sma_cross_requires_fresh_crossover`; `eng._ema_cross`→`eng._sma_cross` in the three asserts.

Also update the SMA-cross in-window test body (they pass `window_end_min=15` — remove that kwarg). Final forms:

```python
def test_run_boom_sma_cross_emits_in_postboom_window(monkeypatch):
    h1, m15, m5 = _frames(14)
    m5.index = pd.date_range("2024-01-05 00:00", periods=len(m5), freq="5min")
    _patch(monkeypatch, m5)
    monkeypatch.setattr(eng, "_sma_cross", lambda series, direction: direction == "up")
    monkeypatch.setattr(eng, "_sma", lambda series, period: 100.3 if period == 9 else 100.2)
    marks = tuple_marks([(0, 30), (1, 15)])

    trades = eng.run_boom(h1, m15, m5, marks, wait_min=5, ema_cross=True)

    assert len(trades) == 8
    trade = trades[0]
    assert trade.direction == "long"
    assert trade.sl == 100.35
    assert trade.tp == 102.0
    assert trade.rr >= 1.5
    assert trade.outcome == "hit"
    assert trade.verdict.postboom is True
```

```python
def test_run_boom_sma_cross_skips_when_not_aligned(monkeypatch):
    h1, m15, m5 = _frames()
    _patch(monkeypatch, m5)
    monkeypatch.setattr(eng, "_sma", lambda series, period: 101.5)

    marks = tuple_marks([(0, 30), (1, 15)])
    trades = eng.run_boom(h1, m15, m5, marks, wait_min=5, ema_cross=True)

    assert trades == []
```

```python
def test_sma_cross_requires_fresh_crossover():
    flat = pd.Series([100.0] * 27)
    jump = pd.concat([flat, pd.Series([110.0])], ignore_index=True)
    repeated = pd.concat([jump, pd.Series([110.0])], ignore_index=True)
    assert eng._sma_cross(jump, "up") is True
    assert eng._sma_cross(repeated, "up") is False
    assert eng._sma_cross(flat, "down") is False
```

- [ ] **Step 2: Run failing subset**

Run: `& PythonAI/.venv/Scripts/python.exe -m pytest PythonAI/tests/test_boom_engine.py -q`
Expected: FAIL (ImportError `_sma_cross` / count mismatches)

- [ ] **Step 3: Implement — replace `_ema`/`_ema_cross` with SMA**

Replace lines 89-112 of `engine.py`:

```python
def _sma(series: pd.Series, period: int) -> float:
    """Simple MA over the closed series up to the last row (MQL5 SmaValue mirror)."""
    values = series.to_numpy()
    if len(values) < period:
        return float(values[-1])
    return float(values[-period:].mean())


def _sma_cross(series: pd.Series, direction: str) -> bool:
    """True when a FRESH SMA9/SMA21 crossover happened on the newest bar."""
    fast = _sma(series, 9)
    slow = _sma(series, 21)
    prev = series.iloc[:-1]
    if len(prev) == 0:
        return False
    fast_p = _sma(prev, 9)
    slow_p = _sma(prev, 21)
    if direction == "up":
        return fast_p <= slow_p and fast > slow
    return fast_p >= slow_p and fast < slow
```

- [ ] **Step 4: Implement — `_mark_for` most-recent mark**

Replace lines 83-87 of `engine.py`:

```python
def _mark_for(close_t, marks) -> int:
    """Most recent mark at/before `close_t`, as minutes-of-day. With full
    post-boom coverage every bar belongs to the boom that just fired; the
    verdict must score that boom (not the next one)."""
    cur = close_t.hour * 60 + close_t.minute
    return min(marks, key=lambda m: (cur - m) % DAY_MINUTES)
```

- [ ] **Step 5: Implement — `run_boom` gate + signature**

Replace the docstring (lines 143-153) and signature (lines 140-142, the `def run_boom(...)` spans three lines):

```python
def run_boom(h1, m15, m5, marks, wait_min: int = 5,
             max_zone_age_bars: int = 48, ema_cross: bool = False,
             outcome_bars: int = DEFAULT_OUTCOME_BARS) -> list:
    """Generate scored BOOM trades over the given timeframes.

    Entry occurs any time in the post-boom cycle `[mark + wait, next mark)`
    (mirrors MQL5 `IsPostBoomWindowUntilNextMark`); `marks` is a tuple of
    minutes-of-day (see `boom.clock.tuple_marks`).

    `ema_cross=True`: trigger is the SMA9/SMA21 M5 alignment in the H1 bias
    direction, SL beyond the decision-bar extreme + ATR buffer.
    `ema_cross=False` (default): classic FVG zone + M5 confirmation path.
    """
```

Replace line 27 import:

```python
from strategies.boom.clock import in_postboom_window_until_next_mark
```

Replace the gate (line 164):

```python
        marks_gate = in_postboom_window_until_next_mark(close_t.to_pydatetime(), marks, wait_min)
```

Replace the EMA-cross branch names inside the loop (lines 182-191):

```python
        if ema_cross:
            ema_win = m5["close"].iloc[max(0, i - 60): i + 1]
            sma9 = _sma(ema_win, 9)
            close1 = float(window["close"].iloc[-1])
            if cand_dir == "long":
                if not (_sma_cross(ema_win, "up") and close1 > sma9):
                    continue
            else:
                if not (_sma_cross(ema_win, "down") and close1 < sma9):
                    continue
```

Also update the module docstring lines 6-7 to reference `in_postboom_window_until_next_mark`.

- [ ] **Step 6: Run full engine tests**

Run: `& PythonAI/.venv/Scripts/python.exe -m pytest PythonAI/tests/test_boom_engine.py -q`
Expected: PASS (all BOOM engine tests)

- [ ] **Step 7: Commit**

```bash
git add PythonAI/strategies/boom/engine.py PythonAI/tests/test_boom_engine.py
git commit -m "feat(boom): SMA9/21 + full-cycle gate + most-recent mark (py engine)"
```

---

## Task 3: Python bias — parametrized SMA (AURUM frozen)

**Files:**
- Modify: `PythonAI/strategies/aurum/bias.py`
- Test: `PythonAI/tests/test_bias.py`
- Modify (call site): `PythonAI/strategies/boom/engine.py:154-155`

- [ ] **Step 1: Write the failing test**

Append to `PythonAI/tests/test_bias.py`:

```python
def test_bias_bull_sma_mode():
    closes = [100.0 + 0.5 * k for k in range(260)]
    b = compute_bias_series(_trend(closes), ma="sma", fast=21, slow=210).iloc[-1]
    assert b["direction"] == "bull"


def test_bias_bear_sma_mode():
    closes = [100.0 - 0.5 * k for k in range(260)]
    b = compute_bias_series(_trend(closes), ma="sma", fast=21, slow=210).iloc[-1]
    assert b["direction"] == "bear"
```

Update the import line at the top of the test file:

```python
from strategies.aurum.bias import compute_bias, compute_bias_series
```

- [ ] **Step 2: Run failing subset**

Run: `& PythonAI/.venv/Scripts/python.exe -m pytest PythonAI/tests/test_bias.py -q`
Expected: FAIL — `TypeError: compute_bias_series() got an unexpected keyword argument 'ma'`

- [ ] **Step 3: Implement — parametrize `compute_bias_series`**

Replace lines 20-25 (the `compute_bias_series` body, incl. the `vwap` line) of `bias.py`:

```python
def compute_bias_series(df: pd.DataFrame, ma: str = "ema",
                        fast: int = 20, slow: int = 50) -> pd.DataFrame:
    """Return the bias series. `ma="ema"` is the AURUM default (frozen);
    `ma="sma"` is used by the BOOM engine (SMA next/close fast versus slow)."""
    cols = df[["close"]].copy()
    if ma == "sma":
        cols["e20"] = df["close"].rolling(fast).mean()
        cols["e50"] = df["close"].rolling(slow).mean()
    else:
        cols["e20"] = ema(df["close"], fast)
        cols["e50"] = ema(df["close"], slow)
    cols["atr"] = atr(df, 14)
    cols["vwap"] = vwap_session(df)
```

- [ ] **Step 4: Make BOOM use SMA**

In `PythonAI/strategies/boom/engine.py`, replace line 154 (the `compute_bias_series(h1)` call — do NOT touch line 155 `m5_dir = ...`):

```python
    h1_bias = compute_bias_series(h1, ma="sma", fast=21, slow=210)
```

Important: this engine call now passes `ma=`/`fast=`/`slow=`. Update the `_patch` stub in `PythonAI/tests/test_boom_engine.py` (line 30-31) so the monkeypatched `compute_bias_series` accepts the extra keyword args, otherwise every engine test using `_patch` fails with `TypeError: unexpected keyword argument`:

```python
    monkeypatch.setattr(eng, "compute_bias_series",
                        lambda h1, **unused: pd.DataFrame({"direction": ["bull"] * len(h1)}, index=h1.index))
```

- [ ] **Step 5: Run all bias + engine tests**

Run: `& PythonAI/.venv/Scripts/python.exe -m pytest PythonAI/tests/test_bias.py PythonAI/tests/test_boom_engine.py -q`
Expected: PASS (AURUM bias tests + BOOM engine tests)

- [ ] **Step 6: Commit**

```bash
git add PythonAI/strategies/aurum/bias.py PythonAI/tests/test_bias.py PythonAI/strategies/boom/engine.py
git commit -m "feat(boom): parametrized SMA bias for BOOM, AURUM EMA frozen"
```

---

## Task 4: Python decision — SMA 9/21/210

**Files:**
- Modify: `PythonAI/strategies/boom/decision.py`
- Test: `PythonAI/tests/test_boom_decision.py`

- [ ] **Step 1: Write/adjust the failing tests**

Replace the import block (lines 3-10) to rename `ema`→`sma`:

```python
from strategies.boom.decision import (
    BoomAction,
    decide,
    fvg_mitigated,
    rsi,
    sma,
    weighted_avg,
)
```

Update the `decide(...)` calls (lines 13-45) — remove `ema50`, rename kwargs `ema9→sma9`, `ema21→sma21`, `ema210→sma210`:

```python
def test_decide_continue_when_retraction_holds():
    action = decide(
        direction="long", mitigated=False, rsi14=60.0,
        sma9=100.0, sma21=99.5, sma210=95.0, close=101.0,
    )
    assert action == BoomAction.CONTINUE


def test_decide_wait_when_neutral():
    action = decide(
        direction="short", mitigated=False, rsi14=52.0,
        sma9=100.0, sma21=99.0, sma210=97.0, close=99.8,
    )
    assert action == BoomAction.WAIT


def test_decide_retreat_when_mitigated_and_against():
    action = decide(
        direction="long", mitigated=True, rsi14=40.0,
        sma9=100.0, sma21=99.0, sma210=97.0, close=99.0,
    )
    assert action == BoomAction.RETREAT


def test_decide_no_retreat_when_mitigated_but_rsi_still_for():
    action = decide(
        direction="long", mitigated=True, rsi14=55.0,
        sma9=100.0, sma21=99.0, sma210=97.0, close=100.2,
    )
    assert action == BoomAction.WAIT
```

Replace the `ema` tests (lines 71-79) with SMA equivalents:

```python
def test_sma_period_average():
    closes = [float(i) for i in range(30)]
    val = sma(closes, 9)
    assert val == pytest.approx(25.0)          # mean of 21..29


def test_sma_short_series_returns_last():
    closes = [1.0, 2.0, 3.0]
    assert sma(closes, 9) == 3.0
```

- [ ] **Step 2: Run failing subset**

Run: `& PythonAI/.venv/Scripts/python.exe -m pytest PythonAI/tests/test_boom_decision.py -q`
Expected: FAIL — `ImportError: cannot import name 'sma'`

- [ ] **Step 3: Implement `sma` and rewrite `decide`**

Replace lines 44-52 of `decision.py`:

```python
def sma(closes, period) -> float:
    """Simple MA of `closes` (chronological) over the last `period` values."""
    if len(closes) < period:
        return float(closes[-1])
    return sum(closes[-period:]) / period
```

Replace the `decide` signature + conditions (lines 67-89):

```python
def decide(direction, mitigated, rsi14, sma9, sma21, sma210, close) -> BoomAction:
    """Post-boom decision: CONTINUE / RETREAT / WAIT.

    long:  CONTINUE when not mitigated and rsi14>=50 and close>sma9 and
           close>sma21 and sma21>sma210; RETREAT when mitigated and rsi14<50
           and close<sma9; else WAIT.
    short: CONTINUE when not mitigated and rsi14<=50 and close<sma9 and
           close<sma21 and sma21<sma210; RETREAT when mitigated and rsi14>50
           and close>sma9; else WAIT.
    """
    if direction == "long":
        if (not mitigated and rsi14 >= 50.0 and close > sma9
                and close > sma21 and sma21 > sma210):
            return BoomAction.CONTINUE
        if mitigated and rsi14 < 50.0 and close < sma9:
            return BoomAction.RETREAT
    else:
        if (not mitigated and rsi14 <= 50.0 and close < sma9
                and close < sma21 and sma21 < sma210):
            return BoomAction.CONTINUE
        if mitigated and rsi14 > 50.0 and close > sma9:
            return BoomAction.RETREAT
    return BoomAction.WAIT
```

- [ ] **Step 4: Run tests**

Run: `& PythonAI/.venv/Scripts/python.exe -m pytest PythonAI/tests/test_boom_decision.py -q`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add PythonAI/strategies/boom/decision.py PythonAI/tests/test_boom_decision.py
git commit -m "feat(boom): SMA9/21/210 decision (drop 50, 21 is mid)"
```

---

## Task 5: Python run_boom_validation call site

**Files:**
- Modify: `PythonAI/run_boom_validation.py:73`

- [ ] **Step 1: Update the call**

Replace line 73-74 (the `run_boom(...)` call in `run_chunks` spans two lines):

```python
        trades = run_boom(h1_w, m15_w, seg, marks, wait_min=5, ema_cross=ema_cross)
```

- [ ] **Step 2: Run validation tests**

Run: `& PythonAI/.venv/Scripts/python.exe -m pytest PythonAI/tests/test_run_boom_validation.py -q`
Expected: PASS (`run_chunks` on synthetic data; H1/M15 truncation no longer starves SMA210 — see page note)

- [ ] **Step 3: Run full Python suite**

Run: `& PythonAI/.venv/Scripts/python.exe -m pytest PythonAI/tests/ -q`
Expected: 104+ passed (original 104 + new until-next-mark / bias-sma / sma tests) — verify final count and 0 failures.

- [ ] **Step 4: Commit**

```bash
git add PythonAI/run_boom_validation.py
git commit -m "refactor(boom): drop window_end_min from run_boom call site"
```

---

## Task 6: MQL5 BoomStrategyEngine — full-cycle gate + SMA

**Files:**
- Modify: `MQL5/Engines/BoomStrategyEngine.mqh`

- [ ] **Step 1: L1 gate → until next mark**

Replace the `requirePreBoom` block (lines 230-247):

```mql5
         if(requirePreBoom)
         {
            bool inWindow = IsPostBoomWindowUntilNextMark(decisionClose, m_boomWindowMin, m_marks);
            if(!inWindow)
            {
               SetDiag(StringFormat("L1 post-boom wait +%d min @%s",
                                    m_boomWindowMin,
                                    TimeToString(decisionClose, TIME_MINUTES)));
               return false;
            }
            Print("[BOOM-DIAG] L1 post-boom full-cycle @", TimeToString(decisionClose, TIME_MINUTES));
            SetDiag(StringFormat("post-boom +%d min .. next mark @%s", m_boomWindowMin,
                                 TimeToString(decisionClose, TIME_MINUTES)));
         }
```

- [ ] **Step 2: H1 fetch 200→260 (SMA210 needs 210 H1 bars)**

Replace line 253:

```mql5
      if(!m_market.GetRates(PERIOD_H1, h1, 260))
```

- [ ] **Step 3: `BiasDirection` → SMA21/210**

Replace the EMA block in `BiasDirection` (lines 434-444, comment at 434 + alpha/seed/loop) with SMA accumulation over the window ending at `targetShift`:

```mql5
      //--- SMA21 / SMA210 over closed H1 bars ending at targetShift
      int count = n - targetShift;
      double s21 = 0.0, s210 = 0.0;
      int m21 = MathMin(21, count);
      for(int s = targetShift; s < targetShift + m21; s++)
         s21 += h1[s].close;
      if(m21 > 0) s21 /= m21;
      int m210 = MathMin(210, count);
      for(int s = targetShift; s < targetShift + m210; s++)
         s210 += h1[s].close;
      if(m210 > 0) s210 /= m210;
```

Then replace the dead-zone/price-zone/direction references further down (lines 467-477), where `e20`/`e50` become `s21`/`s210`:

```mql5
      double d     = s21 - s210;
      double close = h1[targetShift].close;

      if(MathAbs(d) < AURUM_BIAS_DEAD_ZONE * atrVal)
         return "neutral";
      if(MathAbs(close - s21) < AURUM_PRICE_DEAD_ZONE * atrVal)
         return "neutral";

      if(d > 0.0) return "bull";
      if(d < 0.0) return "bear";
      return "neutral";
```

- [ ] **Step 4: `EmaValue` → `SmaValue`**

Replace the `EmaValue` function and its header comment (lines 585-609) with:

```mql5
   //+------------------------------------------------------------------+
   //| SMA over closed M5 bars (shift=1 => series ends at newest closed  |
   //| bar; shift=2 => ends one bar earlier, for crossover detection).   |
   //+------------------------------------------------------------------+
   double SmaValue(MqlRates &rates[], const int period, const int shift = 1)
   {
      int n = ArraySize(rates);
      int m = MathMin(period, n - shift);
      if(m < 1)
         return 0.0;
      double sum = 0.0;
      for(int k = shift; k < shift + m; k++)
         sum += rates[k].close;
      return sum / m;
   }
```

- [ ] **Step 5: `EvaluateEmaCross` → SMA cross**

Inside `EvaluateEmaCross`, replace the EMA reads and cross check (lines 620-641):

```mql5
      double close1  = m5[1].close;
      double sma9    = SmaValue(m5, 9, 1);
      double sma21   = SmaValue(m5, 21, 1);
      double sma9p   = SmaValue(m5, 9, 2);
      double sma21p  = SmaValue(m5, 21, 2);
      if(sma9 <= 0.0 || sma21 <= 0.0 || sma9p <= 0.0 || sma21p <= 0.0)
      {
         SetDiag("L3 SMA9/21 unavailable");
         return false;
      }

      bool crossed = (candDir == "long")
                   ? (sma9p <= sma21p && sma9 > sma21 && close1 > sma9)
                   : (sma9p >= sma21p && sma9 < sma21 && close1 < sma9);
      if(!crossed)
      {
         Print("[BOOM-DIAG] L3 no fresh SMA9/21 cross ", candDir, " @",
               TimeToString(m5[1].time + AURUM_M5_SECONDS, TIME_MINUTES));
         SetDiag(StringFormat("L3 no fresh SMA9/21 %s cross @%s", candDir,
                              TimeToString(m5[1].time + AURUM_M5_SECONDS, TIME_MINUTES)));
         return false;
      }
```

Update the other `EvaluateEmaCross` diag/reason strings that still say `EMA9/21` (comment at lines 707-710, reason string at line 743) to `SMA9/21`, and the header comment (lines 611-616) to SMA semantics.

- [ ] **Step 6: Verify no remaining `EmaValue`/`ema` tokens in the engine**

Run: `Select-String -Path MQL5/Engines/BoomStrategyEngine.mqh -Pattern "EmaValue|EMA9|ema9|ema21"`
Expected: no matches (or only CNBC-class comments referring to AURUM elsewhere — verify each match is out-of-scope).

- [ ] **Step 7: Commit**

```bash
git add MQL5/Engines/BoomStrategyEngine.mqh
git commit -m "feat(boom): MQL5 full-cycle gate + SMA21/210 bias + SMA9/21 cross"
```

---

## Task 7: MQL5 BoomManager — SMA 9/21/210

**Files:**
- Modify: `MQL5/Engines/BoomManager.mqh`

- [ ] **Step 1: M5 fetch 40→260 (SMA210 needs 210 M5 bars)**

Replace lines 156-157 (the `GetRates` check + its `return;`):

```mql5
      if(!m_market.GetRates(PERIOD_M5, m5, 260))
         return;
```

- [ ] **Step 2: `Refresh` — read sma9/sma21/sma210**

Replace lines 159-164:

```mql5
      double rsi14  = Rsi14Value(m5);
      double sma9   = SmaValue(m5, 9);
      double sma21  = SmaValue(m5, 21);
      double sma210 = SmaValue(m5, 210);
      double lastClose = m5[1].close;
```

Replace line 188:

```mql5
      string action = Decide(m5, m_dir, rsi14, sma9, sma21, sma210, lastClose);
```

- [ ] **Step 3: `ManageCycle` → SMA9/21**

Replace lines 400-412 (the `ema9/ema21` reads through the closing `}` of the `if/else`):

```mql5
      double sma9  = SmaValue(m5, 9);
      double sma21 = SmaValue(m5, 21);
      double close = m5[1].close;
      if(m_dir == "long")
      {
         if(!(sma9 > sma21 && close > sma9))
            return;
      }
      else
      {
         if(!(sma9 < sma21 && close < sma9))
            return;
      }
```

Update the trailing comment above the block (lines 387-388) from `EMA9>EMA21` to `SMA9>SMA21`.

- [ ] **Step 4: `EmaValue` → `SmaValue`**

Replace the `EmaValue` function (lines 565-585) with:

```mql5
   double SmaValue(MqlRates &rates[], const int period)
   {
      int n = ArraySize(rates);
      int m = MathMin(period, n - 1);
      if(m < 1)
         return 0.0;
      double sum = 0.0;
      for(int k = 1; k < 1 + m; k++)
         sum += rates[k].close;
      return sum / m;
   }
```

- [ ] **Step 5: `Decide` — new SMA signature + conditions**

Replace the signature and conditions (lines 464-501):

```mql5
   string Decide(MqlRates &m5[], const string direction, const double rsi14,
                 const double sma9, const double sma21,
                 const double sma210, const double close)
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
         if(!mitigated && rsi14 >= 50.0 && close > sma9 && close > sma21
            && sma21 > sma210)
            return "continue";
         if(mitigated && rsi14 < 50.0 && close < sma9)
            return "retreat";
      }
      else
      {
         if(!mitigated && rsi14 <= 50.0 && close < sma9 && close < sma21
            && sma21 < sma210)
            return "continue";
         if(mitigated && rsi14 > 50.0 && close > sma9)
            return "retreat";
      }
      return "wait";
   }
```

- [ ] **Step 6: Verify no remaining `EmaValue`/`ema` tokens**

Run: `Select-String -Path MQL5/Engines/BoomManager.mqh -Pattern "EmaValue|ema9|ema21|ema50|ema210"`
Expected: no matches.

- [ ] **Step 7: Commit**

```bash
git add MQL5/Engines/BoomManager.mqh
git commit -m "feat(boom): MQL5 manager SMA9/21/210 (drop 50)"
```

---

## Task 8: Config default + final verification

**Files:**
- Modify: `MQL5/Config/RobotConfig.mqh:44` (+ comment at 38-40, 230)
- Modify (external): tester `.ini` in the MT5 data folder

- [ ] **Step 1: Flip the default trigger to classic FVG**

Replace line 44:

```mql5
input bool   InpBoomUseEmaCross    = false;  // BOOM entry: SMA9/21 cross (true) vs FVG+pin/engulf (false)
```

Update the config NOTE print (lines 230-231):

```mql5
      Print("[CONFIG] NOTE: BOOM full-cycle window [", InpBoomEntryWindowMin,
            ", next mark) min after mark (window cap inputs unused)");
```

- [ ] **Step 2: Update the tester `.ini`**

In `C:\Users\Luar Studio Angola\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Profiles\Tester\Quan5.XAUUSDm.M5.20260907_20260918.000.ini`, replace:

```
InpBoomUseEmaCross=true||false||0||true||N
```
with:
```
InpBoomUseEmaCross=false||false||0||true||N
```

Leave the rest of the parameters unchanged (same XAUUSDm, M5, all ticks, 2026.09.07→09.18, $100, 1:100).

- [ ] **Step 3: Full Python suite**

Run: `& PythonAI/.venv/Scripts/python.exe -m pytest PythonAI/tests/ -q`
Expected: PASS, 0 failures (count = previous + new SMA/cycle/mark tests)

- [ ] **Step 4: Commit**

```bash
git add MQL5/Config/RobotConfig.mqh
git commit -m "chore(boom): default classic FVG trigger, full-cycle window NOTE"
```

---

## Task 9: Rerun headless test (manual, MT5)

**Files:** none (documentation only)

- [ ] **Step 1: Compile in MetaEditor**

Open `MQL5/Quan5.mq5` in MetaEditor; F7. Expected: 0 errors, 0 warnings.

- [ ] **Step 2: Rerun the tester**

Strategy Tester → `Quan5.ex5`, XAUUSDm M5, all ticks, 2026.09.07→2026.09.18, deposit $100, Visual off. Use the updated `.ini`.
Expected: a materially different trade set vs the previous −34.36% / 3 trades / mostly short balance; entry cadence now covers the full 45-min cycle per mark.

- [ ] **Step 3: Read the tester log**

Read `Tester\logs\<date>.log` under the Terminal folder (`53785E099C927DB68A545C249CDBCE06`). Check `[BOOM-DIAG]` lines now say `full-cycle`/`SMA` and count how many `L1 post-boom wait +5` blocks versus `L3 no FVG zone` blocks.

- [ ] **Step 4: Record results**

Append a dated entry to `PythonAI/Backtests/Reports/boom-validation.md` (or a new `2026-09-20` section) with final balance, trade count, and the L1/L3 block tallies. No commit unless the user asks to keep it tracked.

---

## Notes / Risks

- **SMA210 warmup:** MQL5 `GetRates` bumped to 260 bars for H1 (engine) and M5 (manager). Python `rolling(210)` yields NaN for the first 209 rows → bias returns `neutral` → no trade (correct warmup). The `test_run_chunks_produces_trades_on_synthetic` truncation at segment start is handled by NaN→neutral, matching prior behavior.
- **`_mark_for` semantic change:** previously "nearest mark at-or-after"; now "most recent mark" so each post-boom trade is scored against the boom whose cycle it belongs to. Only `test_mark_for_picks_*` and the verdict `mark` field are affected.
- **AURUM is frozen:** `bias.py` default stays EMA (`ma="ema"`); only the BOOM call site requests SMA. All AURUM tests must remain green.
- **MQL5 editing is manual** (MetaEditor compile in Task 9); Python tests are the automated safety net.

---

## STATUS (execução)

- [x] Tasks 1–8 — código implementado e verificado em 2026-09-20/21:
  - Python: `pytest PythonAI/tests` → **146 passed** (SMA 9/21/210 + full-cycle gate + most-recent mark).
  - MQL5: compile CLI `Quan5.mq5` → **0 errors / 16 warnings** (InfoPanel pré-existentes).
  - `.ini` do tester: `InpBoomUseEmaCross=false`; `InpBoomCycleEnable=false` (paridade com o novo default).
  - Extras adotados no working tree (evolução posterior ao plano): timeframes `EntryTF=M1 / ContextTF=M5 / AnalysisTF=H1`, `InpBoomMinConfluence=2`, `InpBoomMinSlAtrMult=1.0`.
- [ ] Task 9 — rerun backtest headless (manual, MT5) ainda pendente.