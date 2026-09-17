# MT5 Day Trading Robot — Institutional-Grade Architecture

**Version:** 1.0 | **Standard:** Quant Hedge Fund / Production EA  
**Platform:** MetaTrader 5 · MQL5 · Python 3.11+ · PostgreSQL · Next.js

---

## 1. System Overview

This architecture defines a professional, modular algorithmic trading system built around a **Trend Following + Pullback + Volatility Confirmation** strategy. The design follows clean architecture principles: business logic is fully decoupled from execution, every module has a single responsibility, and all interfaces are defined before implementation begins.

The system is structured in four physical tiers:

| Tier | Technology | Responsibility |
|---|---|---|
| Core EA | MQL5 | Signal generation, risk, execution, trade management |
| AI Layer | Python 3.11+ | Analytics, ML (future), backtesting, API |
| Persistence | PostgreSQL + file logs | Trade journal, metrics, structured exports |
| Dashboard | Next.js | Real-time monitoring, reporting |

---

## 2. Folder Structure

```
/MT5-ROBOT/
│
├── /MQL5/                          # MetaTrader 5 EA source (deployed to MT5 data folder)
│   ├── /Core/
│   │   ├── Interfaces/             # Pure interface definitions (IMarketData, ITrend, …)
│   │   ├── Types/                  # Shared enums, structs, constants
│   │   └── EventBus.mqh            # Internal pub/sub event dispatcher
│   │
│   ├── /Engines/
│   │   ├── MarketDataEngine.mqh    # Candle, tick, ATR, spread, volume, session state
│   │   ├── TrendEngine.mqh         # EMA, VWAP, BOS, HH/HL, momentum
│   │   ├── VolatilityEngine.mqh    # ATR context, spread filter, candle expansion
│   │   ├── EntryStrategyEngine.mqh # Confluence validation, setup detection
│   │   ├── RiskEngine.mqh          # Position sizing, drawdown guard, shutdown
│   │   └── TradeEngine.mqh         # Open, trail, breakeven, partial close, exit
│   │
│   ├── /Filters/
│   │   ├── SessionFilter.mqh       # London, NY, overlap, rollover avoidance
│   │   └── NewsFilter.mqh          # High-impact event blackout (mock-ready)
│   │
│   ├── /AI/
│   │   └── AIDecisionStub.mqh      # Pass-through interface for future ML integration
│   │
│   ├── /Indicators/
│   │   ├── EMAWrapper.mqh          # Wrapped iMA handle with caching
│   │   ├── VWAPCalculator.mqh      # Session VWAP calculation
│   │   └── ATRWrapper.mqh          # Wrapped iATR handle
│   │
│   ├── /Logging/
│   │   ├── FileLogger.mqh          # CSV / JSON file-based logging
│   │   └── DBLogger.mqh            # Socket-based log forwarding to Python API
│   │
│   ├── /Config/
│   │   └── RobotConfig.mqh         # All input parameters, defaults, validation
│   │
│   └── MT5Robot.mq5                # Main EA entry point (OnInit / OnTick / OnDeinit)
│
├── /PythonAI/
│   ├── /analytics/
│   │   ├── performance.py          # Sharpe, profit factor, win rate, drawdown
│   │   ├── session_analysis.py     # Per-session profitability breakdown
│   │   └── pair_analysis.py        # Per-symbol profitability
│   │
│   ├── /ml/                        # Future ML integration (stub modules)
│   │   ├── feature_engineering.py  # OHLCV → feature vectors
│   │   ├── setup_classifier.py     # Trade setup classification model (stub)
│   │   └── volatility_predictor.py # ATR/vol regime prediction model (stub)
│   │
│   ├── /api/
│   │   ├── app.py                  # FastAPI application entry
│   │   ├── routes/
│   │   │   ├── trades.py           # Trade log endpoints
│   │   │   ├── analytics.py        # Performance metrics endpoints
│   │   │   └── config.py           # Remote config push endpoint
│   │   └── websocket.py            # Live trade event streaming
│   │
│   ├── /backtesting/
│   │   ├── backtest_runner.py      # MT5 strategy tester integration + custom runner
│   │   ├── walk_forward.py         # Walk-forward analysis
│   │   └── report_generator.py     # HTML/PDF backtest report export
│   │
│   ├── /db/
│   │   ├── models.py               # SQLAlchemy ORM models
│   │   ├── migrations/             # Alembic migration scripts
│   │   └── seed.py                 # Initial schema + config seed
│   │
│   └── main.py                     # Python service entry point
│
├── /Dashboard/                     # Next.js monitoring UI
│   ├── /app/
│   │   ├── page.tsx                # Live P&L overview
│   │   ├── /trades/page.tsx        # Trade journal table
│   │   ├── /analytics/page.tsx     # Charts: Sharpe, drawdown, win rate
│   │   └── /config/page.tsx        # Remote parameter adjustment
│   ├── /components/
│   │   ├── LivePnL.tsx
│   │   ├── DrawdownChart.tsx
│   │   └── TradeTable.tsx
│   └── /lib/api.ts                 # REST + WebSocket client
│
├── /Config/
│   ├── robot_config.json           # Default runtime parameters
│   └── pairs_config.json           # Per-symbol ATR multipliers, session overrides
│
├── /Docs/
│   ├── Architecture.md             # This document
│   ├── ModuleContracts.md          # Interface specifications
│   └── RiskRules.md                # Risk parameter rationale
│
└── /Backtests/
    ├── /Reports/                   # Generated HTML/PDF backtest reports
    └── /Data/                      # Historical tick/bar data exports
```

