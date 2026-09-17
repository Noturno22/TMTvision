# AURUM Engine Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpawers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Estrategia AURUM XAUUSD em Python, validada por walk-forward com PF>1.3 e Sharpe>1.2 em OOS continuo.

**Architecture:** 4 camadas (relogio CLOCK + vies H1 + estrutura SMC M15 + confirmacao M5) com unanimidade; backtester OHLC com custos; walk-forward; relatorio.

**Tech Stack:** Python 3.11+ (venv `PythonAI/.venv`: pandas 3.0.5, numpy 2.5.3, pytest 9.1.1) — sem libs pesadas.

**Spec:** `.superpawers/specs/2026-09-17-aurum-engine-design.md`

**Convencoes:** Timestamps naive = hora servidor Exness. Ouro: point=0.01, pip=0.10. Precos em dolares. TDD: teste falha -> implementa -> passa -> commit.

---

### Task 1: Pacote `strategies/aurum` + utilitarios de tempo

**Files:**
- Create: `PythonAI/strategies/__init__.py`
- Create: `PythonAI/strategies/aurum/__init__.py`
- Create: `PythonAI/strategies/aurum/timeutil.py`
- Test: `PythonAI/tests/timeutil_test.py`
- Create: `PythonAI/pytest.ini`

- [ ] **Step 1: escrever teste de `timeutil`** (normalizacao de timestamps MT5)

```python
# tests/timeutil_test.py
import datetime as dt
from strategies.aurum.timeutil import parse_mt5_time

def test_parse_mt5_time():
    t = parse_mt5_time("2024.01.05", "12:30")
    assert t == dt.datetime(2024, 1, 5, 12, 30)

def test_parse_mt5_time_no_padding():
    t = parse_mt5_time("2024.01.05", "9:5")
    assert t == dt.datetime(2024, 1, 5, 9, 5)
```

- [ ] **Step 2: rodar e ver falha** — Run: `& PythonAI\.venv\Scripts\python.exe -m pytest PythonAI/tests/timeutil_test.py -q` -> FAIL (module not found)
- [ ] **Step 3: implementar**

```python
# timeutil.py
import datetime as dt

def parse_mt5_time(date_str: str, time_str: str) -> dt.datetime:
    d = date_str.replace(".", "-") if "." in date_str else date_str
    return dt.datetime.fromisoformat(f"{d} {time_str}")
```

- [ ] **Step 4: rodar e ver passar** -> PASS (2 passed)
- [ ] **Step 5: commit** — `git add PythonAI && git commit -m "feat: aurum package + timeutil"`
- [ ] **Step 6: criar `pytest.ini`** com `[pytest] testpaths = tests` e `pythonpath = .`, rodar pytest em `PythonAI/` para confirmar 2 testes descobertos.

---

### Task 2: CLOCK — marcas e beats (camada temporal)

**Files:**
- Create: `PythonAI/strategies/aurum/clock.py`
- Test: `PythonAI/tests/clock_test.py`

- [ ] **Step 1: teste**

```python
import datetime as dt
from pathlib import Path
from strategies.aurum.clock import load_marks, is_clock_beat

MARKS = [(0, 30), (1, 15), (2, 0), (23, 45)]

def test_load_marks_from_md(tmp_path):
    f = tmp_path / "CLOCK.md"
    f.write_text("00:30  perto do fim\n01:15  manha\n23:45  fim do dia\n", encoding="utf-8")
    assert load_marks(f) == [(0, 30), (1, 15), (23, 45)]

def test_beat_exact():
    assert is_clock_beat(dt.datetime(2024, 1, 5, 1, 15), MARKS, tolerance_minutes=0) is True
    assert is_clock_beat(dt.datetime(2024, 1, 5, 1, 16), MARKS, tolerance_minutes=0) is False

def test_beat_with_tolerance():
    assert is_clock_beat(dt.datetime(2024, 1, 5, 1, 17), MARKS, tolerance_minutes=5) is True
    assert is_clock_beat(dt.datetime(2024, 1, 5, 1, 21), MARKS, tolerance_minutes=5) is False

def test_beat_on_real_clock_md():
    marks = load_marks(Path("..") / "CLOCK.md")
    assert len(marks) == 32
    assert is_clock_beat(dt.datetime(2024, 1, 5, 0, 30), marks) is True
```

