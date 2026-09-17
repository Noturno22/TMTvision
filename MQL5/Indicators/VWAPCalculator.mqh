//+------------------------------------------------------------------+
//|                                          VWAPCalculator.mqh      |
//|                     Indicator — Session VWAP Calculator           |
//+------------------------------------------------------------------+
// Calculates session VWAP from tick/volume data.
// Resets at session start (configurable).
//+------------------------------------------------------------------+

#property strict

//+------------------------------------------------------------------+
//| Class: CVWAPCalculator                                           |
//+------------------------------------------------------------------+
class CVWAPCalculator
{
private:
   string   m_symbol;
   datetime m_sessionStart;
   double   m_cumulativeTPV;
   double   m_cumulativeVol;
   double   m_currentVWAP;

public:
   //+------------------------------------------------------------------+
   //| Constructor                                                      |
   //+------------------------------------------------------------------+
   CVWAPCalculator(const string symbol)
   {
      m_symbol         = symbol;
      m_sessionStart   = 0;
      m_cumulativeTPV  = 0;
      m_cumulativeVol  = 0;
      m_currentVWAP    = 0;
   }
   
   //+------------------------------------------------------------------+
   //| Destructor                                                       |
   //+------------------------------------------------------------------+
   ~CVWAPCalculator() {}
   
   //+------------------------------------------------------------------+
   //| Reset session accumulators                                       |
   //+------------------------------------------------------------------+
   void ResetSession()
   {
      m_sessionStart  = TimeCurrent();
      m_cumulativeTPV = 0;
      m_cumulativeVol = 0;
      m_currentVWAP   = 0;
   }
   
   //+------------------------------------------------------------------+
   //| Update VWAP with latest bar data                                 |
   //+------------------------------------------------------------------+
   void Update()
   {
      double typicalPrice = (SymbolInfoDouble(m_symbol, SYMBOL_BID) +
                            SymbolInfoDouble(m_symbol, SYMBOL_ASK) +
                            SymbolInfoDouble(m_symbol, SYMBOL_LAST)) / 3.0;
      double volume = SymbolInfoDouble(m_symbol, SYMBOL_VOLUME);
      
      m_cumulativeTPV += typicalPrice * volume;
      m_cumulativeVol += volume;
      
      if(m_cumulativeVol > 0)
         m_currentVWAP = m_cumulativeTPV / m_cumulativeVol;
   }
   
   //+------------------------------------------------------------------+
   //| Get current VWAP value                                           |
   //+------------------------------------------------------------------+
   double GetVWAP() const
   {
      return m_currentVWAP;
   }
   
   //+------------------------------------------------------------------+
   //| Check if price is above VWAP                                     |
   //+------------------------------------------------------------------+
   bool IsPriceAboveVWAP(double price) const
   {
      if(m_currentVWAP == 0) return false;
      return price > m_currentVWAP;
   }
};
