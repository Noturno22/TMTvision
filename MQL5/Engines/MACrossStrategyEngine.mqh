//+------------------------------------------------------------------+
//|                                      MACrossStrategyEngine.mqh   |
//|                     Engine - Moving Average Cross (standalone)   |
//+------------------------------------------------------------------+
// Standalone MA strategy: SMA fast/slow cross + optional touch filter.
// Can run independently (own entries) and/or feed BOOM confluence.
//+------------------------------------------------------------------+
#property strict
#ifndef MACROSS_STRATEGY_ENGINE_MQH
#define MACROSS_STRATEGY_ENGINE_MQH

#include "..\Core\Types\Types.mqh"
#include "..\Core\Interfaces\IEntryStrategy.mqh"
#include "..\Core\Interfaces\IMarketDataProvider.mqh"

class CMACrossStrategyEngine : public IEntryStrategy
{
private:
   IMarketDataProvider *m_market;
   ENUM_TIMEFRAMES      m_tf;
   int                  m_fast;
   int                  m_slow;
   int                  m_touchPeriod;   // 0 = disabled
   int                  m_lookback;
   double               m_minRR;
   double               m_slAtrMult;
   bool                 m_enabled;

   double Sma(MqlRates &r[], int period, int shift)
   {
      int n = ArraySize(r);
      int m = MathMin(period, n - shift);
      if(m < period || m <= 0) return 0.0;
      double sum = 0.0;
      for(int k = shift; k < shift + m; k++) sum += r[k].close;
      return sum / m;
   }

   double Atr(MqlRates &r[], int period, int shift)
   {
      int n = ArraySize(r);
      if(n - shift < period + 1) return 0.0;
      double atr = r[n - 1].high - r[n - 1].low;
      for(int i = n - 2; i >= shift; i--)
      {
         double hl = r[i].high - r[i].low;
         double hc = MathAbs(r[i].high - r[i + 1].close);
         double lc = MathAbs(r[i].low  - r[i + 1].close);
         double tr = MathMax(hl, MathMax(hc, lc));
         atr = atr + (tr - atr) / (double)period;
      }
      return atr;
   }

   bool CrossUp(MqlRates &r[])
   {
      double f1=Sma(r,m_fast,1), f2=Sma(r,m_fast,2), s1=Sma(r,m_slow,1), s2=Sma(r,m_slow,2);
      if(f1==0||f2==0||s1==0||s2==0) return false;
      return (f2 <= s2 && f1 > s1);
   }

   bool CrossDown(MqlRates &r[])
   {
      double f1=Sma(r,m_fast,1), f2=Sma(r,m_fast,2), s1=Sma(r,m_slow,1), s2=Sma(r,m_slow,2);
      if(f1==0||f2==0||s1==0||s2==0) return false;
      return (f2 >= s2 && f1 < s1);
   }

   bool TouchOk(MqlRates &r[], const string dir)
   {
      if(m_touchPeriod <= 0) return true;
      for(int s=1; s<=m_lookback && s < ArraySize(r); s++)
      {
         double ma = Sma(r, m_touchPeriod, s);
         if(ma <= 0) continue;
         if(r[s].low <= ma && r[s].high >= ma)
         {
            if(dir == "long")  return (r[s].close >= ma);
            if(dir == "short") return (r[s].close <= ma);
         }
      }
      return false;
   }

public:
   CMACrossStrategyEngine(IMarketDataProvider *market)
   {
      m_market = market;
      m_tf = PERIOD_M15;
      m_fast = 9; m_slow = 21; m_touchPeriod = 50; m_lookback = 5;
      m_minRR = 1.5; m_slAtrMult = 1.0; m_enabled = false;
   }

   void SetParameters(ENUM_TIMEFRAMES tf, int fast, int slow, int touchPeriod,
                      int lookback, double minRR, double slAtrMult, bool enabled)
   {
      m_tf = tf;
      m_fast = MathMax(1, fast);
      m_slow = MathMax(m_fast + 1, slow);
      m_touchPeriod = MathMax(0, touchPeriod);
      m_lookback = MathMax(1, lookback);
      m_minRR = MathMax(0.5, minRR);
      m_slAtrMult = MathMax(0.1, slAtrMult);
      m_enabled = enabled;
   }

   bool IsEnabled() const { return m_enabled; }
   void SetEnabled(const bool enabled) { m_enabled = enabled; }

   // Confluence helper: +1 bull cross, -1 bear cross, 0 none (respects touch filter)
   int DirectionSignal()
   {
      if(!m_enabled) return 0;
      MqlRates r[]; if(!m_market.GetRates(m_tf, r, 300)) return 0;
      if(ArraySize(r) < m_slow + 5) return 0;
      if(CrossUp(r) && TouchOk(r,"long")) return 1;
      if(CrossDown(r) && TouchOk(r,"short")) return -1;
      return 0;
   }

   string LastReason() const
   {
      return StringFormat("MA_CROSS SMA%d/%d tf=%s", m_fast, m_slow, EnumToString(m_tf));
   }

   TradeSignal Evaluate() override
   {
      TradeSignal signal; signal.type=SIGNAL_NONE; signal.entryPrice=0; signal.stopLoss=0;
      signal.takeProfit=0; signal.rrRatio=0; signal.highProb=false; signal.confidence=0; signal.reason="";
      if(!m_enabled) return signal;

      MqlRates r[]; if(!m_market.GetRates(m_tf, r, 300)) return signal;
      if(ArraySize(r) < m_slow + 5) return signal;
      double atr = Atr(r, 14, 1); if(atr <= 0) return signal;

      string dir = "";
      if(CrossUp(r) && TouchOk(r,"long")) dir = "long";
      else if(CrossDown(r) && TouchOk(r,"short")) dir = "short";
      else return signal;

      double entry = (dir=="long") ? m_market.Ask() : m_market.Bid();
      double slDist = MathMax(atr * m_slAtrMult, MathAbs(entry - ((dir=="long")?r[1].low:r[1].high)) + atr*0.2);
      double sl = (dir=="long") ? (entry - slDist) : (entry + slDist);
      double tp = (dir=="long") ? (entry + slDist*m_minRR) : (entry - slDist*m_minRR);

      signal.type = (dir=="long") ? SIGNAL_BUY : SIGNAL_SELL;
      signal.entryPrice = entry; signal.stopLoss = sl; signal.takeProfit = tp;
      signal.rrRatio = m_minRR;
      signal.confidence = signal.highProb ? 4 : 3;
      signal.reason = StringFormat("MA_CROSS %s SMA%d/%d tf=%s RR %.2f",
                        (dir=="long")?"LONG":"SHORT", m_fast, m_slow, EnumToString(m_tf), m_minRR);
      return signal;
   }
};

#endif