- [ ] **Step 2: rodar e ver falhar**
- [ ] **Step 3: implementar** — `load_marks(path)`: regex `^\s*(\d{1,2}):(\d{2})`, retorna lista deduplicada ordenada de `(h,m)`. `is_clock_beat(dt, marks, tolerance_minutes=0)`: True se existe mark com distancia em minutos (comparando time-of-day, ciclica a meia-noite) <= tolerance.

```python
import re
import datetime as dt
from pathlib import Path

_MARK_RE = re.compile(r"^\s*(\d{1,2}):(\d{2})")

def load_marks(path) -> list:
    marks = set()
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = _MARK_RE.match(line)
        if m:
            marks.add((int(m.group(1)), int(m.group(2))))
    return sorted(marks)

def _minute_of_day(t: dt.time) -> int:
    return t.hour * 60 + t.minute

def is_clock_beat(dt_naive, marks, tolerance_minutes: int = 0) -> bool:
    cur = _minute_of_day(dt_naive.time())
    for h, mm in marks:
        mark = h * 60 + mm
        dist = min(abs(cur - mark), 1440 - abs(cur - mark))
        if dist <= tolerance_minutes:
            return True
    return False
```

- [ ] **Step 4: rodar e ver passar** (5 passed; inclui len==32 lido do CLOCK.md real — path relativo a `PythonAI/` ao rodar pytest la)
- [ ] **Step 5: commit**

---

### Task 3: L1 — Vies de Sessao H1 (`bias.py`)

**Files:**
- Create: `PythonAI/strategies/aurum/bias.py`
- Test: `PythonAI/tests/bias_test.py`

- [ ] **Step 1: teste** (fixtures H1 pequenos, deterministicos)

```python
import pandas as pd
from strategies.aurum.bias import compute_bias

def _h1(closes, opens=None, highs=None, lows=None):
    n = len(closes)
    idx = pd.date_range("2024-01-01", periods=n, freq="1h")
    opens = opens or [c for c in closes]
    highs = highs or [c + 1.0 for c in closes]
    lows = lows or [c - 1.0 for c in closes]
    return pd.DataFrame({"open": opens, "high": highs, "low": lows, "close": closes, "volume": 100.0}, index=idx)

def test_bull_trend():
    df = _h1([100 + i * 0.5 for i in range(120)])
    b = compute_bias(df)
    assert b.direction == "bull"

def test_bear_trend():
    df = _h1([200 - i * 0.5 for i in range(120)])
    b = compute_bias(df)
    assert b.direction == "bear"

def test_neutral_flat():
    df = _h1([100.0] * 60)
    b = compute_bias(df)
    assert b.direction == "neutral"

def test_dead_regime():
    df = _h1([100 + (i % 2) * 0.01 for i in range(80)])
    b = compute_bias(df)
    assert b.regime == "dead"
```

- [ ] **Step 2: ver falhar**
- [ ] **Step 3: implementar** — EMA20/50 sobre close (`ewm(span, adjust=False)`), dead-zone |ema20-ema50| < `0.10 * atr14` -> neutral; regime via atr14: `atr < p25` do rolling 200 -> `dead`, `atr > p97` -> `spike`, senao `normal`. VWAP diario: `close < vwap -> discount`, `> vwap -> premium`. ATR aproximado por `close.diff().abs().rolling(14).mean()`. Direcao final: bull se ema20 > ema50; tambem `|prev_close - ema20| < 0.05*atr` -> neutral. Campo `preference`: long preferido em discount, short em premium.
- [ ] **Step 4: ver passar** (4 passed)
- [ ] **Step 5: commit**

---

### Task 4: Motores de indicadores (`indicators.py`)

**Files:**
- Create: `PythonAI/strategies/aurum/indicators.py`
- Test: `PythonAI/tests/indicators_test.py`

- [ ] **Step 1: teste**

```python
import pandas as pd
from strategies.aurum.indicators import ema, atr, vwap_session

def test_ema():
    s = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
    e = ema(s, 2)
    assert abs(e.iloc[-1] - 4.6316) < 1e-3   # ema(2) adjust=False

def test_atr_positive():
    df = pd.DataFrame({"high": [10, 11, 12], "low": [9, 9.5, 10], "close": [9.5, 10.5, 11.5]})
    a = atr(df, 2)
    assert a.iloc[-1] > 0

def test_vwap_first_bar_typical_price():
    idx = pd.date_range("2024-01-01", periods=2, freq="1h")
    df = pd.DataFrame({"high": [10, 11], "low": [8, 9], "close": [10, 10], "volume": [100, 100]}, index=idx)
    v = vwap_session(df)
    assert abs(v.iloc[0] - (10 + 8 + 10) / 3) < 1e-9
```

