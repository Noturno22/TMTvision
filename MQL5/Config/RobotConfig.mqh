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
input StrategyMode InpStrategyMode    = STRATEGY_AURUM; // Strategy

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
input int    InpBoomEntryWindowMin = 5;    // BOOM entry window before mark (min)
input int    InpBoomHoldbackMin    = 1;    // BOOM holdback before mark (min)
input double InpBoomMinRR          = 1.5;  // BOOM min risk:reward
input int    InpBoomMaxOpenTrades  = 1;    // BOOM max initial positions
input int    InpBoomMaxAddOns      = 2;    // BOOM max continuation add-ons

//+------------------------------------------------------------------+
//| RISK PARAMETERS                                                   |
//+------------------------------------------------------------------+
input group "=== Risk Management ==="
input double InpRiskPerTradePct      = 0.5;     // Risk per trade (%)
input double InpMaxDailyDrawdownPct  = 2.0;     // Max daily drawdown (%)
input double InpMaxWeeklyDrawdownPct = 4.0;     // Max weekly drawdown (%)
input int    InpMaxConsecLosses      = 3;       // Max consecutive losses
input int    InpCooldownMinutes      = 60;      // Cooldown after max losses (min)
input double InpStopEquityPct        = 20.0;    // Emergency stop equity (%)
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
   
   Print("[CONFIG] All parameters validated successfully");
   return true;
}
