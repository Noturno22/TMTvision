//+------------------------------------------------------------------+
//|                                        IEntryStrategy.mqh        |
//|                     Core Interface — Entry Strategy               |
//+------------------------------------------------------------------+
// Pure interface. Defines the contract for entry signal generation.
//+------------------------------------------------------------------+

#property strict

#include "..\Types\Types.mqh"

//+------------------------------------------------------------------+
//| Interface: IEntryStrategy                                        |
//+------------------------------------------------------------------+
class IEntryStrategy
{
public:
   virtual ~IEntryStrategy() {}
   
   // Evaluate market conditions and return a trade signal
   virtual TradeSignal Evaluate() = 0;
};
