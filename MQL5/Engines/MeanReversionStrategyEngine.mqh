//+------------------------------------------------------------------+
//|                                MeanReversionStrategyEngine.mqh   |
//|                     Engine - Mean Reversion (standalone)         |
//+------------------------------------------------------------------+
// Reversao a media: entra contra o extremo quando o preco esta
// esticado da SMA (>= devAtrMult x ATR) e o RSI confirma exaustao.
// Alvo = retorno a media; SL atras do extremo recente + buffer ATR.
//+------------------------------------------------------------------+
#property strict
#ifndef MEAN_REVERSION_STRATEGY_ENGINE_MQH
#define MEAN_REVERSION_STRATEGY_ENGINE_MQH

#include "..\Core\Types\Types.mqh"
#include "..\Core\Interfaces\IEntryStrategy.mqh"
#include "..\Core\Interfaces\IMarketDataProvider.mqh"

class CMeanReversionStrategyEngine : public IEntryStrategy
{
private:
   IMarketDataProvider *m_market;
   ENUM_TIMEFRAMES      m_tf;
   int                  m_period;
   int                  m_lookback;
   double               m_devAtrMult;
   int                  m_rsiPeriod;
   double               m_osLevel;
   double               m_obLevel;
   double               m_slAtrMult;
   double               m_minRR;
   bool                 m_enabled;
   double               m_lastStretch;
   int                  m_lastRsi;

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

   // Wilder RSI, closes ending at `shift` (mirror BoomManager.Rsi14Value).
   double Rsi(MqlRates &r[], int period, int shift)
   {
      int n = ArraySize(r);
      int count = n - shift;
      if(count < period + 1) return 50.0;
      double c[];
      ArrayResize(c, count);
      for(int k = 0; k < count; k++)
         c[k] = r[n - 1 - k].close;      // k=0 oldest ... count-1 newest
      double avgGain = 0.0, avgLoss = 0.0;
      for(int i = 1; i <= period; i++)
      {
         double d = c[i] - c[i - 1];
         if(d > 0) avgGain += d; else avgLoss -= d;
      }
      avgGain /= (double)period;
      avgLoss /= (double)period;
      for(int i = period + 1; i < count; i++)
      {
         double d = c[i] - c[i - 1];
         double g = (d > 0) ? d : 0.0;
         double l = (d < 0) ? -d : 0.0;
         avgGain = (avgGain * (period - 1) + g) / (double)period;
         avgLoss = (avgLoss * (period - 1) + l) / (double)period;
      }
      if(avgLoss == 0.0) return 100.0;
      return 100.0 - 100.0 / (1.0 + avgGain / avgLoss);
   }

public:
   CMeanReversionStrategyEngine(IMarketDataProvider *market)
   {
      m_market     = market;
      m_tf         = PERIOD_M5;
      m_period     = 50;
      m_lookback   = 20;
      m_devAtrMult = 2.0;
      m_rsiPeriod  = 14;
      m_osLevel    = 30.0;
      m_obLevel    = 70.0;
      m_slAtrMult  = 1.0;
      m_minRR      = 1.2;
      m_enabled    = false;
      m_lastStretch = 0.0;
      m_lastRsi    = 50;
   }

   void SetParameters(ENUM_TIMEFRAMES tf, int period, int lookback, double devAtrMult,
                      int rsiPeriod, double osLevel, double obLevel,
                      double slAtrMult, double minRR, bool enabled)
   {
      m_tf         = tf;
      m_period     = MathMax(5, period);
      m_lookback   = MathMax(2, lookback);
      m_devAtrMult = MathMax(0.1, devAtrMult);
      m_rsiPeriod  = MathMax(2, rsiPeriod);
      m_osLevel    = MathMax(1.0, MathMin(49.0, osLevel));
      m_obLevel    = MathMax(51.0, MathMin(99.0, obLevel));
      m_slAtrMult  = MathMax(0.1, slAtrMult);
      m_minRR      = MathMax(1.0, minRR);
      m_enabled    = enabled;
   }

   bool   IsEnabled()    const { return m_enabled; }
   void   SetEnabled(const bool enabled) { m_enabled = enabled; }
   double LastStretch()  const { return m_lastStretch; }
   int    LastRsi()      const { return m_lastRsi; }

   TradeSignal Evaluate() override
   {
      TradeSignal s;
      s.type = SIGNAL_NONE; s.entryPrice = 0.0; s.stopLoss = 0.0;
      s.takeProfit = 0.0; s.rrRatio = 0.0; s.highProb = false;
      s.confidence = 0; s.reason = "";
      if(!m_enabled) return s;

      MqlRates r[];
      if(!m_market.GetRates(m_tf, r, 400)) return s;
      if(ArraySize(r) < MathMax(m_period, m_rsiPeriod + 2) + 2) return s;

      double atr = Atr(r, 14, 1);
      if(atr <= 0.0) return s;
      double sma = Sma(r, m_period, 1);
      if(sma <= 0.0) return s;

      double close = r[1].close;
      double dev = close - sma;
      double stretch = MathAbs(dev) / atr;
      m_lastStretch = stretch;
      if(stretch < m_devAtrMult) return s;

      double rsi = Rsi(r, m_rsiPeriod, 1);
      m_lastRsi = (int)rsi;

      bool longSetup  = (dev < 0.0 && rsi <= m_osLevel && r[1].close > r[1].open);
      bool shortSetup = (dev > 0.0 && rsi >= m_obLevel && r[1].close < r[1].open);
      if(!longSetup && !shortSetup) return s;

      double extreme = longSetup ? r[1].low : r[1].high;
      for(int k = 2; k <= m_lookback && k < ArraySize(r); k++)
      {
         if(longSetup) extreme = MathMin(extreme, r[k].low);
         else          extreme = MathMax(extreme, r[k].high);
      }

      double buffer = atr * m_slAtrMult;
      double entry = longSetup ? m_market.Ask() : m_market.Bid();
      double sl = longSetup ? (extreme - buffer) : (extreme + buffer);
      double risk = longSetup ? (entry - sl) : (sl - entry);
      if(risk <= 0.0) return s;

      double tp = sma;   // alvo = retorno a media
      double rr = longSetup ? (tp - entry) / risk : (entry - tp) / risk;
      if(rr < m_minRR) return s;

      s.type = longSetup ? SIGNAL_BUY : SIGNAL_SELL;
      s.entryPrice = entry;
      s.stopLoss = sl;
      s.takeProfit = tp;
      s.rrRatio = rr;
      s.confidence = (int)MathMin(6, 3 + (int)((stretch - m_devAtrMult) * 2.0));
      s.highProb = (stretch >= m_devAtrMult * 1.5);
      s.reason = StringFormat("MEAN_REV %s dev=%.2f ATR rsi=%.0f rr=%.2f",
                              longSetup ? "LONG" : "SHORT", stretch, rsi, rr);
      return s;
   }
};

#endif   // MEAN_REVERSION_STRATEGY_ENGINE_MQH
