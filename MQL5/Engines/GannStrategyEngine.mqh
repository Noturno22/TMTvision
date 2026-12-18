//+------------------------------------------------------------------+
//|                                          GannStrategyEngine.mqh  |
//|           Engine - GANN map reactions (standalone + confluence)   |
//| Mirror of PythonAI/strategies/gann/engine.py                     |
//+------------------------------------------------------------------+
#property strict

#ifndef GANN_STRATEGY_ENGINE_MQH
#define GANN_STRATEGY_ENGINE_MQH

#include "..\Core\Types\Types.mqh"
#include "..\Core\Interfaces\IEntryStrategy.mqh"
#include "..\Core\Interfaces\IMarketDataProvider.mqh"
#include "..\Indicators\GannMap.mqh"

class CGannStrategyEngine : public IEntryStrategy
{
private:
   IMarketDataProvider *m_market;
   CGannMap            *m_map;
   ENUM_TIMEFRAMES      m_tf;
   double               m_minRR;
   double               m_slAtrMult;
   double               m_tolAtrMult;
   bool                 m_enabled;

   //--- ATR14 Wilder sobre array serie (idx0 = formando; shift 1 = fechada)
   double Atr(MqlRates &r[], const int period, const int shift) const
   {
      const int n = ArraySize(r);
      if(n - shift < period + 1)
         return 0.0;
      double a = r[n - 1].high - r[n - 1].low;
      for(int i = n - 2; i >= shift; i--)
      {
         const double hl = r[i].high - r[i].low;
         const double hc = MathAbs(r[i].high - r[i + 1].close);
         const double lc = MathAbs(r[i].low  - r[i + 1].close);
         const double tr = MathMax(hl, MathMax(hc, lc));
         a += (tr - a) / (double)period;
      }
      return a;
   }

public:
   CGannStrategyEngine(IMarketDataProvider *market)
   {
      m_market     = market;
      m_map        = NULL;
      m_tf         = PERIOD_M15;
      m_minRR      = 1.5;
      m_slAtrMult  = 0.5;
      m_tolAtrMult = GANN_TOUCH_TOL_ATR_MULT;
      m_enabled    = false;
   }

   void SetMap(CGannMap *map) { m_map = map; }

   void SetParameters(const ENUM_TIMEFRAMES tf, const double minRR,
                      const double slAtrMult, const double tolAtrMult,
                      const bool enabled)
   {
      m_tf         = tf;
      m_minRR      = MathMax(1.0, minRR);
      m_slAtrMult  = MathMax(0.1, slAtrMult);
      m_tolAtrMult = MathMax(0.05, tolAtrMult);
      m_enabled    = enabled;
   }

   bool IsEnabled() const { return m_enabled; }

   string LastReason() const
   {
      return StringFormat("GANN tf=%s minRR=%.2f", EnumToString(m_tf), m_minRR);
   }

