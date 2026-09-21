# Filtro de Entrada Pós-Boom (Confluência) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpawers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Substituir o gate L3/L4 (FVG clássico + candle) da estratégia BOOM por um filtro de confluência pós-boom: **qualquer 1 de 4 sinais** (sweep de liquidez, volatilidade do momento, POC do volume profile de sessão mitigado, mitigação de order block + Fib 88/95%) dispara a operação, com **lado definido pelo SMA9/21 M5** e janela pós-boom `[mark+1.5, mark+15]`.

**Architecture:** Construir os 4 componentes primeiro no Python (TDD puro, espelho `PythonAI/strategies/boom/`), validar junto ao `run_boom` existente, e depois portar ao MQL5 (`VolumeProfile`, `OrderBlock`, `SweepDetector`, engine). O lado do trade vem do SMA9×21 M5; o novo gate L3 é disjuntivo (OR dos 4 sinais), não conjuntivo.

**Tech Stack:** Python 3 (pandas, pytest), MQL5 (MetaEditor), MetaTrader 5 Tester.

**Spec:** `.superpawers/specs/2026-09-20-boom-entry-filter-design.md`

---

## Contexto do Worktree / Pré-requisitos

- Branch atual: `feature/boom-strategy` (confirme com `git branch --show-current` antes de cada commit).
- Testes Python: rodar a partir de `PythonAI/` → `python -m pytest tests/ -q`.
- Compilar MQL5: tecla F7 no MetaEditor para `MQL5/Quan5.mq5` (esperado 0 erros).
- Backtest headless via `terminal64.exe /config:"<tester ini>"` (pattern validado no teste 3).
- Regra de direções no MQL5: interno `"bull"/"bear"` (H1) vs `"long"/"short"` (candidato).
- A janela pós-boom MQL5 hoje é `since >= wait && until > 0` (até o próximo mark). A spec quer teto de 15 min.

---

## Task 1: Candidato de sweep — `sweep_recent` (Python, TDD)

**Files:**
- Create: `PythonAI/strategies/boom/confluence.py`
- Test: `PythonAI/tests/test_confluence.py`

Design: reaproveitar `_pivots`/`find_sweeps` de `strategies/aurum/structure.py`; expor `sweep_recent(df_m5, now, lookback_minutes) -> bool`. Sweep "low" → buy-side limpo (long); sweep "high" → short. O bool não carrega o lado; o lado final será definido pelo SMA9/21 no engine.

- [ ] **Step 1: Write the failing test**

```python
import pandas as pd
import pytest

from strategies.boom.confluence import sweep_recent


def _df(rows):
    idx = pd.date_range("2024-01-05 00:00", periods=len(rows), freq="5min")
    return pd.DataFrame(rows, index=idx)


def _sweep_df():
    """12 M5 bars 00:00-00:55; pivot low @00:10, sweep @00:25, now @00:55."""
    return _df([
        {"high": 101.5, "low": 101.0, "close": 101.2, "volume": 1},  # 00:00
        {"high": 101.4, "low": 101.0, "close": 101.1, "volume": 1},  # 00:05
        {"high": 101.0, "low": 100.0, "close": 100.6, "volume": 1},  # 00:10 pivot low
        {"high": 101.2, "low": 100.8, "close": 101.0, "volume": 1},  # 00:15
        {"high": 101.1, "low": 100.8, "close": 100.9, "volume": 1},  # 00:20
        {"high": 100.6, "low": 99.5, "close": 100.4, "volume": 1},   # 00:25 SWEEP
        {"high": 101.3, "low": 100.9, "close": 101.1, "volume": 1},  # 00:30
        {"high": 101.4, "low": 101.1, "close": 101.3, "volume": 1},  # 00:35
        {"high": 101.5, "low": 101.2, "close": 101.4, "volume": 1},  # 00:40
        {"high": 101.6, "low": 101.3, "close": 101.5, "volume": 1},  # 00:45
        {"high": 101.7, "low": 101.4, "close": 101.6, "volume": 1},  # 00:50
        {"high": 101.8, "low": 101.5, "close": 101.7, "volume": 1},  # 00:55 (now)
    ])


def test_sweep_low_within_window_is_true():
    df = _sweep_df()
    assert sweep_recent(df, pd.to_datetime("2024-01-05 00:55"), lookback_minutes=30) is True


def test_sweep_high_within_window_is_true():
    df = _df([
        {"high": 100.3, "low": 99.9, "close": 100.1, "volume": 1},
        {"high": 100.2, "low": 99.8, "close": 100.0, "volume": 1},
        {"high": 100.4, "low": 99.7, "close": 99.9, "volume": 1},   # pivot high @00:10
        {"high": 100.2, "low": 99.8, "close": 99.9, "volume": 1},
        {"high": 100.1, "low": 99.7, "close": 99.8, "volume": 1},
        {"high": 100.9, "low": 99.6, "close": 99.5, "volume": 1},   # 00:25 SWEEP (pierce + close below)
        {"high": 100.7, "low": 99.5, "close": 99.6, "volume": 1},
    ])
    assert sweep_recent(df, df.index[-1], lookback_minutes=30) is True


def test_sweep_outside_window_is_false():
    # sweep @00:25, now @00:55 -> 30 min ago; 5-min window must hide it
    assert sweep_recent(_sweep_df(), pd.to_datetime("2024-01-05 00:55"), lookback_minutes=5) is False


def test_sweep_noise_window_is_false():
    df = _df([{"high": h, "low": l, "close": c, "volume": 1} for h, l, c in [
        (100.3, 100.0, 100.2), (100.4, 100.1, 100.3), (100.5, 100.2, 100.4),
        (100.4, 100.1, 100.3), (100.3, 100.0, 100.2), (100.4, 100.1, 100.3),
        (100.5, 100.2, 100.4), (100.6, 100.3, 100.5),
    ]])
    assert sweep_recent(df, df.index[-1], lookback_minutes=30) is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd PythonAI; python -m pytest tests/test_confluence.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'strategies.boom.confluence'`

