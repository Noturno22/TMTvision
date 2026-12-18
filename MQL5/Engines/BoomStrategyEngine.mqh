//+------------------------------------------------------------------+
//|                                       BoomStrategyEngine.mqh      |
//|                Engine — BOOM Post-Boom Trend Entry                 |
//+------------------------------------------------------------------+
// Port of PythonAI/strategies/boom/* (XAUUSD). Entry AFTER a CLOCK.md
// mark hits: wait `waitAfterMark` minutes for the boom to fire, then
// ride the dominant trend (H1 bias direction):
//   L1 CLOCK   -> post-boom gate (IsPostBoomWindow from BoomClock)
//   L2 H1 bias -> EMA20/50 + ATR dead-zones -> bull/bear/neutral
//   L3 M15 SMC -> FVG zone selection (age, distance to prev close)
//   L4 M5 rev  -> momentum absorption + pin/engulf inside zone
// AURUM-model order (zone SL + ATR buffer, liquidity TP, RR >= 1.5).
// Also publishes the confirmed zone to CBoomManager and supports
// recurring decision evaluation (EvaluateNow).
// Producer only, no execution.
//+------------------------------------------------------------------+

#property strict

#include "..\Core\Types\Types.mqh"
#include "..\Core\Interfaces\IEntryStrategy.mqh"
#include "..\Core\Interfaces\IMarketDataProvider.mqh"
#include "..\Indicators\SweepDetector.mqh"
#include "..\Indicators\VolumeProfile.mqh"
#include "..\Indicators\OrderBlock.mqh"
#include "..\Indicators\StructureContext.mqh"
#include "..\Filters\BoomClock.mqh"
#include "MACrossStrategyEngine.mqh"

// When both engines are included in MT5Robot.mq5, AURUM is included
// first and defines AURUM_M5_SECONDS. Keying off that symbol skips
// the duplicate defs/structs. When compiled standalone the guard
// is false and the fork remains self-contained.  (AURUM is frozen.)
#ifndef AURUM_M5_SECONDS

//+------------------------------------------------------------------+
//| AURUM CONSTANTS (mirror PythonAI strategies/aurum/*)             |
//+------------------------------------------------------------------+
#define AURUM_MARKS_COUNT         32
#define AURUM_M5_SECONDS          300
#define AURUM_M15_SECONDS         900
#define AURUM_H1_SECONDS          3600
#define AURUM_MOMENTUM_WINDOW     10
#define AURUM_TARGET_LOOKBACK_M15 24
#define AURUM_BIAS_DEAD_ZONE      0.10
#define AURUM_PRICE_DEAD_ZONE     0.05
#define AURUM_MIN_BARS            7

//+------------------------------------------------------------------+
//| Zone for M15 SMC (mirror structure.Zone)                         |
//+------------------------------------------------------------------+
struct AurumZone
{
   string   direction;   // "bull" | "bear"
   double   bottom;
   double   top;
   double   slLevel;
   datetime created;     // bar (i+2) close time in seconds
};

//+------------------------------------------------------------------+
//| Exit model (mirror order.ExitModel)                              |
//+------------------------------------------------------------------+
struct AurumExit
{
   string   direction;
   double   entry;
   double   sl;
   double   tp;
   double   rr;
   bool     accept;
};

#endif   // AURUM_M5_SECONDS

//+------------------------------------------------------------------+
//| Class: CBoomStrategyEngine                                       |
//+------------------------------------------------------------------+
class CBoomStrategyEngine : public IEntryStrategy
{
private:
   IMarketDataProvider *m_market;

   double   m_minRR;             // default 1.5
   int      m_boomWindowMin;     // post-boom wait after mark (min), default 5
   int      m_boomWindowMax;     // post-boom window cap (min after mark), default 20
   int      m_boomHoldbackMin;   // upper bound of post-boom window (min), FVG path
   int      m_maxZoneAgeBars;    // default 48 (M15)
   double   m_slBufferATR;       // default 0.25 (x ATR5)
   bool     m_useEmaCross;       // entry trigger: SMA9/21 M5 cross vs FVG+pin
   bool     m_useConfluence;     // OR-gate confluence path (mirror run_boom confluence)
   int      m_confluenceWindowMax;  // post-boom window cap (min), 0 = until next mark
   int      m_sweepMinutes;      // sweep lookback (min), default 15
   double   m_volExpansionMult;  // volatility moment: range >= mult * ATR5, default 1.5
   double   m_minSlAtrMult;      // minimum stop distance (x context ATR), default 1.0
   int      m_minConfluence;     // minimum valid confluence signals to accept (default 2)

   //--- R1/R4: CLOCK gate + quality score
   bool     m_requireClock;      // L1 CLOCK only required when BOOM is the active strategy
   int      m_minQuality;        // minimum confidence floor (replaces confluence hard veto)
   int      m_lastConfidence;    // last published confidence score (telemetry)

   //--- strict post-boom confirmation (user: "respeitar totalmente")
   bool     m_obMitigatedGate;   // OB must be mitigated and on the trade side (gate)
   bool     m_maTouchGate;       // trigger: price touches SMA (P1 or P2) on entry TF
   int      m_maTouchP1;         // first SMA touch period, default 50
   int      m_maTouchP2;         // second SMA touch period, default 210
   int      m_maTouchBars;       // bars to look back for the touch, default 3
   bool     m_maCrossGate;       // trigger: fresh SMA21x9 or SMA21x3 cross on entry TF
   bool     m_m1HhGate;          // final M1 structure: HH (long) / LL (short) sequence
   int      m_m1HhBars;          // M1 bars used by the HH/LL sequence check, default 3

   //--- timeframes (analise / entrada / contexto)
   ENUM_TIMEFRAMES m_analysisTF;  // H1: Wyckoff/bias/zonas/alvos
   ENUM_TIMEFRAMES m_entryTF;     // M1: gatilho + clock (barras de decisao)
   ENUM_TIMEFRAMES m_contextTF;   // M5: confirmacao de rompimento

   CSweepDetector  m_sweep;
   CVolumeProfile  m_volProfile;
   COrderBlock     m_orderBlock;
   CStructureContext m_structure;
   bool              m_structureGate;
   bool              m_structureBlockedLast;
   string            m_structureBlockReason;

   CMACrossStrategyEngine *m_maCross;
   bool                    m_maCrossAsConfluence;

   int      m_marks[BOOM_MARKS_COUNT];

   // Once-per-mark gate (mirror run_boom traded_marks): the main Evaluate
   // path publishes at most one signal per CLOCK.md mark. EvaluateNow
   // (add-ons / reversals) does not consume the gate.
   datetime m_pendingMarkTs;   // mark timestamp of the current decision bar
   datetime m_lastEntryMarkTs; // mark timestamp of the last published signal

   // Last produced setup, consumed by CBoomManager
   string   m_lastDir;
   double   m_lastZoneBottom;
   double   m_lastZoneTop;
   bool     m_lastHighProb;   // last signal cleared all 4 confirmation layers

   // Last evaluation decision (reason), consumed by the chart info panel
   string   m_lastDiag;
   datetime m_lastDiagTime;

public:
   //+------------------------------------------------------------------+
   //| Constructor                                                      |
   //+------------------------------------------------------------------+
   CBoomStrategyEngine(IMarketDataProvider *market)
   {
      m_market           = market;
      m_minRR            = 1.5;
      m_boomWindowMin    = 5;
      m_boomWindowMax    = 20;
      m_boomHoldbackMin  = 1;
      m_maxZoneAgeBars   = 48;
      m_slBufferATR      = 0.25;
      m_useEmaCross      = true;
      m_useConfluence    = false;
      m_confluenceWindowMax = 0;
      m_sweepMinutes     = 15;
      m_volExpansionMult = 1.5;
      m_minConfluence    = 2;
      m_minSlAtrMult     = 1.0;
      m_requireClock     = true;
      m_minQuality       = 2;
      m_lastConfidence   = 0;
      m_obMitigatedGate  = true;
      m_maTouchGate      = true;
      m_maTouchP1        = 50;
      m_maTouchP2        = 210;
      m_maTouchBars      = 3;
      m_maCrossGate      = true;
      m_m1HhGate         = true;
      m_m1HhBars         = 3;
      m_analysisTF       = PERIOD_H1;
      m_entryTF          = PERIOD_M1;
      m_contextTF        = PERIOD_M5;
      m_structureGate        = false;
      m_structureBlockedLast = false;
      m_structureBlockReason = "";
      m_maCross              = NULL;
      m_maCrossAsConfluence  = false;
      m_lastDir          = "";
      m_lastZoneBottom   = 0.0;
      m_lastZoneTop      = 0.0;
      m_lastHighProb     = false;
      m_lastDiag         = "";
      m_lastDiagTime     = 0;
      m_pendingMarkTs    = 0;
      m_lastEntryMarkTs  = 0;
      int boomMarks[];
      ArrayResize(boomMarks, BOOM_MARKS_COUNT);
      BoomMarks(boomMarks);
      ArrayCopy(m_marks, boomMarks);
   }

