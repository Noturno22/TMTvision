//+------------------------------------------------------------------+
//|                                        IVolatilityFilter.mqh     |
//|                     Core Interface — Volatility Filter            |
//+------------------------------------------------------------------+
// Pure interface. Defines the contract for volatility filtering.
//+------------------------------------------------------------------+

#property strict

#include "..\Types\Types.mqh"

//+------------------------------------------------------------------+
//| Interface: IVolatilityFilter                                     |
//+------------------------------------------------------------------+
class IVolatilityFilter
{
public:
   virtual ~IVolatilityFilter() {}
   
   // Evaluate current volatility conditions
   virtual VolatilityContext Evaluate() = 0;
};