- [ ] **Step 2: ver falhar**
- [ ] **Step 3: implementar** — `ema(series, span)`, `atr(df, period)` com TR=max(h-l,|h-pc|,|l-pc|) e media de Wilder `ewm(alpha=1/period, adjust=False)`, `vwap_session(df)`: groupby de dia; tp=(h+l+c)/3; vwap cumulativo = cumsum(tp*v)/cumsum(v); primeiro bar do dia igual tp.
- [ ] **Step 4: ver passar**
- [ ] **Step 5: commit**

---

### Task 5: L2 — Estrutura SMC M15 (`structure.py`)

**Files:**
- Create: `PythonAI/strategies/aurum/structure.py`
- Test: `PythonAI/tests/structure_test.py`

- [ ] **Step 1: teste**

```python
import pandas as pd
from strategies.aurum.structure import find_sweeps, bos_breaks, find_fvgs, choose_zone

def _m15(rows):
    idx = pd.date_range("2024-01-01", periods=len(rows), freq="15min")
    return pd.DataFrame({"open": [r[0] for r in rows], "high": [r[1] for r in rows],
                         "low": [r[2] for r in rows], "close": [r[3] for r in rows],
                         "volume": [100] * len(rows)}, index=idx)

def test_sweep_high_detected():
    rows = [(100,100,100,100),(100,102,99,101),(101,103,100,102),(102,105,101,104),
            (103,104,100,101),(100,101,99,100),(99,100,98,99)]
    df = _m15(rows)
    sw = find_sweeps(df, lookback=5)
    assert any(s.side == "high" for s in sw)

def test_bull_bos():
    rows = [(100,100,100,100),(100,104,99,103),(102,105,101,104),(104,104,102,103),
            (103,103,100,101),(102,102,100,101),(101,106,103,107)]
    df = _m15(rows)
    b = bos_breaks(df, direction="bull", lookback=6)
    assert len(b) >= 1

def test_bullish_fvg_zone():
    rows = [(99,100,98,99),(99.5,102,99.5,101),(101,102,101,101.5),
            (101.5,103,100,102),(100,101,99.5,100.5)]
    df = _m15(rows)
    f = find_fvgs(df)
    assert any(z.direction == "bull" and z.top == 101 and z.bottom == 100 for z in f)

def test_no_zone_in_dull_market():
    df = _m15([(100, 101, 99, 100)] * 30)
    assert find_fvgs(df) == []
```

- [ ] **Step 2: ver falhar**
- [ ] **Step 3: implementar**: fractals com `left=2,right=2` via rolling; `find_sweeps(df, lookback)`: para cada fractal swing high recente, barra com `high > swing_high` e `close < swing_high` -> sweep(side=high); simetrico para low; `bos_breaks(df, direction, lookback)`: swing de direcao oposta recente nao quebrado + close rompe; `find_fvgs(df)`: vela i e i+2, bull se `low(i+2) > high(i)` -> zone(bottom=high(i), top=low(i+2)); bear simetrico `high(i+2) < low(i)`; `choose_zone(zones, direction, prev_close, atr5)`: validas se nao-testada e idade <= 48 barras M15, escolhe a mais proxima do preco.
- [ ] **Step 4: ver passar** — ajustar series se a semantica do fractal (2 esq/2 dir) precisar de mais barras de ambiente.
- [ ] **Step 5: commit**

---

### Task 6: L3 — Confirmacao M5 (`confirmation.py`)

**Files:**
- Create: `PythonAI/strategies/aurum/confirmation.py`
- Test: `PythonAI/tests/confirmation_test.py`

- [ ] **Step 1: teste** — sinal LONG quando preco retoma zona bull e candle final e pin/engulfing com absorcao; NONE caso contrario.