   //+------------------------------------------------------------------+
   //| Destructor                                                       |
   //+------------------------------------------------------------------+
   ~CBoomStrategyEngine() {}

   //+------------------------------------------------------------------+
   //| Set BOOM parameters                                              |
   //+------------------------------------------------------------------+
   void SetParameters(double minRR, int boomWindowMin, int boomWindowMax,
                      int boomHoldbackMin, int maxZoneAgeBars, double slBufferATR, bool useEmaCross = true)
   {
      m_minRR            = minRR;
      m_boomWindowMin    = boomWindowMin;
      m_boomWindowMax    = (boomWindowMax < boomWindowMin) ? boomWindowMin : boomWindowMax;
      m_boomHoldbackMin  = (boomHoldbackMin < boomWindowMin) ? boomWindowMin : boomHoldbackMin;
      m_maxZoneAgeBars   = maxZoneAgeBars;
      m_slBufferATR      = slBufferATR;
      m_useEmaCross      = useEmaCross;
   }

   //+------------------------------------------------------------------+
   //| Strict post-boom confirmation ("respeitar totalmente"):           |
   //| 1) OB must be mitigated and on the trade side;                    |
   //| 2) trigger = price touches SMA(P1) or SMA(P2) on the entry TF     |
   //|    AND a fresh SMA21x9 or SMA21x3 cross in the trade direction;   |
   //| 3) final M1 structure = higher highs (long) / lower lows (short). |
   //+------------------------------------------------------------------+
   void SetStrictConfirmation(const bool obMitigatedGates, const bool maTouchGates,
                              const int maTouchP1, const int maTouchP2,
                              const int maTouchBars, const bool maCrossGates,
                              const bool m1HhGates, const int m1HhBars)
   {
      m_obMitigatedGate = obMitigatedGates;
      m_maTouchGate     = maTouchGates;
      m_maTouchP1       = (maTouchP1 < 2) ? 2 : maTouchP1;
      m_maTouchP2       = (maTouchP2 < m_maTouchP1) ? m_maTouchP1 : maTouchP2;
      m_maTouchBars     = (maTouchBars < 1) ? 1 : maTouchBars;
      m_maCrossGate     = maCrossGates;
      m_m1HhGate        = m1HhGates;
      m_m1HhBars        = (m1HhBars < 2) ? 2 : m1HhBars;
   }

   //+------------------------------------------------------------------+
   //| Timeframes: analise (H1), entrada (M1) e contexto (M5)           |
   //+------------------------------------------------------------------+
   void SetTimeframes(ENUM_TIMEFRAMES analysisTF, ENUM_TIMEFRAMES entryTF,
                      ENUM_TIMEFRAMES contextTF)
   {
      m_analysisTF = analysisTF;
      m_entryTF    = entryTF;
      m_contextTF  = contextTF;
   }
   ENUM_TIMEFRAMES AnalysisTF(void) const { return m_analysisTF; }
   ENUM_TIMEFRAMES EntryTF(void)    const { return m_entryTF; }
   ENUM_TIMEFRAMES ContextTF(void)  const { return m_contextTF; }
   double TfSeconds(ENUM_TIMEFRAMES tf) const { return (double)PeriodSeconds(tf); }

   //+------------------------------------------------------------------+
   //| Minimum stop distance as a multiple of the CONTEXT ATR (survive   |
   //| the noise of a fast entry timeframe). Default 1.0 x ATR(context). |
   //+------------------------------------------------------------------+
   void SetRiskModel(const double minSlAtrMult)
   {
      m_minSlAtrMult = (minSlAtrMult < 0.0) ? 0.0 : minSlAtrMult;
   }

   //+------------------------------------------------------------------+
   //| Enable the confluence OR-gate path (mirror of run_boom           |
   //| confluence=True). Disables the SMA-cross path.                   |
   //+------------------------------------------------------------------+
   void SetConfluence(const bool use, const int confluenceWindowMax = 0,
                      const int sweepMinutes = 15, const double volExpansionMult = 1.5,
                      const int minConfluence = 2)
   {
      m_useConfluence      = use;
      m_confluenceWindowMax = (confluenceWindowMax < 0) ? 0 : confluenceWindowMax;
      m_sweepMinutes       = (sweepMinutes < 1) ? 1 : sweepMinutes;
      m_volExpansionMult   = (volExpansionMult < 1.0) ? 1.0 : volExpansionMult;
      m_minConfluence      = (minConfluence < 1) ? 1 : minConfluence;
      if(use)
         m_useEmaCross     = false;
   }

   //+------------------------------------------------------------------+
   //| Wyckoff structure gate config (skip ACC/DIST zones)              |
   //+------------------------------------------------------------------+
   void SetStructureConfig(const int minTouches, const double rangeAtrMult,
                           const double breakoutAtrMult, const int breakoutBars,
                           const bool gate)
   {
      m_structure.Configure(minTouches, rangeAtrMult, breakoutAtrMult,
                            breakoutBars, 0, "Q5_");
      m_structureGate        = gate;
      m_structureBlockedLast = false;
   }

   void SetMACrossConfluence(CMACrossStrategyEngine *engine, const bool enabled)
   {
      m_maCross = engine;
      m_maCrossAsConfluence = enabled;
   }

   void SetClockRequired(const bool required) { m_requireClock = required; }
   void SetQualityFloor(const int floor)      { m_minQuality = (floor < 1) ? 1 : floor; }
   int  LastConfidence(void) const            { return m_lastConfidence; }

   bool   IsStructureBlockedLast(void) const { return m_structureBlockedLast; }
   string StructureBlockReason(void)   const { return m_structureBlockReason; }

   //+------------------------------------------------------------------+
   //| Update + draw the Wyckoff structure (LTA/LTB) on every bar, even |
   //| outside the entry window, so the lines are always visible.       |
   //+------------------------------------------------------------------+
   void RefreshStructure(void)
   {
      if(!m_structureGate)
         return;
      MqlRates analysis[], context[];
      if(!m_market.GetRates(m_analysisTF, analysis, 260))
         return;
      if(!m_market.GetRates(m_contextTF, context, 150))
         return;
      if(ArraySize(analysis) < 20 || ArraySize(context) < 6)
         return;
      m_structure.Update(analysis, context, ArraySize(analysis), ArraySize(context));
      m_structure.DrawObjects();
   }

   //+------------------------------------------------------------------+
   //| Last confirmed setup (zone) for the open series                  |
   //+------------------------------------------------------------------+
   bool GetLastSetup(string &direction, double &zoneBottom, double &zoneTop) const
   {
      if(m_lastDir == "")
         return false;
      direction  = m_lastDir;
      zoneBottom = m_lastZoneBottom;
      zoneTop    = m_lastZoneTop;
      return true;
   }

   //+------------------------------------------------------------------+
   //| Last evaluation decision (for the chart info panel)              |
   //+------------------------------------------------------------------+
   bool GetLastDiag(string &text, datetime &t) const
   {
      if(m_lastDiag == "")
         return false;
      text = m_lastDiag;
      t    = m_lastDiagTime;
      return true;
   }

   //+------------------------------------------------------------------+
   //| Last signal cleared all 4 confirmation layers (cycle gate)       |
   //+------------------------------------------------------------------+
   bool GetLastHighProb() const
   {
      return m_lastHighProb;
   }

