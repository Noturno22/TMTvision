//+------------------------------------------------------------------+
//|                                               BoomManager.mqh    |
//|                     Engine - Post-boom management (BOOM)          |
//+------------------------------------------------------------------+
// State machine over an open BOOM series. Runs on every closed M5 bar.
//   WAITING    -> retraction unresolved; observe (trailing still on)
//   CONTINUE   -> retraction held zone + RSI confirms -> add-on + BE
//   RETREAT    -> FVG mitigated + RSI against -> close series
//   REVERSE    -> retreat + valid opposite FVG -> close and reverse
// Break-even aggregated over all series positions (weighted avg entry).
// Mirror of PythonAI/strategies/boom/decision.py for the pure parts.
//+------------------------------------------------------------------+

#property strict

#include "..\Core\Types\Types.mqh"
#include "..\Core\Interfaces\IMarketDataProvider.mqh"
#include "..\Core\Interfaces\IRiskManager.mqh"
#include "..\Filters\BoomClock.mqh"
#include <Trade\Trade.mqh>

// Forward declaration (defined in BoomStrategyEngine.mqh)
class CBoomStrategyEngine;

//+------------------------------------------------------------------+
//| Class: CBoomManager                                              |
//+------------------------------------------------------------------+
class CBoomManager
{
private:
   IMarketDataProvider *m_market;
   IRiskManager        *m_risk;
   CBoomStrategyEngine *m_entry;
   string              m_symbol;
   CTrade              m_trade;         // modify / close series positions

   int      m_maxAddOns;
   int      m_windowMin;
   int      m_windowMax;
   int      m_holdbackMin;
   double   m_minRR;
   int      m_marks[BOOM_MARKS_COUNT];

   bool     m_active;
   string   m_dir;              // "long" | "short"
   double   m_zoneBottom;
   double   m_zoneTop;
   bool     m_scalpDone;        // scalp leg closed (TP or SL)
   bool     m_protectionOn;     // scalp hit TP -> manage the long leg
   int      m_addOns;
   bool     m_entriesEnabled;   // dashboard master switch (no new opens when false)

   // Millisecond cycle (3rd leg on high-prob sets)
   bool     m_cycleEnabled;
   double   m_cycleTargetR;     // mini take-profit (x setup risk), default 0.3
   double   m_cycleLotMult;     // cycle lot = main leg volume x factor
   bool     m_seriesHighProb;   // this series opened on a high-prob signal
   double   m_setupRisk;        // initial risk (price) of the long leg
   datetime m_lastCycleBar;     // last M5 close an open cycle was placed on
   datetime m_lastEntryBar;     // last entry-TF bar the expensive analysis ran on

public:
   CBoomManager(IMarketDataProvider *market, IRiskManager *risk,
                CBoomStrategyEngine *entry, const string symbol)
   {
      m_market       = market;
      m_risk         = risk;
      m_entry        = entry;
      m_symbol       = symbol;
      m_maxAddOns    = 2;
      m_windowMin    = 5;
      m_windowMax    = 15;
      m_holdbackMin  = 1;
      m_minRR        = 1.5;
      m_active       = false;
      m_dir          = "";
      m_zoneBottom   = 0.0;
      m_zoneTop      = 0.0;
      m_scalpDone    = false;
      m_protectionOn = false;
      m_addOns       = 0;
      m_entriesEnabled = true;
      m_cycleEnabled  = false;
      m_cycleTargetR  = 0.3;
      m_cycleLotMult  = 1.0;
      m_seriesHighProb = false;
      m_setupRisk     = 0.0;
      m_lastCycleBar  = 0;
      m_lastEntryBar  = 0;
      m_trade.SetExpertMagicNumber(BOOM_LONG_MAGIC);
      BoomMarks(m_marks);
   }

   ~CBoomManager() {}

   void SetParameters(int maxAddOns, int windowMin, int holdbackMin, double minRR,
                      int windowMax = 0)
   {
      m_maxAddOns   = maxAddOns;
      m_windowMin   = windowMin;
      m_windowMax   = (windowMax > windowMin) ? windowMax : windowMin;
      m_holdbackMin = holdbackMin;
      m_minRR       = minRR;
   }

   void SetEntriesEnabled(const bool enabled)
   {
      m_entriesEnabled = enabled;
   }

   //+------------------------------------------------------------------+
   //| Configure the millisecond cycle (3rd leg on high-prob series)    |
   //+------------------------------------------------------------------+
   void SetCycleParameters(bool enabled, double targetR, double lotMult)
   {
      m_cycleEnabled = enabled;
      if(targetR > 0.0)
         m_cycleTargetR = targetR;
      if(lotMult > 0.0)
         m_cycleLotMult = lotMult;
   }