- [ ] **Step 3: Write minimal implementation**

```python
"""Post-boom entry filter — confluence signals (Python mirror)."""
import pandas as pd

from strategies.aurum.structure import find_sweeps

DETECT_BARS = 40  # tail bars searched for pivots + sweep; event time decides window


def sweep_recent(df: pd.DataFrame, now, lookback_minutes: int = 15) -> bool:
    """True if a liquidity sweep event occurred within [now - lookback, now] on M5.

    Detection runs over a generous 40-bar tail so pivots near the window edge
    survive slicing; the *event* timestamp (not the pivot) decides the window.
    """
    if df.empty:
        return False
    span = pd.Timedelta(minutes=lookback_minutes)
    sweeps = find_sweeps(df.iloc[-DETECT_BARS:], lookback=DETECT_BARS)
    return any((now - s.time) <= span for s in sweeps)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd PythonAI; python -m pytest tests/test_confluence.py -q`
Expected: PASS (4 passed)

- [ ] **Step 5: Commit**

```bash
git add PythonAI/strategies/boom/confluence.py PythonAI/tests/test_confluence.py
git commit -m "feat(boom): sweep_recent confluence signal (TDD)"
```

---

## Task 2: POC do volume profile de sessão — `poc_mitigated` (Python, TDD)

**Files:**
- Modify: `PythonAI/strategies/boom/confluence.py`
- Test: `PythonAI/tests/test_confluence.py`

Design: perfil de volume acumulado por sessão (desde 00:00), bucket de preço. POC = preço com maior volume acumulado. Retorna `"long"` se o preço fecha acima do POC; `"short"` abaixo; `None` senão.

- [ ] **Step 1: Write the failing test**

```python
def test_poc_mitigated_above():
    from strategies.boom.confluence import poc_mitigated
    df = _df([
        {"high": 100.0, "low": 99.0, "close": 99.5, "volume": 10},
        {"high": 100.2, "low": 99.2, "close": 99.8, "volume": 50},   # heavy zone here
        {"high": 100.4, "low": 99.8, "close": 100.3, "volume": 10},  # above POC
        {"high": 100.5, "low": 100.1, "close": 100.4, "volume": 10},
    ])
    assert poc_mitigated(df, df.index[-1]) == "long"


def test_poc_below_is_short():
    from strategies.boom.confluence import poc_mitigated
    df = _df([
        {"high": 100.0, "low": 99.0, "close": 99.5, "volume": 10},
        {"high": 100.2, "low": 99.2, "close": 99.8, "volume": 50},
        {"high": 99.4, "low": 98.8, "close": 99.0, "volume": 10},    # below POC
        {"high": 99.2, "low": 98.7, "close": 98.9, "volume": 10},
    ])
    assert poc_mitigated(df, df.index[-1]) == "short"


def test_poc_reshapes_session_from_0000():
    from strategies.boom.confluence import poc_mitigated
    # bars straddle midnight: new day starts fresh (bar 3 is first of day 2)
    idx = pd.date_range("2024-01-04 23:50", periods=3, freq="5min")
    df = pd.DataFrame(
        [{"high": 100.0, "low": 99.0, "close": 99.5, "volume": 10},
         {"high": 100.2, "low": 99.2, "close": 99.8, "volume": 10},
         {"high": 100.4, "low": 100.0, "close": 100.3, "volume": 60}],  # new day heavy
        index=idx)
    assert poc_mitigated(df, idx[-1]) == "long"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd PythonAI; python -m pytest tests/test_confluence.py -q`
Expected: FAIL — `ImportError: cannot import name 'poc_mitigated'`

- [ ] **Step 3: Write minimal implementation**

```python
_POC_BUCKET = 0.25  # price bucket width in session $


def _poc_from_df(df: pd.DataFrame) -> float:
    if "volume" not in df.columns or df["volume"].sum() <= 0:
        return float("nan")
    buckets = {}
    for lo, hi, vol in zip(df["high"], df["low"], df["volume"]):
        mid = (hi + lo) / 2.0
        b = round(mid / _POC_BUCKET)
        buckets[b] = buckets.get(b, 0.0) + float(vol)
    if not buckets:
        return float("nan")
    return max(buckets, key=buckets.get) * _POC_BUCKET


def poc_mitigated(df: pd.DataFrame, now) -> str:
    """'long' if price closed above session POC, 'short' below, None otherwise."""
    if df.empty:
        return None
    day = pd.Timestamp(now).normalize()
    session = df[df.index >= day] if (df.index >= day).any() else df
    poc = _poc_from_df(session)
    if pd.isna(poc):
        return None
    close = session.iloc[-1]["close"]
    if close > poc:
        return "long"
    if close < poc:
        return "short"
    return None
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd PythonAI; python -m pytest tests/test_confluence.py -q`
Expected: PASS (7 passed)

- [ ] **Step 5: Commit**

