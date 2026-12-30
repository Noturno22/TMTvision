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
#include "Engines\MACrossStrategyEngine.mqh"
#include "Engines\MeanReversionStrategyEngine.mqh"
#include "Engines\HftScalpStrategyEngine.mqh"
#include "Engines\BoomStrategyEngine.mqh"
#include "Indicators\GannMap.mqh"
#include "Engines\GannStrategyEngine.mqh"
#include "Engines\VisionMapStrategyEngine.mqh"
#include "Engines\BoomManager.mqh"
#include "Engines\RiskEngine.mqh"
#include "Engines\TradeEngine.mqh"
#include "Filters\SessionFilter.mqh"
#include "Filters\NewsFilter.mqh"
#include "AI\AIDecisionStub.mqh"
#include "AI\PythonBridgeAI.mqh"
#include "Logging\FileLogger.mqh"
#include "Logging\DBLogger.mqh"
#include "UI\InfoPanel.mqh"
#include "Control\ControlChannel.mqh"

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
IAIDecisionLayer    *g_ai      = NULL;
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

// Strategy engines (independent; can run alone or as confluence voters)
CMACrossStrategyEngine       *g_maCross  = NULL;
CMeanReversionStrategyEngine *g_meanRev = NULL;
CHftScalpStrategyEngine      *g_hft     = NULL;
CAurumStrategyEngine         *g_aurum   = NULL;
CEntryStrategyEngine         *g_pullback = NULL;
CGannStrategyEngine          *g_gann    = NULL;
CVisionMapStrategyEngine     *g_visionMap = NULL;
CGannMap                     *g_gannMap = NULL;
datetime g_lastBarBoom=0,g_lastBarMACross=0,g_lastBarMeanRev=0,g_lastBarAurum=0,g_lastBarPullback=0;
datetime g_lastBarGann=0,g_lastBarGannEval=0;
datetime g_lastBarVisionMap=0;
datetime g_lastBarStruct=0;

// Closed-deal stats are only consumed by the panel and the dashboard status
// blob; mark them dirty on events and recompute at most once a second.
bool     g_statsDirty  = false;
uint     g_statsLastMs = 0;

// Active strategy (selected by the InpStrategyMode input at runtime)
StrategyMode             g_strategyMode = STRATEGY_BOOM;

string StrategyName(const StrategyMode m)
{
   switch(m)
   {
      case STRATEGY_PULLBACK:       return "PULLBACK";
      case STRATEGY_AURUM:          return "AURUM";
      case STRATEGY_MA_CROSS:       return "MA_CROSS";
      case STRATEGY_MEAN_REVERSION: return "MEAN_REVERSION";
      case STRATEGY_HFT:            return "HFT";
      case STRATEGY_GANN:           return "GANN";
      case STRATEGY_VISIONMAP:      return "VISIONMAP";
      default:                      return "BOOM";
   }
}

// On-chart status panel
CInfoPanel              *g_panel = NULL;

// Dashboard control channel (PythonAI/api <-> MQL5/Files bridge)
CControlChannel         *g_ctrl = NULL;
RuntimeFlags             g_rtFlags;
RuntimeParams            g_rtParams;

