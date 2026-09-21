//+------------------------------------------------------------------+
//|                                            RobotConfig.mqh       |
//|                     Config — All Input Parameters & Validation    |
//+------------------------------------------------------------------+
// All parameters defined as MT5 input variables AND mirrored in
// robot_config.json for remote push via dashboard.
//+------------------------------------------------------------------+

#property strict

//+------------------------------------------------------------------+
//| STRATEGY MODE                                                     |
//+------------------------------------------------------------------+
enum StrategyMode
{
   STRATEGY_PULLBACK = 0,             // Pullback (legacy)
   STRATEGY_AURUM    = 1,             // AURUM (multi-layer)
   STRATEGY_BOOM     = 2              // BOOM (clock marks + pre-boom entry)
};

input group "=== Strategy Mode ==="
input StrategyMode InpStrategyMode    = STRATEGY_BOOM;  // Strategy

//+------------------------------------------------------------------+
//| AURUM PARAMETERS                                                 |
//+------------------------------------------------------------------+
input group "=== AURUM Strategy ==="
input double InpAurumMinRR            = 1.5;   // AURUM min risk:reward
input int    InpAurumClockTolerance   = 0;     // AURUM CLOCK tolerance (min)
input int    InpAurumMaxZoneAgeBars   = 48;    // AURUM max zone age (M15 bars)
input double InpAurumSLBufferATR      = 0.25;  // AURUM SL buffer (x ATR5)
input int    InpAurumMaxOpenTrades    = 1;     // AURUM max open positions

//+------------------------------------------------------------------+
//| BOOM PARAMETERS                                                   |
//+------------------------------------------------------------------+
input group "=== BOOM Strategy ==="
input int    InpBoomEntryWindowMin = 5;    // BOOM wait after mark (min) - post-boom entry
input int    InpBoomWindowMaxMin   = 15;   // BOOM post-boom window cap (min after mark, EMA mode)
input int    InpBoomHoldbackMin    = 15;   // BOOM post-boom window end (min after mark, FVG mode)
input double InpBoomMinRR          = 1.5;  // BOOM min risk:reward
input int    InpBoomMaxOpenTrades  = 1;    // BOOM max initial positions
input int    InpBoomMaxAddOns      = 2;    // BOOM max continuation add-ons
input bool   InpBoomUseEmaCross    = false;  // BOOM entry: SMA9/21 cross (true) vs FVG+pin/engulf (false)
input group "=== BOOM Confluence Filter ==="
input bool   InpBoomUseConfluenceFilter = true;  // gate L3 = OR de 4 sinais pós-boom (sweep/poc/vol/ob)
input int    InpBoomSweepMinutes         = 15;   // janela de sweep de liquidez (M5)
input double InpBoomVolExpansionMult     = 1.5;  // range/ATR5 mínimo p/ volatilidade do momento
input int    InpBoomMinConfluence        = 2;    // min de sinais de confluência p/ entrar (1-4)
input double InpBoomMinSlAtrMult         = 1.0;  // distância mínima de SL (x ATR do contexto)
input double InpBoomOBLevel1             = 0.88; // (reservado p/ fib; não usado nas detectors atuais)
input double InpBoomOBLevel2             = 0.95; // (reservado p/ fib; não usado nas detectors atuais)
input bool   InpBoomUseH1BiasWeight      = true; // H1 vira PESO (penaliza confidence), não gate — reservado

input group "=== BOOM Timeframes (analise / entrada / contexto) ==="
input ENUM_TIMEFRAMES InpBoomAnalysisTF  = PERIOD_H1;  // Analise: Wyckoff/LTA-LTB/bias/zonas/alvos
input ENUM_TIMEFRAMES InpBoomEntryTF     = PERIOD_M1;  // Entrada: gatilho (SMA/sweep/POC/vol/candle)
input ENUM_TIMEFRAMES InpBoomContextTF   = PERIOD_M5;  // Contexto: confirmacao de rompimento

input group "=== BOOM Structure (Wyckoff) ==="
input bool   InpStructureGate             = true;  // skip ACC/DIST zones (hard gate)
input int    InpStructureMinTouches       = 2;     // touches minimos em LTA/LTB
input double InpStructureRangeAtrMult     = 1.5;   // altura maxima da faixa (x ATR15)
input double InpStructureBreakoutAtrMult  = 0.3;   // distancia de rompimento (x ATR5)
input int    InpStructureBreakoutBars     = 2;     // closes M5 p/ confirmar rompimento

//+------------------------------------------------------------------+
//| BOOM SPLIT ENTRY (scalp + long legs of the same setup)            |
//+------------------------------------------------------------------+
input group "=== BOOM Split Entry ==="
input bool   InpBoomSplitEntry        = true;   // Open scalp + long leg per setup (same SL)
input double InpBoomScalpTargetR      = 1.0;    // Scalp take-profit (x initial risk)
input double InpBoomLongTargetR       = 2.75;   // Long take-profit (x initial risk)
input double InpBoomTrailAfterScalpATR = 2.0;   // Long trailing distance after scalp TP (x ATR)