```bash
git add PythonAI/strategies/boom/confluence.py PythonAI/tests/test_confluence.py
git commit -m "feat(boom): session POC mitigation confluence signal (TDD)"
```

---

## Task 3: Volatilidade do momento — `volatility_moment` (Python, TDD)

**Files:**
- Modify: `PythonAI/strategies/boom/confluence.py`
- Test: `PythonAI/tests/test_confluence.py`

Design: compara o range da última barra com o ATR5 das 5 barras anteriores (pré-boom). Se `range >= mult * atr5`, há expansão; direção = lado do preço vs. midpoint do boom.

- [ ] **Step 1: Write the failing test**

```python
def test_volatility_expansion_long():
    from strategies.boom.confluence import volatility_moment
    quiet = {"high": 100.0, "low": 99.9, "close": 99.95, "volume": 5}
    df = _df([quiet] * 5 + [
        {"high": 100.1, "low": 99.8, "close": 99.9, "volume": 5},
        {"high": 101.0, "low": 99.9, "close": 100.8, "volume": 8},   # boom bar
        {"high": 101.2, "low": 100.6, "close": 101.0, "volume": 8},
    ])
    assert volatility_moment(df, df.index[-1], expansion_mult=1.4) == "long"


def test_null_flat_market():
    from strategies.boom.confluence import volatility_moment
    quiet = {"high": 100.0, "low": 99.9, "close": 99.95, "volume": 5}
    df = _df([quiet] * 8)
    assert volatility_moment(df, df.index[-1], expansion_mult=1.4) is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd PythonAI; python -m pytest tests/test_confluence.py -q`
Expected: FAIL — `cannot import name 'volatility_moment'`

- [ ] **Step 3: Write minimal implementation**

```python
def _atr5(df: pd.DataFrame) -> float:
    if len(df) < 6:
        return 0.0
    trs = []
    prev_close = df["close"].iloc[0]
    for i in range(1, len(df)):
        h, l, c = df["high"].iloc[i], df["low"].iloc[i], df["close"].iloc[i]
        prevc = df["close"].iloc[i - 1]
        trs.append(max(h - l, abs(h - prevc), abs(l - prevc)))
    if len(trs) >= 5:
        return float(sum(trs[:5])) / 5.0
    return float(sum(trs)) / max(1, len(trs))


def volatility_moment(df: pd.DataFrame, now, expansion_mult: float = 1.5) -> str:
    """'long'/'short' if last bar range >= mult * pre-boom ATR5."""
    if len(df) < 7:
        return None
    atr5 = _atr5(df.iloc[-7:-1])
    if atr5 <= 0.0:
        return None
    last, boom = df.iloc[-1], df.iloc[-2]
    rng = last["high"] - last["low"]
    if rng < expansion_mult * atr5:
        return None
    mid = (boom["high"] + boom["low"]) / 2.0
    return "long" if last["close"] > mid else "short"
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd PythonAI; python -m pytest tests/test_confluence.py -q`
Expected: PASS (9 passed)

- [ ] **Step 5: Commit**

```bash
git add PythonAI/strategies/boom/confluence.py PythonAI/tests/test_confluence.py
git commit -m "feat(boom): volatility moment confluence signal (TDD)"
```

---

## Task 4: Order block + Fibonacci 88/95% — `ob_retracement` (Python, TDD)

**Files:**
- Modify: `PythonAI/strategies/boom/confluence.py`
- Test: `PythonAI/tests/test_confluence.py`

Design: OB = última vela da base do swing (M15). Swing via `_pivots`. Impulso para cima → OB bull; o sinal dispara quando o preço retrai de volta **para dentro** da zona OB (retracement do swing) — aproximação dos níveis Fib 88/95%: o retraço toca a zona OB inteira (que está na faixa do fim do impulso), sem depender de um pivô M15 exato para cada nível.

- [ ] **Step 1: Write the failing test**

```python
def _m15(rows):
    idx = pd.date_range("2024-01-05 00:00", periods=len(rows), freq="15min")
    return pd.DataFrame(rows, index=idx)


def test_ob_retracement_long():
    from strategies.boom.confluence import ob_retracement
    df = _m15([
        {"high": 101.2, "low": 100.8, "close": 101.0, "volume": 1},
        {"high": 100.9, "low": 100.4, "close": 100.6, "volume": 1},
        {"high": 100.6, "low": 99.6, "close": 100.0, "volume": 1},   # pivot low @00:30
        {"high": 100.2, "low": 99.7, "close": 100.1, "volume": 1},
        {"high": 100.4, "low": 99.9, "close": 100.3, "volume": 1},
        {"high": 101.6, "low": 100.5, "close": 101.4, "volume": 1},  # impulse up
        {"high": 100.8, "low": 99.9, "close": 100.3, "volume": 1},   # retrace into OB
    ])
    assert ob_retracement(df, df.index[-1]) == "long"


def test_ob_retracement_short():
    from strategies.boom.confluence import ob_retracement
    df = _m15([
        {"high": 99.8, "low": 99.2, "close": 99.6, "volume": 1},
        {"high": 100.2, "low": 99.4, "close": 100.1, "volume": 1},
        {"high": 100.8, "low": 100.4, "close": 100.6, "volume": 1},  # pivot high @00:30
        {"high": 100.5, "low": 99.8, "close": 100.0, "volume": 1},
        {"high": 100.3, "low": 99.9, "close": 100.1, "volume": 1},
        {"high": 99.6, "low": 98.6, "close": 98.9, "volume": 1},     # impulse down
        {"high": 100.2, "low": 99.6, "close": 99.9, "volume": 1},    # retrace into OB
    ])
    assert ob_retracement(df, df.index[-1]) == "short"


def test_no_retracement_returns_none():
    from strategies.boom.confluence import ob_retracement
    df = _m15([
        {"high": 99.0, "low": 98.6, "close": 98.8, "volume": 1},
        {"high": 99.2, "low": 98.9, "close": 99.0, "volume": 1},
        {"high": 100.0, "low": 99.2, "close": 99.8, "volume": 1},    # steady drift up,
        {"high": 101.0, "low": 100.4, "close": 100.8, "volume": 1},  # no pivot -> no OB
        {"high": 101.2, "low": 100.6, "close": 101.0, "volume": 1},
        {"high": 101.5, "low": 100.9, "close": 101.3, "volume": 1},
    ])
    assert ob_retracement(df, df.index[-1]) is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd PythonAI; python -m pytest tests/test_confluence.py -q`