   //+------------------------------------------------------------------+
   //| IEntryStrategy: Evaluate BOOM and return a signal                |
   //+------------------------------------------------------------------+
   TradeSignal Evaluate() override
   {
      TradeSignal signal;
      signal.type       = SIGNAL_NONE;
      signal.entryPrice = 0.0;
      signal.stopLoss   = 0.0;
      signal.takeProfit = 0.0;
      signal.rrRatio    = 0.0;
      signal.reason     = "";
      EvaluateInternal(m_requireClock, "", signal);
      if(signal.type != SIGNAL_NONE)
         m_lastEntryMarkTs = m_pendingMarkTs;   // main path consumed the mark
      return signal;
   }

   //+------------------------------------------------------------------+
   //| Recurring evaluation for add-ons / reversals (no post-boom gate). |
   //| requiredDirection: "long" | "short" | "" (any).                 |
   //+------------------------------------------------------------------+
   bool EvaluateNow(const string requiredDirection, TradeSignal &out_signal)
   {
      out_signal.type       = SIGNAL_NONE;
      out_signal.entryPrice = 0.0;
      out_signal.stopLoss   = 0.0;
      out_signal.takeProfit = 0.0;
      out_signal.rrRatio    = 0.0;
      out_signal.reason     = "";
      return EvaluateInternal(false, requiredDirection, out_signal);
   }

private:
   //+------------------------------------------------------------------+
   //| Record the last evaluation decision                              |
   //+------------------------------------------------------------------+
   void SetDiag(const string text)
   {
      m_lastDiag     = text;
      m_lastDiagTime = TimeCurrent();
   }

   //+------------------------------------------------------------------+
   //| Shared evaluation logic (L2-L4 identical to AURUM)               |
   //+------------------------------------------------------------------+
   bool EvaluateInternal(const bool requirePreBoom, const string forceDirection,
                         TradeSignal &signal)
   {
      //--- L1 CLOCK: the last closed ENTRY bar must be at least m_boomWindowMin
      //    minutes AFTER a mark has fired (post-boom gate).
      datetime decisionClose = m_market.BarOpen(m_entryTF);
      if(decisionClose <= 0)
         return false;
      if(requirePreBoom)
      {
         bool inWindow = IsPostBoomWindowUntilNextMark(decisionClose, m_boomWindowMin,
                                                       m_boomWindowMax, m_marks);
         if(!inWindow)
         {
            SetDiag(StringFormat("L1 post-boom wait +%d-%d min @%s",
                                 m_boomWindowMin, m_boomWindowMax,
                                 TimeToString(decisionClose, TIME_MINUTES)));
            return false;
         }
         if(InpBoomDiag)
            Print("[BOOM-DIAG] L1 post-boom window +", m_boomWindowMin, "-",
                  m_boomWindowMax, "min @", TimeToString(decisionClose, TIME_MINUTES));
         SetDiag(StringFormat("post-boom +%d-%d min @%s", m_boomWindowMin, m_boomWindowMax,
                              TimeToString(decisionClose, TIME_MINUTES)));

         //--- L1 ONCE-PER-MARK gate: one main signal per CLOCK.md mark
         m_pendingMarkTs = LastMarkTs(decisionClose);
         if(m_lastEntryMarkTs != 0 && m_pendingMarkTs == m_lastEntryMarkTs)
         {
            if(InpBoomDiag)
               Print("[BOOM-DIAG] L1 already traded mark @",
                     TimeToString(decisionClose, TIME_MINUTES));
            SetDiag(StringFormat("already traded this mark @%s",
                                 TimeToString(decisionClose, TIME_MINUTES)));
            return false;
         }
      }

      if(!requirePreBoom)
         SetDiag(StringFormat("L1 clock not required (BOOM inactive) @%s",
                              TimeToString(decisionClose, TIME_MINUTES)));

      datetime decisionOpen = decisionClose - (datetime)PeriodSeconds(m_entryTF);

      //--- Rates (series order, index 0 = newest/forming pane)
      MqlRates analysis[];   // analysis TF: Wyckoff/bias/zones/targets
      if(!m_market.GetRates(m_analysisTF, analysis, 260))
      {
         SetDiag("no analysis rates");
         return false;
      }

      MqlRates context[];    // context TF: breakout confirmation
      if(!m_market.GetRates(m_contextTF, context, 150))
      {
         SetDiag("no context rates");
         return false;
      }

      MqlRates entryRates[]; // entry TF: trigger + clock
      if(!m_market.GetRates(m_entryTF, entryRates, 260))
      {
         SetDiag("no entry rates");
         return false;
      }
      if(ArraySize(entryRates) < AURUM_MIN_BARS + 1)
      {
         SetDiag(StringFormat("L1-L4 entry warmup %d/%d bars",
                              ArraySize(entryRates), AURUM_MIN_BARS + 1));
         return false;
      }

      //--- L2' WYCKOFF STRUCTURE GATE: skip accumulation/distribution zones.
      //    Só rodado quando L1 post-boom já passou (janela de boom garantida).
      m_structureBlockedLast = false;
      m_structureBlockReason = "";
      if(m_structureGate)
      {
         m_structure.Update(analysis, context, ArraySize(analysis), ArraySize(context));
         m_structure.DrawObjects();
         if(m_structure.IsEntryBlocked())
         {
            m_structureBlockedLast = true;
            m_structureBlockReason = (m_structure.Phase() == PHASE_ACCUMULATION)
                                   ? "ACCUMULATION" : "DISTRIBUTION";
            SetDiag(StringFormat("L2' structure %s (SKIP zone)", m_structureBlockReason));
            return false;
         }
      }

      //--- L3' confluence OR-gate path (no analysis-TF bias; side from SMA9/21 entry TF)
      if(m_useConfluence)
         return EvaluateConfluence(entryRates, analysis, context, decisionClose, signal);

      //--- L2 analysis-TF bias (merged as-of decision bar open)
      int h1Shift = LastClosedBarShift(analysis, decisionOpen, m_analysisTF);
      if(h1Shift < 0)
      {
         SetDiag("no closed analysis bar for bias");
         return false;
      }

      string dir = BiasDirection(analysis, h1Shift);
      if(dir == "neutral")
      {
         if(InpBoomDiag)
            Print("[BOOM-DIAG] L2 bias neutral @", TimeToString(decisionClose, TIME_MINUTES));
         SetDiag(StringFormat("L2 bias neutral @%s",
                              TimeToString(decisionClose, TIME_MINUTES)));
         return false;
      }

      if(forceDirection != "")
      {
         if(forceDirection == "long" && dir != "bull")
            return false;
         if(forceDirection == "short" && dir != "bear")
            return false;
      }

      //--- L3/L4/order: EMA-cross trigger (default) or classic FVG path
      double atr5 = AtrValue(entryRates, 5, 1);
      if(atr5 <= 0.0)
      {
         SetDiag(StringFormat("L4 ATR unavailable @%s",
                              TimeToString(decisionClose, TIME_MINUTES)));
         return false;
      }

      if(m_useEmaCross)
      {
         string candDirEma = (dir == "bull") ? "long" : "short";
         return EvaluateEmaCross(entryRates, analysis, context, candDirEma, signal);
      }

      //--- L3 analysis-TF FVG zones (classic path)
      AurumZone zones[];
      int zoneCount = BuildFVGs(analysis, zones, m_analysisTF);

      double prevClose = entryRates[2].close;

      AurumZone zone;
      bool hasZone = ChooseZone(zones, zoneCount, dir, prevClose, decisionClose, zone, m_analysisTF);
      if(!hasZone)
      {
         if(InpBoomDiag)
            Print("[BOOM-DIAG] L3 no FVG zone (", dir, ") @", TimeToString(decisionClose, TIME_MINUTES));
         SetDiag(StringFormat("L3 no analysis FVG zone (%s) @%s", dir,
                              TimeToString(decisionClose, TIME_MINUTES)));
         return false;
      }

      if(!MomentumOk(entryRates))
      {
         SetDiag(StringFormat("L4 entry momentum flat @%s",
                              TimeToString(decisionClose, TIME_MINUTES)));
         return false;
      }

      if(!ZoneTouch(entryRates, zone))
      {
         SetDiag(StringFormat("L4 entry no zone touch @%s",
                              TimeToString(decisionClose, TIME_MINUTES)));
         return false;
      }

      string candDir = (dir == "bull") ? "long" : "short";
      if(!(IsPin(entryRates[1], candDir) || IsEngulfing(entryRates[1], entryRates[2], candDir)))
      {
         if(InpBoomDiag)
            Print("[BOOM-DIAG] L4 no candlestick ", candDir, " @", TimeToString(decisionClose, TIME_MINUTES));
         SetDiag(StringFormat("L4 no %s candlestick @%s", candDir,
                              TimeToString(decisionClose, TIME_MINUTES)));
         return false;
      }

      //--- Order model
      double swings[]; ArrayResize(swings, 48);
      int nsw = TargetSwings(analysis, decisionClose, dir, swings, m_analysisTF);

      double entry = entryRates[1].close;

      AurumExit ex = BuildExit(candDir, entry, zone, atr5, swings, nsw);
      if(!ex.accept)
      {
         if(InpBoomDiag)
            Print("[BOOM-DIAG] order rejected rr=", DoubleToString(ex.rr, 2),
                  " @", TimeToString(decisionClose, TIME_MINUTES));
         SetDiag(StringFormat("order rejected rr=%.2f @%s", ex.rr,
                              TimeToString(decisionClose, TIME_MINUTES)));
         return false;
      }

      //--- Publish signal with live quotes
      double liveEntry = (candDir == "long") ? m_market.Ask() : m_market.Bid();
      double rrLive = 0.0;
      if(candDir == "long")
      {
         if(ex.sl < liveEntry)
            rrLive = (ex.tp - liveEntry) / (liveEntry - ex.sl);
      }
      else
      {
         if(ex.sl > liveEntry)
            rrLive = (liveEntry - ex.tp) / (ex.sl - liveEntry);
      }

      signal.type       = (candDir == "long") ? SIGNAL_BUY : SIGNAL_SELL;
      signal.entryPrice = liveEntry;
      signal.stopLoss   = ex.sl;
      signal.takeProfit = ex.tp;
      signal.rrRatio    = rrLive;
      signal.highProb   = false;   // high-prob cycle gate is an EMA-cross path feature
      signal.confidence = 3;       // classic FVG baseline quality
      m_lastConfidence  = 3;
      signal.reason     = StringFormat(
         "BOOM %s @%s %s bias %s FVG %s confirm RR %.2f",
         (candDir == "long") ? "LONG" : "SHORT",
         TimeToString(decisionClose, TIME_MINUTES),
         EnumToString(m_analysisTF),
         dir,
         EnumToString(m_entryTF),
         rrLive);

      m_lastDir          = candDir;
      m_lastZoneBottom   = zone.bottom;
      m_lastZoneTop      = zone.top;
      m_lastHighProb     = false;

      if(InpBoomDiag)
         Print("[BOOM-DIAG] SIGNAL ", candDir, " rr=", DoubleToString(rrLive, 2),
               " @", TimeToString(decisionClose, TIME_MINUTES));
      SetDiag(StringFormat("SIGNAL %s rr=%.2f @%s", candDir, rrLive,
                           TimeToString(decisionClose, TIME_MINUTES)));
      return true;
   }