---

## 3. Module Contracts & Responsibilities

### 3.1 Market Data Engine (`MarketDataEngine.mqh`)

**Role:** Single source of truth for all market state. No other module accesses MT5 API directly.

**Outputs (MarketSnapshot struct):**
```cpp
struct MarketSnapshot {
    double   bid, ask, spread;
    double   atr14, atr5;           // multi-period ATR
    double   volume;
    long     sessionFlags;          // bitmask: LONDON | NEWYORK | OVERLAP | ROLLOVER
    datetime barTime;
    bool     isNewBar;
    // OHLCV for M1, M5, M15, H1, H4 (multi-timeframe cache)
    MqlRates bars_M5[];
    MqlRates bars_H1[];
    MqlRates bars_H4[];
};
```

**Design:** Uses a `CopyRates` cache invalidated on new bar event. All indicator handles are created once in `OnInit` and stored by handle ID. Never recalculates within a single tick.

---

### 3.2 Trend Engine (`TrendEngine.mqh`)

**Role:** Determine market bias and strength. Never triggers trades — only provides context.

**Algorithm stack:**

1. **EMA ribbon** (20, 50, 200 on H1/H4) → macro bias
2. **VWAP** (session) → intraday mean reversion zone
3. **Break of Structure (BOS)** → detects HH/HL (bullish) or LH/LL (bearish) sequences on M15
4. **Momentum filter** → rate of change of close vs 20-period average

**Output (TrendContext struct):**
```cpp
enum TrendBias { BIAS_BULL, BIAS_BEAR, BIAS_RANGING };

struct TrendContext {
    TrendBias  htfBias;           // H4 bias
    TrendBias  ltfBias;           // M15 bias
    double     momentumScore;     // normalised [-1.0, 1.0]
    bool       aboveVWAP;
    bool       bosConfirmed;
    double     ema20, ema50, ema200;
};
```

**Ranging detection:** When price oscillates within 1.5× ATR of the 50 EMA without a confirmed BOS for N bars → `BIAS_RANGING`. No trades taken in ranging markets.

---

### 3.3 Volatility Engine (`VolatilityEngine.mqh`)

**Role:** Protect against bad market conditions. Acts as a gate before any entry.

**Checks performed:**

| Check | Logic | Action on fail |
|---|---|---|
| Spread filter | spread > MaxSpreadPips | REJECT |
| ATR floor | ATR14 < MinATR | REJECT (dead market) |
| ATR ceiling | ATR14 > MaxATR | REJECT (news spike) |
| Candle expansion | Bar range > 2.5× ATR14 | REJECT |
| Liquidity window | Outside permitted session hours | REJECT |