input group "=== BOOM Millisecond Cycle ==="
input bool   InpBoomCycleEnable     = false;   // High-prob (4 confirmations) setups -> cycle scalp 3rd leg
input double InpBoomCycleTargetR    = 0.3;     // Cycle take-profit (x initial risk)
input double InpBoomCycleLotMult    = 1.0;     // Cycle lot (x main leg lot; min-lot floor, <= 1.0)

//+------------------------------------------------------------------+
//| RISK PARAMETERS                                                   |
//+------------------------------------------------------------------+
input group "=== Risk Management ==="
input double InpRiskPerTradePct      = 1.5;     // Risk per trade (%)
input double InpMaxDailyDrawdownPct  = 10.0;    // Max daily drawdown (%) — REGRA: 10%/dia, mesmo em banca de $100
input double InpMaxWeeklyDrawdownPct = 20.0;    // Max weekly drawdown (%)
input int    InpMaxConsecLosses      = 3;       // Max consecutive losses
input int    InpCooldownMinutes      = 60;      // Cooldown after max losses (min)
input double InpStopEquityPct        = 20.0;    // Emergency stop equity (%)
input double InpMaxRiskPerLegPct     = 3.0;     // Min-lot leg risk alert (% of balance) - warning only, never blocks
input double InpRiskMarginBuffer     = 3.0;     // Box de margem: free margin >= n x margem do lote
input int    InpMaxOpenTrades        = 2;       // Max open positions
input double InpMinRR                = 1.8;     // Minimum risk:reward ratio

//+------------------------------------------------------------------+
//| VOLATILITY PARAMETERS                                             |
//+------------------------------------------------------------------+
input group "=== Volatility Filters ==="
input double InpMaxSpreadPips        = 2.0;     // Max allowed spread (pips)
input double InpMinATR               = 5.0;     // Min ATR (pips) — dead market filter
input double InpMaxATR               = 50.0;    // Max ATR (pips) — news spike filter

//+------------------------------------------------------------------+
//| TREND PARAMETERS                                                  |
//+------------------------------------------------------------------+
input group "=== Trend Analysis ==="
input int    InpEMAFast              = 20;      // Fast EMA period
input int    InpEMASlow              = 50;      // Slow EMA period
input int    InpEMAMacro             = 200;     // Macro EMA period
input bool   InpVWAPEnabled          = true;    // Enable VWAP filter

//+------------------------------------------------------------------+
//| SESSION PARAMETERS                                                |
//+------------------------------------------------------------------+
input group "=== Trading Sessions ==="
input bool   InpLondonEnabled        = true;    // London session (08:00-16:00)
input bool   InpNewYorkEnabled       = true;    // New York session (13:00-20:00)
input bool   InpAsianEnabled         = true;    // Asian session (00:00-08:00)
input int    InpRolloverBlockMinutes = 0;       // Rollover blackout (min) — 0 = disabled (24h)

//+------------------------------------------------------------------+
//| TRADE MANAGEMENT PARAMETERS                                       |
//+------------------------------------------------------------------+
input group "=== Trade Management ==="
input double InpBreakevenTriggerATR  = 1.0;     // Breakeven trigger (ATR multiple)
input double InpTrailingATR          = 1.0;     // Trailing stop distance (ATR)           
input double InpTrailMinStepATR      = 0.3;     // Trailing min step before modify (ATR)
input double InpPartialCloseRatio    = 0.5;     // Partial close ratio (50%)

//+------------------------------------------------------------------+
//| LOGGING PARAMETERS                                                |
//+------------------------------------------------------------------+
input group "=== Logging ==="
input bool   InpFileLoggingEnabled   = true;    // Enable file logging
input bool   InpDBLoggingEnabled     = true;    // Enable DB logging
input string InpDBSocketHost         = "127.0.0.1";  // DB socket host
input int    InpDBSocketPort         = 9876;    // DB socket port