   //+------------------------------------------------------------------+
   //| Newest fully closed bar of `tf` with close time <= decision open |
   //+------------------------------------------------------------------+
   int LastClosedBarShift(MqlRates &rates[], datetime decisionOpen, ENUM_TIMEFRAMES tf)
   {
      int n = ArraySize(rates);
      datetime secs = (datetime)PeriodSeconds(tf);
      for(int s = 1; s < n; s++)
      {
         if(rates[s].time + secs <= decisionOpen)
            return s;
      }
      return -1;
   }

   //+------------------------------------------------------------------+
   //| Datetime of the most recent mark at/before `closeTime` (mirror     |
   //| engine._last_mark_ts): walks the minute-of-day grid back without   |
   //| colliding across calendar days.                                    |
   //+------------------------------------------------------------------+
   datetime LastMarkTs(const datetime closeTime)
   {
      int cur = MinuteOfDay(closeTime);
      int bestBack = BOOM_MINUTES_DAY;
      for(int i = 0; i < BOOM_MARKS_COUNT; i++)
      {
         int back = (cur - m_marks[i]) % BOOM_MINUTES_DAY;
         if(back < 0)
            back += BOOM_MINUTES_DAY;
         if(back < bestBack)
            bestBack = back;
      }
      if(bestBack >= BOOM_MINUTES_DAY)
         return closeTime;
      return closeTime - (datetime)(bestBack * 60);
   }

   //+------------------------------------------------------------------+
   //| H1 (analysis TF) bias direction as-of a given bar (mirror bias.py)|
   //+------------------------------------------------------------------+
   string BiasDirection(MqlRates &h1[], int targetShift)
   {
      int n = ArraySize(h1);

      //--- SMA21 / SMA210 over closed H1 bars ending at targetShift
      int count = n - targetShift;
      double s21 = 0.0, s210 = 0.0;
      int m21 = MathMin(21, count);
      for(int s = targetShift; s < targetShift + m21; s++)
         s21 += h1[s].close;
      if(m21 > 0) s21 /= m21;
      int m210 = MathMin(210, count);
      for(int s = targetShift; s < targetShift + m210; s++)
         s210 += h1[s].close;
      if(m210 > 0) s210 /= m210;

      //--- ATR14 (Wilder smoothing) as of targetShift
      double atrVal = 0.0;
      int barsToTarget = n - targetShift;
      if(barsToTarget >= 14)
      {
         double tr0 = h1[n - 1].high - h1[n - 1].low;
         double atr = tr0;
         for(int s = n - 2; s >= targetShift; s--)
         {
            double hl  = h1[s].high - h1[s].low;
            double hpc = MathAbs(h1[s].high - h1[s + 1].close);
            double lpc = MathAbs(h1[s].low  - h1[s + 1].close);
            double tr  = MathMax(hl, MathMax(hpc, lpc));
            atr = atr + (tr - atr) / 14.0;
         }
         atrVal = atr;
      }

      if(atrVal <= 0.0)
         return "neutral";

      double d     = s21 - s210;
      double close = h1[targetShift].close;

      if(MathAbs(d) < AURUM_BIAS_DEAD_ZONE * atrVal)
         return "neutral";
      if(MathAbs(close - s21) < AURUM_PRICE_DEAD_ZONE * atrVal)
         return "neutral";

      if(d > 0.0) return "bull";
      if(d < 0.0) return "bear";
      return "neutral";
   }

   //+------------------------------------------------------------------+
   //| Build analysis-TF FVG zones over recent bars (mirror structure.py)|
   //+------------------------------------------------------------------+
   int BuildFVGs(MqlRates &m15[], AurumZone &zones[], ENUM_TIMEFRAMES tf)
   {
      ArrayResize(zones, 0);
      int n = ArraySize(m15);
      datetime tfSecs = (datetime)PeriodSeconds(tf);
      int cnt = 0;
      int start = n - 3;
      if(start < 1) start = 1;

      for(int s = start; s >= 1; s--)               // s = shift of newest of triple
      {
         double hi   = m15[s + 2].high;
         double lo   = m15[s + 2].low;
         double hi1  = m15[s + 1].high;
         double lo1  = m15[s + 1].low;
         double hi2  = m15[s].high;
         double lo2  = m15[s].low;

         if(lo2 > hi)                               // bullish FVG
         {
            double gap = lo2 - hi;
            double zl  = MathMin(lo, MathMin(lo1, lo2)) - gap;
            cnt++; ArrayResize(zones, cnt);
            zones[cnt - 1].direction = "bull";
            zones[cnt - 1].bottom    = hi;
            zones[cnt - 1].top       = lo2;
            zones[cnt - 1].slLevel   = zl;
            zones[cnt - 1].created   = m15[s].time + tfSecs;
         }
         else if(hi2 < lo)                          // bearish FVG
         {
            double gap = lo - hi2;
            double zh  = MathMax(hi, MathMax(hi1, hi2)) + gap;
            cnt++; ArrayResize(zones, cnt);
            zones[cnt - 1].direction = "bear";
            zones[cnt - 1].bottom    = hi2;
            zones[cnt - 1].top       = lo;
            zones[cnt - 1].slLevel   = zh;
            zones[cnt - 1].created   = m15[s].time + tfSecs;
         }
      }
      return cnt;
   }