**Output (VolatilityContext struct):**
```cpp
struct VolatilityContext {
    bool   tradeable;
    double atrRatio;           // current ATR / 20-period average ATR
    double spreadPips;
    string rejectReason;       // populated on reject for logging
};
```

---

### 3.4 Entry Strategy Engine (`EntryStrategyEngine.mqh`)

**Role:** Validate full confluence and generate a trade signal. The only module allowed to request a new trade.

**Confluence logic (all conditions required for LONG):**

```
1. TrendContext.htfBias == BIAS_BULL
2. TrendContext.bosConfirmed == true
3. Price has pulled back to EMA20 zone (within 0.3× ATR)
4. VolatilityContext.tradeable == true
5. SessionFilter.isPermittedWindow == true
6. NewsFilter.isClear == true
7. Confirmation candle: bullish engulf or pin bar on M5/M15
8. AIDecisionStub.approve() == true   ← always true at v1.0
```

**Output (TradeSignal struct):**
```cpp
enum SignalType { SIGNAL_BUY, SIGNAL_SELL, SIGNAL_NONE };

struct TradeSignal {
    SignalType type;
    double     entryPrice;
    double     stopLoss;        // pre-calculated ATR-based SL
    double     takeProfit;      // initial TP; dynamic TP applied post-entry
    double     rrRatio;         // must be >= MinRR (e.g. 1.8)
    string     reason;          // human-readable confluence summary for logs
};
```

---

### 3.5 Risk Management Engine (`RiskEngine.mqh`) ⚠️ CRITICAL

**Role:** The last line of defense. Overrides everything. Never bypassed.

**Position sizing (fixed fractional):**
```
lotSize = (AccountBalance × RiskPerTrade%) / (StopLossPips × PipValue)
lotSize = clamp(lotSize, MinLot, MaxLot)
```

**Circuit breakers (checked every tick):**

| Trigger | Condition | Action |
|---|---|---|
| Daily drawdown | Daily PnL < -MaxDailyDrawdownPct% | Close all + block until next day |
| Consecutive losses | N losses in a row ≥ MaxConsecLosses | Pause trading for CooldownMinutes |
| Equity stop | Equity < StopEquityPct% of balance | Emergency shutdown (all positions closed, EA disabled) |
| Max open trades | Open positions ≥ MaxOpenTrades | Block new entries |
| Weekly drawdown | Weekly PnL < -MaxWeeklyDrawdownPct% | Block until Monday |

**Emergency shutdown sequence:**
1. Close all open market orders at market
2. Delete all pending orders
3. Write `EMERGENCY_SHUTDOWN` event to log
4. Set internal `shutdownFlag = true`
5. Send alert to dashboard via API

**Output:**
```cpp
struct RiskDecision {
    bool   approved;
    double approvedLotSize;
    string blockReason;       // populated when not approved
};
```

---

### 3.6 Trade Management Engine (`TradeEngine.mqh`)

**Role:** Manage the lifecycle of open positions.

**Features:**

- **Break-even:** Move SL to entry + 0.5 pips once price moves 1× ATR in favour
- **Trailing stop:** After break-even, trail SL at 1× ATR below the swing low (longs) or above swing high (shorts)
- **Partial close:** Close 50% of position at 1.5× ATR profit; let remainder run with trailing stop
- **Dynamic TP:** Initial TP set at 2× ATR; adjusted to recent swing high/low if closer

**Execution wrapper:** All orders use `CTrade` class with slippage tolerance and retry on partial fill. Execution time is logged.

---

### 3.7 Session Filter (`SessionFilter.mqh`)

**Permitted windows (UTC):**

| Session | Open | Close | Notes |
|---|---|---|---|
| London | 08:00 | 16:00 | Core window |
| New York | 13:00 | 20:00 | Core window |
| London/NY Overlap | 13:00 | 16:00 | Highest priority |
| Rollover | 21:45 | 22:15 | BLOCKED always |
| Asian | 00:00 | 08:00 | BLOCKED by default (configurable) |

DST offsets are applied automatically based on broker server time zone.

---

### 3.8 News Filter (`NewsFilter.mqh`)

