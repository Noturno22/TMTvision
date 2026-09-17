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
#include "..\Engines\BoomStrategyEngine.mqh"
#include "..\Filters\BoomClock.mqh"
#include <Trade\Trade.mqh>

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
   int      m_holdbackMin;
   double   m_minRR;
   int      m_marks[BOOM_MARKS_COUNT];

   bool     m_active;
   string   m_dir;              // "long" | "short"
   double   m_zoneBottom;
   double   m_zoneTop;
   double   m_beTriggerATR;     // ATR5 multiple for aggregate BE
   bool     m_beApplied;
   int      m_addOns;

public:
   //+------------------------------------------------------------------+
   //| Constructor                                                      |
   //+------------------------------------------------------------------+
   CBoomManager(IMarketDataProvider *market, IRiskManager *risk,
                CBoomStrategyEngine *entry, const string symbol)
   {
      m_market       = market;
      m_risk         = risk;
      m_entry        = entry;
      m_symbol       = symbol;
      m_maxAddOns    = 2;
      m_windowMin    = 5;
      m_holdbackMin  = 1;
      m_minRR        = 1.5;
      m_beTriggerATR = 1.0;
      m_active       = false;
      m_dir          = "";
      m_zoneBottom   = 0.0;
      m_zoneTop      = 0.0;
      m_beApplied    = false;
      m_addOns       = 0;
      m_trade.SetExpertMagicNumber(123456);
      BoomMarks(m_marks);
   }

   //+------------------------------------------------------------------+
   //| Destructor                                                       |
   //+------------------------------------------------------------------+
   ~CBoomManager() {}

   //+------------------------------------------------------------------+
   //| Set post-boom parameters                                         |
   //+------------------------------------------------------------------+
   void SetParameters(int maxAddOns, int windowMin, int holdbackMin, double minRR)
   {
      m_maxAddOns   = maxAddOns;
      m_windowMin   = windowMin;
      m_holdbackMin = holdbackMin;
      m_minRR       = minRR;
   }

   //+------------------------------------------------------------------+
   //| Called by MT5Robot right after the initial BOOM entry executed. |
   //+------------------------------------------------------------------+
   void OnEntry()
   {
      if(m_active)
         return;
      OnEntryInternal();
   }

   //+------------------------------------------------------------------+
   //| Decision loop. Call once per closed M5 bar while in BOOM mode.  |
   //+------------------------------------------------------------------+
   void ManageOpenPositions()
   {
      if(!SeriesOpen())
      {
         m_active    = false;
         m_dir       = "";
         m_beApplied = false;
         m_addOns    = 0;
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

      MqlRates m5[];
      if(!m_market.GetRates(PERIOD_M5, m5, 40))
         return;

      double atr5   = Atr5Value(m5);
      double rsi14  = Rsi14Value(m5);
      double ema9   = EmaValue(m5, 9);
      double ema21  = EmaValue(m5, 21);
      double ema50  = EmaValue(m5, 50);
      double ema210 = EmaValue(m5, 210);
      double lastClose = m5[1].close;

      //--- Aggregate break-even (always after series confirmed)
      if(!m_beApplied && atr5 > 0.0)
      {
         double lots = 0.0;
         double wAvg = WeightedEntry(lots);
         double fav  = (m_dir == "long") ? (lastClose - wAvg) : (wAvg - lastClose);
         if(fav >= m_beTriggerATR * atr5)
         {
            ApplyBreakEven(wAvg, atr5);
            m_beApplied = true;
         }
      }

      //--- Decision at/near a mark (just hit within 5 min) or any close
      bool atMark = (MinutesUntilNextMark(MinuteOfDay(m_market.BarOpen(PERIOD_M5)),
                                          m_marks) <= 5);
      if(!atMark)
         return;

      string action = Decide(m5, m_dir, rsi14, ema9, ema21, ema50, ema210, lastClose);
      if(action == "retreat" || action == "reverse")
      {
         CloseSeries();
         m_active = false;
         AddOnOrReverse();           // opens opposite direction when a valid opposite FVG exists
         m_active    = false;
         m_dir       = "";
         m_beApplied = false;
         m_addOns    = 0;
      }
      else if(action == "continue")
      {
         if(m_addOns < m_maxAddOns)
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
      m_active     = true;
      m_dir        = d;
      m_zoneBottom = zb;
      m_zoneTop    = zt;
      m_beApplied  = false;
      m_addOns     = 0;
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
         if(PositionGetInteger(POSITION_MAGIC) != 123456) continue;
         if(PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) return true;
         if(PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_SELL) return true;
      }
      return false;
   }

   //+------------------------------------------------------------------+
   //| Volume-weighted average entry of the series                      |
   //+------------------------------------------------------------------+
   double WeightedEntry(double &lots)
   {
      double sum = 0.0;
      double tot = 0.0;
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket <= 0) continue;
         if(PositionGetString(POSITION_SYMBOL) != m_symbol) continue;
         if(PositionGetInteger(POSITION_MAGIC) != 123456) continue;
         double vol = PositionGetDouble(POSITION_VOLUME);
         sum += PositionGetDouble(POSITION_PRICE_OPEN) * vol;
         tot += vol;
      }
      lots = tot;
      return (tot > 0.0) ? (sum / tot) : 0.0;
   }

   //+------------------------------------------------------------------+
   //| Aggregate break-even: move every series SL to WAvg + buffer      |
   //+------------------------------------------------------------------+
   void ApplyBreakEven(const double weightedEntry, const double atr5)
   {
      double digits = (double)SymbolInfoInteger(m_symbol, SYMBOL_DIGITS);
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket <= 0) continue;
         if(PositionGetString(POSITION_SYMBOL) != m_symbol) continue;
         if(PositionGetInteger(POSITION_MAGIC) != 123456) continue;
         long type = PositionGetInteger(POSITION_TYPE);
         double tp = PositionGetDouble(POSITION_TP);
         double be = 0.0;
         if(type == POSITION_TYPE_BUY)
            be = weightedEntry + atr5 * 0.05;
         else
            be = weightedEntry - atr5 * 0.05;
         be = NormalizeDouble(be, (int)digits);
         m_trade.PositionModify(ticket, be, tp);
         Print("[BoomManager] Aggregate break-even #", ticket, " -> ", be);
      }
   }

   //+------------------------------------------------------------------+
   //| Close every position of the series                               |
   //+------------------------------------------------------------------+
   void CloseSeries()
   {
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket <= 0) continue;
         if(PositionGetString(POSITION_SYMBOL) != m_symbol) continue;
         if(PositionGetInteger(POSITION_MAGIC) != 123456) continue;
         m_trade.PositionClose(ticket);
         Print("[BoomManager] Series closed #", ticket);
      }
   }

   //+------------------------------------------------------------------+
   //| Continuation decision (mirror PythonAI strategies/boom/decision)|
   //+------------------------------------------------------------------+
   string Decide(MqlRates &m5[], const string direction, const double rsi14,
                 const double ema9, const double ema21, const double ema50,
                 const double ema210, const double close)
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
         if(!mitigated && rsi14 >= 50.0 && close > ema9 && close > ema21
            && ema50 > ema210)
            return "continue";
         if(mitigated && rsi14 < 50.0 && close < ema9)
            return "retreat";
      }
      else
      {
         if(!mitigated && rsi14 <= 50.0 && close < ema9 && close < ema21
            && ema50 < ema210)
            return "continue";
         if(mitigated && rsi14 > 50.0 && close > ema9)
            return "retreat";
      }
      return "wait";
   }

   //+------------------------------------------------------------------+
   //| Act on a decision: add-on (same direction, when m_active) or     |
   //| reversal (opposite direction, when series was closed).           |
   //+------------------------------------------------------------------+
   bool AddOnOrReverse()
   {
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

   double EmaValue(MqlRates &rates[], const int period)
   {
      int n = ArraySize(rates);
      int count = n - 1;
      if(count < 1)
         return 0.0;
      double c[];
      ArrayResize(c, count);
      for(int k = 0; k < count; k++)
         c[k] = rates[n - 1 - k].close;
      if(count < period)
         return c[count - 1];
      double alpha = 2.0 / (period + 1.0);
      double emaVal = 0.0;
      for(int k = 0; k < period; k++)
         emaVal += c[k];
      emaVal /= period;
      for(int k = period; k < count; k++)
         emaVal = alpha * c[k] + (1.0 - alpha) * emaVal;
      return emaVal;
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