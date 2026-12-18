//+------------------------------------------------------------------+
//|                                          AIDecisionStub.mqh      |
//|                     AI — Decision Stub (v1.0 Pass-Through)        |
//+------------------------------------------------------------------+
// v1.0: Pass-through interface. All methods return permissive defaults.
// Future: Replace with PythonBridgeAI for ML integration.
//+------------------------------------------------------------------+

#property strict

#include "..\Core\Types\Types.mqh"
#include "..\Core\Interfaces\IAIDecisionLayer.mqh"

//+------------------------------------------------------------------+
//| Class: CAIDecisionStub                                           |
//+------------------------------------------------------------------+
class CAIDecisionStub : public IAIDecisionLayer
{
public:
   CAIDecisionStub() {}
   ~CAIDecisionStub() {}

   void SetEnabled(const bool enabled) override {}

   // Always approve in v1.0
   bool Approve(MarketSnapshot &snap, TrendContext &trend, TradeSignal &signal) override
   {
      return true;
   }
   
   // Neutral score in v1.0
   double ScoreSetup(MarketSnapshot &snap, TrendContext &trend) override
   {
      return 0.5;
   }
   
   // Neutral prediction in v1.0
   double PredictVolatilityRegime(MarketSnapshot &snap) override
   {
      return 1.0;  // normal volatility
   }
};