**Architecture (mock-ready, live-ready):**

```cpp
interface INewsProvider {
    bool isClear(string symbol, datetime time, int lookAheadMinutes);
};

class MockNewsProvider : public INewsProvider {
    // Returns true (always clear) - used in v1.0
};

class ForexFactoryNewsProvider : public INewsProvider {
    // HTTP request to Python API → cached ForexFactory/TradingEconomics data
    // v2.0 implementation
};
```

Blackout window: ±30 minutes around high-impact events (NFP, CPI, FOMC, rate decisions). The filter is injected at construction time — switching from mock to live requires zero changes to consuming code.

---

### 3.9 AI Decision Stub (`AIDecisionStub.mqh`)

**v1.0:** Pass-through interface. `approve()` always returns `true`.

**Future interface contract:**
```cpp
interface IAIDecisionLayer {
    bool   approve(MarketSnapshot &snap, TrendContext &trend, TradeSignal &signal);
    double scoreSetup(MarketSnapshot &snap, TrendContext &trend);
    double predictVolatilityRegime(MarketSnapshot &snap);
};
```

When the Python ML models are production-ready, the stub is replaced with a `PythonBridgeAI` implementation that calls the FastAPI `/ai/score` endpoint over a local socket.

---

### 3.10 Performance Analytics Engine (`analytics/performance.py`)

**Metrics computed from PostgreSQL trade log:**

| Metric | Formula |
|---|---|
| Win rate | wins / total_trades |
| Profit factor | gross_profit / gross_loss |
| Sharpe ratio | mean_daily_return / std_daily_return × √252 |
| Calmar ratio | annual_return / max_drawdown |
| Max drawdown | peak-to-trough equity decline |
| Avg RR achieved | mean(actual_profit / risk_per_trade) |
| Session P&L | grouped by session flag |
| Pair P&L | grouped by symbol |

---

### 3.11 Logging System

**Two simultaneous sinks:**

1. **FileLogger:** Writes CSV rows per event. Schema:
   ```
   timestamp, event_type, symbol, direction, price, sl, tp, lots,
   spread_pips, atr, slippage_pips, exec_ms, reason, equity, balance
   ```

2. **DBLogger:** Forwards structured JSON to Python API over local TCP socket. Python service writes to PostgreSQL asynchronously. On socket failure, falls back to file-only with retry queue.

**Event types:** `SIGNAL_DETECTED | ORDER_PLACED | ORDER_FILLED | SL_HIT | TP_HIT | TRAIL_MOVED | BREAKEVEN | PARTIAL_CLOSE | RISK_BLOCK | FILTER_BLOCK | EMERGENCY_SHUTDOWN | ERROR`

---

## 4. Data Flow

```
[MT5 Broker Feed]
        │
        ▼
[MarketDataEngine] ──── builds MarketSnapshot ────────────────────────┐
        │                                                              │
        ├──► [SessionFilter]  ──► isPermitted?                         │
        ├──► [NewsFilter]     ──► isClear?                             │
        │    (both must pass)                                          │
        ▼                                                              │
[TrendEngine]  ──── produces TrendContext                             │
        │                                                              │
        ▼                                                              │
[VolatilityEngine] ──── produces VolatilityContext                    │
        │                                                              │
        ▼                                                              │
[EntryStrategyEngine] ──── produces TradeSignal (or NONE)            │
        │                                                              │
        ▼                                                              │
[AIDecisionStub] ──── approve / reject (future ML gate)              │
        │                                                              │
        ▼                                                              │
[RiskEngine] ──── validates drawdown / sizing → RiskDecision         │
        │                                                              │
        ▼                                                              │
[TradeEngine] ──── order execution / management                       │
        │                                                              │
        ▼                                                              │
[LoggingSystem] ────────────────────────────────────────────────────►┘
        │
   ┌────┴────┐
   ▼         ▼
[FileLog] [Python API] ──► [PostgreSQL] ──► [Next.js Dashboard]
```

---

## 5. Design Patterns Applied