Expected: FAIL — `cannot import name 'ob_retracement'`

- [ ] **Step 3: Write minimal implementation**

```python
def _ob_zone(df: pd.DataFrame):
    """(ob_lo, ob_hi, direction) for the last bull/bear impulse OB, else (None,None,None)."""
    if len(df) < 6:
        return None, None, None
    from strategies.aurum.structure import _pivots
    p_high, p_low = _pivots(df)
    closes = df["close"].to_numpy()
    # bull impulse: last pivot low -> current close above it
    if p_low and closes[-1] > p_low[-1][1]:
        base = int(p_low[-1][2])
        lo = min(df["low"].iloc[max(0, base - 1):base + 2])
        hi = max(df["high"].iloc[max(0, base - 1):base + 2])
        return float(lo), float(hi), "bull"
    # bear impulse: last pivot high -> current close below it
    if p_high and closes[-1] < p_high[-1][1]:
        base = int(p_high[-1][2])
        lo = min(df["low"].iloc[max(0, base - 1):base + 2])
        hi = max(df["high"].iloc[max(0, base - 1):base + 2])
        return float(lo), float(hi), "bear"
    return None, None, None


def ob_retracement(df: pd.DataFrame, now):
    """'long' when price pulled back into the bull OB zone, 'short' for bear, else None."""
    lo, hi, direction = _ob_zone(df)
    if lo is None:
        return None
    close = df["close"].iloc[-1]
    if lo <= close <= hi:
        return "long" if direction == "bull" else "short"
    return None
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd PythonAI; python -m pytest tests/test_confluence.py -q`
Expected: PASS (12 passed)

- [ ] **Step 5: Commit**

```bash
git add PythonAI/strategies/boom/confluence.py PythonAI/tests/test_confluence.py
git commit -m "feat(boom): order-block retracement confluence signal (TDD)"
```

---

## Task 5: Integração no engine — `run_boom` com gate de confluência (Python, TDD)

**Files:**
- Modify: `PythonAI/strategies/boom/engine.py`
- Test: `PythonAI/tests/test_boom_engine_confluence.py`

Design: `run_boom` ganha flag `confluence: bool = False`. Com `confluence=True` o gate passa a ser **disjuntivo**: qualquer 1 dos 4 sinais (`sweep_recent`, `poc_mitigated`, `volatility_moment`, `ob_retracement`) validado na janela pós-boom aprova a operação; o **lado sempre vem do SMA9×21 M5** (cross up → long, down → short), independente de qual sinal disparou. Sinal "bearish"/"bullish" no verdict = SMA9/21. `high_prob` vira **contagem de sinais válidos** (0..4) em vez de bool, para análise.

Nota: `m5_dir[i]` hoje é o **viés H1** (H1 bias em M5). No path confluência o lado NÃO usa esse viés — o SMA9/21 é calculado sobre `m5["close"]`.

- [ ] **Step 1: Write failing test**

```python
import pandas as pd

from strategies.boom.engine import run_boom
from strategies.boom.clock import tuple_marks


def _frame(freq, rows):
    idx = pd.date_range("2024-01-05 00:00", periods=len(rows), freq=freq)
    return pd.DataFrame(rows, index=idx)


def _happy_path_frames():
    """60 M5 bars 00:00-04:55 monotonic climb. POC signal fires once close
    exceeds session POC (~100.5); SMA9/21 goes long ~bar 20. Verified in probe."""
    m5 = _frame("5min", [
        {"high": c + 0.6, "low": c - 0.4, "close": c, "volume": 5}
        for k in range(60) for c in [100.0 + 0.02 * k]
    ])
    # H1/M15 minimal; confluence ignores them for side/gate
    h1 = _frame("1h", [{"high": 102.0, "low": 100.0, "close": 101.0}] * 3)
    m15 = _frame("15min", [{"high": 102.0, "low": 100.0, "close": 101.0}] * 3)
    return h1, m15, m5


def _constant_frames():
    """60 M5 bars, constant price: no pivot/sweep, POC == close (no side),
    flat vol -> no signals."""
    c = 100.0
    m5 = _frame("5min", [{"high": c, "low": c, "close": c, "volume": 5}] * 60)
    h1 = _frame("1h", [{"high": c, "low": c, "close": c}] * 3)
    m15 = _frame("15min", [{"high": c, "low": c, "close": c}] * 3)
    return h1, m15, m5


def test_confluence_gate_trades_on_valid_signal():
    h1, m15, m5 = _happy_path_frames()
    trades = run_boom(h1, m15, m5, marks=tuple_marks(((0, 0),)), wait_min=5, confluence=True)
    assert len(trades) >= 1
    # side comes from SMA9/21 (monotonic climb -> long), not from the signal level
    assert all(t.direction == "long" for t in trades)


def test_confluence_gate_silent_when_no_signal():
    h1, m15, m5 = _constant_frames()
    trades = run_boom(h1, m15, m5, marks=tuple_marks(((0, 0),)), wait_min=5, confluence=True)
    assert trades == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd PythonAI; python -m pytest tests/test_boom_engine_confluence.py -q`