```python
import pandas as pd
from strategies.aurum.structure import Zone
from strategies.aurum.confirmation import confirm_signal

def _m5(rows):
    idx = pd.date_range("2024-01-05", periods=len(rows), freq="5min")
    return pd.DataFrame({"open": [r[0] for r in rows], "high": [r[1] for r in rows],
                         "low": [r[2] for r in rows], "close": [r[3] for r in rows],
                         "volume": [100] * len(rows)}, index=idx)

Z = Zone(direction="bull", bottom=100.0, top=101.0, sl_level=99.5,
         created=pd.Timestamp("2024-01-05 09:00"), age=1)

def test_long_signal_in_zone_with_pinbar():
    df = _m5([(100.5,101.2,100.4,100.8),(100.8,101.0,100.2,100.9),(100.9,101.0,100.1,100.95),
              (100.95,101.0,100.4,100.85),(100.6,101.2,99.8,101.1)])
    sig = confirm_signal(df, Z)
    assert sig is not None and sig.direction == "long"

def test_no_signal_outside_zone():
    df = _m5([(99.0,99.5,98.8,99.2),(99.2,99.6,98.9,99.3)] * 3)
    assert confirm_signal(df, Z) is None

def test_absorption_required():
    df = _m5([(100.5,100.8,100.4,100.6),(100.6,101.0,100.5,100.9),(100.9,102.0,100.8,101.9)])
    assert confirm_signal(df, Z) is None
```

- [ ] **Step 2: ver falhar**
- [ ] **Step 3: implementar** — `confirm_signal(df_m5, zone, atr5=None)`: avalia ultimas 3 barras M5; entrada na zona se alguma das ultimas 3 sobrepoe `[zone.bottom, zone.top]` (bull) ou `[zone.top, zone.bottom]` (bear). Absorcao: range da ultima barra <= `0.6 * ATR5` (fallback desvio) e movimento acumulado das 3 ultimas menor que o impulso anterior. Candle de confirmacao: pin bar (wick na direcao >= 2x body) ou engulfing na direcao. Retorna `SignalCandidate(direction, entry_time=ultima barra, entry_price=close)`.
- [ ] **Step 4: ver passar**
- [ ] **Step 5: commit**

---

### Task 7: Saida e risco (`order.py`)

**Files:**
- Create: `PythonAI/strategies/aurum/order.py`
- Test: `PythonAI/tests/order_test.py`

- [ ] **Step 1: teste**

```python
from strategies.aurum.order import build_exit

def test_long_rr_ge_15():
    e = build_exit("long", 100.5, zone_top=101.0, zone_bottom=100.0, sl_level=99.0,
                   atr5=0.4, target_swings=[103.0])
    assert e.sl < 100.5 and e.tp > 100.5 and e.rr >= 1.5 and e.accept is True

def test_rr_below_min_rejected():
    e = build_exit("long", 100.5, zone_top=101.0, zone_bottom=100.0, sl_level=100.45,
                   atr5=0.2, target_swings=[100.9])
    assert e.rr < 1.5 and e.accept is False
```

- [ ] **Step 2: ver falhar**
- [ ] **Step 3: implementar** — para long: `sl = sl_level - atr5 * 0.25` (buffer), `risk = entry - sl`; `tp = min(target_swings acima)` se >= `entry + 1.5*risk`, senao `tp = entry + 1.5*risk` (RR floor); `rr = (tp - entry) / risk`; `accept = rr >= 1.5`. Simetrico short. `ExitModel(direction, sl, tp, rr, accept)`.
- [ ] **Step 4: ver passar**
- [ ] **Step 5: commit**

---

### Task 8: Motor AURUM (`engine.py`)

**Files:**
- Create: `PythonAI/strategies/aurum/engine.py`
- Test: `PythonAI/tests/engine_test.py`

- [ ] **Step 1: teste** — caso simples: sem beat nas marcas -> 0 trades (deterministico); caminho feliz com beat + confirmacao -> 1 trade long.

```python
import pandas as pd, datetime as dt
from pathlib import Path
from strategies.aurum.engine import run_aurum
from strategies.aurum.clock import load_marks

def _h1():
    idx = pd.date_range("2024-01-05 00:00", periods=24, freq="1h")
    base = [100 + i * 0.5 for i in range(24)]
    return pd.DataFrame({"open": base, "high": [b+1 for b in base], "low": [b-1 for b in base],
                         "close": [b + 0.4 for b in base], "volume": [100]*24}, index=idx)

def _m15():
    idx = pd.date_range("2024-01-05 00:00", periods=96, freq="15min")
    base = [100 + i * 0.1 for i in range(96)]
    return pd.DataFrame({"open": base, "high": [b+0.3 for b in base], "low": [b-0.3 for b in base],
                         "close": [b + 0.05 for b in base], "volume": [100]*96}, index=idx)

def _m5():
    idx = pd.date_range("2024-01-05 00:00", periods=300, freq="5min")
    base = [100 + i * 0.02 for i in range(300)]
    return pd.DataFrame({"open": base, "high": [b+0.5 for b in base], "low": [b-0.5 for b in base],
                         "close": [b + 0.1 for b in base], "volume": [100]*300}, index=idx)

def test_engine_no_beat_no_trades():
    marks = load_marks(Path("..") / "CLOCK.md")
    trades = run_aurum(_h1(), _m15(), _m5(), marks, tolerance_minutes=0)
    assert trades == []

def test_engine_happy_path():
    marks = [(0, 30)]
    # construir serie que gera zona bull, sweep, e vela M5 a fechar as 00:30 em confirmacao
    trades = run_aurum(_h1(), _m15(), _m5(), marks, tolerance_minutes=0)
    # (ajustado durante implementacao para pelo menos 1 trade determinístico)
    assert len(trades) >= 1
```