//+------------------------------------------------------------------+
//| Recompute closed-deal stats (expensive ÔÇö new M5 bar only)         |
//+------------------------------------------------------------------+
void RefreshClosedStats()
{
   // Panel-only data: the strategy tester has no chart to render it on, and
   // this scans the whole deal history — never run it during a backtest.
   if(MQLInfoInteger(MQL_TESTER))
      return;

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
         if(!IsRobotMagic(dealMagic)) continue;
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
//| Recompute closed-deal stats when dirty, at most once a second     |
//+------------------------------------------------------------------+
void RefreshClosedStatsThrottled()
{
   if(!g_statsDirty)
      return;
   uint nowMs = GetTickCount();
   if(nowMs - g_statsLastMs < 1000)
      return;
   g_statsLastMs = nowMs;
   g_statsDirty  = false;
   RefreshClosedStats();
}

//+------------------------------------------------------------------+
//| Redraw the on-chart info panel                                    |
//+------------------------------------------------------------------+
void DrawInfoPanel()
{
   if(g_panel == NULL)
      return;
   // The tester has no interactive chart: skip the whole HUD rebuild.
   if(MQLInfoInteger(MQL_TESTER))
      return;

   string diag = "no evaluation yet";
   datetime dTime = 0;
   bool haveDiag = false;
   if(g_boomEntry != NULL)
      haveDiag = g_boomEntry.GetLastDiag(diag, dTime);
   else if(g_hft != NULL)
      haveDiag = g_hft.GetLastDiag(diag, dTime);
   if(haveDiag)
      diag += StringFormat(" @%s", TimeToString(dTime, TIME_MINUTES));

   color led = PANEL_OK;
   if(g_risk.IsShutdown())
      led = PANEL_NEG;
   else if(g_risk.IsBlocked())
      led = PANEL_WARN;

   g_panel.Begin(led);

   g_panel.Title("QUAN5 - " + StrategyName(g_strategyMode));
   ENUM_TIMEFRAMES panelTF;
   switch(g_strategyMode)
   {
      case STRATEGY_BOOM:           panelTF = InpBoomEntryTF;  break;
      case STRATEGY_AURUM:          panelTF = PERIOD_M5;       break;
      case STRATEGY_MA_CROSS:       panelTF = InpMaCrossTF;    break;
      case STRATEGY_MEAN_REVERSION: panelTF = InpMeanRevTF;    break;
      case STRATEGY_HFT:            panelTF = InpHftContextTF; break;
      case STRATEGY_GANN:           panelTF = InpGannTF;       break;
      case STRATEGY_VISIONMAP:      panelTF = InpVisionMapTF;  break;
      default:                      panelTF = PERIOD_M5;       break;
   }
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
//| Dashboard control channel - runtime config & status              |
//+------------------------------------------------------------------+
void InitRuntimeConfig()
{
   g_rtFlags.entriesEnabled       = true;
   g_rtFlags.hftEnabled           = true;
   g_rtFlags.confluenceEnabled    = InpBoomUseConfluenceFilter;
   g_rtFlags.structureGateEnabled = InpStructureGate;
   g_rtFlags.strictObGate         = InpBoomObMitigatedGate;
   g_rtFlags.strictMaTouchGate    = InpBoomMaTouchGate;
   g_rtFlags.strictMaCrossGate    = InpBoomMaCrossGate;
   g_rtFlags.strictM1HhGate       = InpBoomM1HhGate;
   g_rtFlags.managementEnabled    = true;
   g_rtFlags.offScheduleEnabled   = InpOffScheduleEnabled;
   g_rtFlags.maCrossEnabled       = InpMaCrossEnabled || (g_strategyMode == STRATEGY_MA_CROSS);
   g_rtFlags.maCrossAsConfluence  = InpMaCrossAsConfluence;
   g_rtFlags.paperMode            = InpAIPaperMode;
   g_rtFlags.aiPaused             = false;
   g_rtFlags.aiEnabled            = InpAIEnabled;   // semente de boot; dashboard pode mudar em runtime

   // per-strategy run flags: default = only selected InpStrategyMode
   g_rtFlags.runBoom     = (g_strategyMode == STRATEGY_BOOM);
   g_rtFlags.runMaCross  = (g_strategyMode == STRATEGY_MA_CROSS) || InpMaCrossEnabled;
   g_rtFlags.runMeanRev  = (g_strategyMode == STRATEGY_MEAN_REVERSION);
   g_rtFlags.runHft      = (g_strategyMode == STRATEGY_HFT);
   g_rtFlags.runAurum    = (g_strategyMode == STRATEGY_AURUM);
   g_rtFlags.runPullback = (g_strategyMode == STRATEGY_PULLBACK);
   g_rtFlags.runGann     = (g_strategyMode == STRATEGY_GANN) || InpGannEnabled;
   g_rtFlags.runVisionMap= (g_strategyMode == STRATEGY_VISIONMAP);
   // confluence voters (used when comboMode != 0); confBoom also mirrors the
   // BOOM confluence filter so the dashboard switch starts in sync with it
   g_rtFlags.confBoom     = InpConfBoom || (g_rtFlags.runBoom && g_rtFlags.confluenceEnabled);
   g_rtFlags.confMaCross  = InpMaCrossAsConfluence;
   g_rtFlags.confMeanRev  = false;
   g_rtFlags.confHft      = false;
   g_rtFlags.confAurum    = false;
   g_rtFlags.confPullback = false;
   g_rtFlags.confGann     = InpGannAsConfluence || (g_strategyMode == STRATEGY_GANN);
   g_rtFlags.confVisionMap= InpConfVisionMap;
   g_rtFlags.comboMode = InpComboMode; // 0=off(independent),1=AND,2=OR,3=N_OF_M
   g_rtFlags.comboMin  = InpComboMin;

   g_rtParams.riskPerTradePct       = InpRiskPerTradePct;
   g_rtParams.maxDailyDrawdownPct   = InpMaxDailyDrawdownPct;
   g_rtParams.maxWeeklyDrawdownPct  = InpMaxWeeklyDrawdownPct;
   g_rtParams.maxConsecLosses       = InpMaxConsecLosses;
   g_rtParams.cooldownMinutes       = InpCooldownMinutes;
   g_rtParams.stopEquityPct         = InpStopEquityPct;
   g_rtParams.maxRiskPerLegPct      = InpMaxRiskPerLegPct;
   g_rtParams.marginBuffer          = InpRiskMarginBuffer;
   g_rtParams.boomMinRR             = InpBoomMinRR;
   g_rtParams.boomWindowMin         = InpBoomEntryWindowMin;
   g_rtParams.boomWindowMax         = InpBoomWindowMaxMin;
   g_rtParams.boomHoldbackMin       = InpBoomHoldbackMin;
   g_rtParams.boomMinSlAtrMult      = InpBoomMinSlAtrMult;
   g_rtParams.boomSweepMinutes      = InpBoomSweepMinutes;
   g_rtParams.boomVolExpansionMult  = InpBoomVolExpansionMult;
   g_rtParams.boomMinConfluence     = InpBoomMinConfluence;
   g_rtParams.boomMinQuality        = InpBoomMinQuality;
   g_rtParams.maTouchP1             = InpBoomMaTouchP1;
   g_rtParams.maTouchP2             = InpBoomMaTouchP2;
   g_rtParams.maTouchBars           = InpBoomMaTouchBars;
   g_rtParams.m1HhBars              = InpBoomM1HhBars;
   g_rtParams.maCrossFast           = InpMaCrossFast;
   g_rtParams.maCrossSlow           = InpMaCrossSlow;
   g_rtParams.maCrossTouchPeriod    = InpMaCrossTouchPeriod;
   g_rtParams.maCrossLookback       = InpMaCrossLookback;
   g_rtParams.maCrossMinRR          = InpMaCrossMinRR;
   g_rtParams.maCrossSlAtrMult      = InpMaCrossSlAtrMult;
   g_rtParams.offStartMin           = InpOffScheduleStartMin;
   g_rtParams.offEndMin             = InpOffScheduleEndMin;
   g_rtParams.structMinTouches      = InpStructureMinTouches;
   g_rtParams.structRangeAtrMult    = InpStructureRangeAtrMult;
   g_rtParams.structBreakoutAtrMult = InpStructureBreakoutAtrMult;
   g_rtParams.structBreakoutBars    = InpStructureBreakoutBars;
   g_rtParams.beTriggerATR          = InpBreakevenTriggerATR;
   g_rtParams.trailingATR           = InpTrailingATR;
   g_rtParams.trailMinStepATR       = InpTrailMinStepATR;
   g_rtParams.partialCloseRatio     = InpPartialCloseRatio;

   if(g_ctrl != NULL) { delete g_ctrl; g_ctrl = NULL; }
   g_ctrl = new CControlChannel();
   g_ctrl.Init(g_rtFlags, g_rtParams);
}

void ApplyRuntimeConfig()
{
   if(g_ctrl == NULL)
      return;

   RuntimeFlags  f = g_ctrl.Flags();
   RuntimeParams p = g_ctrl.Params();

   int maxOpen = (g_strategyMode == STRATEGY_BOOM)
                 ? (InpBoomMaxOpenTrades + InpBoomMaxAddOns + (InpBoomCycleEnable ? 1 : 0))
                 : ((g_strategyMode == STRATEGY_AURUM) ? InpAurumMaxOpenTrades :
                    ((g_strategyMode == STRATEGY_HFT) ? InpHftMaxOpenTrades :
                    ((g_strategyMode == STRATEGY_VISIONMAP) ? InpVisionMapMaxOpenTrades : InpMaxOpenTrades)));
   double minRR = (g_strategyMode == STRATEGY_BOOM)  ? p.boomMinRR
                : (g_strategyMode == STRATEGY_AURUM) ? InpAurumMinRR
                : (g_strategyMode == STRATEGY_MEAN_REVERSION) ? InpMeanRevMinRR
                : (g_strategyMode == STRATEGY_MA_CROSS) ? InpMaCrossMinRR
                : (g_strategyMode == STRATEGY_HFT) ? InpHftMinRR
                : (g_strategyMode == STRATEGY_GANN) ? InpGannMinRR
                : (g_strategyMode == STRATEGY_VISIONMAP) ? InpVisionMapMinRR
                : InpMinRR;

   if(g_risk != NULL)
   {
      int maxConsec = (g_strategyMode == STRATEGY_HFT) ? InpHftMaxConsecLosses : p.maxConsecLosses;
      int coolMin   = (g_strategyMode == STRATEGY_HFT) ? InpHftCooldownMinutes : p.cooldownMinutes;
      g_risk.SetParameters(p.riskPerTradePct, p.maxDailyDrawdownPct, p.maxWeeklyDrawdownPct,
                           maxConsec, coolMin, p.stopEquityPct,
                           maxOpen, minRR, p.maxRiskPerLegPct);
      g_risk.SetSingleLegMode(g_strategyMode == STRATEGY_HFT);
      g_risk.SetMarginBuffer(p.marginBuffer);
      g_risk.SetPerLegHardBlock(InpRiskPerLegHardBlock);
   }

   if(g_boomEntry != NULL)
   {
      g_boomEntry.SetParameters(p.boomMinRR, p.boomWindowMin, p.boomWindowMax,
                                p.boomHoldbackMin, InpAurumMaxZoneAgeBars,
                                InpAurumSLBufferATR, InpBoomUseEmaCross);
      g_boomEntry.SetRiskModel(p.boomMinSlAtrMult);
      g_boomEntry.SetConfluence(f.confluenceEnabled, 0, p.boomSweepMinutes,
                                p.boomVolExpansionMult, p.boomMinConfluence);
      g_boomEntry.SetStrictConfirmation(f.strictObGate, f.strictMaTouchGate,
                                        p.maTouchP1, p.maTouchP2, p.maTouchBars,
                                        f.strictMaCrossGate, f.strictM1HhGate, p.m1HhBars);
      g_boomEntry.SetStructureConfig(p.structMinTouches, p.structRangeAtrMult,
                                     p.structBreakoutAtrMult, p.structBreakoutBars,
                                     f.structureGateEnabled);
      g_boomEntry.SetClockRequired(f.runBoom && InpBoomRequireClock);
      g_boomEntry.SetQualityFloor(p.boomMinQuality);
      g_boomEntry.SetMACrossConfluence(g_maCross, f.maCrossAsConfluence);
   }

   // Per-engine enable = the same predicate OnTick uses to evaluate it, so a
   // dashboard toggle alone decides whether the engine ever runs (bug: hidden
   // master flags such as maCrossEnabled/hftEnabled used to veto the card).
   if(g_maCross != NULL)
   {
      bool maEnabled = f.runMaCross || (f.comboMode != 0 && f.confMaCross)
                       || f.maCrossAsConfluence;   // BOOM confluence reads DirectionSignal()
      g_maCross.SetParameters(InpMaCrossTF, p.maCrossFast, p.maCrossSlow,
                              p.maCrossTouchPeriod, p.maCrossLookback,
                              p.maCrossMinRR, p.maCrossSlAtrMult, maEnabled);
   }

   if(g_meanRev != NULL)
      g_meanRev.SetEnabled(f.runMeanRev || (f.comboMode != 0 && f.confMeanRev));

   if(g_hft != NULL)
      g_hft.SetEnabled(f.runHft || (f.comboMode != 0 && f.confHft));

    if(g_gann != NULL)
    {
       bool gannEnabled = f.runGann || f.confGann;
       g_gann.SetParameters(InpGannTF, InpGannMinRR, InpGannSlAtrMult,
                            InpGannTouchTolAtr, gannEnabled);
    }

    if(g_visionMap != NULL)
       g_visionMap.SetParameters(InpVisionMapTF, InpVisionMapMinRR,
                                 f.runVisionMap || (f.comboMode != 0 && f.confVisionMap));

   // AURUM / PULLBACK have no internal flag: OnTick gates them on runAurum /
   // runPullback directly.

   if(g_boomMan != NULL)
   {
      g_boomMan.SetParameters(InpBoomMaxAddOns, p.boomWindowMin, p.boomHoldbackMin,
                              p.boomMinRR, p.boomWindowMax);
      g_boomMan.SetEntriesEnabled(f.entriesEnabled);
   }

   if(g_trade != NULL)
   {
      g_trade.SetParameters(p.beTriggerATR, p.trailingATR, p.partialCloseRatio,
                            p.trailMinStepATR);
      g_trade.SetPaperMode(f.paperMode);
   }

   if(g_ai != NULL)
      g_ai.SetEnabled(f.aiEnabled && !f.aiPaused);

   if(g_risk != NULL)
      g_risk.SetLimits(InpMaxOrdersPerMinute, InpMaxOrdersPerBar);

   // Verification aid: one journal line with the effective strategy set
   string active = "";
   if(f.runBoom)     active += "BOOM,";
   if(f.runMaCross)  active += "MA_CROSS,";
   if(f.runMeanRev)  active += "MEAN_REVERSION,";
   if(f.runHft)      active += "HFT,";
   if(f.runAurum)    active += "AURUM,";
   if(f.runPullback) active += "PULLBACK,";
   if(f.runGann)     active += "GANN,";
   if(f.runVisionMap) active += "VISIONMAP,";
   if(StringLen(active) > 0)
      active = StringSubstr(active, 0, StringLen(active) - 1);
   else
      active = "NONE";
   Print("[EA] active strategies: ", active,
         " combo=", f.comboMode, " entries=", f.entriesEnabled,
         " engines=", (g_boomEntry!=NULL?1:0), (g_maCross!=NULL?1:0),
         (g_meanRev!=NULL?1:0), (g_hft!=NULL?1:0), (g_aurum!=NULL?1:0),
         (g_pullback!=NULL?1:0), (g_gann!=NULL?1:0), (g_visionMap!=NULL?1:0));
}

bool OffScheduleActive(const RuntimeParams &p, const RuntimeFlags &f)
{
   if(!f.offScheduleEnabled)
      return false;
   if(p.offStartMin == p.offEndMin)
      return false;
   MqlDateTime dt;
   TimeCurrent(dt);
   int nowMin = dt.hour * 60 + dt.min;
   if(p.offStartMin < p.offEndMin)
      return (nowMin >= p.offStartMin && nowMin < p.offEndMin);
   return (nowMin >= p.offStartMin || nowMin < p.offEndMin);
}

string JsonEsc(const string s)
{
   string out = "";
   int n = StringLen(s);
   for(int i = 0; i < n; i++)
   {
      ushort c = StringGetCharacter(s, i);
      if(c == '"')            out += "\\\"";
      else if(c == '\\')      out += "\\\\";
      else if(c == '\n')      out += "\\n";
      else if(c == '\r')      out += "\\r";
      else if(c == '\t')      out += "\\t";
      else if(c < 32)         { }
      else                    out += ShortToString(c);
   }
   return out;
}

string JTime(const datetime t)
{
   return (t > 0) ? TimeToString(t, TIME_DATE | TIME_MINUTES | TIME_SECONDS) : "";
}

string JF(const string k, const bool v)
{
   return "\"" + k + "\":" + (v ? "true" : "false");
}

string JN(const string k, const double v, const int digits)
{
   return "\"" + k + "\":" + DoubleToString(v, digits);
}

string JI(const string k, const long v)
{
   return "\"" + k + "\":" + IntegerToString(v);
}

string JS(const string k, const string v)
{
   return "\"" + k + "\":\"" + JsonEsc(v) + "\"";
}

string StrategyEntry(const string name, const bool enabled, const string engine, const int positions)
{
   return "{" + JS("name", name)
        + "," + JF("enabled", enabled)
        + "," + JS("engine", engine)
        + "," + JI("positions", (long)positions) + "}";
}

string BuildStatusJson()
{
   RuntimeFlags  f = (g_ctrl != NULL) ? g_ctrl.Flags()  : g_rtFlags;
   RuntimeParams p = (g_ctrl != NULL) ? g_ctrl.Params() : g_rtParams;

   string flagsJson = "{" + JF("entriesEnabled", f.entriesEnabled)
      + "," + JF("hftEnabled", f.hftEnabled)
      + "," + JF("confluenceEnabled", f.confluenceEnabled)
      + "," + JF("structureGateEnabled", f.structureGateEnabled)
      + "," + JF("strictObGate", f.strictObGate)
      + "," + JF("strictMaTouchGate", f.strictMaTouchGate)
      + "," + JF("strictMaCrossGate", f.strictMaCrossGate)
      + "," + JF("strictM1HhGate", f.strictM1HhGate)
      + "," + JF("managementEnabled", f.managementEnabled)
      + "," + JF("offScheduleEnabled", f.offScheduleEnabled)
      + "," + JF("maCrossEnabled", f.maCrossEnabled)
      + "," + JF("maCrossAsConfluence", f.maCrossAsConfluence)
      + "," + JF("runBoom", f.runBoom) + "," + JF("runMaCross", f.runMaCross)
      + "," + JF("runMeanRev", f.runMeanRev) + "," + JF("runHft", f.runHft)
      + "," + JF("runAurum", f.runAurum) + "," + JF("runPullback", f.runPullback)
      + "," + JF("runGann", f.runGann) + "," + JF("runVisionMap", f.runVisionMap)
      + "," + JF("confBoom", f.confBoom) + "," + JF("confMaCross", f.confMaCross)
      + "," + JF("confMeanRev", f.confMeanRev) + "," + JF("confHft", f.confHft)
      + "," + JF("confAurum", f.confAurum) + "," + JF("confPullback", f.confPullback)
      + "," + JF("confGann", f.confGann) + "," + JF("confVisionMap", f.confVisionMap)
      + "," + JI("comboMode", f.comboMode) + "," + JI("comboMin", f.comboMin)
      + ","       + JF("paperMode", f.paperMode) + "," + JF("aiPaused", f.aiPaused) + "}";

   string paramsJson = "{" + JN("riskPerTradePct", p.riskPerTradePct, 4)
      + "," + JN("maxDailyDrawdownPct", p.maxDailyDrawdownPct, 4)
      + "," + JN("maxWeeklyDrawdownPct", p.maxWeeklyDrawdownPct, 4)
      + "," + JI("maxConsecLosses", p.maxConsecLosses)
      + "," + JI("cooldownMinutes", p.cooldownMinutes)
      + "," + JN("stopEquityPct", p.stopEquityPct, 4)
      + "," + JN("maxRiskPerLegPct", p.maxRiskPerLegPct, 4)
      + "," + JN("marginBuffer", p.marginBuffer, 4)
      + "," + JN("boomMinRR", p.boomMinRR, 4)
      + "," + JI("boomWindowMin", p.boomWindowMin)
      + "," + JI("boomWindowMax", p.boomWindowMax)
      + "," + JI("boomHoldbackMin", p.boomHoldbackMin)
      + "," + JN("boomMinSlAtrMult", p.boomMinSlAtrMult, 4)
      + "," + JI("boomSweepMinutes", p.boomSweepMinutes)
      + "," + JN("boomVolExpansionMult", p.boomVolExpansionMult, 4)
      + "," + JI("boomMinConfluence", p.boomMinConfluence)
      + "," + JI("boomMinQuality", p.boomMinQuality)
      + "," + JI("maTouchP1", p.maTouchP1)
      + "," + JI("maTouchP2", p.maTouchP2)
      + "," + JI("maTouchBars", p.maTouchBars)
      + "," + JI("m1HhBars", p.m1HhBars)
      + "," + JI("maCrossFast", p.maCrossFast)
      + "," + JI("maCrossSlow", p.maCrossSlow)
      + "," + JI("maCrossTouchPeriod", p.maCrossTouchPeriod)
      + "," + JI("maCrossLookback", p.maCrossLookback)
      + "," + JN("maCrossMinRR", p.maCrossMinRR, 4)
      + "," + JN("maCrossSlAtrMult", p.maCrossSlAtrMult, 4)
      + "," + JI("offStartMin", p.offStartMin)
      + "," + JI("offEndMin", p.offEndMin)
      + "," + JI("structMinTouches", p.structMinTouches)
      + "," + JN("structRangeAtrMult", p.structRangeAtrMult, 4)
      + "," + JN("structBreakoutAtrMult", p.structBreakoutAtrMult, 4)
      + "," + JI("structBreakoutBars", p.structBreakoutBars)
      + "," + JN("beTriggerATR", p.beTriggerATR, 4)
      + "," + JN("trailingATR", p.trailingATR, 4)
      + "," + JN("trailMinStepATR", p.trailMinStepATR, 4)
      + "," + JN("partialCloseRatio", p.partialCloseRatio, 4) + "}";

   double balance     = AccountInfoDouble(ACCOUNT_BALANCE);
   double equity      = AccountInfoDouble(ACCOUNT_EQUITY);
   double marginFree  = AccountInfoDouble(ACCOUNT_MARGIN_FREE);
   double marginLevel = AccountInfoDouble(ACCOUNT_MARGIN_LEVEL);
   long   leverage    = AccountInfoInteger(ACCOUNT_LEVERAGE);
   string currency    = AccountInfoString(ACCOUNT_CURRENCY);

   string accountJson = "{" + JN("balance", balance, 2)
      + "," + JN("equity", equity, 2)
      + "," + JN("marginFree", marginFree, 2)
      + "," + JN("marginLevel", marginLevel, 1)
      + "," + JI("leverage", leverage)
      + "," + JS("currency", currency) + "}";

   string riskState = (g_risk != NULL) ? g_risk.RiskStateText() : "UNKNOWN";
   bool   blocked   = (g_risk != NULL) ? g_risk.IsBlocked()  : false;
   bool   shutdown  = (g_risk != NULL) ? g_risk.IsShutdown() : false;
   long   coolUntil = (g_risk != NULL) ? (long)g_risk.CooldownUntil() : 0;
   long   consec    = (g_risk != NULL) ? g_risk.ConsecLosses() : 0;

   string riskJson = "{" + JS("state", riskState)
      + "," + JF("blocked", blocked)
      + "," + JF("shutdown", shutdown)
      + "," + JI("cooldownUntilUnix", coolUntil)
      + "," + JI("consecLosses", consec) + "}";

   string evalText = "";
   datetime evalTime = 0;
   if(g_boomEntry != NULL)
      g_boomEntry.GetLastDiag(evalText, evalTime);
   else if(g_hft != NULL)
      g_hft.GetLastDiag(evalText, evalTime);
   string lastEvalJson = "{" + JS("text", evalText) + "," + JS("time", JTime(evalTime)) + "}";

   double winRate = (g_cClosedCnt > 0) ? (100.0 * g_cWinCnt / double(g_cClosedCnt)) : 0.0;
   string closedJson = "{" + JI("count", g_cClosedCnt)
      + "," + JI("wins", g_cWinCnt)
      + "," + JN("winRate", winRate, 2)
      + "," + JN("pnl", g_cClosedPnl, 2)
      + "," + JI("days", g_cUniqueDays)
      + "," + JN("lastPnl", g_cLastPnl, 2)
      + "," + JS("lastPnlTime", JTime(g_cLastPnlTime)) + "}";

   MqlDateTime dt;
   TimeCurrent(dt);
   int serverMin = dt.hour * 60 + dt.min;
   bool offActive = OffScheduleActive(p, f);
   string offJson = "{" + JF("enabled", f.offScheduleEnabled)
      + "," + JI("startMin", p.offStartMin)
      + "," + JI("endMin", p.offEndMin)
      + "," + JI("serverMin", serverMin)
      + "," + JF("active", offActive) + "}";

   int digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
   string positions = "";
   int posCount = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket <= 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      long magic = PositionGetInteger(POSITION_MAGIC);
      if(!IsRobotMagic(magic)) continue;
      long ptype = PositionGetInteger(POSITION_TYPE);
      if(ptype != POSITION_TYPE_BUY && ptype != POSITION_TYPE_SELL) continue;

      if(posCount > 0) positions += ",";
      positions += "{" + JI("ticket", (long)ticket)
         + "," + JS("type", (ptype == POSITION_TYPE_BUY ? "BUY" : "SELL"))
         + "," + JN("lots", PositionGetDouble(POSITION_VOLUME), 2)
         + "," + JN("open", PositionGetDouble(POSITION_PRICE_OPEN), digits)
         + "," + JN("sl", PositionGetDouble(POSITION_SL), digits)
         + "," + JN("tp", PositionGetDouble(POSITION_TP), digits)
         + "," + JN("profit", PositionGetDouble(POSITION_PROFIT)
                              + PositionGetDouble(POSITION_SWAP), 2) + "}";
      posCount++;
   }

   int boomPos = 0, maPos=0, mrPos=0, hftPos=0, aurPos=0, pbPos=0, gannPos=0, vmPos=0;
   for(int pi=PositionsTotal()-1; pi>=0; pi--)
   {
      if(PositionGetTicket(pi)<=0) continue;
      if(PositionGetString(POSITION_SYMBOL)!=_Symbol) continue;
      long mg = PositionGetInteger(POSITION_MAGIC);
      if(mg==BOOM_LONG_MAGIC||mg==BOOM_SCALP_MAGIC||mg==BOOM_CYCLE_MAGIC) boomPos++;
      else if(mg==MA_CROSS_MAGIC) maPos++;
      else if(mg==MEAN_REVERSION_MAGIC) mrPos++;
      else if(IsHftMagic(mg)) hftPos++;
      else if(mg==AURUM_MAGIC) aurPos++;
      else if(mg==PULLBACK_MAGIC) pbPos++;
      else if(mg==GANN_MAGIC) gannPos++;
      else if(mg==VISIONMAP_MAGIC) vmPos++;
   }
   string strategiesJson = "["
       + "{" + JS("name","BOOM") + "," + JF("enabled", f.runBoom) + "," + JF("confluence", f.confBoom) + "," + JS("engine","CBoomStrategyEngine") + "," + JI("positions", boomPos) + "}"
       + ",{" + JS("name","MA_CROSS") + "," + JF("enabled", f.runMaCross) + "," + JF("confluence", f.confMaCross) + "," + JS("engine","CMACrossStrategyEngine") + "," + JI("positions", maPos) + "}"
       + ",{" + JS("name","MEAN_REVERSION") + "," + JF("enabled", f.runMeanRev) + "," + JF("confluence", f.confMeanRev) + "," + JS("engine","CMeanReversionStrategyEngine") + "," + JI("positions", mrPos) + "}"
       + ",{" + JS("name","HFT") + "," + JF("enabled", f.runHft) + "," + JF("confluence", f.confHft) + "," + JS("engine","CHftScalpStrategyEngine") + "," + JI("positions", hftPos) + "}"
       + ",{" + JS("name","AURUM") + "," + JF("enabled", f.runAurum) + "," + JF("confluence", f.confAurum) + "," + JS("engine","CAurumStrategyEngine") + "," + JI("positions", aurPos) + "}"
       + ",{" + JS("name","PULLBACK") + "," + JF("enabled", f.runPullback) + "," + JF("confluence", f.confPullback) + "," + JS("engine","CEntryStrategyEngine") + "," + JI("positions", pbPos) + "}"
       + ",{" + JS("name","GANN") + "," + JF("enabled", f.runGann) + "," + JF("confluence", f.confGann) + "," + JS("engine","CGannStrategyEngine") + "," + JI("positions", gannPos) + "}"
       + ",{" + JS("name","VISIONMAP") + "," + JF("enabled", f.runVisionMap) + "," + JF("confluence", f.confVisionMap) + "," + JS("engine","CVisionMapStrategyEngine") + "," + JI("positions", vmPos) + "}"
       + "]";

   string json = "{";
   json += JS("heartbeat", JTime(TimeCurrent())) + ",";
   json += JI("heartbeatUnix", (long)TimeCurrent()) + ",";
   json += JS("symbol", _Symbol) + ",";
   json += JS("strategy", StrategyName(g_strategyMode)) + ",";
   json += JS("executionMode", f.paperMode ? "PAPER" : "LIVE") + ",";
   json += "\"strategies\":" + strategiesJson + ",";
   json += JI("configRevision", (g_ctrl != NULL) ? g_ctrl.Revision() : 0) + ",";
   json += JS("lastCommandId", (g_ctrl != NULL) ? g_ctrl.LastCommandId() : "") + ",";
   json += JS("lastCommand", (g_ctrl != NULL) ? g_ctrl.LastCommand() : "") + ",";
   json += JS("lastCommandAt", JTime((g_ctrl != NULL) ? g_ctrl.LastCommandAt() : 0)) + ",";
   json += "\"flags\":" + flagsJson + ",";
   json += "\"params\":" + paramsJson + ",";
   json += "\"offSchedule\":" + offJson + ",";
   json += "\"account\":" + accountJson + ",";
   json += "\"risk\":" + riskJson + ",";
   json += "\"lastEval\":" + lastEvalJson + ",";
   string aiJson;
   if(g_ai != NULL)
      aiJson = "{" + JF("enabled", f.aiEnabled)
         + "," + JF("paused", f.aiPaused)
         + "," + JN("scoreMin", InpAIScoreMin, 4)
         + "," + JS("model", g_ai.LastModel())
         + "," + JN("latencyMs", g_ai.LastLatencyMs(), 1)
         + "," + JS("error", g_ai.LastError())
         + "," + JN("score", g_ai.LastScore(), 4)
         + "," + JS("endpoint", InpAIEndpoint)
         + "," + JF("paperMode", InpAIPaperMode)
         + "," + JS("failMode", (InpAIFailMode == AI_FAIL_BLOCK) ? "block" : "stub") + "}";
   else
      aiJson = "{" + JF("enabled", f.aiEnabled)
         + "," + JF("paused", f.aiPaused)
         + "," + JN("scoreMin", InpAIScoreMin, 4)
         + "," + JS("model", "unavailable") + "," + JS("error", "bridge_null") + "}";

    json += "\"closed\":" + closedJson + ",";
    json += "\"ai\":" + aiJson + ",";
    json += "\"positions\":[" + positions + "]";
   json += "}";
   return json;
}

void OnTimer()
{
   if(g_ctrl == NULL)
      return;

   // Throttle to ~1 wall-clock second. The dashboard reads status from the
   // agent's Files dir (activeSource=tester), so Poll/Commit must run in the
   // tester too — but bounded by real time regardless of how often OnTimer
   // fires there (keeps F10's file-I/O cost at O(wall seconds)).
   static uint lastCtrlMs = 0;
   uint nowMs = (uint)GetTickCount();
   if(lastCtrlMs != 0 && nowMs - lastCtrlMs < 1000)
      return;
   lastCtrlMs = nowMs;

   g_ctrl.Poll();

   if(g_ctrl.ConsumeApply())
   {
      ApplyRuntimeConfig();
      Print("[EA] Dashboard config applied (rev ", g_ctrl.Revision(), ")");
   }

   if(g_ctrl.ConsumeCloseAll() && g_trade != NULL)
   {
      int n = g_trade.CloseAllPositions();
      Print("[EA] Dashboard closeAll: ", n, " position(s) closed");
   }

   if(g_ctrl.ConsumeResetBlock() && g_risk != NULL)
   {
      bool ok = g_risk.ClearBlock();
      Print("[EA] Dashboard resetBlock: ", ok ? "cleared" : "ignored (emergency shutdown)");
   }

   if(g_ctrl.ConsumePauseAi())
   {
      g_fileLog.Log(EVENT_AI_PAUSED, _Symbol, "pauseAI");
      Print("[EA] AI paused by dashboard");
   }

   if(g_ctrl.ConsumeResumeAi())
   {
      g_fileLog.Log(EVENT_AI_PAUSED, _Symbol, "resumeAI");
      Print("[EA] AI resumed by dashboard");
   }

   g_ctrl.CommitStatus(BuildStatusJson());
}

//+------------------------------------------------------------------+
//| Expert initialization function                                     |
//+------------------------------------------------------------------+
int OnInit()
{
   // Validate configuration
   if(!ValidateConfig())
   {
      Print("[EA] Configuration validation failed ÔÇö aborting initialization");
      return INIT_PARAMETERS_INCORRECT;
   }
   
   g_strategyMode = InpStrategyMode;
   Print("[EA] Strategy mode (default): ", StrategyName(g_strategyMode));
   
   // Create event bus
   g_eventBus = new CEventBus();
   
   // Dependency injection ÔÇö construct all modules
   g_news    = new CMockNewsProvider();
    g_ai      = new CPythonBridgeAI(InpAIEndpoint, InpAIScoreMin, InpAITimeoutMs,
                                   InpAIEnabled, InpAIFailMode == AI_FAIL_BLOCK,
                                   InpAIModelVersion);
   g_market  = new CMarketDataEngine(_Symbol);
   g_session = new CSessionFilter();
   g_trend   = new CTrendEngine(g_market);
   g_vol     = new CVolatilityEngine(g_market);
   // Gann map (always built: drawing + filter queries for every strategy)
   g_gannMap = new CGannMap();
   g_gannMap.Configure(InpGannLookbackBars, InpGannTimeStepBars, InpGannCells,
                       InpGannPriceStep, InpGannTouchTolAtr, 0, InpGannDraw);
   // All 7 engines are created ALWAYS: they are pure logic (no indicator handle
   // is opened in a constructor), so every dashboard toggle can be honored.
   // g_entry only mirrors the engine of the selected InpStrategyMode (compat);
   // each engine is switched on/off at runtime by its run*/conf* flag.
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
   g_boomEntry = boom;

   g_maCross = new CMACrossStrategyEngine(g_market);
   g_maCross.SetParameters(InpMaCrossTF, InpMaCrossFast, InpMaCrossSlow,
                           InpMaCrossTouchPeriod, InpMaCrossLookback,
                           InpMaCrossMinRR, InpMaCrossSlAtrMult, true);

   g_meanRev = new CMeanReversionStrategyEngine(g_market);
   g_meanRev.SetParameters(InpMeanRevTF, InpMeanRevPeriod, InpMeanRevLookback,
                           InpMeanRevDevAtrMult, InpMeanRevRsiPeriod,
                           InpMeanRevOversold, InpMeanRevOverbought,
                           InpMeanRevSlAtrMult, InpMeanRevMinRR, true);

   g_hft = new CHftScalpStrategyEngine(g_market);
   g_hft.SetParameters(InpHftIntervalMs, InpHftContextTF, InpHftWindowSec,
                       InpHftMinSamples, InpHftEntryZ, InpHftSlAtrMult,
                       InpHftRewardRatio, InpHftMaxSpreadAtr,
                       InpHftCooldownMs, InpHftMomentumConfirm, true);
   g_hft.SetFortunaParameters(_Symbol, InpHftSignalTF, InpHftTrendTF, InpHftFortunaMode,
                              InpHftRsiPeriod, InpHftRsiBuy, InpHftRsiSell,
                              InpHftStochK, InpHftStochD, InpHftStochSlowing,
                              InpHftStochOversold, InpHftStochOverbought,
                              InpHftEmaPeriod, InpHftUseTrendFilter, InpHftCandleConfirm,
                              InpHftFortunaSlAtrMult, InpHftFortunaRewardRatio,
                              InpHftDailyLock, InpHftDailyTargetPct,
                              InpHftDailyLossPct, InpHftMaxTradesPerDay,
                              InpHftSwingEvery, InpHftSwingRewardMult, InpHftSwingSlAtrMult);
   g_hft.SetVisionBias(g_ai, InpHftUseVisionBias);

   g_aurum = new CAurumStrategyEngine(g_market);
   g_aurum.SetParameters(InpAurumMinRR, InpAurumClockTolerance,
                         InpAurumMaxZoneAgeBars, InpAurumSLBufferATR);

   g_pullback = new CEntryStrategyEngine(g_trend, g_vol, g_market, g_session, g_news, g_ai);
   g_pullback.SetMinRR(InpMinRR);

    g_gann = new CGannStrategyEngine(g_market);
    g_gann.SetMap(g_gannMap);
    g_gann.SetParameters(InpGannTF, InpGannMinRR, InpGannSlAtrMult,
                         InpGannTouchTolAtr, true);

    // VisionMap: traduz o sinal R1 do servidor (g_ai.GetSignal) em TradeSignal
    g_visionMap = new CVisionMapStrategyEngine(g_ai);
    g_visionMap.SetParameters(InpVisionMapTF, InpVisionMapMinRR, true);

    switch(g_strategyMode)
    {
      case STRATEGY_MA_CROSS:       g_entry = g_maCross;   break;
      case STRATEGY_MEAN_REVERSION: g_entry = g_meanRev;   break;
      case STRATEGY_HFT:            g_entry = g_hft;       break;
      case STRATEGY_AURUM:          g_entry = g_aurum;     break;
      case STRATEGY_GANN:           g_entry = g_gann;      break;
      case STRATEGY_VISIONMAP:      g_entry = g_visionMap; break;
      case STRATEGY_PULLBACK:       g_entry = g_pullback;  break;
      default:                      g_entry = g_boomEntry; break; // STRATEGY_BOOM
    }

   // MA-cross doubles as BOOM confluence (separate engine, NOT g_entry)
   g_boomEntry.SetMACrossConfluence(g_maCross, InpMaCrossAsConfluence);
   g_risk    = new CRiskEngine();
   g_trade   = new CTradeEngine(g_risk, _Symbol);
   g_trade.SetGannMap(g_gannMap, InpGannSnapTP);
   g_fileLog = new CFileLogger("MT5Robot");
   g_dbLog   = new CDBLogger(InpDBSocketHost, InpDBSocketPort);
   
   // Post-boom series manager (always built: gated by f.runBoom in OnTick)
   if(g_boomEntry != NULL && g_risk != NULL)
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
                         (g_strategyMode == STRATEGY_HFT) ? InpHftMaxConsecLosses : InpMaxConsecLosses,
                         (g_strategyMode == STRATEGY_HFT) ? InpHftCooldownMinutes : InpCooldownMinutes,
                         InpStopEquityPct,
                          (g_strategyMode == STRATEGY_BOOM)  ? (InpBoomMaxOpenTrades + InpBoomMaxAddOns
                                         + (InpBoomCycleEnable ? 1 : 0)) :
                          (g_strategyMode == STRATEGY_AURUM) ? InpAurumMaxOpenTrades :
                          (g_strategyMode == STRATEGY_HFT)   ? InpHftMaxOpenTrades :
                          (g_strategyMode == STRATEGY_VISIONMAP) ? InpVisionMapMaxOpenTrades :
                                                                 InpMaxOpenTrades,
                          (g_strategyMode == STRATEGY_BOOM)  ? InpBoomMinRR :
                          (g_strategyMode == STRATEGY_AURUM) ? InpAurumMinRR :
                          (g_strategyMode == STRATEGY_HFT)   ? InpHftMinRR :
                          (g_strategyMode == STRATEGY_VISIONMAP) ? InpVisionMapMinRR :
                                                                 InpMinRR,
                          InpMaxRiskPerLegPct);
    g_risk.SetMarginBuffer(InpRiskMarginBuffer);
    g_risk.SetPerLegHardBlock(InpRiskPerLegHardBlock);
    g_risk.SetSingleLegMode(g_strategyMode == STRATEGY_HFT);
    g_risk.SetLimits(InpMaxOrdersPerMinute, InpMaxOrdersPerBar);
   g_trade.SetParameters(InpBreakevenTriggerATR, InpTrailingATR, InpPartialCloseRatio,
                          InpTrailMinStepATR);
   g_trade.SetMinRiskPriceFloor(InpMinRiskPriceFloor);
   g_trade.SetPaperMode(InpAIPaperMode);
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
   if(InpDBLoggingEnabled && !MQLInfoInteger(MQL_TESTER))
   {
      if(!g_dbLog.Initialize())
      {
         Print("[EA] DBLogger initialization failed ÔÇö falling back to file-only logging");
      }
   }
   
      InitRuntimeConfig();
   ApplyRuntimeConfig();
   EventSetTimer(1);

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
            " (1=hedging, 0=netting) ÔÇö split entry requires hedging");
   }
   if(g_strategyMode == STRATEGY_HFT)
   {
       Print("[EA] HFT throttle=", InpHftIntervalMs, "ms window=", InpHftWindowSec,
             "s minN=", InpHftMinSamples, " z>=", InpHftEntryZ, " slAtr=", InpHftSlAtrMult,
             " reward=", InpHftRewardRatio, " maxSpreadAtr=", InpHftMaxSpreadAtr,
             " cooldown=", InpHftCooldownMs, "ms fortunaMode=", InpHftFortunaMode,
             " dailyTarget=", InpHftDailyTargetPct, "% dailyLoss=", InpHftDailyLossPct,
             "% maxTrades=", InpHftMaxTradesPerDay,
             " maxOpen=", InpHftMaxOpenTrades, " swingEvery=", InpHftSwingEvery);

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

   // HFT: sample the tick mid on every tick (decisions are throttled below)
   if(g_hft != NULL)
   {
      RuntimeFlags hf = (g_ctrl == NULL) ? g_rtFlags : g_ctrl.Flags();
      if(hf.runHft || (hf.comboMode != 0 && hf.confHft))
         g_hft.Observe(g_market.Bid(), g_market.Ask());
   }

    // Live panel refresh (throttled to avoid per-tick object churn)
    static uint lastPanelDraw = 0;
    uint nowMs = GetTickCount();
    if(nowMs - lastPanelDraw >= 500)
    {
       lastPanelDraw = nowMs;
       DrawInfoPanel();
    }
    // Closed-deal stats: O(history) scan, at most once a second when dirty
    RefreshClosedStatsThrottled();

   // Check circuit breakers every tick
   g_risk.CheckCircuitBreakers();
   if(g_risk.IsShutdown())
      return;
   
   // Manage open positions (trail, breakeven, partial close)
   // Dashboard: management master switch (respect BOOM split-entry wait)
   if(g_trade != NULL && g_ctrl != NULL)
   {
      bool manageOn = g_ctrl.Flags().managementEnabled;
      if(g_ctrl.Flags().runBoom && InpBoomSplitEntry && g_boomMan != NULL
         && !g_boomMan.ProtectionActive())
         manageOn = false;
      g_trade.SetManageEnabled(manageOn);
   }

    g_trade.ManageOpenPositions();

    if(g_hft != NULL && g_trade != NULL)
    {
       g_hft.RefreshDailyState();
       if(g_hft.ShouldCloseAll())
       {
           int n = g_trade.ClosePositionsByMagic(HFT_MAGIC);
           n += g_trade.ClosePositionsByMagic(HFT_SWING_MAGIC);
           if(n > 0)
             Print("[EA] HFT daily lock closed ", n, " position(s) dayPnl=",
                   DoubleToString(g_hft.DayPnl(), 2));
       }
    }

    // Gann map: re-anchors on each new M15 bar (drawing + line queries for gate/exit)

   if(g_gannMap != NULL)
   {
      datetime bt15 = g_market.BarOpen(PERIOD_M15);
      if(bt15 != g_lastBarGann)
      {
         g_lastBarGann = bt15;
         MqlRates m15[];
         if(g_market.GetRates(PERIOD_M15, m15, InpGannLookbackBars + 5)
            && g_gannMap.Update(m15, ArraySize(m15)))
         {
            if(InpGannDraw) g_gannMap.DrawObjects();
            else            g_gannMap.DeleteObjects();
         }
      }
   }

   // ---- multi-strategy evaluation (independent + optional combo/confluence) ----
   RuntimeFlags f = (g_ctrl != NULL) ? g_ctrl.Flags() : g_rtFlags;
   if(g_ctrl != NULL)
   {
      if(!f.entriesEnabled) return;
      if(OffScheduleActive(g_ctrl.Params(), f)) return;
   }
   if(g_risk.IsBlocked()) return;

   // BOOM management
   if(g_boomMan != NULL && g_ctrl != NULL)
      g_boomMan.SetEntriesEnabled(f.entriesEnabled && !OffScheduleActive(g_ctrl.Params(), f));
   if(g_boomEntry != NULL && g_boomMan != NULL && f.runBoom)
      g_boomMan.ManageOpenPositions();
   if(InpBoomSplitEntry && g_boomMan != NULL && g_boomMan.ProtectionActive())
   {
      g_trade.SetParameters(InpBreakevenTriggerATR, InpBoomTrailAfterScalpATR,
                            InpPartialCloseRatio, InpTrailMinStepATR);
      g_trade.SetManageEnabled(g_ctrl == NULL ? true : f.managementEnabled);
   }

    // AI snapshot FIRST: aquece o cache de score da barra (EnsureScore) antes
    // de qualquer engine — sem isso o sinal R1 do VisionMap so nasceria apos
    // Approve no loop de execucao e Evaluate() nao veria sinal nesta barra.
    MarketSnapshot aiSnap;
    TrendContext aiTrend;
    bool aiReady = false;
    if(f.aiEnabled && !f.aiPaused && g_ai != NULL && g_market != NULL && g_trend != NULL)
    {
      g_market.GetSnapshot(aiSnap);
      aiTrend = g_trend.Analyze();
      g_ai.ScoreSetup(aiSnap, aiTrend);   // 1 WebRequest/barra (cache por barTime)
      aiReady = true;
    }

    // collect signals per enabled strategy (respect cadence)
    TradeSignal sBoom; sBoom.type=SIGNAL_NONE; bool boomReady=false;
    TradeSignal sMa;   sMa.type=SIGNAL_NONE;   bool maReady=false;
    TradeSignal sMr;   sMr.type=SIGNAL_NONE;   bool mrReady=false;
    TradeSignal sHft;  sHft.type=SIGNAL_NONE;  bool hftReady=false;
    TradeSignal sAur;  sAur.type=SIGNAL_NONE;  bool aurReady=false;
    TradeSignal sPb;   sPb.type=SIGNAL_NONE;   bool pbReady=false;
    TradeSignal sGann; sGann.type=SIGNAL_NONE; bool gannReady=false;
    TradeSignal sVm;   sVm.type=SIGNAL_NONE;   bool vmReady=false;

   if(f.runBoom && g_boomEntry != NULL)
   {
      // Structure reads H1 + M5 series and rebuilds chart objects: a new
      // context bar is the finest cadence that can possibly change it.
      datetime stBt = g_market.BarOpen(InpBoomContextTF);
      if(stBt != g_lastBarStruct)
      {
         g_lastBarStruct = stBt;
         g_boomEntry.RefreshStructure();
      }

      datetime bt = g_market.BarOpen(InpBoomEntryTF);
      if(bt != g_lastBarBoom)
      {
         g_lastBarBoom = bt;
         sBoom = g_boomEntry.Evaluate(); boomReady = true;
         g_statsDirty = true;   // panel/status refresh, throttled in OnTick
      }
   }
   if((f.runMaCross || (f.comboMode!=0 && f.confMaCross)) && g_maCross != NULL)
   {
      datetime bt = g_market.BarOpen(InpMaCrossTF);
      if(bt != g_lastBarMACross) { g_lastBarMACross = bt; sMa = g_maCross.Evaluate(); maReady = true; }
   }
   if((f.runMeanRev || (f.comboMode!=0 && f.confMeanRev)) && g_meanRev != NULL)
   {
      datetime bt = g_market.BarOpen(InpMeanRevTF);
      if(bt != g_lastBarMeanRev) { g_lastBarMeanRev = bt; sMr = g_meanRev.Evaluate(); mrReady = true; }
   }
   if((f.runAurum || (f.comboMode!=0 && f.confAurum)) && g_aurum != NULL)
   {
      datetime bt = g_market.BarOpen(PERIOD_M5);
      if(bt != g_lastBarAurum) { g_lastBarAurum = bt; sAur = g_aurum.Evaluate(); aurReady = true; }
   }
   if((f.runPullback || (f.comboMode!=0 && f.confPullback)) && g_pullback != NULL)
   {
      datetime bt = g_market.BarOpen(PERIOD_M5);
      if(bt != g_lastBarPullback) { g_lastBarPullback = bt; sPb = g_pullback.Evaluate(); pbReady = true; }
   }
   if((f.runHft || (f.comboMode!=0 && f.confHft)) && g_hft != NULL && g_hft.Ready())
   { sHft = g_hft.Evaluate(); hftReady = true; }
    if((f.runGann || (f.comboMode!=0 && f.confGann)) && g_gann != NULL)
    {
      datetime bt = g_market.BarOpen(InpGannTF);
      if(bt != g_lastBarGannEval) { g_lastBarGannEval = bt; sGann = g_gann.Evaluate(); gannReady = true; }
    }
    if((f.runVisionMap || (f.comboMode!=0 && f.confVisionMap)) && g_visionMap != NULL)
    {
      datetime bt = g_market.BarOpen(InpVisionMapTF);
      if(bt != g_lastBarVisionMap) { g_lastBarVisionMap = bt; sVm = g_visionMap.Evaluate(); vmReady = true; }
    }

    // helper: direction
    int dirBoom = (sBoom.type==SIGNAL_BUY)?1:((sBoom.type==SIGNAL_SELL)?-1:0);
    int dirMa   = (sMa.type==SIGNAL_BUY)?1:((sMa.type==SIGNAL_SELL)?-1:0);
    int dirMr   = (sMr.type==SIGNAL_BUY)?1:((sMr.type==SIGNAL_SELL)?-1:0);
    int dirHft  = (sHft.type==SIGNAL_BUY)?1:((sHft.type==SIGNAL_SELL)?-1:0);
    int dirAur  = (sAur.type==SIGNAL_BUY)?1:((sAur.type==SIGNAL_SELL)?-1:0);
    int dirPb   = (sPb.type==SIGNAL_BUY)?1:((sPb.type==SIGNAL_SELL)?-1:0);
    int dirGann = (sGann.type==SIGNAL_BUY)?1:((sGann.type==SIGNAL_SELL)?-1:0);
    int dirVm   = (sVm.type==SIGNAL_BUY)?1:((sVm.type==SIGNAL_SELL)?-1:0);

    // execute per strategy (independent by default; combo gates when comboMode!=0)
    struct _Cand { bool run; bool ready; int dir; TradeSignal sig; string name; long magic; bool isBoom; };
    _Cand cands[8];
   cands[0].run=f.runBoom;     cands[0].ready=boomReady; cands[0].dir=dirBoom; cands[0].sig=sBoom; cands[0].name="BOOM";          cands[0].magic=BOOM_LONG_MAGIC;      cands[0].isBoom=true;
   cands[1].run=f.runMaCross;  cands[1].ready=maReady;   cands[1].dir=dirMa;   cands[1].sig=sMa;   cands[1].name="MA_CROSS";      cands[1].magic=MA_CROSS_MAGIC;       cands[1].isBoom=false;
   cands[2].run=f.runMeanRev;  cands[2].ready=mrReady;   cands[2].dir=dirMr;   cands[2].sig=sMr;   cands[2].name="MEAN_REVERSION"; cands[2].magic=MEAN_REVERSION_MAGIC; cands[2].isBoom=false;
   cands[3].run=f.runAurum;    cands[3].ready=aurReady;  cands[3].dir=dirAur;  cands[3].sig=sAur;  cands[3].name="AURUM";         cands[3].magic=AURUM_MAGIC;          cands[3].isBoom=false;
   cands[4].run=f.runPullback; cands[4].ready=pbReady;   cands[4].dir=dirPb;   cands[4].sig=sPb;   cands[4].name="PULLBACK";      cands[4].magic=PULLBACK_MAGIC;       cands[4].isBoom=false;
   cands[5].run=f.runHft;      cands[5].ready=hftReady;  cands[5].dir=dirHft;  cands[5].sig=sHft;  cands[5].name="HFT";           cands[5].magic=HFT_MAGIC;            cands[5].isBoom=false;
    cands[6].run=f.runGann;     cands[6].ready=gannReady; cands[6].dir=dirGann; cands[6].sig=sGann; cands[6].name="GANN";          cands[6].magic=GANN_MAGIC;           cands[6].isBoom=false;
    cands[7].run=f.runVisionMap;cands[7].ready=vmReady;   cands[7].dir=dirVm;   cands[7].sig=sVm;   cands[7].name="VISIONMAP";     cands[7].magic=VISIONMAP_MAGIC;      cands[7].isBoom=false;

    for(int ci=0; ci<8; ci++)
   {
      if(!cands[ci].run || !cands[ci].ready) continue;
      if(cands[ci].sig.type == SIGNAL_NONE) continue;
      int dir = cands[ci].dir;

      bool okCombo = true;
      if(f.comboMode != 0)
      {
         int agree=0, voters=0;
         if(f.confBoom)     { voters++; if(boomReady && dirBoom==dir && dir!=0) agree++; }
         if(f.confMaCross)  { voters++; if(maReady   && dirMa==dir   && dir!=0) agree++; }
         if(f.confMeanRev)  { voters++; if(mrReady   && dirMr==dir   && dir!=0) agree++; }
         if(f.confHft)      { voters++; if(hftReady  && dirHft==dir  && dir!=0) agree++; }
         if(f.confAurum)    { voters++; if(aurReady  && dirAur==dir  && dir!=0) agree++; }
           if(f.confPullback) { voters++; if(pbReady   && dirPb==dir   && dir!=0) agree++; }
           if(f.confGann)     { voters++; if(gannReady && dirGann==dir && dir!=0) agree++; }
           if(f.confVisionMap){ voters++; if(vmReady   && dirVm==dir   && dir!=0) agree++; }
         if(voters <= 1) okCombo = (dir!=0);
         else if(f.comboMode == 1) okCombo = (agree == voters && dir!=0);
         else if(f.comboMode == 2) okCombo = (agree >= 1 && dir!=0);
         else { int need=MathMax(2,f.comboMin); if(need>voters) need=voters; okCombo = (agree>=need && dir!=0); }
         if(!okCombo) { Print("[COMBO] blocked ", cands[ci].name, " dir=", dir, " agree=", agree, "/", voters, " mode=", f.comboMode); continue; }
      }

      TradeSignal signal = cands[ci].sig;
      
      // Keep SL/TP inside the broker stop/freeze zone BEFORE sizing:
      // the risk engine must price the distance that is actually sent.
      if(g_trade != NULL && !g_trade.NormalizeStops(signal))
      {
         string _sr = cands[ci].name + ": stops rejected (min risk floor / invalid SL)";
         g_fileLog.Log(EVENT_RISK_BLOCK, _Symbol, _sr);
         Print("[TradeEngine] ", _sr);
         continue;
      }
      
      // Gann map filter/confluence: block entries into a line; bonus when the map agrees
      if(g_gannMap != NULL && g_gannMap.Valid()
         && (InpGannBlockIntoResistance || (InpGannConfluenceBonus && f.confGann)))
      {
         const double gTol = InpGannTouchTolAtr * g_gannMap.Atr15();
         const int    gPos = g_gannMap.LastPos();
         const bool   gBlocked = g_gannMap.Blocked(dir, signal.entryPrice, gPos, gTol);
         if(gBlocked && InpGannBlockIntoResistance)
         {
            string _gb = cands[ci].name + ": Gann line blocks dir " + IntegerToString(dir);
            g_fileLog.Log(EVENT_RISK_BLOCK, _Symbol, _gb);
            continue;
         }
         if(!gBlocked && InpGannConfluenceBonus && f.confGann && signal.confidence < 6)
            signal.confidence++;
      }

      if(aiReady)
      {
         double aiScore = g_ai.ScoreSetup(aiSnap, aiTrend);
         if(!g_ai.Approve(aiSnap, aiTrend, signal))
         {
            string _am = cands[ci].name + ": AI REJECT score=" +
                         DoubleToString(aiScore, 3) + " min=" +
                         DoubleToString(InpAIScoreMin, 3);
            g_fileLog.Log(EVENT_AI_GATE, _Symbol, _am);
            Print("[AI] ", _am);
            continue;
         }
         if(aiScore >= InpAIScoreMin) signal.confidence++;
         Print("[AI] ", cands[ci].name, " APPROVE score=",
               DoubleToString(aiScore, 3));
      }

      RiskDecision rd = g_risk.Approve(signal);
      if(!rd.approved) { string _r=cands[ci].name+": "+rd.blockReason; g_fileLog.Log(EVENT_RISK_BLOCK, _Symbol, _r); continue; }

      bool executed=false;
      if(cands[ci].isBoom && InpBoomSplitEntry)
      {
         double risk = MathAbs(signal.entryPrice - signal.stopLoss);
         int digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
         TradeSignal longLeg=signal, scalpLeg=signal;
         if(signal.type==SIGNAL_BUY){ longLeg.takeProfit=NormalizeDouble(signal.entryPrice+InpBoomLongTargetR*risk,digits); scalpLeg.takeProfit=NormalizeDouble(signal.entryPrice+InpBoomScalpTargetR*risk,digits);}
         else { longLeg.takeProfit=NormalizeDouble(signal.entryPrice-InpBoomLongTargetR*risk,digits); scalpLeg.takeProfit=NormalizeDouble(signal.entryPrice-InpBoomScalpTargetR*risk,digits);}
         double legLot=rd.approvedLotSize; bool okLong=false, okScalp=false, okCycle=false;
         if(rd.adaptiveLegs>=1) okLong=g_trade.ExecuteLeg(longLeg, legLot, BOOM_LONG_MAGIC);
         if(rd.adaptiveLegs>=2 && okLong) okScalp=g_trade.ExecuteLeg(scalpLeg, legLot, BOOM_SCALP_MAGIC);
         if(InpBoomCycleEnable && signal.highProb && rd.adaptiveLegs>=3){ TradeSignal cycleLeg=signal; cycleLeg.takeProfit=(signal.type==SIGNAL_BUY)?NormalizeDouble(signal.entryPrice+InpBoomCycleTargetR*risk,digits):NormalizeDouble(signal.entryPrice-InpBoomCycleTargetR*risk,digits); double cycleLot=MathMax(SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN), legLot); okCycle=g_trade.ExecuteLeg(cycleLeg, cycleLot, BOOM_CYCLE_MAGIC);} 
         executed=(okLong||okScalp||okCycle);
         if(executed){ g_trade.SetManageEnabled(false); if(g_boomMan!=NULL) g_boomMan.OnEntry(); }
      }
      else
      {
         long execMagic = cands[ci].magic;
         if(cands[ci].name == "HFT" && signal.highProb)
            execMagic = HFT_SWING_MAGIC;
         executed = g_trade.ExecuteLeg(signal, rd.approvedLotSize, execMagic);
      }
      if(executed){ string _msg=cands[ci].name+": "+signal.reason; g_fileLog.Log(EVENT_ORDER_PLACED,_Symbol,_msg); if(InpDBLoggingEnabled && !MQLInfoInteger(MQL_TESTER)) g_dbLog.Send(EVENT_ORDER_PLACED, _msg); }
   }
}

