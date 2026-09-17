//+------------------------------------------------------------------+
//|                                        ITradeExecutor.mqh        |
//|                     Core Interface — Trade Executor               |
//+------------------------------------------------------------------+
// Pure interface. Defines the contract for trade execution.
//+------------------------------------------------------------------+

#property strict

#include "..\Types\Types.mqh"

//+------------------------------------------------------------------+
//| Interface: ITradeExecutor                                        |
//+------------------------------------------------------------------+
class ITradeExecutor
{
public:
   virtual ~ITradeExecutor() {}
   
   // Execute a trade signal with the approved lot size
   virtual bool Execute(const TradeSignal &signal, double lotSize) = 0;
   
   // Manage all open positions (trail, breakeven, partial close)
   virtual void ManageOpenPositions() = 0;
};
