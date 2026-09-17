//+------------------------------------------------------------------+
//|                                              TrendEngine.mqh     |
//|                     Engine — Trend Analysis                       |
//+------------------------------------------------------------------+
// Determines market bias and strength using EMA ribbon, VWAP,
// Break of Structure (BOS), and momentum filter.
// Never triggers trades — only provides context.
//+------------------------------------------------------------------+

#property strict

#include "..\Core\Types\Types.mqh"
#include "..\Core\Interfaces\ITrendAnalyzer.mqh"
#include "..\Core\Interfaces\IMarketDataProvider.mqh"

//+------------------------------------------------------------------+
//| Class: CTrendEngine                                              |
//+------------------------------------------------------------------+
class CTrendEngine : public ITrendAnalyzer
{
private:
   IMarketDataProvider *m_market;
   
   // EMA handles
   int m_hEMA20;
   int m_hEMA50;
   int m_hEMA200;
   
   // Cached values
   double m_ema20;
   double m_ema50;
   double m_ema200;
   bool   m_aboveVWAP;
   bool   m_bosConfirmed;
   double m_momentumScore;
   
   // BOS tracking
   double m_lastHigh;
   double m_lastLow;
   double m_prevHigh;
   double m_prevLow;
   
   // Config
   int m_periodFast;
   int m_periodSlow;
   int m_periodMacro;

public:
   //+------------------------------------------------------------------+
   //| Constructor                                                      |
   //+------------------------------------------------------------------+
   CTrendEngine(IMarketDataProvider *market)
   {
      m_market         = market;
      m_hEMA20         = INVALID_HANDLE;
      m_hEMA50         = INVALID_HANDLE;
      m_hEMA200        = INVALID_HANDLE;
      m_ema20          = 0;
      m_ema50          = 0;
      m_ema200         = 0;
      m_aboveVWAP      = false;
      m_bosConfirmed   = false;
      m_momentumScore  = 0;
      m_lastHigh       = 0;
      m_lastLow        = 0;
      m_prevHigh       = 0;
      m_prevLow        = 0;
      m_periodFast     = 20;
      m_periodSlow     = 50;
      m_periodMacro    = 200;
   }
   
   //+------------------------------------------------------------------+
   //| Destructor                                                       |
   //+------------------------------------------------------------------+
   ~CTrendEngine()
   {
      Deinitialize();
   }
   
   //+------------------------------------------------------------------+
   //| Initialize EMA handles                                           |
   //+------------------------------------------------------------------+
   bool Initialize()
   {
      string symbol = m_market.Symbol();
      
      m_hEMA20 = iMA(symbol, PERIOD_CURRENT, m_periodFast, 0, MODE_EMA, PRICE_CLOSE);
      if(m_hEMA20 == INVALID_HANDLE)
      {
         Print("[TrendEngine] ERROR: Failed to create EMA", m_periodFast, " handle");
         return false;
      }
      
      m_hEMA50 = iMA(symbol, PERIOD_CURRENT, m_periodSlow, 0, MODE_EMA, PRICE_CLOSE);
      if(m_hEMA50 == INVALID_HANDLE)
      {
         Print("[TrendEngine] ERROR: Failed to create EMA", m_periodSlow, " handle");
         return false;
      }
      
      m_hEMA200 = iMA(symbol, PERIOD_CURRENT, m_periodMacro, 0, MODE_EMA, PRICE_CLOSE);
      if(m_hEMA200 == INVALID_HANDLE)
      {
         Print("[TrendEngine] ERROR: Failed to create EMA", m_periodMacro, " handle");
         return false;
      }
      
      Print("[TrendEngine] Initialized with EMA ", m_periodFast, "/", m_periodSlow, "/", m_periodMacro);
      return true;
   }
   
   //+------------------------------------------------------------------+
   //| ITrendAnalyzer: Analyze current trend                            |
   //+------------------------------------------------------------------+
   TrendContext Analyze() override
   {
      TrendContext ctx;
      
      // Update EMA values
      UpdateEMAValues();
      
      // Determine HTF bias from EMA ribbon
      ctx.htfBias = DetermineHTFBias();
      
      // Determine LTF bias
      ctx.ltfBias = DetermineLTFBias();
      
      // Momentum score
      ctx.momentumScore = CalculateMomentum();
      
      // VWAP check (simplified: price vs EMA50 as proxy)
      ctx.aboveVWAP = m_market.Bid() > m_ema50;
      
      // BOS detection
      ctx.bosConfirmed = CheckBOS();
      
      // Store EMA values
      ctx.ema20  = m_ema20;
      ctx.ema50  = m_ema50;
      ctx.ema200 = m_ema200;
      
      return ctx;
   }
   
