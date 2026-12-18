//+------------------------------------------------------------------+
//|                                        EntryStrategyEngine.mqh   |
//|                     Engine — Entry Strategy                       |
//+------------------------------------------------------------------+
// Validates full confluence and generates trade signals.
// The only module allowed to request a new trade.
//+------------------------------------------------------------------+

#property strict

#include "..\Core\Types\Types.mqh"
#include "..\Core\Interfaces\IEntryStrategy.mqh"
#include "..\Core\Interfaces\ITrendAnalyzer.mqh"
#include "..\Core\Interfaces\IVolatilityFilter.mqh"
#include "..\Core\Interfaces\IMarketDataProvider.mqh"
#include "..\Core\Interfaces\INewsProvider.mqh"
#include "..\Core\Interfaces\IAIDecisionLayer.mqh"
#include "..\Filters\SessionFilter.mqh"

//+------------------------------------------------------------------+
//| Class: CEntryStrategyEngine                                      |
//+------------------------------------------------------------------+
class CEntryStrategyEngine : public IEntryStrategy
{
private:
   ITrendAnalyzer      *m_trend;
   IVolatilityFilter   *m_volatility;
   IMarketDataProvider *m_market;
   ISessionFilter      *m_session;
   INewsProvider       *m_news;
   IAIDecisionLayer    *m_ai;
   double              m_minRR;

public:
   //+------------------------------------------------------------------+
   //| Constructor                                                      |
   //+------------------------------------------------------------------+
   CEntryStrategyEngine(
      ITrendAnalyzer *trend,
      IVolatilityFilter *volatility,
      IMarketDataProvider *market,
      ISessionFilter *session,
      INewsProvider *news,
      IAIDecisionLayer *ai
   )
   {
      m_trend      = trend;
      m_volatility = volatility;
      m_market     = market;
      m_session    = session;
      m_news       = news;
      m_ai         = ai;
      m_minRR      = 1.8;
   }
   
   //+------------------------------------------------------------------+
   //| Destructor                                                       |
   //+------------------------------------------------------------------+
   ~CEntryStrategyEngine() {}
   
   //+------------------------------------------------------------------+
   //| Set minimum risk:reward ratio                                    |
   //+------------------------------------------------------------------+
   void SetMinRR(double minRR)
   {
      m_minRR = minRR;
   }
   
   //+------------------------------------------------------------------+
   //| IEntryStrategy: Evaluate confluence and return signal            |
   //+------------------------------------------------------------------+
   TradeSignal Evaluate() override
   {
      TradeSignal signal;
      signal.type       = SIGNAL_NONE;
      signal.entryPrice = 0;
      signal.stopLoss   = 0;
      signal.takeProfit = 0;
      signal.rrRatio    = 0;
      signal.highProb   = false;
      signal.confidence = 0;
      signal.reason     = "";
      
      // 1. Analyze trend
      TrendContext trend = m_trend.Analyze();
      if(trend.htfBias == BIAS_RANGING)
         return signal;
      
      // 2. Check BOS
      if(!trend.bosConfirmed)
         return signal;
      
      // 3. Check volatility
      VolatilityContext vol = m_volatility.Evaluate();
      if(!vol.tradeable)
         return signal;
      
      // 4. Check session
      if(m_session != NULL && !m_session.IsPermittedWindow())
         return signal;
      
      // 5. Check news
      if(m_news != NULL && !m_news.IsClear(m_market.Symbol(), TimeCurrent(), 30))
         return signal;
      
      // 6. AI approval (always true in v1.0)
      MarketSnapshot snap;
      m_market.GetSnapshot(snap);
      if(!m_ai.Approve(snap, trend, signal))
         return signal;
      
      // 7. Generate signal based on trend bias
      if(trend.htfBias == BIAS_BULL)
      {
         signal = GenerateBuySignal(trend, vol);
      }
      else if(trend.htfBias == BIAS_BEAR)
      {
         signal = GenerateSellSignal(trend, vol);
      }
      
      return signal;
   }

private:
   //+------------------------------------------------------------------+
   //| Generate buy signal with ATR-based SL/TP                         |
   //+------------------------------------------------------------------+
   TradeSignal GenerateBuySignal(TrendContext &trend, VolatilityContext &vol)
   {
      TradeSignal signal;
      signal.type       = SIGNAL_BUY;
      signal.entryPrice = m_market.Ask();
      signal.highProb   = false;
      signal.confidence = 3;
      
      double atr = m_market.GetATR(14);
      signal.stopLoss   = signal.entryPrice - atr * 1.5;
      signal.takeProfit = signal.entryPrice + atr * 3.0;
      
      double slPips = (signal.entryPrice - signal.stopLoss);
      double tpPips = (signal.takeProfit - signal.entryPrice);
      signal.rrRatio = (slPips > 0) ? (tpPips / slPips) : 0;
      
      if(signal.rrRatio < m_minRR)
      {
         signal.type = SIGNAL_NONE;
         return signal;
      }
      
      signal.reason = "BULL trend + BOS confirmed + pullback to EMA zone + vol OK + session OK";
      return signal;
   }
   
   //+------------------------------------------------------------------+
   //| Generate sell signal with ATR-based SL/TP                        |
   //+------------------------------------------------------------------+
   TradeSignal GenerateSellSignal(TrendContext &trend, VolatilityContext &vol)
   {
      TradeSignal signal;
      signal.type       = SIGNAL_SELL;
      signal.entryPrice = m_market.Bid();
      signal.highProb   = false;
      signal.confidence = 3;
      
      double atr = m_market.GetATR(14);
      signal.stopLoss   = signal.entryPrice + atr * 1.5;
      signal.takeProfit = signal.entryPrice - atr * 3.0;
      
      double slPips = (signal.stopLoss - signal.entryPrice);
      double tpPips = (signal.entryPrice - signal.takeProfit);
      signal.rrRatio = (slPips > 0) ? (tpPips / slPips) : 0;
      
      if(signal.rrRatio < m_minRR)
      {
         signal.type = SIGNAL_NONE;
         return signal;
      }
      
      signal.reason = "BEAR trend + BOS confirmed + pullback to EMA zone + vol OK + session OK";
      return signal;
   }
};
