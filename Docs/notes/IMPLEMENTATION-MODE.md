You are now entering IMPLEMENTATION MODE.

Use the architecture document `MT5_Robot_Architecture.md` as the SINGLE SOURCE OF TRUTH.

Your task is to START BUILDING the production-grade MT5 robot system step-by-step.

IMPORTANT:
Do NOT redesign the architecture.
Do NOT simplify the architecture.
Do NOT generate fake/demo trading logic.
Follow the architecture exactly.

Your mission now is implementation execution.

# IMPLEMENTATION RULES

* Use clean architecture
* Respect SOLID principles
* Production-grade code only
* No spaghetti code
* No duplicated logic
* Use modular structure
* Every module must be isolated and reusable
* Use dependency injection where defined
* Create strongly typed interfaces
* Keep the code scalable for future AI integration

---

# FIRST IMPLEMENTATION PHASE

Start ONLY with the CORE FOUNDATION.

Implement in this order:

## STEP 1 — PROJECT STRUCTURE

Generate the FULL folder structure exactly as defined in the architecture document.

Create:

* folders
* placeholder files
* interfaces
* stubs
* configs
* README files

DO NOT implement trading logic yet.

---

## STEP 2 — CORE TYPES

Create:

* enums
* structs
* constants
* shared types

Examples:

* TradeSignal
* RiskDecision
* TrendContext
* VolatilityContext
* MarketSnapshot
* Event types
* Session flags

Use strong typing.

---

## STEP 3 — CONFIGURATION SYSTEM

Implement:

* RobotConfig.mqh
* validation system
* grouped parameters
* defaults
* runtime safety validation

The config system must support:

* MT5 input variables
* JSON mirror config
* future remote config push

---

## STEP 4 — LOGGING FOUNDATION

Implement:

* FileLogger.mqh
* structured CSV logging
* JSON event formatting
* log rotation preparation
* async-ready architecture

NO database yet.

---

## STEP 5 — MARKET DATA ENGINE

Implement:

* MarketDataEngine.mqh

Responsibilities:

* CopyRates caching
* spread collection
* ATR
* session state
* multi-timeframe snapshots
* new bar detection

Requirements:

* zero recalculation redundancy
* high performance
* handle caching
* memory safety

---

# AFTER EACH STEP

Generate:

1. Full code
2. File tree
3. Explanation
4. Dependency graph
5. Possible improvements
6. Risk analysis
7. Performance considerations

---

# IMPORTANT CONSTRAINTS

DO NOT:

* implement martingale
* implement grid systems
* implement dangerous recovery systems
* hardcode broker values
* mix execution logic with business logic
* create giant monolithic classes

---

# MQL5 STANDARDS

* Use CTrade correctly
* Use proper handle management
* Release handles safely
* Use NormalizeDouble correctly
* Avoid expensive operations inside OnTick
* Use new-bar logic whenever possible
* Minimize allocations

---

# OUTPUT FORMAT

For every module:

* explain architecture decisions
* explain why design choices were made
* explain scalability considerations
* explain MT5 performance implications

---

# END GOAL

Build an institutional-grade MT5 trading framework capable of:

* real live trading
* AI integration
* multi-pair scaling
* advanced analytics
* robust risk management
* professional monitoring

Start now with STEP 1 only.