- [ ] **Step 2: ver falhar**
- [ ] **Step 3: implementar** — concatenacao de timeframes via `merge_asof`; por vela M5 t: se `is_clock_beat(close_time)`; L1 `compute_bias(h1_at_t)`; L2 `choose_zone(zones_at_t, direction)`; L3 `confirm_signal(m5_window)`; L4 `build_exit`; se aceitavel -> trade unico (1 posicao simultanea). Retorna lista de `Trade`.
- [ ] **Step 4: ver passar**
- [ ] **Step 5: commit**

---

### Task 9: Importador de dados (`data_loader.py`)

**Files:**
- Create: `PythonAI/backtesting/data_loader.py`
- Test: `PythonAI/tests/data_loader_test.py`

- [ ] **Step 1: teste**

```python
import datetime as dt
from backtesting.data_loader import load_mt5_csv, synthetic_ohlc

def test_load_mt5_csv(tmp_path):
    csv = ("DATE,TIME,OPEN,HIGH,LOW,CLOSE,TICKVOL,VOL,SPREAD\n"
           "2024.01.02,00:00,2050.00,2051.00,2049.00,2050.50,100,100,20\n"
           "2024.01.02,00:05,2050.50,2052.00,2050.00,2051.00,120,120,20\n")
    p = tmp_path / "XAUUSD_M5.csv"
    p.write_text(csv)
    df = load_mt5_csv(p)
    assert list(df.columns) == ["dt", "open", "high", "low", "close", "tickvol", "vol", "spread"]
    assert df.iloc[0]["dt"] == dt.datetime(2024, 1, 2, 0, 0)
    assert abs(df.iloc[1]["close"] - 2051.0) < 1e-9

def test_synthetic_ohlc_size():
    df = synthetic_ohlc(n_bars=1000, freq="5min")
    assert len(df) == 1000
    assert (df["high"] >= df[["open", "close"]].max(axis=1)).all()
```

- [ ] **Step 2: ver falhar**
- [ ] **Step 3: implementar** — parse do CSV MT5 (cabecalhos DATE,TIME,OPEN,HIGH,LOW,CLOSE,TICKVOL,VOL,SPREAD), coluna `dt`; `synthetic_ohlc(n_bars, freq, start=None, seed=None)` gera passeio aleatorio geometrico com high/low coerentes (deterministico por seed).
- [ ] **Step 4: ver passar**
- [ ] **Step 5: commit**

---

### Task 10: Backtester OHLC com custos (`backtester.py`)

**Files:**
- Create: `PythonAI/backtesting/backtester.py`
- Test: `PythonAI/tests/backtester_test.py`

- [ ] **Step 1: teste**

```python
import pandas as pd, datetime as dt
from backtesting.backtester import Backtester
from strategies.aurum.engine import Trade

def _m5():
    idx = pd.date_range("2024-01-05 00:00", periods=48, freq="5min")
    base = [100 + i * 0.05 for i in range(48)]
    return pd.DataFrame({"open": [b for b in base], "high": [b+0.3 for b in base],
                         "low": [b-0.3 for b in base], "close": [b+0.05 for b in base],
                         "volume": [100]*48}, index=idx)

def test_sl_hit_loss_with_costs():
    df = _m5()
    t = Trade(entry_time=df.index[5], direction="long", entry_price=df.iloc[5]["close"],
              sl=99.0, tp=105.0, rr=2.5)
    bt = Backtester(spread=0.2, slippage=0.05, risk_pct=0.005, gold_oz=100, balance=10000.0)
    out = bt.run([t], df)
    assert len(out.records) == 1 and out.records[0].pnl < 0
```

