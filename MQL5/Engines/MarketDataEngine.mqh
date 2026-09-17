//+------------------------------------------------------------------+
//|                                          MarketDataEngine.mqh    |
//|                     Engine — Market Data                          |
//+------------------------------------------------------------------+
// Single source of truth for all market state.
// Handles: CopyRates caching, spread collection, ATR, session state,
// multi-timeframe snapshots, new bar detection.
//+------------------------------------------------------------------+

#property strict

#include "..\Core\Types\Types.mqh"
#include "..\Core\Interfaces\IMarketDataProvider.mqh"

//+------------------------------------------------------------------+
//| Class: CMarketDataEngine                                         |
//+------------------------------------------------------------------+
class CMarketDataEngine : public IMarketDataProvider
{
private:
   string            m_symbol;
   datetime          m_lastBarTime;
   bool              m_isNewBar;
   double            m_bid;
   double            m_ask;
   double            m_spread;
   double            m_atr14;
   double            m_atr5;
   double            m_volume;
   long              m_sessionFlags;
   
   // Indicator handles
   int               m_hATR14;
   int               m_hATR5;
   
   // Cached rates
   MqlRates          m_rates_M5[];
   MqlRates          m_rates_H1[];
   MqlRates          m_rates_H4[];
   bool              m_ratesCached;
   
   // Pip size for the symbol
   double            m_pointValue;
   int               m_pipMultiplier;

public:
   //+------------------------------------------------------------------+
   //| Constructor                                                      |
   //+------------------------------------------------------------------+
   CMarketDataEngine(const string symbol)
   {
      m_symbol           = symbol;
      m_lastBarTime      = 0;
      m_isNewBar         = false;
      m_bid              = 0;
      m_ask              = 0;
      m_spread           = 0;
      m_atr14            = 0;
      m_atr5             = 0;
      m_volume           = 0;
      m_sessionFlags     = 0;
      m_hATR14           = INVALID_HANDLE;
      m_hATR5            = INVALID_HANDLE;
      m_ratesCached      = false;
      
      // Determine pip size based on symbol digits
      int digits = (int)SymbolInfoInteger(symbol, SYMBOL_DIGITS);
      if(digits == 3 || digits == 5)
         m_pipMultiplier = 10;
      else
         m_pipMultiplier = 1;
      
      m_pointValue = SymbolInfoDouble(symbol, SYMBOL_POINT);
   }
   
   //+------------------------------------------------------------------+
   //| Destructor                                                       |
   //+------------------------------------------------------------------+
   ~CMarketDataEngine()
   {
      Deinitialize();
   }
   
   //+------------------------------------------------------------------+
   //| Initialize indicator handles; call from OnInit                   |
   //+------------------------------------------------------------------+
   bool Initialize()
   {
      m_hATR14 = iATR(m_symbol, PERIOD_CURRENT, 14);
      if(m_hATR14 == INVALID_HANDLE)
      {
         Print("[MarketData] ERROR: Failed to create ATR14 handle for ", m_symbol);
         return false;
      }
      
      m_hATR5 = iATR(m_symbol, PERIOD_CURRENT, 5);
      if(m_hATR5 == INVALID_HANDLE)
      {
         Print("[MarketData] ERROR: Failed to create ATR5 handle for ", m_symbol);
         return false;
      }
      
      // Prepare rate arrays
      ArraySetAsSeries(m_rates_M5, true);
      ArraySetAsSeries(m_rates_H1, true);
      ArraySetAsSeries(m_rates_H4, true);
      
      m_ratesCached = false;
      
      Print("[MarketData] Initialized for ", m_symbol, " (pip multiplier: ", m_pipMultiplier, ")");
      return true;
   }
   
   //+------------------------------------------------------------------+
   //| Refresh all market data; call every tick                         |
   //+------------------------------------------------------------------+
   void Update()
   {
      m_isNewBar = false;
      
      // Get current prices
      MqlTick tick;
      if(SymbolInfoTick(m_symbol, tick))
      {
         m_bid   = tick.bid;
         m_ask   = tick.ask;
         m_spread = (tick.ask - tick.bid) / m_pointValue;
         m_volume = (double)tick.volume;
      }
      
      // New bar detection
      datetime currentBarTime = iTime(m_symbol, PERIOD_CURRENT, 0);
      if(currentBarTime != m_lastBarTime && m_lastBarTime != 0)
      {
         m_isNewBar = true;
         m_ratesCached = false;
      }
      m_lastBarTime = currentBarTime;
      
      // Update ATR values
      UpdateATR();
      
      // Cache rates on new bar
      if(m_isNewBar || !m_ratesCached)
      {
         CacheRates();
      }
      
      // Update session flags
      m_sessionFlags = GetSessionFlags();
   }
   
   //+------------------------------------------------------------------+
   //| IMarketDataProvider: IsNewBar                                    |
   //+------------------------------------------------------------------+
   bool IsNewBar() const override
   {
      return m_isNewBar;
   }
   
   //+------------------------------------------------------------------+
   //| IMarketDataProvider: CurrentSpread (in pips)                     |
   //+------------------------------------------------------------------+
   double CurrentSpread() const override
   {
      return m_spread / m_pipMultiplier;
   }
   
