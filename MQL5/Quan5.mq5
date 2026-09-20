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
#include "UI\InfoPanel.mqh"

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
int                  g_diagEvals     = 0;

// Cached closed-deal stats (recomputed on new M5 bar, not every tick)
int                  g_cClosedCnt  = 0;
int                  g_cWinCnt     = 0;
int                  g_cUniqueDays = 0;
double               g_cClosedPnl  = 0.0;
double               g_cLastPnl    = 0.0;
datetime             g_cLastPnlTime = 0;

// BOOM module instances
CBoomStrategyEngine  *g_boomEntry = NULL;
CBoomManager         *g_boomMan   = NULL;

// Active strategy (this build is BOOM-only; always STRATEGY_BOOM at runtime)
const StrategyMode      g_strategyMode = STRATEGY_BOOM;

// On-chart status panel
CInfoPanel              *g_panel = NULL;

//+------------------------------------------------------------------+
//| Recompute closed-deal stats (expensive — new M5 bar only)         |
//+------------------------------------------------------------------+
void RefreshClosedStats()
{
   int    closedCnt  = 0;
   int    winCnt     = 0;
   int    uniqueDays = 0;
   double closedPnl  = 0.0;
   double lastPnl    = 0.0;
   datetime lastPnlTime = 0;
   datetime dayBuckets[64];
   for(int d = 0; d < 64; d++)
      dayBuckets[d] = 0;

   if(HistorySelect(0, TimeCurrent()))
   {
      int n = HistoryDealsTotal();
      for(int i = 0; i < n; i++)
      {
         ulong deal = HistoryDealGetTicket(i);
         if(deal == 0) continue;
         if(HistoryDealGetString(deal, DEAL_SYMBOL) != _Symbol) continue;
         if(HistoryDealGetInteger(deal, DEAL_MAGIC) != 123456) continue;
         if(HistoryDealGetInteger(deal, DEAL_ENTRY) != DEAL_ENTRY_OUT) continue;
         if(HistoryDealGetInteger(deal, DEAL_TYPE) != DEAL_TYPE_BUY &&
            HistoryDealGetInteger(deal, DEAL_TYPE) != DEAL_TYPE_SELL) continue;

         double pnl = HistoryDealGetDouble(deal, DEAL_PROFIT)
                    + HistoryDealGetDouble(deal, DEAL_SWAP);
         datetime t = (datetime)HistoryDealGetInteger(deal, DEAL_TIME);
         closedCnt++;
         closedPnl += pnl;
         if(pnl > 0.0) winCnt++;
         if(t > lastPnlTime)
         {
            lastPnlTime = t;
            lastPnl = pnl;
         }
         datetime d0 = t - (t % 86400);
         bool seen = false;
         for(int k = 0; k < uniqueDays; k++)
            if(dayBuckets[k] == d0) { seen = true; break; }
         if(!seen && uniqueDays < 64)
            dayBuckets[uniqueDays++] = d0;
      }
   }

   g_cClosedCnt  = closedCnt;
   g_cWinCnt     = winCnt;
   g_cUniqueDays = uniqueDays;
   g_cClosedPnl  = closedPnl;
   g_cLastPnl    = lastPnl;
   g_cLastPnlTime = lastPnlTime;
}

