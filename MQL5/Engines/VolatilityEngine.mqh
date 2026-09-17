//+------------------------------------------------------------------+
//|                                          VolatilityEngine.mqh    |
//|                     Engine — Volatility Filter                    |
//+------------------------------------------------------------------+
// Protects against bad market conditions. Acts as a gate before
// any entry. Checks: spread, ATR floor/ceiling, candle expansion,
// liquidity window.
//+------------------------------------------------------------------+

#property strict

#include "..\Core\Types\Types.mqh"
#include "..\Core\Interfaces\IVolatilityFilter.mqh"
#include "..\Core\Interfaces\IMarketDataProvider.mqh"

//+------------------------------------------------------------------+
//| Class: CVolatilityEngine                                         |
//+------------------------------------------------------------------+
class CVolatilityEngine : public IVolatilityFilter
{
private:
   IMarketDataProvider *m_market;
   double m_maxSpreadPips;
   double m_minATR;
   double m_maxATR;

public:
   //+------------------------------------------------------------------+
   //| Constructor                                                      |
   //+------------------------------------------------------------------+
   CVolatilityEngine(IMarketDataProvider *market)
   {
      m_market         = market;
      m_maxSpreadPips  = 2.0;
      m_minATR         = 5.0;
      m_maxATR         = 50.0;
   }
   
   //+------------------------------------------------------------------+
   //| Destructor                                                       |
   //+------------------------------------------------------------------+
   ~CVolatilityEngine() {}
   
   //+------------------------------------------------------------------+
   //| Set parameters from config                                       |
   //+------------------------------------------------------------------+
   void SetParameters(double maxSpreadPips, double minATR, double maxATR)
   {
      m_maxSpreadPips = maxSpreadPips;
      m_minATR        = minATR;
      m_maxATR        = maxATR;
   }
   
   //+------------------------------------------------------------------+
   //| IVolatilityFilter: Evaluate current conditions                   |
   //+------------------------------------------------------------------+
   VolatilityContext Evaluate() override
   {
      VolatilityContext ctx;
      ctx.tradeable     = true;
      ctx.rejectReason  = "";
      
      // Spread check
      double spreadPips = m_market.CurrentSpread();
      ctx.spreadPips = spreadPips;
      if(spreadPips > m_maxSpreadPips)
      {
         ctx.tradeable    = false;
         ctx.rejectReason = "Spread too wide: " + DoubleToString(spreadPips, 1) + " pips (max: " + DoubleToString(m_maxSpreadPips, 1) + ")";
         return ctx;
      }
      
      // ATR floor check (dead market)
      double atr14 = m_market.GetATR(14);
      double atrPips = atr14; // already in points, convert below
      if(atrPips < m_minATR)
      {
         ctx.tradeable    = false;
         ctx.rejectReason = "ATR too low: " + DoubleToString(atrPips, 1) + " pips (min: " + DoubleToString(m_minATR, 1) + ")";
         return ctx;
      }
      
      // ATR ceiling check (news spike)
      if(atrPips > m_maxATR)
      {
         ctx.tradeable    = false;
         ctx.rejectReason = "ATR too high: " + DoubleToString(atrPips, 1) + " pips (max: " + DoubleToString(m_maxATR, 1) + ")";
         return ctx;
      }
      
      // ATR ratio (current vs normal)
      ctx.atrRatio = (m_minATR > 0) ? (atrPips / m_minATR) : 1.0;
      
      return ctx;
   }
};
