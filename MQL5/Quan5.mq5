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
         long dealMagic = HistoryDealGetInteger(deal, DEAL_MAGIC);
         if(dealMagic != BOOM_LONG_MAGIC && dealMagic != BOOM_SCALP_MAGIC) continue;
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
      forced = "  (forced BOOM)";

   string diag = "no evaluation yet";
   datetime dTime = 0;
   if(g_boomEntry != NULL && g_boomEntry.GetLastDiag(diag, dTime))
      diag += StringFormat(" @%s", TimeToString(dTime, TIME_MINUTES));

   color led = PANEL_OK;
   if(g_risk.IsShutdown())
      led = PANEL_NEG;
   else if(g_risk.IsBlocked())
      led = PANEL_WARN;

   g_panel.Begin(led);

   g_panel.Title("QUAN5 · BOOM" + forced);
   ENUM_TIMEFRAMES panelTF = (g_strategyMode == STRATEGY_BOOM) ? InpBoomEntryTF : PERIOD_M5;
   g_panel.Sub(StringFormat("%s  %s  |  bar open %s",
                            _Symbol,
                            EnumToString(panelTF),
                            TimeToString(g_market.BarOpen(panelTF), TIME_MINUTES)));
   g_panel.Divider();

   g_panel.Section("status");
   bool diagBlocked = (StringFind(diag, "no ") == 0) ||
                      (StringFind(diag, "NO-") == 0)  ||
                      (StringFind(diag, "warmup") >= 0);
   g_panel.Row("last eval", diag, diagBlocked ? PANEL_WARN : PANEL_TEXT);

   g_panel.Section("risk");
   string guardV = "free";
   color guardC = PANEL_OK;
   if(g_risk.IsShutdown())
   {
      guardV = "SHUTDOWN";
      guardC = PANEL_NEG;
   }
   else if(g_risk.IsBlocked())
   {
      guardV = "blocked";
      guardC = PANEL_WARN;
   }
   g_panel.Row("risk guard", guardV, guardC);
   g_panel.Row("balance", StringFormat("%.2f", AccountInfoDouble(ACCOUNT_BALANCE)), PANEL_TEXT);
   g_panel.Row("equity",  StringFormat("%.2f", AccountInfoDouble(ACCOUNT_EQUITY)),  PANEL_TEXT);
   double marginLevel = AccountInfoDouble(ACCOUNT_MARGIN_LEVEL);
   if(marginLevel > 0.0)
      g_panel.Row("margin", StringFormat("%.0f%%", marginLevel),
                  (marginLevel < 200.0) ? PANEL_WARN : PANEL_TEXT);

   g_panel.Section("positions");
   int openCount = 0;
   for(int i = PositionsTotal() - 1; i >= 0 && openCount < 6; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket <= 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      long posType = PositionGetInteger(POSITION_TYPE);
      if(posType != POSITION_TYPE_BUY && posType != POSITION_TYPE_SELL) continue;
      string dir  = (posType == POSITION_TYPE_BUY) ? "BUY" : "SELL";
      double lots = PositionGetDouble(POSITION_VOLUME);
      double entry = PositionGetDouble(POSITION_PRICE_OPEN);
      double sl    = PositionGetDouble(POSITION_SL);
      double tp    = PositionGetDouble(POSITION_TP);
      double prof  = PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
      g_panel.Raw(StringFormat("%s  %.2f lot  e %.5f  sl %.5f  tp %.5f  %+.2f",
                               dir, lots, entry, sl, tp, prof),
                  (prof >= 0.0) ? PANEL_OK : PANEL_NEG);
      openCount++;
   }
   if(openCount == 0)
      g_panel.Raw("no open positions", PANEL_SUB);

   g_panel.Section("closed");
   if(g_cClosedCnt > 0)
   {
      double winRate = 100.0 * g_cWinCnt / double(g_cClosedCnt);
      double bal0 = AccountInfoDouble(ACCOUNT_BALANCE) - g_cClosedPnl;
      double pct  = (bal0 > 0.0) ? (100.0 * g_cClosedPnl / bal0) : 0.0;
      color pnlC  = (g_cClosedPnl >= 0.0) ? PANEL_OK : PANEL_NEG;

      g_panel.Row("closed", StringFormat("%d", g_cClosedCnt), PANEL_TEXT);
      g_panel.Row("wins",   StringFormat("%d (%.1f%%)", g_cWinCnt, winRate), PANEL_TEXT);
      g_panel.Row("P/L",    StringFormat("%+.2f (%+.2f%%)", g_cClosedPnl, pct), pnlC);
      if(g_cUniqueDays > 0)
         g_panel.Row("days", StringFormat("%d", g_cUniqueDays), PANEL_TEXT);
      g_panel.Row("last close",
                  StringFormat("%s  %+.2f",
                               TimeToString(g_cLastPnlTime, TIME_DATE | TIME_MINUTES),
                               g_cLastPnl),
                  (g_cLastPnl >= 0.0) ? PANEL_OK : PANEL_NEG);
   }
   else
   {
      g_panel.Raw("no closed deals yet", PANEL_SUB);
   }

   g_panel.Commit();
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
      boom.SetParameters(InpBoomMinRR, InpBoomEntryWindowMin, InpBoomWindowMaxMin,
                         InpBoomHoldbackMin, InpAurumMaxZoneAgeBars, InpAurumSLBufferATR, InpBoomUseEmaCross);
      boom.SetTimeframes(InpBoomAnalysisTF, InpBoomEntryTF, InpBoomContextTF);
      boom.SetRiskModel(InpBoomMinSlAtrMult);
      boom.SetConfluence(InpBoomUseConfluenceFilter, 0, InpBoomSweepMinutes,
                         InpBoomVolExpansionMult, InpBoomMinConfluence);
      boom.SetStructureConfig(InpStructureMinTouches, InpStructureRangeAtrMult,
                              InpStructureBreakoutAtrMult, InpStructureBreakoutBars,
                              InpStructureGate);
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
                              InpBoomHoldbackMin, InpBoomMinRR, InpBoomWindowMaxMin);
      g_boomMan.SetCycleParameters(InpBoomCycleEnable, InpBoomCycleTargetR,
                                   InpBoomCycleLotMult);
   }
   
   // Configure modules with input parameters
   g_session.SetConfig(InpLondonEnabled, InpNewYorkEnabled, InpAsianEnabled, InpRolloverBlockMinutes);
   g_vol.SetParameters(InpMaxSpreadPips, InpMinATR, InpMaxATR);
