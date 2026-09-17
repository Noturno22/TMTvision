//+------------------------------------------------------------------+
//|                                        IRiskManager.mqh          |
//|                     Core Interface — Risk Manager                 |
//+------------------------------------------------------------------+
// Pure interface. Defines the contract for risk management decisions.
//+------------------------------------------------------------------+

#property strict

#include "..\Types\Types.mqh"

//+------------------------------------------------------------------+
//| Interface: IRiskManager                                          |
//+------------------------------------------------------------------+
class IRiskManager
{
public:
   virtual ~IRiskManager() {}
   
   // Validate a trade signal against risk rules
   virtual RiskDecision Approve(const TradeSignal &signal) = 0;
   
   // Check circuit breakers; call every tick
   virtual void CheckCircuitBreakers() = 0;
   
   // Returns true if trading is blocked
   virtual bool IsBlocked() const = 0;
   
   // Returns true if emergency shutdown is active
   virtual bool IsShutdown() const = 0;
};