//+------------------------------------------------------------------+
//| Config validation — call from OnInit                              |
//+------------------------------------------------------------------+
bool ValidateConfig()
{
   if(InpRiskPerTradePct <= 0.0 || InpRiskPerTradePct > 100.0)
   {
      Print("[CONFIG] ERROR: RiskPerTradePct must be between 0 and 100");
      return false;
   }
   if(InpMaxDailyDrawdownPct <= 0.0)
   {
      Print("[CONFIG] ERROR: MaxDailyDrawdownPct must be positive");
      return false;
   }
   if(InpMaxConsecLosses < 1)
   {
      Print("[CONFIG] ERROR: MaxConsecLosses must be >= 1");
      return false;
   }
   if(InpStopEquityPct <= 0.0 || InpStopEquityPct >= 100.0)
   {
      Print("[CONFIG] ERROR: StopEquityPct must be between 0 and 100");
      return false;
   }
   if(InpMaxRiskPerLegPct <= 0.0 || InpMaxRiskPerLegPct > 15.0)
   {
      Print("[CONFIG] ERROR: MaxRiskPerLegPct must be between 0 and 15");
      return false;
   }
   if(InpRiskMarginBuffer < 1.0 || InpRiskMarginBuffer > 100.0)
   {
      Print("[CONFIG] ERROR: RiskMarginBuffer must be between 1 and 100");
      return false;
   }
   if(InpMaxOpenTrades < 1)
   {
      Print("[CONFIG] ERROR: MaxOpenTrades must be >= 1");
      return false;
   }
   if(InpMinRR < 1.0)
   {
      Print("[CONFIG] ERROR: MinRR must be >= 1.0");
      return false;
   }
   if(InpAurumMinRR < 1.0)
   {
      Print("[CONFIG] ERROR: AurumMinRR must be >= 1.0");
      return false;
   }
   if(InpAurumMaxZoneAgeBars < 1)
   {
      Print("[CONFIG] ERROR: AurumMaxZoneAgeBars must be >= 1");
      return false;
   }
   if(InpAurumMaxOpenTrades < 1)
   {
      Print("[CONFIG] ERROR: AurumMaxOpenTrades must be >= 1");
      return false;
   }
   if(InpMaxSpreadPips <= 0.0)
   {
      Print("[CONFIG] ERROR: MaxSpreadPips must be positive");
      return false;
   }
   if(InpEMAFast >= InpEMASlow)
   {
      Print("[CONFIG] ERROR: EMAFast must be < EMASlow");
      return false;
   }
   if(InpEMASlow >= InpEMAMacro)
   {
      Print("[CONFIG] ERROR: EMASlow must be < EMAMacro");
      return false;
   }
   if(InpBoomEntryWindowMin < 2)
   {
      Print("[CONFIG] ERROR: BoomEntryWindowMin (wait after mark) must be >= 2");
      return false;
   }
   if(InpBoomHoldbackMin < 0)
   {
      Print("[CONFIG] ERROR: BoomHoldbackMin must be >= 0");
      return false;
   }
   if(InpBoomEntryWindowMin > InpBoomHoldbackMin)
   {
      Print("[CONFIG] WARN: BoomHoldbackMin (window end) < wait; clamping to wait=",
            InpBoomEntryWindowMin);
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
   if(InpTrailMinStepATR < 0.0)
   {
      Print("[CONFIG] ERROR: TrailMinStepATR must be >= 0");
      return false;
   }
   if(InpBoomWindowMaxMin < InpBoomEntryWindowMin)
   {
      Print("[CONFIG] ERROR: BoomWindowMaxMin must be >= BoomEntryWindowMin (wait)");
      return false;
   }
   if(InpBoomUseEmaCross)
   {
      Print("[CONFIG] NOTE: BOOM bounded window [", InpBoomEntryWindowMin,
            ", ", InpBoomWindowMaxMin, ") min after mark (InpBoomWindowMaxMin cap)");
   }
   if(InpBoomUseConfluenceFilter && InpBoomUseEmaCross)
   {
      Print("[CONFIG] WARN: InpBoomUseConfluenceFilter=true -> InpBoomUseEmaCross ignored (confluence path wins)");
   }
   if(InpBoomUseConfluenceFilter && InpBoomSweepMinutes <= 0)
   {
      Print("[CONFIG] ERROR: BoomSweepMinutes must be > 0");
      return false;
   }
   if(InpBoomVolExpansionMult < 1.0)
   {
      Print("[CONFIG] ERROR: BoomVolExpansionMult must be >= 1.0");
      return false;
   }
   if(InpBoomScalpTargetR <= 0.0)
   {
      Print("[CONFIG] ERROR: BoomScalpTargetR must be positive");
      return false;
   }
   if(InpBoomLongTargetR <= InpBoomScalpTargetR)
   {
      Print("[CONFIG] ERROR: BoomLongTargetR must be > BoomScalpTargetR");
      return false;
   }
   if(InpBoomTrailAfterScalpATR < 0.0)
   {
      Print("[CONFIG] ERROR: BoomTrailAfterScalpATR must be >= 0");
      return false;
   }
   if(InpBoomCycleTargetR <= 0.05)
   {
      Print("[CONFIG] ERROR: BoomCycleTargetR must be > 0.05");
      return false;
   }
   if(InpBoomCycleLotMult <= 0.0 || InpBoomCycleLotMult > 1.0)
   {
      Print("[CONFIG] ERROR: BoomCycleLotMult must be in (0, 1] (igual ou menor que a main)");
      return false;
   }

   if(PeriodSeconds(InpBoomEntryTF) > PeriodSeconds(InpBoomContextTF)
      || PeriodSeconds(InpBoomContextTF) > PeriodSeconds(InpBoomAnalysisTF))
   {
      Print("[CONFIG] ERROR: BOOM timeframes must satisfy EntryTF <= ContextTF <= AnalysisTF");
      return false;
   }

   Print("[CONFIG] BOOM timeframes: entry=", EnumToString(InpBoomEntryTF),
         " context=", EnumToString(InpBoomContextTF),
         " analysis=", EnumToString(InpBoomAnalysisTF));

   Print("[CONFIG] All parameters validated successfully");
   return true;
}
