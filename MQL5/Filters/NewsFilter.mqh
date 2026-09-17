//+------------------------------------------------------------------+
//|                                              NewsFilter.mqh      |
//|                     Filter — News Event Filter                    |
//+------------------------------------------------------------------+
// Mock-ready, live-ready architecture.
// v1.0: MockNewsProvider always returns true.
// v2.0: ForexFactoryNewsProvider via Python API.
//+------------------------------------------------------------------+

#property strict

#include "..\Core\Interfaces\INewsProvider.mqh"

//+------------------------------------------------------------------+
//| Class: CMockNewsProvider                                         |
//+------------------------------------------------------------------+
class CMockNewsProvider : public INewsProvider
{
public:
   CMockNewsProvider() {}
   ~CMockNewsProvider() {}
   
   // Always returns true — no news filtering in v1.0
   bool IsClear(string symbol, datetime time, int lookAheadMinutes) override
   {
      return true;
   }
};
