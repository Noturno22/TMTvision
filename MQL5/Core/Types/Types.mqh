//+------------------------------------------------------------------+
//|                                                    Types.mqh     |
//|                     Core Types — Enums, Structs, Constants        |
//+------------------------------------------------------------------+
// Central type definitions for the entire MT5 Robot system.
// All modules include this file for shared type safety.
//+------------------------------------------------------------------+

#property strict

//+------------------------------------------------------------------+
//| ENUMS                                                             |
//+------------------------------------------------------------------+

// Trade signal type
enum SignalType
{
   SIGNAL_BUY,
   SIGNAL_SELL,
   SIGNAL_NONE
};

// Trend bias direction
enum TrendBias
{
   BIAS_BULL,
   BIAS_BEAR,
   BIAS_RANGING
};

// Logging event types
enum LogEventType
{
   EVENT_SIGNAL_DETECTED,
   EVENT_ORDER_PLACED,
   EVENT_ORDER_FILLED,
   EVENT_SL_HIT,
   EVENT_TP_HIT,
   EVENT_TRAIL_MOVED,
   EVENT_BREAKEVEN,
   EVENT_PARTIAL_CLOSE,
   EVENT_RISK_BLOCK,
   EVENT_FILTER_BLOCK,
   EVENT_EMERGENCY_SHUTDOWN,
   EVENT_ERROR,
   EVENT_HEARTBEAT
};

// Risk engine state
enum RiskState
{
   RISK_NORMAL,
   RISK_DAILY_BLOCKED,
   RISK_COOLDOWN,
   RISK_EMERGENCY
};

// Session flags (bitmask)
enum SessionFlag
{
   SESSION_NONE    = 0,
   SESSION_LONDON  = 1,
   SESSION_NEWYORK = 2,
   SESSION_OVERLAP = 4,
   SESSION_ROLLOVER = 8,
   SESSION_ASIAN   = 16
};

//+------------------------------------------------------------------+
//| STRUCTS                                                           |
//+------------------------------------------------------------------+

// Market snapshot — single source of truth for market state
struct MarketSnapshot
{
   double   bid;
   double   ask;
   double   spread;
   double   atr14;
   double   atr5;
   double   volume;
   long     sessionFlags;
   datetime barTime;
   bool     isNewBar;
   
   // Multi-timeframe rate arrays (dynamically sized)
   // NOTE: Arrays inside structs cannot be used directly in MQL5.
   // The MarketDataEngine holds these separately; this struct carries
   // only scalar values for lightweight passing between modules.
};

// Trend analysis context
struct TrendContext
{
   TrendBias  htfBias;
   TrendBias  ltfBias;
   double     momentumScore;
   bool       aboveVWAP;
   bool       bosConfirmed;
   double     ema20;
   double     ema50;
   double     ema200;
};

// Volatility filter context
struct VolatilityContext
{
   bool   tradeable;
   double atrRatio;
   double spreadPips;
   string rejectReason;
};

// Trade signal output from EntryStrategyEngine
struct TradeSignal
{
   SignalType type;
   double     entryPrice;
   double     stopLoss;
   double     takeProfit;
   double     rrRatio;
   string     reason;
};

// Risk decision output from RiskEngine
struct RiskDecision
{
   bool   approved;
   double approvedLotSize;
   string blockReason;
};

//+------------------------------------------------------------------+
//| CONSTANTS                                                         |
//+------------------------------------------------------------------+

// Pip conversion helpers
#define PIP_5DIGIT  0.0001
#define PIP_3DIGIT  0.01

// Default point multiplier for 5-digit brokers
#define DEFAULT_POINT_MULTIPLIER 10

// Maximum string lengths
#define MAX_SYMBOL_LEN    32
#define MAX_REASON_LEN    256
#define MAX_LOG_LINE      1024

// Invalid/ sentinel values
#define INVALID_HANDLE    INVALID_HANDLE
#define EMPTY_PRICE       0.0
#define EMPTY_TIMESTAMP   0
