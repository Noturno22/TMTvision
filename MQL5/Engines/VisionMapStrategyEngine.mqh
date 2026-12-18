//+------------------------------------------------------------------+
//|                                VisionMapStrategyEngine.mqh        |
//|          Engine - VisionMap R1 (sinal gerado no servidor)        |
//+------------------------------------------------------------------+
// O servidor (campo `signal` do POST /ai/score) calcula a R1: zona do
// zonemap + reacao -> entry/sl/tp prontos. Este engine so traduz o
// AISignal carregado pela camada AI em TradeSignal — sem logica local
// de mercado (paridade com o backtest VisionMap/python/signal_r1.py).
//+------------------------------------------------------------------+
#property strict
#ifndef VISIONMAP_STRATEGY_ENGINE_MQH
#define VISIONMAP_STRATEGY_ENGINE_MQH

#include "..\Core\Types\Types.mqh"
#include "..\Core\Interfaces\IEntryStrategy.mqh"
#include "..\Core\Interfaces\IAIDecisionLayer.mqh"

class CVisionMapStrategyEngine : public IEntryStrategy
{
private:
   IAIDecisionLayer *m_ai;
   ENUM_TIMEFRAMES   m_tf;
   double            m_minRR;
   bool              m_enabled;

public:
   CVisionMapStrategyEngine(IAIDecisionLayer *ai)
   {
      m_ai      = ai;
      m_tf      = PERIOD_M15;
      m_minRR   = 1.5;
      m_enabled = false;
   }

   void SetParameters(const ENUM_TIMEFRAMES tf, const double minRR, const bool enabled)
   {
      m_tf      = tf;
      m_minRR   = MathMax(1.0, minRR);
      m_enabled = enabled;
   }

   bool IsEnabled() const { return m_enabled; }
   void SetEnabled(const bool enabled) { m_enabled = enabled; }

   string LastReason() const
   {
      return StringFormat("VISIONMAP tf=%s minRR=%.2f", EnumToString(m_tf), m_minRR);
   }

   TradeSignal Evaluate() override
   {
      TradeSignal signal;
      signal.type = SIGNAL_NONE; signal.entryPrice = 0; signal.stopLoss = 0;
      signal.takeProfit = 0; signal.rrRatio = 0; signal.highProb = false;
      signal.confidence = 0; signal.reason = "";

      if(!m_enabled || m_ai == NULL)
         return signal;

      AISignal s;
      if(!m_ai.GetSignal(s) || s.direction == 0)
         return signal;

      // geometria e RR ja validados no servidor; revalida aqui (defesa em
      // profundidade — nunca monta TradeSignal com SL/TP invertidos)
      if(!(s.entry > 0.0 && s.sl > 0.0 && s.tp > 0.0) || s.rr < m_minRR)
         return signal;
      if(s.direction > 0 && !(s.tp > s.entry && s.entry > s.sl)) return signal;
      if(s.direction < 0 && !(s.tp < s.entry && s.entry < s.sl)) return signal;

      const int digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
      signal.type        = (s.direction > 0) ? SIGNAL_BUY : SIGNAL_SELL;
      signal.entryPrice  = NormalizeDouble(s.entry, digits);
      signal.stopLoss    = NormalizeDouble(s.sl, digits);
      signal.takeProfit  = NormalizeDouble(s.tp, digits);
      signal.rrRatio     = s.rr;
      signal.confidence  = 4;   // setup validado no servidor (R1)
      signal.highProb    = false;
      signal.reason      = StringFormat("VISIONMAP %s zone=%s src=%s RR %.2f",
                                        (s.direction > 0) ? "LONG" : "SHORT",
                                        s.zoneId, s.source, s.rr);
      return signal;
   }
};

#endif