   //+------------------------------------------------------------------+
   //| Choose nearest valid zone for the direction (mirror structure)  |
   //+------------------------------------------------------------------+
   bool ChooseZone(AurumZone &zones[], int zoneCount, string direction,
                   double prevClose, datetime now, AurumZone &out, ENUM_TIMEFRAMES tf)
   {
      double span = (double)PeriodSeconds(tf) * m_maxZoneAgeBars;
      bool   found = false;
      double bestDist = DBL_MAX;

      for(int i = 0; i < zoneCount; i++)
      {
         if(zones[i].direction != direction)
            continue;
         if(zones[i].created > now)
            continue;
         if((double)(now - zones[i].created) > span)
            continue;

         double d = 0.0;
         if(prevClose < zones[i].bottom)
            d = zones[i].bottom - prevClose;
         else if(prevClose > zones[i].top)
            d = prevClose - zones[i].top;
         else
            d = 0.0;

         if(!found || d < bestDist)
         {
            found = true;
            bestDist = d;
            out = zones[i];
         }
      }
      return found;
   }

   //+------------------------------------------------------------------+
   //| Wilder ATR for M5 at a given shift (mirror indicators.atr)      |
   //+------------------------------------------------------------------+
   double AtrValue(MqlRates &rates[], int period, int targetShift)
   {
      int n = ArraySize(rates);
      if(n - targetShift < period)
         return 0.0;

      double tr = rates[n - 1].high - rates[n - 1].low;
      double atr = tr;
      for(int s = n - 2; s >= targetShift; s--)
      {
         double hl  = rates[s].high - rates[s].low;
         double hpc = MathAbs(rates[s].high - rates[s + 1].close);
         double lpc = MathAbs(rates[s].low  - rates[s + 1].close);
         tr = MathMax(hl, MathMax(hpc, lpc));
         atr = atr + (tr - atr) / (double)period;
      }
      return atr;
   }

   //+------------------------------------------------------------------+
   //| SMA over closed M5 bars (shift=1 => series ends at newest closed  |
   //| bar; shift=2 => ends one bar earlier, for crossover detection).   |
   //+------------------------------------------------------------------+
   double SmaValue(MqlRates &rates[], const int period, const int shift = 1)
   {
      int n = ArraySize(rates);
      int m = MathMin(period, n - shift);
      if(m < 1)
         return 0.0;
      double sum = 0.0;
      for(int k = shift; k < shift + m; k++)
         sum += rates[k].close;
      return sum / m;
   }

   //+------------------------------------------------------------------+
   //| Price touched the SMA(period) level: the bar at `shift` straddles |
   //| the SMA value (mirror of a "toque de média").                     |
   //+------------------------------------------------------------------+
   bool SmaTouchBar(MqlRates &rates[], const int period, const int shift, const string candDir)
   {
      int n = ArraySize(rates);
      if(n - shift < period)
         return false;
      double sma = SmaValue(rates, period, shift);
      if(sma <= 0.0)
         return false;
      double lo = rates[shift].low;
      double hi = rates[shift].high;
      return (lo <= sma && sma <= hi);
   }

   //+------------------------------------------------------------------+
   //| STRICT TRIGGER #1: price touched SMA(P1) OR SMA(P2) within the    |
   //| last m_maTouchBars closed entry bars.                             |
   //+------------------------------------------------------------------+
   bool MaTouchTrigger(MqlRates &m5[])
   {
      int maxShift = m_maTouchBars;
      int n = ArraySize(m5);
      for(int s = 1; s <= maxShift; s++)
      {
         if(s >= n)
            break;
         if(SmaTouchBar(m5, m_maTouchP1, s, "long") ||
            SmaTouchBar(m5, m_maTouchP2, s, "long"))
            return true;
      }
      return false;
   }

   //+------------------------------------------------------------------+
   //| Fresh cross of SMA(fast) over SMA(slow) at the decision bar.      |
   //+------------------------------------------------------------------+
   bool FreshCross(MqlRates &rates[], const int fast, const int slow, const string candDir)
   {
      double fs1 = SmaValue(rates, fast, 1);
      double fs2 = SmaValue(rates, fast, 2);
      double sl1 = SmaValue(rates, slow, 1);
      double sl2 = SmaValue(rates, slow, 2);
      if(fs1 <= 0.0 || fs2 <= 0.0 || sl1 <= 0.0 || sl2 <= 0.0)
         return false;
      if(candDir == "long")
         return (fs2 <= sl2 && fs1 > sl1);
      return (fs2 >= sl2 && fs1 < sl1);
   }

   //+------------------------------------------------------------------+
   //| STRICT TRIGGER #2: fresh SMA21x9 OR SMA21x3 cross in direction.   |
   //+------------------------------------------------------------------+
   bool MaCrossTrigger(MqlRates &m5[], const string candDir)
   {
      return (FreshCross(m5, 9, 21, candDir) || FreshCross(m5, 3, 21, candDir));
   }

   //+------------------------------------------------------------------+
   //| STRICT FINAL GATE: the last m_m1HhBars closed ENTRY (M1) bars     |
   //| print higher highs (long) / lower lows (short) — "movimentos de   |
   //| alo mais alto em M1 depois de tudo".                              |
   //+------------------------------------------------------------------+
   bool M1HhSupreme(MqlRates &m5[], const string candDir)
   {
      int n = ArraySize(m5);
      if(n < m_m1HhBars + 1)
         return false;
      if(candDir == "long")
      {
         for(int s = 1; s < m_m1HhBars; s++)
            if(m5[s].high <= m5[s + 1].high)
               return false;
         return true;
      }
      for(int s = 1; s < m_m1HhBars; s++)
         if(m5[s].low >= m5[s + 1].low)
            return false;
      return true;
   }