- [ ] **Step 2: ver falhar**
- [ ] **Step 3: implementar** — `Backtester(spread, slippage, risk_pct, gold_oz=100, balance=10000)`: por trade, walk M5 do entry; intrabar: `if low<=sl -> exit=sl` (piorado por slippage), `elif high>=tp -> exit=tp`, senao segue; fim -> close a mercado. Lot sizing: `risk_dollars = risk_pct * balance`, `lots = risk_dollars / (|entry - sl| * gold_oz)`; pnl = `(exit - entry) * gold_oz * lots` (direcao). Spread: entry na ask, exit na bid. Posicao unica. `BacktestResult(records)`.
- [ ] **Step 4: ver passar**
- [ ] **Step 5: commit**

---

### Task 11: Walk-forward (`walk_forward.py`)

**Files:**
- Create: `PythonAI/backtesting/walk_forward.py`
- Test: `PythonAI/tests/walk_forward_test.py`

- [ ] **Step 1: teste**

```python
import pandas as pd, datetime as dt
from backtesting.walk_forward import oos_chunks

def test_oos_chunks_empty_and_disjoint():
    idx = pd.date_range("2023-01-01", periods=9000, freq="5min")
    df = pd.DataFrame({"close": [1] * 9000}, index=idx)
    chunks = oos_chunks(df, chunk_days=7, warmup_days=30)
    assert len(chunks) >= 4
    first_oos = chunks[0]["oos"]
    assert first_oos.index[0].date() == dt.date(2023, 1, 31)
    for a, b in zip(chunks, chunks[1:]):
        assert a["oos"].index.max() < b["oos"].index.min()
```

- [ ] **Step 2: ver falhar**
- [ ] **Step 3: implementar** — `oos_chunks(df, chunk_days, warmup_days)`: primeira OOS comeca apos `warmup_days`; cada chunk = warmup (indicadores) + chunk OOS; sem sobreposicao de OOS.
- [ ] **Step 4: ver passar**
- [ ] **Step 5: commit**

---

### Task 12: Relatorio (`report.py`)

**Files:**
- Create: `PythonAI/backtesting/report.py`
- Test: `PythonAI/tests/report_test.py`

- [ ] **Step 1: teste**

```python
import pandas as pd, datetime as dt
from backtesting.report import compute_metrics, annual_table

def test_compute_metrics():
    records = pd.DataFrame({"exit_time": pd.date_range("2024-02-01", periods=10, freq="D"),
                            "pnl": [100, 100, -20, -20, 100, 200, -50, 150, -30, 40]})
    m = compute_metrics(records)
    assert m["win_rate"] == 0.6 and m["n_trades"] == 10
    assert m["profit_factor"] > 1.0 and m["sharpe"] is not None and m["max_drawdown"] > 0

def test_annual_table():
    records = pd.DataFrame({"exit_time": pd.to_datetime(["2023-05-01", "2024-05-01", "2024-08-01"]),
                            "pnl": [10, 20, 30]})
    t = annual_table(records)
    assert sorted(t["year"]) == [2023, 2024]
```

- [ ] **Step 2: ver falhar**
- [ ] **Step 3: implementar** — `compute_metrics(records)`: n_trades, win_rate, gross_profit, gross_loss, profit_factor, net, expectancy, sharpe (diario: agregar pnl por dia, mean/std * sqrt(365)); max_drawdown (~equity cumulada). `annual_table` por ano {year, n, pf, win_rate, net, sharpe, mdd}. `write_markdown_report(path, metrics, annual, config)`.
- [ ] **Step 4: ver passar**
- [ ] **Step 5: commit**

---

### Task 13: Pipeline completo + smoke test

**Files:**
- Create: `PythonAI/run_validation.py` — orquestrador: le `Backtests/Data/XAUUSD_*.csv`, constroi timeframes, roda walk-forward, escreve relatorio.
- Create: `PythonAI/backtesting/build_dataset.py` — M5 -> M15/H1 via resample.
- Create: `PythonAI/README.md` — documenta exportacao real de dados MT5 Exness.

- [ ] **Step 1: smoke test sintetico** — 2 anos de synthetic_ohlc M5, build_dataset, run_validation -> relatorio gerado.
- [ ] **Step 2: rodar suíte toda** — `& PythonAI\.venv\Scripts\python.exe -m pytest PythonAI/tests -q` -> 35+ passed, 0 failed.
- [ ] **Step 3: commit** — `feat: aurum validation pipeline + report`

## Fora de escopo desta iteracao
- Port MQL5, dashboard, IA (fases futuras).
- Otimizacao de parametros (anti-overfitting: parametros fixos do spec).