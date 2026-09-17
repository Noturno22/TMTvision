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
   
   // Approve or reject a trade signal
   virtual bool Approve(MarketSnapshot &snap, TrendContext &trend, TradeSignal &signal) = 0;
   
   // Score a setup (0.0 to 1.0)
   virtual double ScoreSetup(MarketSnapshot &snap, TrendContext &trend) = 0;
   
   // Predict volatility regime
   virtual double PredictVolatilityRegime(MarketSnapshot &snap) = 0;
};