Expected: FAIL — `TypeError: run_boom() got an unexpected keyword argument 'confluence'`

- [ ] **Step 3: Write minimal implementation**

```python
def _sma9_21_side(m5_close_win) -> str:
    """'long' if SMA9 > SMA21, 'short' if below, else None (window too short)."""
    sma9 = _sma(m5_close_win, 9)
    sma21 = _sma(m5_close_win, 21)
    if sma9 is None or sma21 is None:
        return None
    if sma9 > sma21:
        return "long"
    if sma9 < sma21:
        return "short"
    return None


def _confluence_signals(m5, m15, i, close_t) -> list:
    """List of valid confluence signals at bar i (each string aids analysis)."""
    from strategies.boom.confluence import (
        DETECT_BARS, sweep_recent, poc_mitigated, volatility_moment,
        ob_retracement,
    )
    valid = []
    window = m5.iloc[max(0, i - DETECT_BARS): i + 1]
    now = close_t.to_pydatetime()
    if sweep_recent(window, now, lookback_minutes=15):
        valid.append("sweep")
    if poc_mitigated(window, now):
        valid.append("poc")
    if volatility_moment(window, now, expansion_mult=1.5):
        valid.append("vol")
    ob_frame = m15.loc[m15.index <= close_t].iloc[-12:] if (m15.index <= close_t).any() else m15
    if ob_retracement(ob_frame, now):
        valid.append("ob")
    return valid
```

```python
def run_boom(h1, m15, m5, marks, wait_min: int = 5,
             max_zone_age_bars: int = 48, ema_cross: bool = False,
             outcome_bars: int = DEFAULT_OUTCOME_BARS,
             confluence: bool = False) -> list:
    """... (docstring existente) ...

    `confluence=True`: trigger = OR dos 4 sinais de confluência pós-boom
    (sweep/poc/vol/ob); lado = SMA9×21 M5 (ignora viés H1 e FVG).
    `high_prob` vira contagem de sinais válidos (0..4). Mutuamente exclusivo
    com `ema_cross` (assert).
    """
    assert not (confluence and ema_cross), "confluence and ema_cross are exclusive"
    h1_bias = compute_bias_series(h1, ma="sma", fast=21, slow=210)
    m5_dir = _h1_state_at_m5(h1_bias, m5.index)
    m15_zones = find_fvgs(m15)
    m5_atr_series = atr(m5, 5)

    trades = []
    for i in range(len(m5)):
        open_t = m5.index[i]
        close_t = open_t + pd.Timedelta(minutes=M5_MINUTES)

        marks_gate = in_postboom_window_until_next_mark(close_t.to_pydatetime(), marks, wait_min)
        if not marks_gate:
            continue

        window = m5.iloc[max(0, i - MOMENTUM_WINDOW): i + 1]
        if window.shape[0] < 7:
            continue

        if confluence:
            # side does NOT use m5_dir / H1 bias
            side = _sma9_21_side(m5["close"].iloc[max(0, i - 60): i + 1])
            if side is None:
                continue
            signals = _confluence_signals(m5, m15, i, close_t)
            if not signals:
                continue
            cand_dir = side
            direction = "bull" if cand_dir == "long" else "bear"
            atr5 = float(m5_atr_series.iloc[i])
            if not atr5 > 0.0:
                continue
            entry = float(window["close"].iloc[-1])
            if cand_dir == "long":
                sl = min(window["low"].iloc[-2], window["low"].iloc[-1]) - 0.25 * atr5
            else:
                sl = max(window["high"].iloc[-2], window["high"].iloc[-1]) + 0.25 * atr5
            risk = entry - sl if cand_dir == "long" else sl - entry
            if risk <= 0.0:
                continue
            recent_m15 = m15.loc[
                (m15.index >= close_t - pd.Timedelta(minutes=M15_MINUTES * TARGET_LOOKBACK_M15))
                & (m15.index <= close_t)
            ]
            if cand_dir == "long":
                target_swings = sorted(float(x) for x in recent_m15["high"].tolist())
                tp_floor = entry + 1.5 * risk
                tp = next((s for s in target_swings if s > entry and s >= tp_floor), tp_floor)
            else:
                target_swings = sorted(float(x) for x in recent_m15["low"].tolist())
                tp_floor = entry - 1.5 * risk
                tp = next((s for s in reversed(target_swings) if s < entry and s <= tp_floor), tp_floor)
            rr = (tp - entry) / risk if cand_dir == "long" else (entry - tp) / risk
            if rr < 1.5:
                continue
            exit_model = BoomExit(direction=cand_dir, entry=entry, sl=sl, tp=tp, rr=rr)
            sl_level = sl
            high_prob = len(signals)  # NEW: count of valid signals (0..4)
            entry_price = entry
        elif ema_cross:
            ...  # (bloco existente inalterado)
        else:
            ...  # (bloco FVG clássico inalterado; continua a usar m5_dir e choose_zone)

        # bloco compartilhado de outcome/verdict inalterado (usa entry_price,
        # entry, exit_model, sl_level, cand_dir, direction, high_prob)
        ...
```