//+------------------------------------------------------------------+
//| Redraw the on-chart info panel                                    |
//+------------------------------------------------------------------+
void DrawInfoPanel()
{
   if(g_panel == NULL)
      return;

   string forced = "";
   if(InpStrategyMode != STRATEGY_BOOM)
      forced = "  (input was " + EnumToString(InpStrategyMode) + " -> BOOM)";

   string diag = "no evaluation yet";
   datetime dTime = 0;
   if(g_boomEntry != NULL && g_boomEntry.GetLastDiag(diag, dTime))
      diag += StringFormat(" @%s", TimeToString(dTime, TIME_MINUTES));

   string lines[18];
   int li = 0;
   lines[li++] = StringFormat("QUAN5  BOOM-only%s", forced);
   lines[li++] = StringFormat("%s  TF %s | M5 bar %s",
                            _Symbol,
                            EnumToString((ENUM_TIMEFRAMES)Period()),
                            TimeToString(g_market.BarOpen(PERIOD_M5), TIME_MINUTES));
   lines[li++] = "last: " + diag;
   lines[li++] = "risk: "  + ((g_risk.IsShutdown()) ? "SHUTDOWN" : "ok") +
                " | "  + ((g_risk.IsBlocked())     ? "blocked"  : "free");
   lines[li++] = StringFormat("balance: %.2f  equity: %.2f",
                            AccountInfoDouble(ACCOUNT_BALANCE),
                            AccountInfoDouble(ACCOUNT_EQUITY));

   //--- Open positions detail (cheap: positions only, no history scan)
   string posLines[6];
   int openCount = 0;
   for(int i = PositionsTotal() - 1; i >= 0 && openCount < 6; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket <= 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      long posType = PositionGetInteger(POSITION_TYPE);
      if(posType != POSITION_TYPE_BUY && posType != POSITION_TYPE_SELL) continue;
      string dir   = (posType == POSITION_TYPE_BUY) ? "BUY " : "SELL";
      double lots  = PositionGetDouble(POSITION_VOLUME);
      double entry = PositionGetDouble(POSITION_PRICE_OPEN);
      double sl    = PositionGetDouble(POSITION_SL);
      double tp    = PositionGetDouble(POSITION_TP);
      double prof  = PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
      posLines[openCount] = StringFormat("   %s %.2f lot e%.1f sl%.1f tp%.1f pnl%+.2f",
                                         dir, lots, entry, sl, tp, prof);
      openCount++;
   }
   lines[li++] = StringFormat("open: %d pos", openCount);
   for(int p = 0; p < openCount && li < ArraySize(lines); p++)
      lines[li++] = posLines[p];

   //--- Closed-deal stats from cache
   if(g_cClosedCnt > 0 && li < ArraySize(lines))
   {
      double winRate = 100.0 * g_cWinCnt / double(g_cClosedCnt);
      double bal0 = AccountInfoDouble(ACCOUNT_BALANCE) - g_cClosedPnl;
      double pct  = (bal0 > 0.0) ? (100.0 * g_cClosedPnl / bal0) : 0.0;
      lines[li++] = StringFormat("closed: %d  win: %d (%.0f%% pos)",
                                 g_cClosedCnt, g_cWinCnt, winRate);
      lines[li++] = StringFormat("P/L: %+.2f (%+.2f%%)  days: %d",
                                 g_cClosedPnl, pct, g_cUniqueDays);
      if(li < ArraySize(lines))
         lines[li++] = StringFormat("last close %s %.2f",
                                    TimeToString(g_cLastPnlTime, TIME_DATE | TIME_MINUTES),
                                    g_cLastPnl);
   }
   else if(li < ArraySize(lines))
   {
      lines[li++] = "closed: 0";
   }

   g_panel.Draw(lines);
}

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
   
   // BOOM-only enforcement: no non-BOOM trade is ever permitted in this build.
   // Never abort initialization — stale tester inputs (e.g. saved AURUM mode)
   // must not silently kill a test run; warn loudly and stay in BOOM.
   if(InpStrategyMode != STRATEGY_BOOM)
   {
      Print("[EA] BOOM-only build — running as STRATEGY_BOOM (input was ", EnumToString(InpStrategyMode), ")");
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
   if(g_strategyMode == STRATEGY_BOOM)
   {
      CBoomStrategyEngine *boom = new CBoomStrategyEngine(g_market);
      boom.SetParameters(InpBoomMinRR, InpBoomEntryWindowMin, InpBoomHoldbackMin,
                         InpAurumMaxZoneAgeBars, InpAurumSLBufferATR, InpBoomUseEmaCross);
      g_entry = boom;
      g_boomEntry = boom;
   }
   else if(g_strategyMode == STRATEGY_AURUM)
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
   if(g_strategyMode == STRATEGY_BOOM && g_boomEntry != NULL)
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
                        (g_strategyMode == STRATEGY_BOOM)  ? (InpBoomMaxOpenTrades + InpBoomMaxAddOns) :
                        (g_strategyMode == STRATEGY_AURUM) ? InpAurumMaxOpenTrades :
                                                              InpMaxOpenTrades,
                        (g_strategyMode == STRATEGY_BOOM)  ? InpBoomMinRR :
                        (g_strategyMode == STRATEGY_AURUM) ? InpAurumMinRR :
                                                              InpMinRR);
   g_trade.SetParameters(InpBreakevenTriggerATR, InpTrailingATR, InpPartialCloseRatio,
                         InpTrailMinStepATR);
   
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
   Print("[EA] Strategy mode: ", EnumToString(InpStrategyMode));
   if(g_strategyMode == STRATEGY_BOOM)
   {
      Print("[EA] BOOM window=", InpBoomEntryWindowMin, " holdback=", InpBoomHoldbackMin,
            " minRR=", InpBoomMinRR, " maxAddOns=", InpBoomMaxAddOns);
   }

   if(g_panel == NULL)
      g_panel = new CInfoPanel();
   RefreshClosedStats();
   DrawInfoPanel();

   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
