//+------------------------------------------------------------------+
//|                                            OrderBlock.mqh        |
//|                  Indicator — Order Block Zone (M15)               |
//+------------------------------------------------------------------+
// Mirrors PythonAI/strategies/boom/confluence.py ob_retracement() with
// structure._pivots: finds the last bull/bear impulse order block from
// M15 pivots and returns the zone (obLo..obHi) the decision bar must be
// retracing into. The engine fires the OB confluence signal when the
// decision-bar close sits inside [obLo, obHi].
// Input rates are in series order (index 0 = newest).
// Stateless: every call re-scans, so it cross-checks the Python
// replicator exactly.
//+------------------------------------------------------------------+

#ifndef ORDER_BLOCK_MQH
#define ORDER_BLOCK_MQH

#property strict

#define ORDER_BLOCK_PIVOT_LEFT  2
#define ORDER_BLOCK_PIVOT_RIGHT 2
#define ORDER_BLOCK_LOOKBACK    12     // closed M15 bars scanned (12 ~ 3h)

//+------------------------------------------------------------------+
//| Class: COrderBlock                                               |
//+------------------------------------------------------------------+
class COrderBlock
{
private:
   int m_pivotLeft;
   int m_pivotRight;
   int m_lookback;

   // Reverses the newest `count` closed bars into chronological order.
   bool Chronological(const MqlRates &rates[], const int total,
                      const int count, MqlRates &out[]) const;

public:
   //+------------------------------------------------------------------+
   //| Constructor                                                      |
   //+------------------------------------------------------------------+
   COrderBlock(void) : m_pivotLeft(ORDER_BLOCK_PIVOT_LEFT),
                       m_pivotRight(ORDER_BLOCK_PIVOT_RIGHT),
                       m_lookback(ORDER_BLOCK_LOOKBACK) {}

   //+------------------------------------------------------------------+
   //| Last impulse OB zone. dir: 1 = bull, -1 = bear, 0 = none.        |
   //+------------------------------------------------------------------+
   bool Zone(const MqlRates &rates[], const int total,
             double &obLo, double &obHi, int &dir) const;
};

//+------------------------------------------------------------------+
//| Reverse the newest `count` bars into chronological order.        |
//| Index 0 is the bar whose open <= decision close (mirror of Python |
//| `m15.loc[m15.index <= close_t].iloc[-12:]` which includes the     |
//| currently-forming M15 bar).                                      |
//+------------------------------------------------------------------+
bool COrderBlock::Chronological(const MqlRates &rates[], const int total,
                                const int count, MqlRates &out[]) const
{
   int n = MathMin(count, total);
   if(n < 6)
      return false;
   ArrayResize(out, n);
   for(int i = 0; i < n; i++)
      out[i] = rates[(n - 1) - i];   // rates[0] (newest) -> out[n-1]
   return true;
}

//+------------------------------------------------------------------+
//| Order block zone of the last bull/bear impulse                    |
//+------------------------------------------------------------------+
bool COrderBlock::Zone(const MqlRates &rates[], const int total,
                       double &obLo, double &obHi, int &dir) const
{
   obLo = 0.0; obHi = 0.0; dir = 0;

   MqlRates bars[];
   if(!Chronological(rates, total, m_lookback, bars))
      return false;

   int n = ArraySize(bars);

   //--- pivots over the tail (mirror _pivots)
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

   double lastClose = bars[n - 1].close;

   //--- bull impulse: last pivot low with price holding above it
   if(ArraySize(pivotLoPos) > 0 && lastClose > pivotLoLevel[ArraySize(pivotLoLevel) - 1])
   {
      int base = pivotLoPos[ArraySize(pivotLoPos) - 1];
      int aLo = MathMax(0, base - 1);
      int aHi = MathMin(n - 1, base + 1);
      obLo = DBL_MAX;
      obHi = DBL_MIN;
      for(int b = aLo; b <= aHi; b++)
      {
         obLo = MathMin(obLo, bars[b].low);
         obHi = MathMax(obHi, bars[b].high);
      }
      dir = 1;   // bull
      return true;
   }
   //--- bear impulse: last pivot high with price held below it
   if(ArraySize(pivotHiPos) > 0 && lastClose < pivotHiLevel[ArraySize(pivotHiLevel) - 1])
   {
      int base = pivotHiPos[ArraySize(pivotHiPos) - 1];
      int aLo = MathMax(0, base - 1);
      int aHi = MathMin(n - 1, base + 1);
      obLo = DBL_MAX;
      obHi = DBL_MIN;
      for(int b = aLo; b <= aHi; b++)
      {
         obLo = MathMin(obLo, bars[b].low);
         obHi = MathMax(obHi, bars[b].high);
      }
      dir = -1;   // bear
      return true;
   }
   return false;
}

#endif   // ORDER_BLOCK_MQH