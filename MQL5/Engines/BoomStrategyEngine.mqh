//+------------------------------------------------------------------+
//|                                       BoomStrategyEngine.mqh      |
//|                Engine — BOOM Pre-Boom Entry Strategy               |
//+------------------------------------------------------------------+
// Port of PythonAI/strategies/boom/* (XAUUSD). Entry during the
// pre-boom window (bar close 1-5 min before a CLOCK.md mark):
//   L1 CLOCK   -> pre-boom gate (IsPreBoomWindow from BoomClock)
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
#include "..\Filters\BoomClock.mqh"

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
   int      m_boomWindowMin;     // pre-boom window (min), default 5
   int      m_boomHoldbackMin;   // holdback (min), default 1
   int      m_maxZoneAgeBars;    // default 48 (M15)
   double   m_slBufferATR;       // default 0.25 (x ATR5)

   int      m_marks[BOOM_MARKS_COUNT];

   // Last produced setup, consumed by CBoomManager
   string   m_lastDir;
   double   m_lastZoneBottom;
   double   m_lastZoneTop;

public:
   //+------------------------------------------------------------------+
   //| Constructor                                                      |
   //+------------------------------------------------------------------+
   CBoomStrategyEngine(IMarketDataProvider *market)
   {
      m_market           = market;
      m_minRR            = 1.5;
      m_boomWindowMin    = 5;
      m_boomHoldbackMin  = 1;
      m_maxZoneAgeBars   = 48;
      m_slBufferATR      = 0.25;
      m_lastDir          = "";
      m_lastZoneBottom   = 0.0;
      m_lastZoneTop      = 0.0;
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
   void SetParameters(double minRR, int boomWindowMin, int boomHoldbackMin,
                      int maxZoneAgeBars, double slBufferATR)
   {
      m_minRR            = minRR;
      m_boomWindowMin    = boomWindowMin;
      m_boomHoldbackMin  = boomHoldbackMin;
      m_maxZoneAgeBars   = maxZoneAgeBars;
      m_slBufferATR      = slBufferATR;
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
      EvaluateInternal(true, "", signal);
      return signal;
   }

   //+------------------------------------------------------------------+
   //| Recurring evaluation for add-ons / reversals (no pre-boom gate). |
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
   //| Shared evaluation logic (L2-L4 identical to AURUM)               |
   //+------------------------------------------------------------------+
   bool EvaluateInternal(const bool requirePreBoom, const string forceDirection,
                         TradeSignal &signal)
   {
      //--- L1 CLOCK: the closed M5 bar must end in the pre-boom window
      datetime decisionClose = m_market.BarOpen(PERIOD_M5);
      if(decisionClose <= 0)
         return false;
      if(requirePreBoom)
      {
         if(!IsPreBoomWindow(decisionClose, m_boomWindowMin, m_boomHoldbackMin, m_marks))
            return false;
      }

      datetime decisionOpen = decisionClose - AURUM_M5_SECONDS;

      //--- Rates (series order, index 0 = newest/forming pane)
      MqlRates h1[];
      if(!m_market.GetRates(PERIOD_H1, h1, 200))
         return false;

      MqlRates m15[];
      if(!m_market.GetRates(PERIOD_M15, m15, 150))
         return false;

      MqlRates m5[];
      if(!m_market.GetRates(PERIOD_M5, m5, 80))
         return false;

      //--- L2 H1 bias (merged as-of decision bar open)
      int h1Shift = LastClosedH1Shift(h1, decisionOpen);
      if(h1Shift < 0)
         return false;

      string dir = BiasDirection(h1, h1Shift);
      if(dir == "neutral")
         return false;

      if(forceDirection != "")
      {
         if(forceDirection == "long" && dir != "bull")
            return false;
         if(forceDirection == "short" && dir != "bear")
            return false;
      }

      //--- L3 M15 FVG zones
      AurumZone zones[];
      int zoneCount = BuildFVGs(m15, zones);

      double prevClose = m5[2].close;

      AurumZone zone;
      bool hasZone = ChooseZone(zones, zoneCount, dir, prevClose, decisionClose, zone);
      if(!hasZone)
         return false;

      //--- L4 M5 confirmation on decision bar (shift 1)
      double atr5 = AtrValue(m5, 5, 1);
      if(atr5 <= 0.0)
         return false;

      if(!MomentumOk(m5))
         return false;

      if(!ZoneTouch(m5, zone))
         return false;

      string candDir = (dir == "bull") ? "long" : "short";
      if(!(IsPin(m5[1], candDir) || IsEngulfing(m5[1], m5[2], candDir)))
         return false;

      //--- Order model
      double swings[]; ArrayResize(swings, 48);
      int nsw = TargetSwings(m15, decisionClose, dir, swings);

      double entry = m5[1].close;

      AurumExit ex = BuildExit(candDir, entry, zone, atr5, swings, nsw);
      if(!ex.accept)
         return false;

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
      signal.reason     = StringFormat(
         "BOOM %s @%s H1 %s M15 FVG M5 confirm RR %.2f",
         (candDir == "long") ? "LONG" : "SHORT",
         TimeToString(decisionClose, TIME_MINUTES),
         dir,
         rrLive);

      m_lastDir          = candDir;
      m_lastZoneBottom   = zone.bottom;
      m_lastZoneTop      = zone.top;

      return true;
   }

   //+------------------------------------------------------------------+
   //| Newest fully closed H1 bar with close time <= decision open     |
   //+------------------------------------------------------------------+
   int LastClosedH1Shift(MqlRates &h1[], datetime decisionOpen)
   {
      int n = ArraySize(h1);
      for(int s = 1; s < n; s++)
      {
         if(h1[s].time + AURUM_H1_SECONDS <= decisionOpen)
            return s;
      }
      return -1;
   }

   //+------------------------------------------------------------------+
   //| H1 bias direction as-of a given bar (mirror bias.py)            |
   //+------------------------------------------------------------------+
   string BiasDirection(MqlRates &h1[], int targetShift)
   {
      int n = ArraySize(h1);

      //--- EMA20 / EMA50 (span, adjust=False) over the copied window
      double alpha20 = 2.0 / (20.0 + 1.0);
      double alpha50 = 2.0 / (50.0 + 1.0);

      double e20 = h1[n - 1].close;
      double e50 = h1[n - 1].close;
      for(int s = n - 2; s >= targetShift; s--)
      {
         e20 = alpha20 * h1[s].close + (1.0 - alpha20) * e20;
         e50 = alpha50 * h1[s].close + (1.0 - alpha50) * e50;
      }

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

      double d     = e20 - e50;
      double close = h1[targetShift].close;

      if(MathAbs(d) < AURUM_BIAS_DEAD_ZONE * atrVal)
         return "neutral";
      if(MathAbs(close - e20) < AURUM_PRICE_DEAD_ZONE * atrVal)
         return "neutral";

      if(d > 0.0) return "bull";
      if(d < 0.0) return "bear";
      return "neutral";
   }

   //+------------------------------------------------------------------+
   //| Build M15 FVG zones over recent bars (mirror structure.py)      |
   //+------------------------------------------------------------------+
   int BuildFVGs(MqlRates &m15[], AurumZone &zones[])
   {
      ArrayResize(zones, 0);
      int n = ArraySize(m15);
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
            zones[cnt - 1].created   = m15[s].time + AURUM_M15_SECONDS;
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
            zones[cnt - 1].created   = m15[s].time + AURUM_M15_SECONDS;
         }
      }
      return cnt;
   }

   //+------------------------------------------------------------------+
   //| Choose nearest valid zone for the direction (mirror structure)  |
   //+------------------------------------------------------------------+
   bool ChooseZone(AurumZone &zones[], int zoneCount, string direction,
                   double prevClose, datetime now, AurumZone &out)
   {
      double span = (double)AURUM_M15_SECONDS * m_maxZoneAgeBars;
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
   int TargetSwings(MqlRates &m15[], datetime now, string direction, double &swings[])
   {
      int n = ArraySize(m15);
      int cnt = 0;
      datetime minTime = now - (datetime)(AURUM_M15_SECONDS * AURUM_TARGET_LOOKBACK_M15);

      for(int s = 1; s < n; s++)
      {
         if(m15[s].time + AURUM_M15_SECONDS > now)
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
};