⚠️ Implementação real: rodar a suite de regressão completa; o path `classic`/`ema_cross` deve permanecer byte-igual em comportamento (probe validou a geometria nova separadamente).

- [ ] **Step 4: Run test to verify it passes**

Run: `cd PythonAI; python -m pytest tests/test_boom_engine_confluence.py -q`
Expected: PASS (2 passed)

- [ ] **Step 5: Regression — toda a suite**

Run: `cd PythonAI; python -m pytest tests/ -q`
Expected: PASS (suite existente intacta; path `ema_cross`/`classic` sem mudança comportamental). Se quebrar, inspecionar com `-x`.

- [ ] **Step 6: Commit**

```bash
git add PythonAI/strategies/boom/engine.py PythonAI/tests/test_boom_engine_confluence.py
git commit -m "feat(boom): confluence OR-gate engine path (Python, TDD)"
```

---

## Task 6: Port MQL5 — indicadores `SweepDetector`, `VolumeProfile`, `OrderBlock`

**Files:**
- Create: `MQL5/Indicators/SweepDetector.mqh`
- Create: `MQL5/Indicators/VolumeProfile.mqh`
- Create: `MQL5/Indicators/OrderBlock.mqh`

Design: espelham o código Python validado nas Tasks 1/2/4 com a **mesma semântica**, style de `VWAPCalculator.mqh` (handle de símbolo/period, `Calculate()` por barra nova, arrays `Alligator`-like). Aqui **não há testes unitários MQL5**; a validação é por compilação (F7) + réplica do número de sinais do Python (Task 8).

- [ ] **Step 1: Reference the validated Python semantics**

Leia `MQL5/Indicators/VWAPCalculator.mqh` (padrão de classe) e as funções validadas em `PythonAI/strategies/boom/confluence.py` (versões FINAIS: `sweep_recent` com DETECT_BARS=40 e filtro por tempo de evento; `_poc_from_df` com bucket×0.25 por sessão desde 00:00; `_ob_zone` com `max(0, base-1)`).

- [ ] **Step 2: Create the three headers**

`SweepDetector.mqh`:
```cpp
// Mirrors PythonAI/strategies/aurum/structure.py find_sweeps() with event-window filter.
class CSweepDetector
  {
private:
   int               m_pivotLeft, m_pivotRight;
   datetime          m_from;        // DETECT_BARS tail start
   bool              m_initialized;
public:
   CSweepDetector(void) : m_pivotLeft(2), m_pivotRight(2), m_from(0), m_initialized(false) {}
   bool         Initialize(void)             { m_initialized=true; return true; }  // stateless
   bool         SweepRecent(const MqlRates &rates[], int total, const datetime now,
                            const int lookbackMinutes, const string &symbol);
  };
```
Funções internas (estáticas, dentro do .mqh ou num helper) replicam `_pivots` (identificar pivot high/low com janela 2-2 e condição vizinho estrito) e o scan `lows[j]<level && closes[j]>level` → coletar `(event_time, side)`. Retornar True se existe um evento com `now - event_time <= lookbackMinutes`. **Buscar apenas M5** (rates do handle M5).

`VolumeProfile.mqh`:
```cpp
// Mirrors PythonAI confluency _poc_from_df(): session buckets from 00:00, width 0.25.
class CVolumeProfile
  {
private:
   double   m_bucket;
   datetime m_sessionStart;
   string   m_symbol;
public:
   CVolumeProfile(void) : m_bucket(0.25), m_sessionStart(0), m_symbol("") { SetSymbolPointer(&m_symbol); }
   double   SessionPOC(const MqlRates &sessionRates[], int total);
   void     SetSessionStart(const datetime t);          // normalize to 00:00
   void     SetSymbol(const string &s)                  { m_symbol = s; }
  };
```
`SessionPOC` acumula `volume` por `round((high+low)/2 / 0.25)` e devolve o bucket de maior volume ×0.25; NaN se volume total ≤ 0.

`OrderBlock.mqh`:
```cpp
// Mirrors confluency _ob_zone(): last bull/bear impulse OB zone from M15 pivots.
class COrderBlock
  {
private:
   int m_pivotLeft, m_pivotRight;
public:
   COrderBlock(void) : m_pivotLeft(2), m_pivotRight(2) {}
   bool   Zone(const MqlRates &rates[], int total, double &obLo, double &obHi, int &dir);
   // dir: 1=bull, -1=bear, 0=none
  };
```
`Zone` replica `_ob_zone` (close atual > pivot low → zona bull = min/max das barras `base-1..base+1`; close < pivot high → bear). `max(0, base-1)` aplicado.

- [ ] **Step 3: Compile**

MetaEditor F7 em `MQL5/Quan5.mq5` (os headers são `#include`-idos por ele). Esperado: 0 erros, 0 warnings novos.

- [ ] **Step 4: Commit**

```bash
git add MQL5/Indicators/SweepDetector.mqh MQL5/Indicators/VolumeProfile.mqh MQL5/Indicators/OrderBlock.mqh
git commit -m "feat(boom): MQL5 confluence detectors (sweep, volume profile, order block)"
```

