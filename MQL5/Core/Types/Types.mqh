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
   EVENT_STRUCTURE_BLOCK,
   EVENT_EMERGENCY_SHUTDOWN,
   EVENT_ERROR,
   EVENT_HEARTBEAT,
   EVENT_AI_GATE,
   EVENT_AI_PAUSED
};

// Risk engine state
enum RiskState
{
   RISK_NORMAL,
   RISK_DAILY_BLOCKED,
   RISK_COOLDOWN,
   RISK_EMERGENCY,
   RISK_WEEKLY_BLOCKED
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
   bool       highProb;   // all confirmation layers agree (BOOM cycle gate)
   int        confidence; // 0..N confluence/quality score (sizing, no hard veto)
   string     reason;
};

// Entrada GERADA pelo VisionMap (campo `signal` do POST /ai/score, Fase 3).
// O servidor calcula a R1 (zona + reacao) e manda entry/sl/tp prontos; o EA
// so monta o TradeSignal. `valid=false` = sem setup nesta barra.
struct AISignal
{
   bool   valid;
   int    direction;   // +1 long / -1 short
   double entry;
   double sl;
   double tp;
   double rr;
   double level;       // preco da zona tocada
   string zoneId;
   string source;
   long   entryBar;    // indice da barra M15 fechada no servidor
};

// Risk decision output from RiskEngine
struct RiskDecision
{
   bool   approved;
   double approvedLotSize;
   string blockReason;
   int    adaptiveLegs;    // BOOM split: quantas pernas o setup pode abrir (1-3); 0 = skip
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

// Magic numbers por estrategia/perna (separados para medir PnL por estrategia)
#define BOOM_LONG_MAGIC      123456
#define BOOM_SCALP_MAGIC    123457
#define BOOM_CYCLE_MAGIC    123458
#define HFT_MAGIC           123459
#define HFT_SWING_MAGIC     123465
#define MA_CROSS_MAGIC      123460
#define MEAN_REVERSION_MAGIC 123461
#define AURUM_MAGIC         123462
#define PULLBACK_MAGIC      123463
#define GANN_MAGIC          123464
#define VISIONMAP_MAGIC     123466

inline bool IsRobotMagic(const long m)
{
   return (m == BOOM_LONG_MAGIC || m == BOOM_SCALP_MAGIC || m == BOOM_CYCLE_MAGIC ||
           m == HFT_MAGIC || m == HFT_SWING_MAGIC || m == MA_CROSS_MAGIC ||
           m == MEAN_REVERSION_MAGIC || m == AURUM_MAGIC || m == PULLBACK_MAGIC ||
           m == GANN_MAGIC || m == VISIONMAP_MAGIC);
}

inline bool IsHftMagic(const long m)
{
   return (m == HFT_MAGIC || m == HFT_SWING_MAGIC);
}

// Invalid/ sentinel values
#ifndef INVALID_HANDLE
#define INVALID_HANDLE    -1
#endif
#define EMPTY_PRICE       0.0
#define EMPTY_TIMESTAMP   0