   TradeSignal Evaluate() override
   {
      TradeSignal signal;
      signal.type = SIGNAL_NONE; signal.entryPrice = 0; signal.stopLoss = 0;
      signal.takeProfit = 0; signal.rrRatio = 0; signal.highProb = false;
      signal.confidence = 0; signal.reason = "";

      if(!m_enabled || m_map == NULL || !m_map.Valid())
         return signal;

      MqlRates r[];
      if(!m_market.GetRates(m_tf, r, 400))
         return signal;
      if(ArraySize(r) < 40)
         return signal;

      //--- barra fechada = idx 1 (serie); posicao nas coords do mapa
      const int pos = m_map.PosOf(r[1].time);
      if(pos < 0)
         return signal;

      const double atr = Atr(r, 14, 1);
      if(atr <= 0.0)
         return signal;
      const double tol = m_tolAtrMult * atr;

      MqlRates bar = r[1];
      const double close = bar.close;
      const double low   = bar.low;
      const double high  = bar.high;

      double prices[GANN_MAX_LINES];
      string names[GANN_MAX_LINES];
      const int nl = m_map.LinesAt(pos, prices, names);
      if(nl <= 0)
         return signal;

      //+------------------------------------------------------------------+
      //| LONG: suporte tocado + reacao de alta                             |
      //+------------------------------------------------------------------+
      int best = -1;
      for(int i = 0; i < nl; i++)
      {
         if(prices[i] >= close - 1e-9)
            continue;
         if(!(prices[i] >= low - tol && low <= prices[i] + tol))
            continue;
         if(best < 0 || prices[i] > prices[best])
            best = i;
      }
      if(best >= 0 && CGannMap::Reaction(bar, prices[best], +1, tol))
      {
         double nlv, nd; string nnm;
         m_map.NearestLine(close, pos, +1, nlv, nd, nnm);
         if(nd > tol)
         {
            const double sl = prices[best] - m_slAtrMult * atr;
            const double entry = m_market.Ask();
            const double risk = entry - sl;
            if(risk > 0.0)
            {
               double tp, td; string tnm;
               m_map.LineBeyond(entry + m_minRR * risk, pos, +1, tp, td, tnm);
               if(tp > entry)
               {
                  const double rr = (tp - entry) / risk;
                  const int digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
                  signal.type        = SIGNAL_BUY;
                  signal.entryPrice  = entry;
                  signal.stopLoss    = NormalizeDouble(sl, digits);
                  signal.takeProfit  = NormalizeDouble(tp, digits);
                  signal.rrRatio     = rr;
                  signal.confidence  = 3 + MathMin(2, m_map.Confluence(entry, pos, tol));
                  signal.highProb    = (signal.confidence >= 5);
                  signal.reason      = StringFormat("GANN LONG %s @%s SL %s TP %s RR %.2f",
                                                    names[best],
                                                    DoubleToString(entry, digits),
                                                    DoubleToString(signal.stopLoss, digits),
                                                    DoubleToString(signal.takeProfit, digits), rr);
                  return signal;
               }
            }
         }
      }

      //+------------------------------------------------------------------+
      //| SHORT: resistencia tocada + reacao de baixa                      |
      //+------------------------------------------------------------------+
      best = -1;
      for(int i = 0; i < nl; i++)
      {
         if(prices[i] <= close + 1e-9)
            continue;
         if(!(prices[i] <= high + tol && high >= prices[i] - tol))
            continue;
         if(best < 0 || prices[i] < prices[best])
            best = i;
      }
      if(best >= 0 && CGannMap::Reaction(bar, prices[best], -1, tol))
      {
         double nlv, nd; string nnm;
         m_map.NearestLine(close, pos, -1, nlv, nd, nnm);
         if(nd > tol)
         {
            const double sl = prices[best] + m_slAtrMult * atr;
            const double entry = m_market.Bid();
            const double risk = sl - entry;
            if(risk > 0.0)
            {
               double tp, td; string tnm;
               m_map.LineBeyond(entry - m_minRR * risk, pos, -1, tp, td, tnm);
               if(tp < entry && tp > 0.0)
               {
                  const double rr = (entry - tp) / risk;
                  const int digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
                  signal.type        = SIGNAL_SELL;
                  signal.entryPrice  = entry;
                  signal.stopLoss    = NormalizeDouble(sl, digits);
                  signal.takeProfit  = NormalizeDouble(tp, digits);
                  signal.rrRatio     = rr;
                  signal.confidence  = 3 + MathMin(2, m_map.Confluence(entry, pos, tol));
                  signal.highProb    = (signal.confidence >= 5);
                  signal.reason      = StringFormat("GANN SHORT %s @%s SL %s TP %s RR %.2f",
                                                    names[best],
                                                    DoubleToString(entry, digits),
                                                    DoubleToString(signal.stopLoss, digits),
                                                    DoubleToString(signal.takeProfit, digits), rr);
                  return signal;
               }
            }
         }
      }

      return signal;
   }
};

#endif