   //+------------------------------------------------------------------+
   //| SMA-cross entry: direction from the analysis-TF bias, trigger from |
   //| a FRESH SMA9/SMA21 crossover on the entry TF (M1) decision bar.   |
   //| Marker/BoomManager series exposure preserved via synthetic zone.  |
   //+------------------------------------------------------------------+
   bool EvaluateEmaCross(MqlRates &m5[], MqlRates &m15[], MqlRates &context[],
                         const string candDir, TradeSignal &signal)
   {
      double close1  = m5[1].close;
      double sma9    = SmaValue(m5, 9, 1);
      double sma21   = SmaValue(m5, 21, 1);
      double sma9p   = SmaValue(m5, 9, 2);
      double sma21p  = SmaValue(m5, 21, 2);
      if(sma9 <= 0.0 || sma21 <= 0.0 || sma9p <= 0.0 || sma21p <= 0.0)
      {
         SetDiag("L3 SMA9/21 unavailable");
         return false;
      }

      bool crossed = (candDir == "long")
                   ? (sma9p <= sma21p && sma9 > sma21 && close1 > sma9)
                   : (sma9p >= sma21p && sma9 < sma21 && close1 < sma9);
      if(!crossed)
      {
         if(InpBoomDiag)
            Print("[BOOM-DIAG] L3 no fresh SMA9/21 cross ", candDir, " @",
                  TimeToString(m5[1].time + (datetime)PeriodSeconds(m_entryTF), TIME_MINUTES));
         SetDiag(StringFormat("L3 no fresh SMA9/21 %s cross @%s", candDir,
                              TimeToString(m5[1].time + (datetime)PeriodSeconds(m_entryTF), TIME_MINUTES)));
         return false;
      }

      double atr5 = AtrValue(m5, 5, 1);
      if(atr5 <= 0.0)
      {
         SetDiag("L4 ATR unavailable");
         return false;
      }
      //--- stop buffer / min-risk use the CONTEXT ATR (entry ATR is too small)
      double atrCtx = AtrValue(context, 5, 1);
      if(atrCtx <= 0.0)
         atrCtx = atr5;

      //--- Order model: SL beyond decision-bar extreme + ATR buffer, TP at swing target
      string dir = (candDir == "long") ? "bull" : "bear";
      double swings[]; ArrayResize(swings, 48);
      int nsw = TargetSwings(m15, m5[1].time + (datetime)PeriodSeconds(m_entryTF), dir, swings,
                             m_analysisTF);

      double entry = close1;
      double sl = 0.0, tp = 0.0, risk = 0.0;
      double buffer = m_slBufferATR * atrCtx;
      if(candDir == "long")
      {
         double extreme = MathMin(m5[1].low, m5[2].low);
         sl   = extreme - buffer;
         risk = entry - sl;
      }
      else
      {
         double extreme = MathMax(m5[1].high, m5[2].high);
         sl   = extreme + buffer;
         risk = sl - entry;
      }

      //--- minimum stop distance (x context ATR)
      double minRisk = m_minSlAtrMult * atrCtx;
      if(minRisk > 0.0 && risk < minRisk)
      {
         risk = minRisk;
         sl   = (candDir == "long") ? entry - minRisk : entry + minRisk;
      }

      if(risk <= 0.0)
      {
         SetDiag("order rejected: no risk");
         return false;
      }

      double tpFloor = (candDir == "long") ? entry + m_minRR * risk
                                           : entry - m_minRR * risk;
      tp = tpFloor;
      if(candDir == "long")
      {
         for(int k = 0; k < nsw; k++)
            if(swings[k] > entry && swings[k] >= tpFloor)
            {
               tp = swings[k];
               break;
            }
      }
      else
      {
         for(int k = nsw - 1; k >= 0; k--)
            if(swings[k] < entry && swings[k] <= tpFloor)
            {
               tp = swings[k];
               break;
            }
      }

      double rr = (candDir == "long") ? (tp - entry) / risk : (entry - tp) / risk;
      if(rr < m_minRR)
      {
         SetDiag(StringFormat("order rejected rr=%.2f @%s", rr,
                              TimeToString(m5[1].time + (datetime)PeriodSeconds(m_entryTF), TIME_MINUTES)));
         return false;
      }

      //--- Millisecond-cycle gate: all four layers agree. H1 bias is already
      //    in `dir`, the fresh SMA9/21 cross is above; high-prob additionally
      //    requires a valid M15 FVG zone in the direction and absorbed M5
      //    momentum (mirror of the classic FVG path checks).
      bool highProb = false;
      {
         AurumZone zones[];
         int zoneCount = BuildFVGs(m15, zones, m_analysisTF);
         AurumZone zone;
         if(ChooseZone(zones, zoneCount, dir, close1,
                       m5[1].time + (datetime)PeriodSeconds(m_entryTF), zone, m_analysisTF))
            highProb = MomentumOk(m5);
      }
      m_lastHighProb = highProb;

      //--- Publish signal with live quotes
      double liveEntry = (candDir == "long") ? m_market.Ask() : m_market.Bid();
      double rrLive = 0.0;
      if(candDir == "long")
      {
         if(sl < liveEntry)
            rrLive = (tp - liveEntry) / (liveEntry - sl);
      }
      else
      {
         if(sl > liveEntry)
            rrLive = (liveEntry - tp) / (sl - liveEntry);
      }

      signal.type       = (candDir == "long") ? SIGNAL_BUY : SIGNAL_SELL;
      signal.entryPrice = liveEntry;
      signal.stopLoss   = sl;
      signal.takeProfit = tp;
      signal.rrRatio    = rrLive;
      signal.highProb   = highProb;
      signal.confidence = highProb ? 4 : 3;
      m_lastConfidence  = signal.confidence;
      signal.reason     = StringFormat(
         "BOOM %s @%s %s bias %s SMA9/21 %s cross RR %.2f%s",
         (candDir == "long") ? "LONG" : "SHORT",
         TimeToString(m5[1].time + (datetime)PeriodSeconds(m_entryTF), TIME_MINUTES),
         EnumToString(m_analysisTF),
         dir,
         EnumToString(m_entryTF),
         rrLive,
         highProb ? " HIGHPROB" : "");

      m_lastDir          = candDir;
      m_lastZoneBottom   = MathMin(sl, entry);
      m_lastZoneTop      = MathMax(sl, entry);

      if(InpBoomDiag)
         Print("[BOOM-DIAG] SIGNAL ", candDir, " rr=", DoubleToString(rrLive, 2),
               " @", TimeToString(m5[1].time + (datetime)PeriodSeconds(m_entryTF), TIME_MINUTES));
      SetDiag(StringFormat("SIGNAL %s rr=%.2f @%s", candDir, rrLive,
                           TimeToString(m5[1].time + (datetime)PeriodSeconds(m_entryTF), TIME_MINUTES)));
      return true;
   }

   //+------------------------------------------------------------------+
   //| Momentum absorption on decision bar (mirror confirmation.py)    |
   //+------------------------------------------------------------------+
   bool MomentumOk(MqlRates &m5[])
   {
      int n = ArraySize(m5);
      if(n < AURUM_MIN_BARS + 1)
         return false;

      // decision bar = shift 1; mom_last vs (i-3) and (i-6)
      double closeI  = m5[1].close;
      double closeI3 = m5[4].close;
      double closeI6 = m5[7].close;

      double momLast = MathAbs(closeI  - closeI3);
      double momPrev = MathAbs(closeI3 - closeI6);
      if(momPrev <= 0.0)
         return false;
      if(momLast >= 0.6 * momPrev)
         return false;
      return true;
   }

   //+------------------------------------------------------------------+
   //| Zone touch on the last 3 M5 bars (mirror confirmation._in_zone) |
   //+------------------------------------------------------------------+
   bool ZoneTouch(MqlRates &m5[], AurumZone &zone)
   {
      for(int s = 1; s <= 3; s++)
      {
         if(m5[s].low <= zone.top && m5[s].high >= zone.bottom)
            return true;
      }
      return false;
   }

   //+------------------------------------------------------------------+
   //| Pin bar definition (mirror confirmation._is_pin)                |
   //+------------------------------------------------------------------+
   bool IsPin(MqlRates &bar, string direction)
   {
      double rng = bar.high - bar.low;
      if(rng <= 0.0)
         return false;
      double body = MathAbs(bar.close - bar.open);
      double uw   = bar.high - MathMax(bar.open, bar.close);
      double lw   = MathMin(bar.open, bar.close) - bar.low;
      double mid  = (bar.high + bar.low) / 2.0;

      if(direction == "long")
         return (lw >= 2.0 * uw && body < 0.5 * rng && bar.close > mid);
      return (uw >= 2.0 * lw && body < 0.5 * rng && bar.close < mid);
   }

   //+------------------------------------------------------------------+
   //| Engulfing definition (mirror confirmation._is_engulfing)        |
   //+------------------------------------------------------------------+
   bool IsEngulfing(MqlRates &last, MqlRates &prev, string direction)
   {
      if(direction == "long")
      {
         return (last.close  > last.open
              && prev.close  < prev.open
              && last.open   <= prev.close
              && last.close  >= prev.open
              && last.low    >  prev.low);
      }
      return (last.close  < last.open
           && prev.close  > prev.open
           && last.open   >= prev.close
           && last.close  <= prev.open
           && last.high   <  prev.high);
   }

   //+------------------------------------------------------------------+
   //| Target swings from recent M15 (mirror engine recent_m15)        |
   //+------------------------------------------------------------------+
   int TargetSwings(MqlRates &m15[], datetime now, string direction, double &swings[],
                    ENUM_TIMEFRAMES tf)
   {
      int n = ArraySize(m15);
      int cnt = 0;
      datetime tfSecs = (datetime)PeriodSeconds(tf);
      datetime minTime = now - (datetime)(tfSecs * AURUM_TARGET_LOOKBACK_M15);

      for(int s = 1; s < n; s++)
      {
         if(m15[s].time + tfSecs > now)
            continue;                       // not closed yet at the mark
         if(m15[s].time < minTime)
            continue;
         if(direction == "bull")
            swings[cnt++] = m15[s].high;
         else
            swings[cnt++] = m15[s].low;
      }

      //--- ascending sort (needed for target picking)
      for(int i = 0; i < cnt - 1; i++)
         for(int j = i + 1; j < cnt; j++)
            if(swings[j] < swings[i])
            {
               double tmp = swings[i];
               swings[i] = swings[j];
               swings[j] = tmp;
            }
      return cnt;
   }