   //+------------------------------------------------------------------+
   //| True once the scalp leg hit TP: the long leg may now be managed   |
   //| (break-even + wide trailing) by CTradeEngine.                     |
   //+------------------------------------------------------------------+
   bool ProtectionActive() const
   {
      return m_protectionOn;
   }

   // Called by MT5Robot right after the initial BOOM entry executed.
   void OnEntry()
   {
      if(m_active)
         return;
      OnEntryInternal();
   }

   // Decision loop. Cheap checks run per tick; the expensive analysis
   // (2x GetRates + RSI/SMA + ManageCycle + Decide) runs once per new
   // entry-TF bar only.
   void ManageOpenPositions()
   {
      if(!SeriesOpen())
      {
         CloseCycle();
         m_active          = false;
         m_dir             = "";
         m_scalpDone       = false;
         m_protectionOn    = false;
         m_addOns          = 0;
         m_seriesHighProb  = false;
         m_setupRisk       = 0.0;
         m_lastEntryBar    = 0;
         return;
      }

      // Recover series context when active but zone unknown (restart/reload)
      if(m_active && (m_dir == "" || m_zoneBottom <= 0.0))
      {
         string d; double zb, zt;
         if(m_entry.GetLastSetup(d, zb, zt))
         {
            m_dir        = d;
            m_zoneBottom = zb;
            m_zoneTop    = zt;
         }
      }

      //--- Scalp leg resolution: once it closes, decide whether the long
      //    leg gets protected (BE + wide trailing) or left to its own SL/TP.
      //    Protection is only switched ON when the scalp closed in profit.
      //    Cheap position scan per tick; history scan only on the close.
      if(!m_scalpDone && !ScalpOpen())
      {
         m_scalpDone    = true;
         m_protectionOn = LastScalpWin();
         Print("[BoomManager] scalp leg closed; long protection ",
               (m_protectionOn ? "ON (BE + wide trailing)" : "OFF"));
      }

      //--- Expensive block: one run per new entry-TF bar
      datetime entryBar = m_market.BarOpen(m_entry.EntryTF());
      if(entryBar == m_lastEntryBar)
         return;
      m_lastEntryBar = entryBar;

      //--- analysis TF drives the continue/retreat/reverse decision
      MqlRates analysis[];
      if(!m_market.GetRates(m_entry.AnalysisTF(), analysis, 260))
         return;

      double rsi14  = Rsi14Value(analysis);
      double sma9   = SmaValue(analysis, 9);
      double sma21  = SmaValue(analysis, 21);
      double sma210 = SmaValue(analysis, 210);
      double lastClose = analysis[1].close;

      //--- entry TF drives the millisecond cycle micro-trend
      MqlRates entry[];
      if(!m_market.GetRates(m_entry.EntryTF(), entry, 260))
         return;

      //--- Millisecond cycle: re-enter on each new M5 bar while the
      //    high-probability main series keeps running.
      if(m_cycleEnabled && m_seriesHighProb)
         ManageCycle(entry);

      //--- Decision at/near a mark (just hit within 5 min) or any close
      bool atMark = (MinutesUntilNextMark(MinuteOfDay(m_market.BarOpen(m_entry.EntryTF())),
                                          m_marks) <= 5);
      if(!atMark)
         return;

      string action = Decide(analysis, m_dir, rsi14, sma9, sma21, sma210, lastClose);
      if(action == "retreat" || action == "reverse")
      {
         CloseSeries();
         if(action == "reverse" && m_entriesEnabled)
            AddOnOrReverse();       // opens opposite direction
         m_active          = false;
         m_dir             = "";
         m_scalpDone       = false;
         m_protectionOn    = false;
         m_addOns          = 0;
         m_seriesHighProb  = false;
         m_setupRisk       = 0.0;
         m_lastCycleBar    = 0;
      }
      else if(action == "continue")
      {
         if(m_entriesEnabled && m_addOns < m_maxAddOns)
            AddOnOrReverse();       // add-on, same direction
      }
   }

private:
   //+------------------------------------------------------------------+
   //| Capture the just-opened series from the entry engine             |
   //+------------------------------------------------------------------+
   void OnEntryInternal()
   {
      string d; double zb, zt;
      if(!m_entry.GetLastSetup(d, zb, zt))
         return;
      m_active       = true;
      m_dir          = d;
      m_zoneBottom   = zb;
      m_zoneTop      = zt;
      m_scalpDone    = !ScalpOpen();      // no scalp leg (single-long) -> already resolved
      m_protectionOn = false;
      m_addOns       = 0;
      m_seriesHighProb = m_entry.GetLastHighProb();
      m_setupRisk    = 0.0;
      m_lastCycleBar = 0;
      m_lastEntryBar = 0;   // evaluate the fresh series on the next tick
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket <= 0) continue;
         if(PositionGetString(POSITION_SYMBOL) != m_symbol) continue;
         if(PositionGetInteger(POSITION_MAGIC) != BOOM_LONG_MAGIC) continue;
         double openP = PositionGetDouble(POSITION_PRICE_OPEN);
         double slP   = PositionGetDouble(POSITION_SL);
         if(slP > 0.0)
            m_setupRisk = MathAbs(openP - slP);
         break;
      }
   }

   //+------------------------------------------------------------------+
   //| Any open position of ours on the symbol?                         |
   //+------------------------------------------------------------------+
   bool SeriesOpen()
   {
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket <= 0) continue;
         if(PositionGetString(POSITION_SYMBOL) != m_symbol) continue;
         if(PositionGetInteger(POSITION_MAGIC) != BOOM_LONG_MAGIC) continue;
         if(PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) return true;
         if(PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_SELL) return true;
      }
      return false;
   }

   //+------------------------------------------------------------------+
   //| Is the scalp leg still open?                                     |
   //+------------------------------------------------------------------+
   bool ScalpOpen()
   {
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket <= 0) continue;
         if(PositionGetString(POSITION_SYMBOL) != m_symbol) continue;
         if(PositionGetInteger(POSITION_MAGIC) != BOOM_SCALP_MAGIC) continue;
         return true;
      }
      return false;
   }

   //+------------------------------------------------------------------+
   //| Did the last closed scalp deal finish in profit (TP1 hit)?        |
   //+------------------------------------------------------------------+
   bool LastScalpWin()
   {
      if(!HistorySelect(0, TimeCurrent()))
         return false;
      int n = HistoryDealsTotal();
      double pnl = 0.0;
      bool found = false;
      for(int i = n - 1; i >= 0; i--)
      {
         ulong deal = HistoryDealGetTicket(i);
         if(deal == 0) continue;
         if(HistoryDealGetString(deal, DEAL_SYMBOL) != m_symbol) continue;
         if(HistoryDealGetInteger(deal, DEAL_MAGIC) != BOOM_SCALP_MAGIC) continue;
         if(HistoryDealGetInteger(deal, DEAL_ENTRY) != DEAL_ENTRY_OUT) continue;
         pnl = HistoryDealGetDouble(deal, DEAL_PROFIT)
             + HistoryDealGetDouble(deal, DEAL_SWAP)
             + HistoryDealGetDouble(deal, DEAL_COMMISSION);
         found = true;
         break;
      }
      return (found && pnl > 0.0);
   }

   //+------------------------------------------------------------------+
   //| Close every position of the series (long/add-ons + scalp)        |
   //+------------------------------------------------------------------+
   void CloseSeries()
   {
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket <= 0) continue;
         if(PositionGetString(POSITION_SYMBOL) != m_symbol) continue;
         long magic = PositionGetInteger(POSITION_MAGIC);
         if(magic != BOOM_LONG_MAGIC && magic != BOOM_SCALP_MAGIC
            && magic != BOOM_CYCLE_MAGIC) continue;
         m_trade.PositionClose(ticket);
         Print("[BoomManager] Series closed #", ticket);
      }
   }

   //+------------------------------------------------------------------+
   //| Any millisecond-cycle position open?                             |
   //+------------------------------------------------------------------+
   bool CycleOpen()
   {
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket <= 0) continue;
         if(PositionGetString(POSITION_SYMBOL) != m_symbol) continue;
         if(PositionGetInteger(POSITION_MAGIC) != BOOM_CYCLE_MAGIC) continue;
         return true;
      }
      return false;
   }

   //+------------------------------------------------------------------+
   //| Current SL of the main (BOOM_LONG) leg; 0 when none              |
   //+------------------------------------------------------------------+
   double MainStopLoss()
   {
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket <= 0) continue;
         if(PositionGetString(POSITION_SYMBOL) != m_symbol) continue;
         if(PositionGetInteger(POSITION_MAGIC) != BOOM_LONG_MAGIC) continue;
         return PositionGetDouble(POSITION_SL);
      }
      return 0.0;
   }

   //+------------------------------------------------------------------+
   //| Volume of the open main leg; 0 when none                         |
   //+------------------------------------------------------------------+
   double MainVolume()
   {
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket <= 0) continue;
         if(PositionGetString(POSITION_SYMBOL) != m_symbol) continue;
         if(PositionGetInteger(POSITION_MAGIC) != BOOM_LONG_MAGIC) continue;
         return PositionGetDouble(POSITION_VOLUME);
      }
      return 0.0;
   }

   //+------------------------------------------------------------------+
   //| Close any lingering cycle position                               |
   //+------------------------------------------------------------------+
   void CloseCycle()
   {
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket <= 0) continue;
         if(PositionGetString(POSITION_SYMBOL) != m_symbol) continue;
         if(PositionGetInteger(POSITION_MAGIC) != BOOM_CYCLE_MAGIC) continue;
         m_trade.PositionClose(ticket);
         Print("[BoomManager] Cycle closed #", ticket);
      }
   }

   //+------------------------------------------------------------------+
   //| Millisecond cycle re-entry: while the high-prob main series is   |
   //| open, place one fresh cycle per new M5 bar when the micro-trend  |
   //| still runs (SMA9>SMA21 and close on the right side). Same SL as  |
   //| the main leg; mini-TP = m_cycleTargetR x setup risk.             |
   //+------------------------------------------------------------------+
   void ManageCycle(MqlRates &m5[])
   {
      if(!m_entriesEnabled)
         return;
      if(!SeriesOpen() || CycleOpen())
         return;
      if(m_setupRisk <= 0.0)
         return;
      datetime barClose = m5[1].time + (datetime)PeriodSeconds(m_entry.EntryTF());
      if(m_lastCycleBar != 0 && barClose <= m_lastCycleBar)
         return;

      //--- clock gate: a perna de ciclo so re-entra DENTRO da janela
      //    pos-boom limitada (nunca "a qualquer momento"), espelhando o L1.
      int since = MinutesSinceLastMark(MinuteOfDay(barClose), m_marks);
      if(since < m_windowMin || since >= m_windowMax)
         return;

      double sma9  = SmaValue(m5, 9);
      double sma21 = SmaValue(m5, 21);
      double close = m5[1].close;
      if(m_dir == "long")
      {
         if(!(sma9 > sma21 && close > sma9))
            return;
      }
      else
      {
         if(!(sma9 < sma21 && close < sma9))
            return;
      }

      double entry = (m_dir == "long") ? m_market.Ask() : m_market.Bid();
      int digits = (int)SymbolInfoInteger(m_symbol, SYMBOL_DIGITS);
      double sl = MainStopLoss();
      if(m_dir == "long")
      {
         if(sl <= 0.0 || sl >= entry)
            sl = entry - m_setupRisk;
         if(sl >= entry)
            return;
      }
      else
      {
         if(sl <= 0.0 || sl <= entry)
            sl = entry + m_setupRisk;
         if(sl <= entry)
            return;
      }

      double tp = (m_dir == "long") ? entry + m_cycleTargetR * m_setupRisk
                                    : entry - m_cycleTargetR * m_setupRisk;
      tp = NormalizeDouble(tp, digits);
      sl = NormalizeDouble(sl, digits);

      // Route the cycle re-entry through the RiskEngine money box.
      TradeSignal sig;
      sig.type        = (m_dir == "long") ? SIGNAL_BUY : SIGNAL_SELL;
      sig.entryPrice  = entry;
      sig.stopLoss    = sl;
      sig.takeProfit  = tp;
      sig.rrRatio     = (m_setupRisk > 0) ? m_cycleTargetR : 0.0;
      sig.highProb    = true;
      sig.reason      = "BOOM minute-cycle 0.3R";

      RiskDecision rd = m_risk.Approve(sig);
      if(!rd.approved || rd.approvedLotSize <= 0)
      {
         Print("[BoomManager] cycle blocked: ", rd.blockReason);
         return;
      }

      double legLot = MathMax(SymbolInfoDouble(m_symbol, SYMBOL_VOLUME_MIN),
                              rd.approvedLotSize);
      m_trade.SetExpertMagicNumber(BOOM_CYCLE_MAGIC);
      bool ok = false;
      if(m_dir == "long")
         ok = m_trade.Buy(legLot, m_symbol, entry, sl, tp, "BOOM minute-cycle 0.3R");
      else
         ok = m_trade.Sell(legLot, m_symbol, entry, sl, tp, "BOOM minute-cycle 0.3R");
      if(ok)
      {
         m_lastCycleBar = barClose;
         Print("[BoomManager] cycle re-entry ", m_dir, " lot ",
               DoubleToString(legLot, 2), " tp ", DoubleToString(tp, 6));
      }
   }

   //+------------------------------------------------------------------+
   //| Continuation decision (mirror PythonAI strategies/boom/decision)|
   //+------------------------------------------------------------------+
   string Decide(MqlRates &m5[], const string direction, const double rsi14,
                 const double sma9, const double sma21,
                 const double sma210, const double close)
   {
      // FVG mitigated: any of last 3 closed M5 bars swept the full gap
      bool mitigated = false;
      for(int s = 1; s <= 3; s++)
      {
         if(direction == "long")
         {
            if(m5[s].low <= m_zoneBottom)
               mitigated = true;
         }
         else
         {
            if(m5[s].high >= m_zoneTop)
               mitigated = true;
         }
      }

      if(direction == "long")
      {
         if(!mitigated && rsi14 >= 50.0 && close > sma9 && close > sma21
            && sma21 > sma210)
            return "continue";
         if(mitigated && rsi14 < 50.0 && close < sma9)
            return "retreat";
      }
      else
      {
         if(!mitigated && rsi14 <= 50.0 && close < sma9 && close < sma21
            && sma21 < sma210)
            return "continue";
         if(mitigated && rsi14 > 50.0 && close > sma9)
            return "retreat";
      }
      return "wait";
   }

   //+------------------------------------------------------------------+
   //| Act on a decision: add-on (same direction, when m_active) or      |
   //| reversal (opposite direction, when series was closed).            |
   //+------------------------------------------------------------------+
   bool AddOnOrReverse()
   {
      if(!m_entriesEnabled)
         return false;
      string dir = m_active ? m_dir : ((m_dir == "long") ? "short" : "long");
      TradeSignal sig;
      if(!m_entry.EvaluateNow(dir, sig))
         return false;
      RiskDecision rd = m_risk.Approve(sig);
      if(!rd.approved)
         return false;
      bool ok = false;
      if(sig.type == SIGNAL_BUY)
         ok = m_trade.Buy(rd.approvedLotSize, m_symbol, sig.entryPrice,
                          sig.stopLoss, sig.takeProfit, sig.reason);
      else if(sig.type == SIGNAL_SELL)
         ok = m_trade.Sell(rd.approvedLotSize, m_symbol, sig.entryPrice,
                           sig.stopLoss, sig.takeProfit, sig.reason);
      if(ok)
      {
         m_addOns++;
         Print("[BoomManager] Add-on/reversal ", dir, " lot ", rd.approvedLotSize);
      }
      return ok;
   }

   //+------------------------------------------------------------------+
   //| MQL5 oscillator ports (mirror PythonAI strategies/boom)         |
   //+------------------------------------------------------------------+
   double Rsi14Value(MqlRates &rates[])
   {
      int n = ArraySize(rates);
      int count = n - 1;                 // closes ending at shift 1
      if(count < 15)
         return 50.0;
      double c[];
      ArrayResize(c, count);
      for(int k = 0; k < count; k++)
         c[k] = rates[n - 1 - k].close;  // k=0 oldest ... count-1 newest
      double avgGain = 0.0, avgLoss = 0.0;
      for(int i = 1; i <= 14; i++)
      {
         double delta = c[i] - c[i - 1];
         if(delta > 0) avgGain += delta; else avgLoss -= delta;
      }
      avgGain /= 14.0;
      avgLoss /= 14.0;
      for(int i = 15; i < count; i++)
      {
         double delta = c[i] - c[i - 1];
         double g = (delta > 0) ? delta : 0.0;
         double l = (delta < 0) ? -delta : 0.0;
         avgGain = (avgGain * 13.0 + g) / 14.0;
         avgLoss = (avgLoss * 13.0 + l) / 14.0;
      }
      if(avgLoss == 0.0)
         return 100.0;
      return 100.0 - 100.0 / (1.0 + avgGain / avgLoss);
   }

   double SmaValue(MqlRates &rates[], const int period)
   {
      int n = ArraySize(rates);
      int m = MathMin(period, n - 1);
      if(m < 1)
         return 0.0;
      double sum = 0.0;
      for(int k = 1; k < 1 + m; k++)
         sum += rates[k].close;
      return sum / m;
   }

   double Atr5Value(MqlRates &rates[])
   {
      int n = ArraySize(rates);
      if(n < 7)
         return 0.0;
      double atr = rates[n - 1].high - rates[n - 1].low;
      for(int s = n - 2; s >= 1; s--)
      {
         double hl  = rates[s].high - rates[s].low;
         double hpc = MathAbs(rates[s].high - rates[s + 1].close);
         double lpc = MathAbs(rates[s].low  - rates[s + 1].close);
         double tr  = MathMax(hl, MathMax(hpc, lpc));
         atr = atr + (tr - atr) / 5.0;
      }
      return atr;
   }
};