g_risk.SetParameters(InpRiskPerTradePct, InpMaxDailyDrawdownPct, InpMaxWeeklyDrawdownPct,
                         InpMaxConsecLosses, InpCooldownMinutes, InpStopEquityPct,
                         (g_strategyMode == STRATEGY_BOOM)  ? (InpBoomMaxOpenTrades + InpBoomMaxAddOns
                                       + (InpBoomCycleEnable ? 1 : 0)) :
                         (g_strategyMode == STRATEGY_AURUM) ? InpAurumMaxOpenTrades :
                                                               InpMaxOpenTrades,
                         (g_strategyMode == STRATEGY_BOOM)  ? InpBoomMinRR :
                         (g_strategyMode == STRATEGY_AURUM) ? InpAurumMinRR :
                                                               InpMinRR,
                         InpMaxRiskPerLegPct);
   g_risk.SetMarginBuffer(InpRiskMarginBuffer);
   g_trade.SetParameters(InpBreakevenTriggerATR, InpTrailingATR, InpPartialCloseRatio,
                          InpTrailMinStepATR);
   // BOOM split entry: keep long-leg management OFF until the scalp hits TP.
   if(g_strategyMode == STRATEGY_BOOM && InpBoomSplitEntry)
      g_trade.SetManageEnabled(false);
   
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
      Print("[EA] BOOM window=", InpBoomEntryWindowMin, "-", InpBoomWindowMaxMin, " holdback=", InpBoomHoldbackMin,
            " minRR=", InpBoomMinRR, " maxAddOns=", InpBoomMaxAddOns);