   //+------------------------------------------------------------------+
   //| Release indicator handles                                        |
   //+------------------------------------------------------------------+
   void Deinitialize()
   {
      if(m_hEMA20 != INVALID_HANDLE)  { IndicatorRelease(m_hEMA20);  m_hEMA20 = INVALID_HANDLE; }
      if(m_hEMA50 != INVALID_HANDLE)  { IndicatorRelease(m_hEMA50);  m_hEMA50 = INVALID_HANDLE; }
      if(m_hEMA200 != INVALID_HANDLE) { IndicatorRelease(m_hEMA200); m_hEMA200 = INVALID_HANDLE; }
   }

private:
   //+------------------------------------------------------------------+
   //| Update cached EMA values                                         |
   //+------------------------------------------------------------------+
   void UpdateEMAValues()
   {
      double buf[];
      ArraySetAsSeries(buf, true);
      
      if(CopyBuffer(m_hEMA20, 0, 0, 1, buf) > 0)  m_ema20  = buf[0];
      if(CopyBuffer(m_hEMA50, 0, 0, 1, buf) > 0)  m_ema50  = buf[0];
      if(CopyBuffer(m_hEMA200, 0, 0, 1, buf) > 0) m_ema200 = buf[0];
   }
   
   //+------------------------------------------------------------------+
   //| Determine higher timeframe bias from EMA ribbon                  |
   //+------------------------------------------------------------------+
   TrendBias DetermineHTFBias()
   {
      if(m_ema20 == 0 || m_ema50 == 0 || m_ema200 == 0)
         return BIAS_RANGING;
      
      double bid = m_market.Bid();
      double atr = m_market.GetATR(14);
      if(atr <= 0) return BIAS_RANGING;
      
      // Bullish: bid > EMA20 > EMA50 > EMA200
      if(bid > m_ema20 && m_ema20 > m_ema50 && m_ema50 > m_ema200)
         return BIAS_BULL;
      
      // Bearish: bid < EMA20 < EMA50 < EMA200
      if(bid < m_ema20 && m_ema20 < m_ema50 && m_ema50 < m_ema200)
         return BIAS_BEAR;
      
      // Ranging: price oscillating within 1.5x ATR of EMA50
      double distFromEMA50 = MathAbs(bid - m_ema50);
      if(distFromEMA50 < 1.5 * atr)
         return BIAS_RANGING;
      
      // Weak bias based on price vs EMA50
      return (bid > m_ema50) ? BIAS_BULL : BIAS_BEAR;
   }
   
   //+------------------------------------------------------------------+
   //| Determine lower timeframe bias                                   |
   //+------------------------------------------------------------------+
   TrendBias DetermineLTFBias()
   {
      if(m_ema20 == 0 || m_ema50 == 0)
         return BIAS_RANGING;
      
      double bid = m_market.Bid();
      if(bid > m_ema20 && m_ema20 > m_ema50)
         return BIAS_BULL;
      if(bid < m_ema20 && m_ema20 < m_ema50)
         return BIAS_BEAR;
      return BIAS_RANGING;
   }
   
   //+------------------------------------------------------------------+
   //| Calculate momentum score [-1.0, 1.0]                             |
   //+------------------------------------------------------------------+
   double CalculateMomentum()
   {
      double close[];
      ArraySetAsSeries(close, true);
      
      if(CopyClose(m_market.Symbol(), PERIOD_CURRENT, 0, 21, close) < 21)
         return 0;
      
      double currentClose = close[0];
      double avgClose = 0;
      for(int i = 1; i <= 20; i++)
         avgClose += close[i];
      avgClose /= 20.0;
      
      if(avgClose == 0) return 0;
      
      double roc = (currentClose - avgClose) / avgClose;
      
      // Normalize to [-1.0, 1.0]
      return MathMax(-1.0, MathMin(1.0, roc * 100.0));
   }
   
   //+------------------------------------------------------------------+
   //| Check Break of Structure (simplified)                            |
   //+------------------------------------------------------------------+
   bool CheckBOS()
   {
      double high[], low[];
      ArraySetAsSeries(high, true);
      ArraySetAsSeries(low, true);
      
      if(CopyHigh(m_market.Symbol(), PERIOD_CURRENT, 0, 50, high) < 50)
         return false;
      if(CopyLow(m_market.Symbol(), PERIOD_CURRENT, 0, 50, low) < 50)
         return false;
      
      // Find recent swing high and low
      double swingHigh = high[0];
      double swingLow  = low[0];
      for(int i = 1; i < 20; i++)
      {
         if(high[i] > swingHigh) swingHigh = high[i];
         if(low[i] < swingLow)   swingLow  = low[i];
      }
      
      double bid = m_market.Bid();
      
      // Bullish BOS: price breaks above previous swing high
      if(bid > swingHigh && m_prevHigh > 0)
      {
         m_bosConfirmed = true;
         m_prevHigh = swingHigh;
         m_prevLow  = swingLow;
         return true;
      }
      
      // Bearish BOS: price breaks below previous swing low
      if(bid < swingLow && m_prevLow > 0)
      {
         m_bosConfirmed = true;
         m_prevHigh = swingHigh;
         m_prevLow  = swingLow;
         return true;
      }
      
      m_prevHigh = swingHigh;
      m_prevLow  = swingLow;
      return m_bosConfirmed;
   }
};