   //+------------------------------------------------------------------+
   //| Build exit from zone + ATR buffer (mirror order.build_exit)     |
   //+------------------------------------------------------------------+
   AurumExit BuildExit(string direction, double entry, AurumZone &zone,
                       double atr5, double &swings[], int nsw)
   {
      AurumExit r;
      r.direction = direction;
      r.entry = entry;
      r.sl = 0.0; r.tp = 0.0; r.rr = 0.0; r.accept = false;

      double buffer = m_slBufferATR * atr5;

      if(direction == "long")
      {
         if(zone.slLevel >= zone.bottom)
            return r;
         double sl = zone.slLevel - buffer;
         if(sl >= entry)
            return r;
         double risk = entry - sl;
         double tpFloor = entry + m_minRR * risk;

         double tp = tpFloor;
         for(int k = 0; k < nsw; k++)
         {
            if(swings[k] > entry && swings[k] >= tpFloor)
            {
               tp = swings[k];
               break;
            }
         }
         r.sl = sl; r.tp = tp; r.rr = (tp - entry) / risk;
         r.accept = (r.rr >= m_minRR);
      }
      else
      {
         if(zone.slLevel <= zone.top)
            return r;
         double sl = zone.slLevel + buffer;
         if(sl <= entry)
            return r;
         double risk = sl - entry;
         double tpFloor = entry - m_minRR * risk;

         double tp = tpFloor;
         for(int k = nsw - 1; k >= 0; k--)
         {
            if(swings[k] < entry && swings[k] <= tpFloor)
            {
               tp = swings[k];
               break;
            }
         }
r.sl = sl; r.tp = tp; r.rr = (entry - tp) / risk;
          r.accept = (r.rr >= m_minRR);
       }
       return r;
    }

   //+------------------------------------------------------------------+
   //| Confluence gate entry (mirror run_boom confluence=True).         |
   //| Side from the ANALYSIS-TF (H1) bias; the entry TF (M1) only times |
   //| the trade inside the (bound) post-boom window. OR-gate of the 4   |
   //| confluence signals (sweep / POC / vol / OB) runs on the ANALYSIS TF. |
   //+------------------------------------------------------------------+
   bool EvaluateConfluence(MqlRates &m5[], MqlRates &m15[], MqlRates &context[],
                           const datetime decisionClose, TradeSignal &signal)
   {
      //--- L2 analysis-TF bias drives the side (mirror run_boom entry_dir[i])
      datetime decisionOpen = decisionClose - (datetime)PeriodSeconds(m_entryTF);
      int h1Shift = LastClosedBarShift(m15, decisionOpen, m_analysisTF);
      if(h1Shift < 0)
      {
         SetDiag("no closed analysis bar for bias");
         return false;
      }
      string dir = BiasDirection(m15, h1Shift);
      if(dir == "neutral")
      {
         if(InpBoomDiag)
            Print("[BOOM-DIAG] L2 bias neutral @", TimeToString(decisionClose, TIME_MINUTES));
         SetDiag(StringFormat("L2 bias neutral @%s",
                              TimeToString(decisionClose, TIME_MINUTES)));
         return false;
      }
      string candDir = (dir == "bull") ? "long" : "short";

      //--- post-boom window (L1 already full-cycle; optional cap here)
      bool inWindow = (m_confluenceWindowMax > 0)
                     ? IsPostBoomWindowUntilNextMark(decisionClose, m_boomWindowMin,
                                                     m_confluenceWindowMax, m_marks)
                     : IsPostBoomWindowUntilNextMark(decisionClose, m_boomWindowMin, m_marks);
      if(!inWindow)
      {
         SetDiag(StringFormat("L1 confluence window @%s",
                              TimeToString(decisionClose, TIME_MINUTES)));
         return false;
      }

      //--- OR-gate of the 4 confluence signals, all on the ANALYSIS TF (m15[]).
      //    Sweep lookback scaled by the analysis timeframe so a "recent" event
      //    on H1 means the same analysis-bars span as the M5 baseline (15 min).
      int n15 = ArraySize(m15);
      int ratio = (int)(PeriodSeconds(m_analysisTF) / AURUM_M5_SECONDS);
      if(ratio < 1)
         ratio = 1;
      int sweepMinutes = m_sweepMinutes * ratio;
      int signals = 0;

      if(SweepSignal(m15, n15, decisionClose, sweepMinutes))
         signals++;

      if(PocSignal(m15, n15, decisionClose))
         signals++;

      if(VolatilityMoment(m15))
         signals++;

      double obLo, obHi;
      int obDir = 0;
      bool obZone = m_orderBlock.Zone(m15, n15, obLo, obHi, obDir);
      if(obZone)
      {
         double obClose = m15[0].close;
         bool mitigated = (obClose >= obLo && obClose <= obHi);
         if(m_obMitigatedGate)
            mitigated = mitigated && ((candDir == "long" && obDir == 1) ||
                                      (candDir == "short" && obDir == -1));
         if(mitigated)
            signals++;
      }
      if(m_obMitigatedGate)
      {
         bool obOk = obZone
                  && (((candDir == "long"  && obDir ==  1)) ||
                      ((candDir == "short" && obDir == -1)))
                  && (m15[0].close >= obLo && m15[0].close <= obHi);
         if(!obOk)
         {
            if(InpBoomDiag)
               Print("[BOOM-DIAG] L3' OB não-mitigado/contra-side @",
                     TimeToString(decisionClose, TIME_MINUTES));
            SetDiag(StringFormat("L3' OB não-mitigado/contra-side @%s",
                                 TimeToString(decisionClose, TIME_MINUTES)));
            return false;
         }
      }

      //--- R4: liquidity analysed on BOTH sides every evaluation.
      //    high pivot swept downward = buy-side taken -> short fuel;
      //    low pivot swept upward   = sell-side taken -> long fuel.
      bool liqHigh = SweepSignalHigh(m15, n15, decisionClose, sweepMinutes);
      bool liqLow  = SweepSignalLow(m15, n15, decisionClose, sweepMinutes);
      int liqAligned = 0;
      if(candDir == "long"  && liqLow)  liqAligned = 1;
      if(candDir == "short" && liqHigh) liqAligned = 1;

      //--- Optional MA-cross confluence: weight, not veto (counted once)
      int maAlign = 0;
      if(m_maCrossAsConfluence && m_maCross != NULL && m_maCross.IsEnabled())
      {
         int maDir = m_maCross.DirectionSignal();
         if((candDir == "long" && maDir == 1) || (candDir == "short" && maDir == -1))
            maAlign = 1;
      }

      //--- R4: confluence becomes a confidence score (0..6), never a hard veto.
      //    `signals` counts sweep/POC/vol/OB; +MA alignment +liquidity alignment.
      int confidence = signals + maAlign + liqAligned;
      m_lastConfidence = confidence;

      if(confidence < m_minQuality)
      {
         if(InpBoomDiag)
            Print("[BOOM-DIAG] quality ", confidence, "/", m_minQuality, " @",
                  TimeToString(decisionClose, TIME_MINUTES));
         SetDiag(StringFormat("quality %d/%d (confluence floor) @%s", confidence, m_minQuality,
                              TimeToString(decisionClose, TIME_MINUTES)));
         return false;
      }

      //--- L4' strict trigger: touch SMA(50/210) + fresh cross 21x9 or 21x3
      if(m_maCrossGate && !MaCrossTrigger(m5, candDir))
      {
         SetDiag(StringFormat("L4' no fresh 21x9/21x3 %s cross @%s", candDir,
                              TimeToString(decisionClose, TIME_MINUTES)));
         return false;
      }
      if(m_maTouchGate && !MaTouchTrigger(m5))
      {
         SetDiag(StringFormat("L4' no SMA %d/%d touch @%s", m_maTouchP1, m_maTouchP2,
                              TimeToString(decisionClose, TIME_MINUTES)));
         return false;
      }

      //--- order model (same as VerifySmaCross path)
      double atr5 = AtrValue(m5, 5, 1);
      if(atr5 <= 0.0)
      {
         SetDiag(StringFormat("L4 ATR unavailable @%s",
                              TimeToString(decisionClose, TIME_MINUTES)));
         return false;
      }
      double atrCtx = AtrValue(context, 5, 1);
      if(atrCtx <= 0.0)
         atrCtx = atr5;
      double minRisk = m_minSlAtrMult * atrCtx;
      double buffer  = m_slBufferATR * atrCtx;

      double entry = m5[1].close;
      double sl = 0.0;
      if(candDir == "long")
         sl = MathMin(m5[1].low, m5[2].low) - buffer;
      else
         sl = MathMax(m5[1].high, m5[2].high) + buffer;

      double risk = (candDir == "long") ? (entry - sl) : (sl - entry);
      if(minRisk > 0.0 && risk < minRisk)
      {
         risk = minRisk;
         sl   = (candDir == "long") ? entry - minRisk : entry + minRisk;
      }
      if(risk <= 0.0)
      {
         SetDiag("order rejected: no risk");
         return false;
      }

      double swings[]; ArrayResize(swings, 48);
      int nsw = TargetSwingsConfluence(m15, decisionClose, dir, swings, m_analysisTF);

      double tpFloor = (candDir == "long") ? entry + m_minRR * risk
                                           : entry - m_minRR * risk;
      double tp = tpFloor;
      if(candDir == "long")
      {
         for(int k = 0; k < nsw; k++)
            if(swings[k] > entry && swings[k] >= tpFloor)
            {
               tp = swings[k];
               break;
            }
      }
      else
      {
         for(int k = nsw - 1; k >= 0; k--)
            if(swings[k] < entry && swings[k] <= tpFloor)
            {
               tp = swings[k];
               break;
            }
      }

      double rr = (candDir == "long") ? (tp - entry) / risk : (entry - tp) / risk;
      if(rr < m_minRR)
      {
         SetDiag(StringFormat("order rejected rr=%.2f @%s", rr,
                              TimeToString(decisionClose, TIME_MINUTES)));
         return false;
      }

      //--- L5' FINAL M1 structure: HH (long) / LL (short) "depois de tudo"
      if(m_m1HhGate && !M1HhSupreme(m5, candDir))
      {
         if(InpBoomDiag)
            Print("[BOOM-DIAG] M1 ", (candDir == "long") ? "HH" : "LL",
                  " structure fail @", TimeToString(decisionClose, TIME_MINUTES));
         SetDiag(StringFormat("L5' M1 %s structure fail @%s",
                              (candDir == "long") ? "HH" : "LL",
                              TimeToString(decisionClose, TIME_MINUTES)));
         return false;
      }

      //--- Publish signal with live quotes
      double liveEntry = (candDir == "long") ? m_market.Ask() : m_market.Bid();
      double rrLive = 0.0;
      if(candDir == "long")
      {
         if(sl < liveEntry)
            rrLive = (tp - liveEntry) / (liveEntry - sl);
      }
      else
      {
         if(sl > liveEntry)
            rrLive = (liveEntry - tp) / (sl - liveEntry);
      }

      signal.type       = (candDir == "long") ? SIGNAL_BUY : SIGNAL_SELL;
      signal.entryPrice = liveEntry;
      signal.stopLoss   = sl;
      signal.takeProfit = tp;
      signal.rrRatio    = rrLive;
      signal.highProb   = (confidence >= 5);   // high-confidence setup -> split/cycle legs
      signal.confidence = confidence;
      signal.reason     = StringFormat(
         "BOOM %s @%s %s/%s CONFLUENCE conf=%d RR %.2f liqH=%d liqL=%d [OB+MA+HH]",
         (candDir == "long") ? "LONG" : "SHORT",
         TimeToString(decisionClose, TIME_MINUTES),
         EnumToString(m_analysisTF),
         EnumToString(m_entryTF),
         confidence,
         rrLive,
         (int)liqHigh,
         (int)liqLow);

      m_lastDir          = candDir;
      m_lastZoneBottom   = MathMin(sl, entry);
      m_lastZoneTop      = MathMax(sl, entry);
      m_lastHighProb     = (confidence >= 5);

      if(InpBoomDiag)
         Print("[BOOM-DIAG] SIGNAL ", candDir, " conf=", confidence,
               " rr=", DoubleToString(rrLive, 2),
               " @", TimeToString(decisionClose, TIME_MINUTES));
      SetDiag(StringFormat("SIGNAL %s conf=%d rr=%.2f @%s", candDir,
                           confidence, rrLive,
                           TimeToString(decisionClose, TIME_MINUTES)));
      return true;
   }

