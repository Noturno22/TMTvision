//+------------------------------------------------------------------+
//|                                        IAIDecisionLayer.mqh      |
//|                     Core Interface — AI Decision Layer            |
//+------------------------------------------------------------------+
// Pure interface. Defines the contract for future AI/ML integration.
//+------------------------------------------------------------------+

#property strict

#include "..\Types\Types.mqh"

//+------------------------------------------------------------------+
//| Interface: IAIDecisionLayer                                      |
//+------------------------------------------------------------------+
class IAIDecisionLayer
{
public:
   virtual ~IAIDecisionLayer() {}

   virtual void SetEnabled(const bool enabled) = 0;

   // Status (para BuildStatusJson) — defaults p/ implementacoes sem rede
   virtual bool    GetEnabled()    const { return false; }
   virtual string  LastError()     const { return ""; }
   virtual double  LastLatencyMs() const { return 0.0; }
   virtual string  LastModel()     const { return ""; }
   virtual double  LastScore()     const { return 0.0; }

   // Approve or reject a trade signal
   virtual bool Approve(MarketSnapshot &snap, TrendContext &trend, TradeSignal &signal) = 0;
   
   // Score a setup (0.0 to 1.0)
   virtual double ScoreSetup(MarketSnapshot &snap, TrendContext &trend) = 0;
   
   // Predict volatility regime
   virtual double PredictVolatilityRegime(MarketSnapshot &snap) = 0;

   // Entrada GERADA pelo VisionMap (R1) nesta barra.
   // false = sem setup (padrao: implementacao sem gerador, ex. o stub).
   virtual bool GetSignal(AISignal &out) const { return false; }
};