---

## Task 7: Requisitos de janela e direção no MQL5 — `BoomClock` teto + `BoomStrategyEngine` gate confluência

**Files:**
- Modify: `MQL5/Filters/BoomClock.mqh` — `IsPostBoomWindowUntilNextMark` ganha parâmetro `maxMinutesAfterMark` (teto; 0 = sem teto, comportamento atual)
- Modify: `MQL5/Engines/BoomStrategyEngine.mqh` — novo path de confluência em `EvaluateInternal`

Design MQL5 espelha o Python Task 5: janela `[mark + wait, mark + maxWindow]`, lado = SMA9/21 M5 (novo helper `EmaCrossSide`), gate = OR dos 4 detectores validados por handle M5/M15.

- [x] **Step 1: `BoomClock.mqh`**

Localizar `IsPostBoomWindowUntilNextMark` (hoje ~:144). Assinatura:
```cpp
bool IsPostBoomWindowUntilNextMark(const datetime now, const MqlRates &rates,
                                   const int waitMin, const int maxWindowMin) const;
```
Semântica: retorna true se `now - mark >= wait*60` (igual hoje) **e** se `maxWindowMin > 0` → `now - mark <= maxWindowMin*60`. Se `maxWindowMin <= 0` conserva o comportamento "until next mark". Atualizar todos os chamadores (compilação obriga).

- [x] **Step 2: `BoomStrategyEngine.mqh` helper de lado SMA9/21**

Adicionar método privado (estilo `MomentumOk`, sem dependência de handle se possível, mas permitido handle M5):
```cpp
int EmaCrossSide(const MqlRates &rates, const int total) const;
// 1=long (SMA9>SMA21 && cross up), -1=short (SMA9<SMA21 && cross down), 0=none
```
Reutilizar lógica já existente em `EvaluateEmaCross` (se houver função de SMA) ou calcular inline com médias móveis simples sobre `close`.

- [x] **Step 3: Path de confluência em `EvaluateInternal`**

Adicionar branch `if (m_useConfluence)` no `EvaluateInternal` (após o gate `IsPostBoomWindow...`):
```cpp
if (m_useConfluence)
  {
   int side = EmaCrossSide(m5Rates, m5Total);
   if (side == 0) return NoSignal("confluence: sma9/21 side none");
   const datetime now = ...;
   const int maxWin = m_entryWindowMaxMin;      // novo param (Task 8)
   if (!m_clock.IsPostBoomWindowUntilNextMark(now, m5Rates, m_entryHoldbackMin,
                                              m_entryWindowMaxMin))
      return NoSignal("confluence: out of post-boom window");
   bool ok = m_sweep.SweepRecent(m5Rates, m5Total, now, m_sweepMinutes, symbol)
          || m_volProfile.SessionPOC(...) > 0  // comparar with close
          || m_volMoment ...                    // range >= mult*atr5
          || m_orderBlock.Zone(m15Rates, m15Total, obLo, obHi, dir) &&
             (dir==1 ? close<=obHi && close>=obLo : close>=obLo && close<=obHi);
   if (!ok) return NoSignal("confluence: no valid signal");
   // montar entrada (SL extremo oposto + buffer ATR5, TP swing M15, RR>=1.5)
   return BuildSignal(...);   // reutilizar TargetSwings existente
  }
```
Direções internas: `side>0` → bullish/long; senão bearish/short. **Não** chamar `BiasDirection`/`ChooseZone` neste path.

- [x] **Step 4: Compile + revisão de coerência**

F7 no MetaEditor → 0 erros. Conferir que chamadores de `IsPostBoomWindowUntilNextMark` (Quan5.mq5 e BoomManager) foram atualizados com o novo parâmetro.

- [x] **Step 5: Commit**

```bash
git add MQL5/Filters/BoomClock.mqh MQL5/Engines/BoomStrategyEngine.mqh
git commit -m "feat(boom): post-boom window cap + confluence OR-gate in engine (MQL5)"
```
_(commit `60a1bea`) — nota: o diff também carrega trabalho pendente do plano respect-all (offset Angola→MT5, full-cycle/EMA9), decisão do usuário adotada.

---

## Task 8: Config, wiring e validação cruzada — `RobotConfig`, `Quan5.mq5`, replicador de sinais

**Files:**
- Modify: `MQL5/Config/RobotConfig.mqh` — novos inputs BOOM + `ValidateConfig()`
- Modify: `MQL5/Quan5.mq5` — wiring dos detectores no branch BOOM
- Modify: `PythonAI/run_boom_validation.py` (ou script análogo) — replicador de sinais para cross-check

- [x] **Step 1: Novos `input` no `RobotConfig.mqh`** (à direita dos existentes BOOM `InpBoomEntryWindowMin` etc.)

```cpp
input bool   InpBoomUseConfluenceFilter = true;   // gate L3 = OR de 4 sinais pós-boom
input int    InpBoomSweepMinutes         = 15;    // janela de sweep de liquidez (M5)
input double InpBoomVolExpansionMult     = 1.5;   // range/ATR5 mínimo p/ volatilidade do momento
input double InpBoomOBLevel1             = 0.88;  // (reservado p/ fib; não usado nas detectors atuais)
input double InpBoomOBLevel2             = 0.95;
input bool   InpBoomUseH1BiasWeight      = true;  // H1 vira PESO (penaliza confidence), não gate — reservado
```
`ValidateConfig()`: WARN quando confluence+emacross simultâneos (emacross ignorado), assert `InpBoomSweepMinutes > 0` e `InpBoomVolExpansionMult >= 1.0`.