//| Expert tick function                                               |
//+------------------------------------------------------------------+
void OnTick()
{
   // Update market data (always)
   g_market.Update();

   // Live panel refresh (throttled to avoid per-tick object churn)
   static uint lastPanelDraw = 0;
   uint nowMs = GetTickCount();
   if(nowMs - lastPanelDraw >= 500)
   {
      lastPanelDraw = nowMs;
      DrawInfoPanel();
   }

   // Check circuit breakers every tick
   g_risk.CheckCircuitBreakers();
   if(g_risk.IsShutdown())
      return;
   
   // Manage open positions (trail, breakeven, partial close)
   g_trade.ManageOpenPositions();

   // Only evaluate on the strategy's evaluation cadence
   if(g_strategyMode == STRATEGY_BOOM || g_strategyMode == STRATEGY_AURUM)
   {
datetime m5Bar = g_market.BarOpen(PERIOD_M5);
         if(m5Bar == g_lastM5BarTime)
            return;
         g_lastM5BarTime = m5Bar;
         RefreshClosedStats();
         DrawInfoPanel();
         if(g_strategyMode == STRATEGY_BOOM && g_diagEvals < 5)
       {
          g_diagEvals++;
          Print("[BOOM-DIAG] cadence bar ", TimeToString(m5Bar, TIME_MINUTES));
       }
   }
   else if(!g_market.IsNewBar())
   {
      return;
   }
   
   // Check if trading is blocked (daily/weekly/cooldown gates)
   if(g_risk.IsBlocked())
      return;
   
   // Post-boom management first (decisions, add-ons, retreat)
   if(g_strategyMode == STRATEGY_BOOM && g_boomMan != NULL)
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
      if(g_strategyMode == STRATEGY_BOOM && g_boomMan != NULL)
         g_boomMan.OnEntry();
      g_fileLog.Log(EVENT_ORDER_PLACED, _Symbol, signal.reason);
      if(InpDBLoggingEnabled)
         g_dbLog.Send(EVENT_ORDER_PLACED, signal.reason);
   }
}

//+------------------------------------------------------------------+
//| Trade transaction handler (refresh closed stats immediately)       |
//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest     &request,
                        const MqlTradeResult      &result)
{
   if(trans.type != TRADE_TRANSACTION_DEAL_ADD)
      return;
   RefreshClosedStats();
   DrawInfoPanel();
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
   if(g_panel != NULL) { delete g_panel; g_panel = NULL; }
   
   Print("[EA] MT5Robot deinitialized. Reason: ", reason);
}