   //+------------------------------------------------------------------+
   //| IMarketDataProvider: Bid                                         |
   //+------------------------------------------------------------------+
   double Bid() const override
   {
      return m_bid;
   }
   
   //+------------------------------------------------------------------+
   //| IMarketDataProvider: Ask                                         |
   //+------------------------------------------------------------------+
   double Ask() const override
   {
      return m_ask;
   }
   
   //+------------------------------------------------------------------+
   //| IMarketDataProvider: GetATR                                      |
   //+------------------------------------------------------------------+
   double GetATR(int period) const override
   {
      if(period == 14) return m_atr14;
      if(period == 5)  return m_atr5;
      return 0;
   }
   
//+------------------------------------------------------------------+
    //| IMarketDataProvider: GetRates                                    |
    //+------------------------------------------------------------------+
    bool GetRates(const ENUM_TIMEFRAMES timeframe, MqlRates &rates[], const int count) const override
    {
       ArraySetAsSeries(rates, true);
       return (CopyRates(m_symbol, timeframe, 0, count, rates) > 0);
    }
    
    //+------------------------------------------------------------------+
    //| IMarketDataProvider: BarOpen                                     |
    //+------------------------------------------------------------------+
    datetime BarOpen(const ENUM_TIMEFRAMES timeframe) const override
    {
       return iTime(m_symbol, timeframe, 0);
    }
    
    //+------------------------------------------------------------------+
    //| IMarketDataProvider: Symbol                                      |
    //+------------------------------------------------------------------+
    string Symbol() const override
    {
       return m_symbol;
    }
    
    //+------------------------------------------------------------------+
    //| Get a populated MarketSnapshot                                   |
   //+------------------------------------------------------------------+
   void GetSnapshot(MarketSnapshot &out_snapshot)
   {
      out_snapshot.bid        = m_bid;
      out_snapshot.ask        = m_ask;
      out_snapshot.spread     = CurrentSpread();
      out_snapshot.atr14      = m_atr14 / m_pointValue / m_pipMultiplier; // in pips
      out_snapshot.atr5       = m_atr5 / m_pointValue / m_pipMultiplier;
      out_snapshot.volume     = m_volume;
      out_snapshot.sessionFlags = m_sessionFlags;
      out_snapshot.barTime    = m_lastBarTime;
      out_snapshot.isNewBar   = m_isNewBar;
   }
   
   //+------------------------------------------------------------------+
   //| Release all indicator handles                                    |
   //+------------------------------------------------------------------+
   void Deinitialize()
   {
      if(m_hATR14 != INVALID_HANDLE)
      {
         IndicatorRelease(m_hATR14);
         m_hATR14 = INVALID_HANDLE;
      }
      if(m_hATR5 != INVALID_HANDLE)
      {
         IndicatorRelease(m_hATR5);
         m_hATR5 = INVALID_HANDLE;
      }
   }

private:
   //+------------------------------------------------------------------+
   //| Update ATR values from handles                                   |
   //+------------------------------------------------------------------+
   void UpdateATR()
   {
      double buf14[];
      double buf5[];
      ArraySetAsSeries(buf14, true);
      ArraySetAsSeries(buf5, true);
      
      if(CopyBuffer(m_hATR14, 0, 0, 1, buf14) > 0)
         m_atr14 = buf14[0];
      
      if(CopyBuffer(m_hATR5, 0, 0, 1, buf5) > 0)
         m_atr5 = buf5[0];
   }
   
   //+------------------------------------------------------------------+
   //| Cache multi-timeframe rates                                      |
   //+------------------------------------------------------------------+
   void CacheRates()
   {
      CopyRates(m_symbol, PERIOD_M5, 0, 100, m_rates_M5);
      CopyRates(m_symbol, PERIOD_H1, 0, 100, m_rates_H1);
      CopyRates(m_symbol, PERIOD_H4, 0, 100, m_rates_H4);
      m_ratesCached = true;
   }
   
   //+------------------------------------------------------------------+
   //| Determine current session flags                                  |
   //+------------------------------------------------------------------+
   long GetSessionFlags()
   {
      MqlDateTime dt;
      TimeCurrent(dt);
      int hour = dt.hour;
      int minute = dt.min;
      int time = hour * 100 + minute; // HHMM format
      
      long flags = SESSION_NONE;
      
      // Rollover block: 21:45 - 22:15
      if(time >= 2145 && time <= 2215)
      {
         flags |= SESSION_ROLLOVER;
         return flags;
      }
      
      // London: 08:00 - 16:00
      if(time >= 800 && time <= 1600)
         flags |= SESSION_LONDON;
      
      // New York: 13:00 - 20:00
      if(time >= 1300 && time <= 2000)
         flags |= SESSION_NEWYORK;
      
      // Overlap: 13:00 - 16:00
      if(time >= 1300 && time <= 1600)
         flags |= SESSION_OVERLAP;
      
      // Asian: 00:00 - 08:00
      if(time >= 0 && time <= 800)
         flags |= SESSION_ASIAN;
      
      return flags;
   }
};
