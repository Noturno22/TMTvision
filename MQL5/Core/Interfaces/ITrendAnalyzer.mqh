//+------------------------------------------------------------------+
//|                                          ITrendAnalyzer.mqh      |
//|                     Core Interface — Trend Analyzer               |
//+------------------------------------------------------------------+
// Pure interface. Defines the contract for trend analysis modules.
//+------------------------------------------------------------------+

#property strict

#include "..\Types\Types.mqh"

//+------------------------------------------------------------------+
//| Interface: ITrendAnalyzer                                        |
//+------------------------------------------------------------------+
class ITrendAnalyzer
{
public:
   virtual ~ITrendAnalyzer() {}
   
   // Analyze current market state and return trend context
   virtual TrendContext Analyze() = 0;
};