   //+------------------------------------------------------------------+
   //| SMA9/21 M5 side (mirror engine._sma9_21_side): "long" when SMA9 > |
   //| SMA21, "short" when below, "" when equal/insufficient.          |
   //+------------------------------------------------------------------+
   string Sma921Side(MqlRates &m5[])
   {
      int n5 = ArraySize(m5);
      if(n5 < 22)
         return "";
      double sma9  = SmaValue(m5, 9, 1);
      double sma21 = SmaValue(m5, 21, 1);
      if(sma9 > sma21)
         return "long";
      if(sma9 < sma21)
         return "short";
      return "";
   }

//+------------------------------------------------------------------+
   //| Sweep OR-signal (mirror confluence.sweep_recent); window minutes |
   //| pre-scaled by the calling timeframe so the detector sees the same |
   //| analysis-bars span on H1 as on the M5 baseline.                  |
   //+------------------------------------------------------------------+
    bool SweepSignal(MqlRates &m5[], int n5, datetime decisionClose, int sweepMinutes)
    {
       return m_sweep.SweepRecent(m5, n5, decisionClose, sweepMinutes);
    }

    //+------------------------------------------------------------------+
    //| Buy-side liquidity taken (high pivot) / sell-side (low pivot)    |
    //+------------------------------------------------------------------+
    bool SweepSignalHigh(MqlRates &rates[], int n, datetime t, int mins)
    {
       return m_sweep.SweepHighRecent(rates, n, t, mins);
    }

    bool SweepSignalLow(MqlRates &rates[], int n, datetime t, int mins)
    {
       return m_sweep.SweepLowRecent(rates, n, t, mins);
    }

   //+------------------------------------------------------------------+
   //| POC OR-signal (mirror confluence.poc_mitigated): close vs POC    |
   //+------------------------------------------------------------------+
   bool PocSignal(MqlRates &m5[], int n5, datetime decisionClose)
   {
      double poc = m_volProfile.SessionPOC(m5, n5, decisionClose);
      if(poc <= 0.0)
         return false;
      double close = m5[1].close;
      return (close > poc) || (close < poc);
   }

   //+------------------------------------------------------------------+
   //| Volatility moment OR-signal (mirror confluence.volatility_moment):|
   //| decision-bar range >= 1.5 x pre-boom ATR5 (over bars m5[2..7]).  |
   //+------------------------------------------------------------------+
   bool VolatilityMoment(MqlRates &m5[])
   {
      int n5 = ArraySize(m5);
      if(n5 < 8)
         return false;

      double trs[5];
      for(int k = 0; k < 5; k++)
      {
         int s = 6 - k;          // bars m5[6]..m5[2] (chronology c1..c5)
         int p = 7 - k;          // prev close m5[7]..m5[3]
         double hl  = m5[s].high - m5[s].low;
         trs[k] = MathMax(hl, MathMax(MathAbs(m5[s].high - m5[p].close),
                                      MathAbs(m5[s].low  - m5[p].close)));
      }
      double atr5 = (trs[0] + trs[1] + trs[2] + trs[3] + trs[4]) / 5.0;
      if(atr5 <= 0.0)
         return false;

      double rng = m5[1].high - m5[1].low;
      return (rng >= m_volExpansionMult * atr5);
   }

   //+------------------------------------------------------------------+
   //| Recent analysis-TF target swings (mirror run_boom recent filter): |
   //| bars inside [now - 24*tf, now], ascending-sorted.                |
   //+------------------------------------------------------------------+
   int TargetSwingsConfluence(MqlRates &m15[], datetime now, string direction,
                              double &swings[], ENUM_TIMEFRAMES tf)
   {
      int n = ArraySize(m15);
      int cnt = 0;
      datetime tfSecs = (datetime)PeriodSeconds(tf);
      datetime minTime = now - (datetime)(tfSecs * AURUM_TARGET_LOOKBACK_M15);

      for(int s = 0; s < n; s++)
      {
         if(m15[s].time < minTime)
            continue;
         if(m15[s].time > now)
            continue;
         if(direction == "bull")
            swings[cnt++] = m15[s].high;
         else
            swings[cnt++] = m15[s].low;
      }

      //--- ascending sort (need target picking order for confluence)
      for(int i = 0; i < cnt - 1; i++)
         for(int j = i + 1; j < cnt; j++)
            if(swings[j] < swings[i])
            {
               double tmp = swings[i];
               swings[i] = swings[j];
               swings[j] = tmp;
            }
      return cnt;
   }
};
