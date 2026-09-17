//+------------------------------------------------------------------+
//|                                             EMAWrapper.mqh       |
//|                     Indicator — EMA Handle Wrapper                |
//+------------------------------------------------------------------+
// Wrapped iMA handle with caching. Creates handle once in OnInit,
// reuses across ticks. Handles cleanup in destructor.
//+------------------------------------------------------------------+

#property strict

//+------------------------------------------------------------------+
//| Class: CEMAWrapper                                               |
//+------------------------------------------------------------------+
class CEMAWrapper
{
private:
   int             m_handle;
   string          m_symbol;
   ENUM_TIMEFRAMES m_timeframe;
   int             m_period;
   double          m_cache[];
   bool            m_cacheValid;

public:
   //+------------------------------------------------------------------+
   //| Constructor                                                      |
   //+------------------------------------------------------------------+
   CEMAWrapper(const string symbol, ENUM_TIMEFRAMES timeframe, int period)
   {
      m_symbol     = symbol;
      m_timeframe  = timeframe;
      m_period     = period;
      m_handle     = INVALID_HANDLE;
      m_cacheValid = false;
      ArrayResize(m_cache, 1);
   }
   
   //+------------------------------------------------------------------+
   //| Destructor                                                       |
   //+------------------------------------------------------------------+
   ~CEMAWrapper()
   {
      Deinitialize();
   }
   
   //+------------------------------------------------------------------+
   //| Create indicator handle                                          |
   //+------------------------------------------------------------------+
   bool Initialize()
   {
      m_handle = iMA(m_symbol, m_timeframe, m_period, 0, MODE_EMA, PRICE_CLOSE);
      if(m_handle == INVALID_HANDLE)
      {
         Print("[EMAWrapper] ERROR: Failed to create EMA", m_period, " handle for ", m_symbol);
         return false;
      }
      m_cacheValid = false;
      return true;
   }
   
   //+------------------------------------------------------------------+
   //| Get EMA value at shift                                           |
   //+------------------------------------------------------------------+
   double GetValue(int shift = 0)
   {
      if(m_handle == INVALID_HANDLE)
         return 0;
      
      if(CopyBuffer(m_handle, 0, shift, 1, m_cache) > 0)
      {
         m_cacheValid = true;
         return m_cache[0];
      }
      return 0;
   }
   
   //+------------------------------------------------------------------+
   //| Invalidate cache (call on new bar)                               |
   //+------------------------------------------------------------------+
   void InvalidateCache()
   {
      m_cacheValid = false;
   }
   
   //+------------------------------------------------------------------+
   //| Release handle                                                   |
   //+------------------------------------------------------------------+
   void Deinitialize()
   {
      if(m_handle != INVALID_HANDLE)
      {
         IndicatorRelease(m_handle);
         m_handle = INVALID_HANDLE;
      }
   }
};