| Pattern | Where used | Rationale |
|---|---|---|
| Strategy | EntryStrategyEngine, INewsProvider | Swap algorithms without changing callers |
| Facade | MarketDataEngine | Single interface over multiple MT5 API calls |
| Observer / Event Bus | EventBus.mqh | Decouple log events from business logic |
| Dependency Injection | INewsProvider, IAIDecisionLayer | Enables mock/live swap without code changes |
| Template Method | BaseFilter (SessionFilter, NewsFilter inherit) | Shared filter lifecycle, custom logic per filter |
| Circuit Breaker | RiskEngine | Protect capital under adverse conditions |
| Repository | db/models.py | Decouple persistence from analytics logic |

---

## 6. Configuration System

All parameters are defined in `RobotConfig.mqh` as `input` variables (accessible via MT5 Strategy Tester and live EA properties dialog) AND mirrored in `robot_config.json` for remote push via dashboard.

**Parameter groups:**

```
[Risk]
RiskPerTradePct       = 0.5       // % of balance per trade
MaxDailyDrawdownPct   = 2.0       // % of daily start balance
MaxWeeklyDrawdownPct  = 4.0
MaxConsecLosses       = 3
CooldownMinutes       = 60
StopEquityPct         = 20.0      // emergency stop
MaxOpenTrades         = 2
MinRR                 = 1.8

[Volatility]
MaxSpreadPips         = 2.0
MinATR                = 5.0       // pips
MaxATR                = 50.0      // pips

[Trend]
EMAFast               = 20
EMASlow               = 50
EMAMacro              = 200
VWAPEnabled           = true

[Sessions]
LondonEnabled         = true
NewYorkEnabled        = true
AsianEnabled          = false
RolloverBlockMinutes  = 30

[TradeManagement]
BreakevenTriggerATR   = 1.0       // ATR multiples
TrailingATR           = 1.0
PartialCloseRatio     = 0.5       // close 50% at first TP

[Logging]
FileLoggingEnabled    = true
DBLoggingEnabled      = true
DBSocketHost          = "127.0.0.1"
DBSocketPort          = 9876
```

---

## 7. Backtesting Architecture

**Primary:** MT5 built-in Strategy Tester (tick data, variable spread, real slippage modelling)

**Extended:** `backtest_runner.py` consumes MT5 exported tick data and runs Monte Carlo simulation over parameter ranges.

**Walk-forward protocol:**
- In-sample: 12 months
- Out-of-sample: 3 months
- Roll forward: quarterly
- Minimum metrics for promotion to paper trading: Sharpe ≥ 1.5, Profit Factor ≥ 1.8, Max DD < 12%, ≥ 200 trades

**Report output:** HTML dashboard + PDF summary per instrument per session.

---

## 8. Integration Architecture

```
MT5 EA (MQL5)
    │
    │  TCP socket (local, port 9876)
    ▼
Python FastAPI service
    ├── POST /trades/log        ← trade event stream from EA
    ├── GET  /analytics/summary ← dashboard polling
    ├── GET  /analytics/live    ← WebSocket live P&L
    ├── POST /config/push       ← parameter update from dashboard
    └── POST /ai/score          ← (future) ML setup scoring
    │
    ├── PostgreSQL (port 5432)
    │     tables: trades, tick_logs, daily_summary, config_history
    │
    └── Next.js dashboard (port 3000)
          WebSocket consumer + REST client
```

---

## 9. Risk Management Architecture (Detail)

### 9.1 Drawdown Guard State Machine

```
NORMAL
  │  daily_dd >= MaxDaily → DAILY_BLOCKED (resets 00:05 UTC next day)
  │  consec_losses >= Max → COOLDOWN (timer resets on next trade)
  │  equity <= StopEquity → EMERGENCY (manual reset required)

DAILY_BLOCKED
  │  new day → NORMAL

COOLDOWN
  │  timer elapsed → NORMAL

EMERGENCY
  │  manual operator reset → NORMAL
```

### 9.2 Position Sizing Formula

```
pip_value     = contract_size × tick_value / tick_size
sl_value_base = sl_pips × pip_value
risk_amount   = AccountBalance() × RiskPerTradePct / 100
raw_lots      = risk_amount / sl_value_base
final_lots    = NormalizeDouble(clamp(raw_lots, MinLot, MaxLot), LotStep_digits)
```