Print("[EA] BOOM split=", InpBoomSplitEntry,
              " scalpR=", InpBoomScalpTargetR, " longR=", InpBoomLongTargetR,
              " trailAfterScalpATR=", InpBoomTrailAfterScalpATR);
      Print("[EA] BOOM cycle=", InpBoomCycleEnable,
              " cycleR=", InpBoomCycleTargetR, " cycleLotMult=", InpBoomCycleLotMult);
      Print("[EA] margin mode=", (int)AccountInfoInteger(ACCOUNT_MARGIN_MODE),
            " (1=hedging, 0=netting) — split entry requires hedging");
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
      ENUM_TIMEFRAMES cadenceTF = (g_strategyMode == STRATEGY_BOOM) ? InpBoomEntryTF : PERIOD_M5;
      datetime m5Bar = g_market.BarOpen(cadenceTF);
         if(m5Bar == g_lastM5BarTime)
            return;
         g_lastM5BarTime = m5Bar;
         RefreshClosedStats();
         DrawInfoPanel();
         if(g_strategyMode == STRATEGY_BOOM && g_boomEntry != NULL)
            g_boomEntry.RefreshStructure();
         if(g_strategyMode == STRATEGY_BOOM && g_diagEvals < 5)
       {
          g_diagEvals++;
          Print("[BOOM-DIAG] cadence bar ", TimeToString(m5Bar, TIME_MINUTES),
                " (", EnumToString(cadenceTF), ")");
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

   // BOOM split entry: the scalp hit TP -> protect the long leg from here on
   // (break-even + a wide trailing distance, instead of the tight 1-ATR one).
   if(g_strategyMode == STRATEGY_BOOM && InpBoomSplitEntry && g_boomMan != NULL
      && g_boomMan.ProtectionActive())
   {
      g_trade.SetParameters(InpBreakevenTriggerATR, InpBoomTrailAfterScalpATR,
                            InpPartialCloseRatio, InpTrailMinStepATR);
      g_trade.SetManageEnabled(true);
   }

   // Evaluate entry conditions
   TradeSignal signal = g_entry.Evaluate();
   if(signal.type == SIGNAL_NONE)
   {
      if(g_boomEntry != NULL && g_boomEntry.IsStructureBlockedLast())
      {
         string structureReason = g_boomEntry.StructureBlockReason();
         g_fileLog.Log(EVENT_STRUCTURE_BLOCK, _Symbol, structureReason);
      }
      return;
   }
   
   // Risk approval
   RiskDecision rd = g_risk.Approve(signal);
   if(!rd.approved)
   {
      g_fileLog.Log(EVENT_RISK_BLOCK, _Symbol, rd.blockReason);
      return;
   }
   
   // Execute trade
   bool executed = false;
   if(g_strategyMode == STRATEGY_BOOM && InpBoomSplitEntry)
   {
      // Same entry and SL, two targets: scalp at ~1R, long at ~2.75R.
      double risk   = MathAbs(signal.entryPrice - signal.stopLoss);
      int    digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
      TradeSignal longLeg  = signal;
      TradeSignal scalpLeg = signal;
      if(signal.type == SIGNAL_BUY)
      {
         longLeg.takeProfit  = NormalizeDouble(signal.entryPrice + InpBoomLongTargetR  * risk, digits);
         scalpLeg.takeProfit = NormalizeDouble(signal.entryPrice + InpBoomScalpTargetR * risk, digits);
      }
      else
      {
         longLeg.takeProfit  = NormalizeDouble(signal.entryPrice - InpBoomLongTargetR  * risk, digits);
         scalpLeg.takeProfit = NormalizeDouble(signal.entryPrice - InpBoomScalpTargetR * risk, digits);
      }

      // Adaptive legs: rd.adaptiveLegs veio do RiskEngine (1 -> so LONG,
      // 2 -> LONG+SCALP, 3 -> LONG+SCALP+CYCLE). Cada perna usa o MESMO
      // lote-por-perna (slice do orcamento), nunca o lote cheio repetido
      // (que triplicava o risco do setup em contas pequenas).
      double legLot  = rd.approvedLotSize;
      bool okLong  = false, okScalp = false, okCycle = false;
      if(rd.adaptiveLegs >= 1)
         okLong  = g_trade.ExecuteLeg(longLeg, legLot, BOOM_LONG_MAGIC);
      if(rd.adaptiveLegs >= 2 && okLong)
         okScalp = g_trade.ExecuteLeg(scalpLeg, legLot, BOOM_SCALP_MAGIC);

      // Millisecond cycle (3rd leg): apenas em high-prob e se o orcamento
      // comportar uma 3a perna. Mesmo entry/SL, mini-TP x risk.
      if(InpBoomCycleEnable && signal.highProb && rd.adaptiveLegs >= 3)
      {
         TradeSignal cycleLeg = signal;
         cycleLeg.takeProfit = (signal.type == SIGNAL_BUY)
            ? NormalizeDouble(signal.entryPrice + InpBoomCycleTargetR * risk, digits)
            : NormalizeDouble(signal.entryPrice - InpBoomCycleTargetR * risk, digits);
         double cycleLot = MathMax(SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN), legLot);
         okCycle = g_trade.ExecuteLeg(cycleLeg, cycleLot, BOOM_CYCLE_MAGIC);
      }

      executed = (okLong || okScalp || okCycle);

      Print("[EA] BOOM split entry: long=", okLong, " scalp=", okScalp,
            " cycle=", okCycle, " highProb=", signal.highProb,
            " legs=", rd.adaptiveLegs, " legLot=", DoubleToString(legLot, 2),
            " risk=", DoubleToString(risk, 2));

      if(executed)
      {
         g_trade.SetManageEnabled(false);   // wait for the scalp TP
         if(g_boomMan != NULL)
            g_boomMan.OnEntry();
      }
   }
   else
   {
      executed = g_trade.Execute(signal, rd.approvedLotSize);
      if(executed && g_strategyMode == STRATEGY_BOOM && g_boomMan != NULL)
         g_boomMan.OnEntry();
   }

   if(executed)
   {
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
