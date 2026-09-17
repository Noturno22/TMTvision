//+------------------------------------------------------------------+
//|                                               MT5Robot.mq5       |
//|                     Main EA Entry Point                           |
//+------------------------------------------------------------------+
// Institutional-grade MT5 Day Trading Robot
// Strategy: Trend Following + Pullback + Volatility Confirmation
//+------------------------------------------------------------------+

#property copyright "Quant Trading System"
#property version   "1.00"
#property strict

//+------------------------------------------------------------------+
//| INCLUDES                                                          |
//+------------------------------------------------------------------+
#include "Core\Types\Types.mqh"
#include "Core\EventBus.mqh"
#include "Config\RobotConfig.mqh"
#include "Engines\MarketDataEngine.mqh"
#include "Engines\TrendEngine.mqh"
#include "Engines\VolatilityEngine.mqh"
#include "Engines\EntryStrategyEngine.mqh"
#include "Engines\AurumStrategyEngine.mqh"
#include "Engines\BoomStrategyEngine.mqh"
#include "Engines\BoomManager.mqh"
#include "Engines\RiskEngine.mqh"
#include "Engines\TradeEngine.mqh"
#include "Filters\SessionFilter.mqh"
#include "Filters\NewsFilter.mqh"
#include "AI\AIDecisionStub.mqh"
#include "Logging\FileLogger.mqh"
#include "Logging\DBLogger.mqh"

//+------------------------------------------------------------------+
//| GLOBAL MODULE INSTANCES                                           |
//+------------------------------------------------------------------+
CMarketDataEngine   *g_market  = NULL;
CTrendEngine        *g_trend   = NULL;
CVolatilityEngine   *g_vol     = NULL;
IEntryStrategy       *g_entry   = NULL;
CRiskEngine         *g_risk    = NULL;
CTradeEngine        *g_trade   = NULL;
CSessionFilter      *g_session = NULL;
CMockNewsProvider   *g_news    = NULL;
CAIDecisionStub     *g_ai      = NULL;
CFileLogger         *g_fileLog = NULL;
CDBLogger           *g_dbLog   = NULL;
CEventBus           *g_eventBus = NULL;

// Last seen M5 bar open time (AURUM/BOOM evaluation gate)
datetime             g_lastM5BarTime = 0;

// BOOM module instances
CBoomStrategyEngine  *g_boomEntry = NULL;
CBoomManager         *g_boomMan   = NULL;

//+------------------------------------------------------------------+
//| Expert initialization function                                     |
//+------------------------------------------------------------------+
int OnInit()
{
   // Validate configuration
   if(!ValidateConfig())
   {
      Print("[EA] Configuration validation failed — aborting initialization");
      return INIT_PARAMETERS_INCORRECT;
   }
   
   // Create event bus
   g_eventBus = new CEventBus();
   
   // Dependency injection — construct all modules
   g_news    = new CMockNewsProvider();
   g_ai      = new CAIDecisionStub();
   g_market  = new CMarketDataEngine(_Symbol);
   g_session = new CSessionFilter();
   g_trend   = new CTrendEngine(g_market);
   g_vol     = new CVolatilityEngine(g_market);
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
   g_risk    = new CRiskEngine();
   g_trade   = new CTradeEngine(g_risk, _Symbol);
   g_fileLog = new CFileLogger("MT5Robot");
   g_dbLog   = new CDBLogger(InpDBSocketHost, InpDBSocketPort);
   
   // Post-boom series manager (BOOM only)
   if(InpStrategyMode == STRATEGY_BOOM && g_boomEntry != NULL)
   {
      g_boomMan = new CBoomManager(g_market, g_risk, g_boomEntry, _Symbol);
      g_boomMan.SetParameters(InpBoomMaxAddOns, InpBoomEntryWindowMin,
                              InpBoomHoldbackMin, InpBoomMinRR);
   }
   
   // Configure modules with input parameters
   g_session.SetConfig(InpLondonEnabled, InpNewYorkEnabled, InpAsianEnabled, InpRolloverBlockMinutes);
   g_vol.SetParameters(InpMaxSpreadPips, InpMinATR, InpMaxATR);
   g_risk.SetParameters(InpRiskPerTradePct, InpMaxDailyDrawdownPct, InpMaxWeeklyDrawdownPct,
                        InpMaxConsecLosses, InpCooldownMinutes, InpStopEquityPct,
                        (InpStrategyMode == STRATEGY_BOOM)  ? (InpBoomMaxOpenTrades + InpBoomMaxAddOns) :
                        (InpStrategyMode == STRATEGY_AURUM) ? InpAurumMaxOpenTrades :
                                                              InpMaxOpenTrades,
                        (InpStrategyMode == STRATEGY_BOOM)  ? InpBoomMinRR :
                        (InpStrategyMode == STRATEGY_AURUM) ? InpAurumMinRR :
                                                              InpMinRR);
   g_trade.SetParameters(InpBreakevenTriggerATR, InpTrailingATR, InpPartialCloseRatio);
   
   // Initialize all modules
   if(!g_market.Initialize())
   {
      Print("[EA] MarketDataEngine initialization failed");
      return INIT_FAILED;
   }
   if(!g_trend.Initialize())
   {
      Print("[EA] TrendEngine initialization failed");
      return INIT_FAILED;
   }
   if(!g_fileLog.Initialize())
   {
      Print("[EA] FileLogger initialization failed");
      return INIT_FAILED;
   }
   if(InpDBLoggingEnabled)
   {
      if(!g_dbLog.Initialize())
      {
         Print("[EA] DBLogger initialization failed — falling back to file-only logging");
      }
   }
   
   Print("[EA] MT5Robot initialized successfully on ", _Symbol);
   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
//| Expert tick function                                               |
//+------------------------------------------------------------------+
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

//+------------------------------------------------------------------+
//| Expert deinitialization function                                   |
//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   // Deinitialize modules in reverse dependency order
   if(g_trade  != NULL) { delete g_trade;  g_trade  = NULL; }
   if(g_boomMan   != NULL) { delete g_boomMan;   g_boomMan   = NULL; }
   if(g_boomEntry != NULL) { g_boomEntry = NULL; }   // owned via g_entry
   if(g_entry  != NULL) { delete g_entry;  g_entry  = NULL; }
   if(g_vol    != NULL) { delete g_vol;    g_vol    = NULL; }
   if(g_trend  != NULL) { g_trend.Deinitialize(); delete g_trend; g_trend = NULL; }
   if(g_market != NULL) { g_market.Deinitialize(); delete g_market; g_market = NULL; }
   if(g_session != NULL) { delete g_session; g_session = NULL; }
   if(g_news   != NULL) { delete g_news;   g_news   = NULL; }
   if(g_ai     != NULL) { delete g_ai;     g_ai     = NULL; }
   if(g_risk   != NULL) { delete g_risk;   g_risk   = NULL; }
   if(g_fileLog != NULL) { g_fileLog.Close(); delete g_fileLog; g_fileLog = NULL; }
   if(g_dbLog  != NULL) { g_dbLog.Close(); delete g_dbLog; g_dbLog = NULL; }
   if(g_eventBus != NULL) { delete g_eventBus; g_eventBus = NULL; }
   
   Print("[EA] MT5Robot deinitialized. Reason: ", reason);
}