//+------------------------------------------------------------------+
//| Trade transaction handler (mark stats dirty; recompute throttled)  |
//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest     &request,
                        const MqlTradeResult      &result)
{
   if(trans.type != TRADE_TRANSACTION_DEAL_ADD)
      return;
   // O(history) scan: never run it inline here (O(n^2) over a backtest).
   // The OnTick throttle picks this up within 1 s; the panel redraws too.
   g_statsDirty = true;
   g_statsLastMs = 0;   // allow an immediate refresh on the next tick
}

//+------------------------------------------------------------------+
//| Expert deinitialization function                                   |
//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   EventKillTimer();
    if(g_ctrl != NULL) { delete g_ctrl; g_ctrl = NULL; }   // Deinitialize modules in reverse dependency order
    if(g_trade  != NULL) { delete g_trade;  g_trade  = NULL; }
    if(g_boomMan   != NULL) { delete g_boomMan;   g_boomMan   = NULL; }
    if(g_boomEntry != NULL) { delete g_boomEntry; g_boomEntry = NULL; }
    if(g_maCross  != NULL) { delete g_maCross;  g_maCross  = NULL; }
    if(g_meanRev  != NULL) { delete g_meanRev;  g_meanRev  = NULL; }
    if(g_hft      != NULL) { delete g_hft;      g_hft      = NULL; }
    if(g_aurum    != NULL) { delete g_aurum;    g_aurum    = NULL; }
    if(g_pullback != NULL) { delete g_pullback; g_pullback = NULL; }
    if(g_gann    != NULL) { delete g_gann;    g_gann    = NULL; }
    if(g_visionMap != NULL) { delete g_visionMap; g_visionMap = NULL; }
    g_entry = NULL;
    if(g_gannMap != NULL) { g_gannMap.DeleteObjects(); delete g_gannMap; g_gannMap = NULL; }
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
