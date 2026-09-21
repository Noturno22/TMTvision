//+------------------------------------------------------------------+
//|                                          SweepDetector.mqh       |
//|                     Indicator — Liquidity Sweep Detector (M5)     |
//+------------------------------------------------------------------+
// Mirrors PythonAI/strategies/boom/confluence.py sweep_recent() with
// structure._pivots / find_sweeps(): detects a fresh liquidity sweep on
// the M5 tail whose *event* (not the pivot) happened within the last
// lookback minutes.
// Input rates are in series order (index 0 = newest, 1 = newest closed),
// like the arrays the engines load via IMarketDataProvider.GetRates.
// Stateless: every call re-scans the tail, so it cross-checks the Python
// replicator exactly (no cached state to drift).
//+------------------------------------------------------------------+

#ifndef SWEEP_DETECTOR_MQH
#define SWEEP_DETECTOR_MQH

#property strict

#define SWEEP_PIVOT_LEFT      2
#define SWEEP_PIVOT_RIGHT     2
#define SWEEP_DETECT_BARS     40   // tail bars scanned for pivots + sweep

//+------------------------------------------------------------------+
//| Class: CSweepDetector                                            |
//+------------------------------------------------------------------+
class CSweepDetector
{
private:
   int m_pivotLeft;
   int m_pivotRight;
   int m_detectBars;

   // Reverses the newest `count` closed bars (series shift 1..count) into
   // chronological order, oldest at index 0 (parity with pandas frames).
   bool Chronological(const MqlRates &rates[], const int total,
                      const int count, MqlRates &out[]) const;

public:
   //+------------------------------------------------------------------+
   //| Constructor                                                      |
   //+------------------------------------------------------------------+
   CSweepDetector(void) : m_pivotLeft(SWEEP_PIVOT_LEFT),
                          m_pivotRight(SWEEP_PIVOT_RIGHT),
                          m_detectBars(SWEEP_DETECT_BARS) {}

   //+------------------------------------------------------------------+
   //| True when a sweep event occurred within [now - lookback, now].   |
   //| `now` is the decision-bar close time (mirror of engine close_t). |
   //+------------------------------------------------------------------+
   bool SweepRecent(const MqlRates &rates[], const int total,
                    const datetime now, const int lookbackMinutes) const;
};

//+------------------------------------------------------------------+
//| Reverse the newest closed bars into chronological order           |
//+------------------------------------------------------------------+
bool CSweepDetector::Chronological(const MqlRates &rates[], const int total,
                                   const int count, MqlRates &out[]) const
{
   int n = MathMin(count, total - 1);
   if(n < 6)
      return false;
   ArrayResize(out, n);
   for(int i = 0; i < n; i++)
      out[i] = rates[1 + (n - 1 - i)];   // rates[1] (newest closed) -> out[n-1]
   return true;
}

//+------------------------------------------------------------------+
//| Liquidity sweep within the lookback window                        |
//+------------------------------------------------------------------+
bool CSweepDetector::SweepRecent(const MqlRates &rates[], const int total,
                                 const datetime now, const int lookbackMinutes) const
{
   MqlRates bars[];
   if(!Chronological(rates, total, m_detectBars, bars))
      return false;

   int n = ArraySize(bars);
   datetime windowStart = now - (datetime)(lookbackMinutes * 60);

   //--- candidate pivots (mirror _pivots: 2-2 windows, strict neighbors)
   int    pivotHiPos[], pivotLoPos[];
   double pivotHiLevel[], pivotLoLevel[];
   for(int i = m_pivotLeft; i < n - m_pivotRight; i++)
   {
      bool hi = (bars[i].high >= bars[i - 2].high && bars[i].high >= bars[i - 1].high
              && bars[i].high >= bars[i + 1].high && bars[i].high >= bars[i + 2].high
              && bars[i - 1].high < bars[i].high && bars[i + 1].high < bars[i].high);
      if(hi)
      {
         int c = ArraySize(pivotHiPos);
         ArrayResize(pivotHiPos, c + 1);
         ArrayResize(pivotHiLevel, c + 1);
         pivotHiPos[c]   = i;
         pivotHiLevel[c] = bars[i].high;
      }
      bool lo = (bars[i].low <= bars[i - 2].low && bars[i].low <= bars[i - 1].low
              && bars[i].low <= bars[i + 1].low && bars[i].low <= bars[i + 2].low
              && bars[i - 1].low > bars[i].low && bars[i + 1].low > bars[i].low);
      if(lo)
      {
         int c = ArraySize(pivotLoPos);
         ArrayResize(pivotLoPos, c + 1);
         ArrayResize(pivotLoLevel, c + 1);
         pivotLoPos[c]   = i;
         pivotLoLevel[c] = bars[i].low;
      }
   }

   int minPos = n - m_detectBars;
   if(minPos < 0) minPos = 0;

   //--- high pivot swept downward (offset low wick) -> buy-side cleaned -> long fuel
   for(int p = 0; p < ArraySize(pivotHiPos); p++)
   {
      int pos = pivotHiPos[p];
      if(pos < minPos)
         continue;
      double level = pivotHiLevel[p];
      for(int j = pos + 1; j < n; j++)
      {
         if(bars[j].high > level && bars[j].close < level)
         {
            datetime evt = bars[j].time;
            if(evt >= windowStart && evt <= now)
               return true;
            break;
         }
      }
   }
   //--- low pivot swept upward -> sell-side cleaned -> short fuel
   for(int p = 0; p < ArraySize(pivotLoPos); p++)
   {
      int pos = pivotLoPos[p];
      if(pos < minPos)
         continue;
      double level = pivotLoLevel[p];
      for(int j = pos + 1; j < n; j++)
      {
         if(bars[j].low < level && bars[j].close > level)
         {
            datetime evt = bars[j].time;
            if(evt >= windowStart && evt <= now)
               return true;
            break;
         }
      }
   }
   return false;
}

#endif   // SWEEP_DETECTOR_MQH