- [x] **Step 2: Wiring no `Quan5.mq5`** (branch BOOM)

Detectores já são membros internos do `CBoomStrategyEngine` (Task 7) — setters de referência desnecessários. Wiring = `boom.SetConfluence(InpBoomUseConfluenceFilter, 0, InpBoomSweepMinutes, InpBoomVolExpansionMult)` com cap=0 (full-cycle = paridade Python).

- [x] **Step 3: Replicador de sinais Python p/ cross-check**

`PythonAI/run_boom_validation.py`: flags `--confluence` + `--signals PATH`; `replicate_confluence_signals()` emite por barra M5 na janela full-cycle pós-boom o lado SMA9/21 e os sinais válidos (`sweep/poc/vol/ob`). 3 testes novos (2 replicador + 1 validate confluence).

- [x] **Step 4: Compile + validação cruzada**

Compilação limpa (0 erros / 17 warnings pré-existentes InfoPanel). Backtest headless com cross-check vs replicador fica para a verificação final (Task 10) quando houver dados/terminal disponível.

- [x] **Step 5: Commit**

```bash
git add MQL5/Config/RobotConfig.mqh MQL5/Quan5.mq5 PythonAI/run_boom_validation.py PythonAI/tests/test_run_boom_validation.py
git commit -m "feat(boom): confluence config+wiring + python signal replicator"
```
_(commit `f16097f`; inclui `run_boom_validation.py` untracked do plano respect-all — decisão do usuário adotada)_

---

## Task 9 (CRÍTICA): Corrigir `EMERGENCY SHUTDOWN` irreversível do RiskEngine

**Files:**
- Modify: `MQL5/Engines/RiskEngine.mqh`

**Contexto do bug:** `m_shutdownFlag` é setado por `CheckCircuitBreakers()` e **nunca resetado** (só no construtor). Com flag setado, `OnTick` retorna sem avaliar nada → EA deixa de operar para sempre até recompilar. Achado correlaciona com o silêncio de fev→set/2026 no teste 3.

- [x] **Step 1: Confirmar a localização**

`m_shutdownFlag` setado em RiskEngine.mqh:108 (emergency equity stop), lido em `IsBlocked`/`IsShutdown` e no `OnTick` do Quan5 (linha 391). O early-return no topo de `CheckCircuitBreakers` (linha 95) impedia o daily reset de rodar → flag nunca resetava.

- [x] **Step 2: DECISÃO DO USUÁRIO — escolher semântica antes de implementar**

**Escolhida: Opção 1 — failsafe com auto-reset por sessão** (aprovada pelo usuário).

- [x] **Step 3: Implementar conforme decisão + testes de compilação**

Daily reset movido para o **topo** de `CheckCircuitBreakers` (antes do early-return `if(m_shutdownFlag)`): quando `dt.day != m_lastResetDay`, limpa `m_shutdownFlag` e volta `RISK_EMERGENCY`→`RISK_NORMAL`. Os checks de drawdown só rodam depois do reset. Compilação: 0 erros / 17 warnings (pré-existentes InfoPanel).

- [x] **Step 4: Commit**

```bash
git add MQL5/Engines/RiskEngine.mqh
git commit -m "fix(risk): reset EMERGENCY SHUTDOWN per session (option 1)"
```
_(commit `d27c86c`; inclui mudanças pré-existentes do RiskEngine — m_magic/maxRiskPerLegPct, decisão do usuário adotada)_

---

## Task 10: Closed-loop — backtest completo + review

- [ ] **Step 1:** Rodar suite Python completa: `cd PythonAI; python -m pytest tests/ -q` → tudo verde.
- [ ] **Step 2:** Compilar MQL5 (F7) → 0 erros; copiar `Quan5.ex5` p/ terminal.
- [ ] **Step 3:** Backtest headless 2026.01.01→2026.09.20 com `InpBoomUseConfluenceFilter=true` (config nova) e comparar com o teste 3 (FVG clássico): métricas de trades/sinais, cobertura de booms, e respeito ao RR≥1.5.
- [ ] **Step 4:** Solicitar code review (superpawers-reviewer) no diff completo; corrigir achados; re-rodar Step 1-2.
- [ ] **Step 5:** Atualizar spec com resultados medidos (taxa de booms com trade, sinais dominantes sweep/poc/vol/ob) e fechar como approved/implemented.

---

## Definições de pronto (Definition of Done)

1. Python: `pytest tests/ -q` verde (12 testes confluência + suite existente).
2. MQL5: F7 compila `Quan5.mq5` com 0 erros.
3. Backtest headless roda de 2026.01.01→2026.09.20 com o filtro novo ativo e o relatório de sinais bate com o replicador Python.
4. Decisão do RiskEngine (Task 9) aprovada pelo usuário; implementada conforme.
5. Diff revisado (reviewer) sem achados críticos.

---

## STATUS (execução)

- [x] Tasks 1–9 — código implementado e commitado (série `797e384` → `f16097f` → `d27c86c`).
- [x] Extensões adotadas no working tree (evolução posterior): timeframes M1/M5/H1, `InpBoomMinConfluence=2`, `InpBoomMinSlAtrMult=1.0`, `InpBoomCycleEnable=false`.
- [ ] Task 10 — closed-loop (backtest completo + code review + fechamento da spec) ainda pendente.