//+------------------------------------------------------------------+
//|                                        INewsProvider.mqh         |
//|                     Core Interface — News Provider                |
//+------------------------------------------------------------------+
// Pure interface. Defines the contract for news event filtering.
//+------------------------------------------------------------------+

#property strict

//+------------------------------------------------------------------+
//| Interface: INewsProvider                                         |
//+------------------------------------------------------------------+
class INewsProvider
{
public:
   virtual ~INewsProvider() {}
   
   // Returns true if no high-impact news events are expected
   virtual bool IsClear(string symbol, datetime time, int lookAheadMinutes) = 0;
};
