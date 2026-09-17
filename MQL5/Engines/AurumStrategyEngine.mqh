//+------------------------------------------------------------------+
//|                                        AurumStrategyEngine.mqh   |
//|                     Engine — AURUM Multi-Layer Entry Strategy     |
//+------------------------------------------------------------------+
// Port of PythonAI/strategies/aurum/* (XAUUSD day trading).
// Four layers, unanimity rule: every layer must agree or no trade.
//   L1 CLOCK   -> only evaluate the M5 bar that closes on a mark
//   L2 H1 bias -> EMA20/50 + ATR dead-zones -> bull/bear/neutral
//   L3 M15 SMC -> FVG zone selection (age, distance to prev close)
//   L4 M5 rev  -> momentum absorption + pin/engulf inside zone
// Order: structural SL (zone edge + ATR buffer), TP at liquidity,
// RR >= 1.5. Serves only as IEntryStrategy producer (no execution).
//+------------------------------------------------------------------+

#property strict

#include "..\Core\Types\Types.mqh"
#include "..\Core\Interfaces\IEntryStrategy.mqh"
#include "..\Core\Interfaces\IMarketDataProvider.mqh"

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

//+------------------------------------------------------------------+
//| Class: CAurumStrategyEngine                                      |
//+------------------------------------------------------------------+
class CAurumStrategyEngine : public IEntryStrategy
{
private:
   IMarketDataProvider *m_market;

   double   m_minRR;             // default 1.5
   int      m_clockTolerance;    // minutes, default 0
   int      m_maxZoneAgeBars;    // default 48 (M15)
   double   m_slBufferATR;       // default 0.25 (x ATR5)

   datetime m_lastM5BarTime;

   int      m_marks[AURUM_MARKS_COUNT];

public:
   //+------------------------------------------------------------------+
   //| Constructor                                                      |
   //+------------------------------------------------------------------+
   CAurumStrategyEngine(IMarketDataProvider *market)
   {
      m_market         = market;
      m_minRR          = 1.5;
      m_clockTolerance = 0;
      m_maxZoneAgeBars = 48;
      m_slBufferATR    = 0.25;
      m_lastM5BarTime  = 0;

      int marks[AURUM_MARKS_COUNT] =
      {
         0*60+30, 1*60+15, 2*60+0,  2*60+45, 3*60+30, 4*60+15, 5*60+0,  5*60+45,
         6*60+30, 7*60+15, 8*60+0,  8*60+45, 9*60+30, 10*60+15,11*60+0,  11*60+45,
         12*60+30,13*60+15,14*60+0, 14*60+45,15*60+30,16*60+15,17*60+0,  17*60+45,
         18*60+30,19*60+15,20*60+0, 20*60+45,21*60+30,22*60+15,23*60+0,  23*60+45
      };
      for(int i = 0; i < AURUM_MARKS_COUNT; i++)
         m_marks[i] = marks[i];
   }

   //+------------------------------------------------------------------+
   //| Destructor                                                       |
   //+------------------------------------------------------------------+
   ~CAurumStrategyEngine() {}

   //+------------------------------------------------------------------+
   //| Set AURUM parameters                                             |
   //+------------------------------------------------------------------+
   void SetParameters(double minRR, int clockToleranceMinutes, int maxZoneAgeBars, double slBufferATR)
   {
      m_minRR          = minRR;
      m_clockTolerance = clockToleranceMinutes;
      m_maxZoneAgeBars = maxZoneAgeBars;
      m_slBufferATR    = slBufferATR;
   }

   //+------------------------------------------------------------------+
   //| IEntryStrategy: Evaluate AURUM and return a signal              |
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

      //--- Only once per closed M5 bar
      datetime m5Open = m_market.BarOpen(PERIOD_M5);
      if(m5Open <= 0)
         return signal;
      if(m5Open == m_lastM5BarTime)
         return signal;
      m_lastM5BarTime = m5Open;

      //--- L1 CLOCK: decision bar is the M5 bar that CLOSED at the mark
      datetime decisionClose = m5Open;            // closed bar ends exactly here
      if(!IsClockBeat(decisionClose, m_clockTolerance))
         return signal;

      datetime decisionOpen = m5Open - AURUM_M5_SECONDS;

      //--- Rates (series order, index 0 = newest/forming pane)
      MqlRates h1[];
      if(!m_market.GetRates(PERIOD_H1, h1, 200))
         return signal;

      MqlRates m15[];
      if(!m_market.GetRates(PERIOD_M15, m15, 150))
         return signal;

      MqlRates m5[];
      if(!m_market.GetRates(PERIOD_M5, m5, 80))
         return signal;

      //--- L2 H1 bias (merged as-of decision bar open)
      int h1Shift = LastClosedH1Shift(h1, decisionOpen);
      if(h1Shift < 0)
         return signal;

      string dir = BiasDirection(h1, h1Shift);
      if(dir == "neutral")
         return signal;

      //--- L3 M15 FVG zones
      AurumZone zones[];
      int zoneCount = BuildFVGs(m15, zones);

      double prevClose = m5[2].close;               // bar i-1 close

      AurumZone zone;
      bool hasZone = ChooseZone(zones, zoneCount, dir, prevClose, decisionClose, zone);
      if(!hasZone)
         return signal;

      //--- L4 M5 confirmation on decision bar (shift 1)
      double atr5 = AtrValue(m5, 5, 1);
      if(atr5 <= 0.0)
         return signal;

      if(!MomentumOk(m5))
         return signal;

      if(!ZoneTouch(m5, zone))
         return signal;

      string candDir = (dir == "bull") ? "long" : "short";
      if(!(IsPin(m5[1], candDir) || IsEngulfing(m5[1], m5[2], candDir)))
         return signal;

      //--- Order model
      double swings[]; ArrayResize(swings, 48);
      int nsw = TargetSwings(m15, decisionClose, dir, swings);

      double entry = m5[1].close;                    // price at mark

      AurumExit ex = BuildExit(candDir, entry, zone, atr5, swings, nsw);
      if(!ex.accept)
         return signal;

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
         "AURUM %s @%s H1 %s M15 FVG M5 confirm RR %.2f",
         (candDir == "long") ? "LONG" : "SHORT",
         TimeToString(decisionClose, TIME_MINUTES),
         dir,
         rrLive);

      return signal;
   }

private:
   //+------------------------------------------------------------------+
   //| CLOCK layer: is t within tolerance of a CLOCK.md mark?          |
   //+------------------------------------------------------------------+
   bool IsClockBeat(datetime t, int toleranceMinutes)
   {
      MqlDateTime dt;
      TimeToStruct(t, dt);
      int cur = dt.hour * 60 + dt.min;
      for(int i = 0; i < AURUM_MARKS_COUNT; i++)
      {
         int dist = MathAbs(cur - m_marks[i]);
         int wrap = 1440 - dist;
         if(wrap < dist)
            dist = wrap;
         if(dist <= toleranceMinutes)
            return true;
      }
      return false;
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