---

## 10. Scalability Roadmap

| Phase | Milestone | Key additions |
|---|---|---|
| v1.0 | Single pair, paper trading | Full architecture + mock AI + file logs |
| v1.1 | Live trading (1 pair) | DB logging live, dashboard v1 |
| v1.2 | Multi-pair (3–5 pairs) | Symbol config per pair, correlation filter |
| v2.0 | AI integration | Setup classifier deployed, Python bridge active |
| v2.1 | Regime detection | Volatility regime ML gates trend engine |
| v3.0 | Reinforcement learning | Adaptive SL/TP via RL policy, paper → live gating |
| v3.1 | Multi-broker | Broker abstraction layer, latency benchmarking |

---

## 11. MQL5 Main File Structure (`MT5Robot.mq5`)

```cpp
#include "Core/Types/Types.mqh"
#include "Core/EventBus.mqh"
#include "Engines/MarketDataEngine.mqh"
#include "Engines/TrendEngine.mqh"
#include "Engines/VolatilityEngine.mqh"
#include "Engines/EntryStrategyEngine.mqh"
#include "Engines/RiskEngine.mqh"
#include "Engines/TradeEngine.mqh"
#include "Filters/SessionFilter.mqh"
#include "Filters/NewsFilter.mqh"
#include "AI/AIDecisionStub.mqh"
#include "Logging/FileLogger.mqh"
#include "Logging/DBLogger.mqh"
#include "Config/RobotConfig.mqh"

// Module instances (constructed in OnInit)
CMarketDataEngine   *g_market;
CTrendEngine        *g_trend;
CVolatilityEngine   *g_vol;
CEntryStrategyEngine*g_entry;
CRiskEngine         *g_risk;
CTradeEngine        *g_trade;
CSessionFilter      *g_session;
CNewsFilter         *g_news;
CAIDecisionStub     *g_ai;
CFileLogger         *g_fileLog;
CDBLogger           *g_dbLog;

int OnInit() {
    // Dependency injection
    g_news    = new CMockNewsProvider();
    g_ai      = new CAIDecisionStub();
    g_market  = new CMarketDataEngine(_Symbol);
    g_trend   = new CTrendEngine(g_market);
    g_vol     = new CVolatilityEngine(g_market);
    g_session = new CSessionFilter();
    g_entry   = new CEntryStrategyEngine(g_trend, g_vol, g_session, g_news, g_ai);
    g_risk    = new CRiskEngine();
    g_trade   = new CTradeEngine(g_risk);
    g_fileLog = new CFileLogger("MT5Robot");
    g_dbLog   = new CDBLogger(DBSocketHost, DBSocketPort);
    return INIT_SUCCEEDED;
}

void OnTick() {
    g_market.Update();
    if(!g_market.IsNewBar()) return;   // bar-close logic only

    g_risk.CheckCircuitBreakers();     // always, every tick
    if(g_risk.IsShutdown()) return;

    g_trade.ManageOpenPositions();     // trail, breakeven, partial close

    if(g_risk.IsBlocked()) return;     // daily/weekly/cooldown gates

    TradeSignal signal = g_entry.Evaluate();
    if(signal.type == SIGNAL_NONE) return;

    RiskDecision rd = g_risk.Approve(signal);
    if(!rd.approved) {
        g_fileLog.Log(EVENT_RISK_BLOCK, signal, rd.blockReason);
        return;
    }

    g_trade.Execute(signal, rd.approvedLotSize);
    g_fileLog.Log(EVENT_ORDER_PLACED, signal, rd);
    g_dbLog.Send(EVENT_ORDER_PLACED, signal, rd);
}

void OnDeinit(const int reason) {
    delete g_market; delete g_trend; delete g_vol;
    delete g_entry;  delete g_risk;  delete g_trade;
    delete g_session; delete g_news; delete g_ai;
    delete g_fileLog; delete g_dbLog;
}
```

---

*This document is the authoritative architecture reference. Implementation begins after all module contracts are reviewed and approved.*
