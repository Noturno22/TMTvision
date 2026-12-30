//+------------------------------------------------------------------+
//|                                     HftScalpStrategyEngine.mqh   |
//|                     Engine - HFT Scalp (tick-based, throttled)   |
//+------------------------------------------------------------------+
// Estilo "medallion": muitas operacoes curtas com edge pequeno.
// A cada tick o mid price e amostrado num ring buffer; a cada
// InpHftIntervalMs o engine testa se o preco esta esticado em relacao
// ao fair value micro (z-score). Entra contra o estiramento quando o
// tick mostra exaustao (primeiro tick de volta a media). SL/TP sao
// escalados por spread + volatilidade recente para preservar o edge
// liquido depois dos custos. Nao e HFT de microssegundos: e um
// scalper de tick com throttle (MT5 de varejo nao permite menos).
//+------------------------------------------------------------------+
#property strict
#ifndef HFT_SCALP_STRATEGY_ENGINE_MQH
#define HFT_SCALP_STRATEGY_ENGINE_MQH

#include "..\Core\Types\Types.mqh"
#include "..\Core\Interfaces\IEntryStrategy.mqh"
#include "..\Core\Interfaces\IMarketDataProvider.mqh"
#include "..\Core\Interfaces\IAIDecisionLayer.mqh"

#define HFT_BUF_SIZE 1024

class CHftScalpStrategyEngine : public IEntryStrategy
{
private:
   IMarketDataProvider *m_market;
   IAIDecisionLayer    *m_biasAI;

   // Ring buffer of tick mid samples (sampled on every tick).
   double   m_mid[HFT_BUF_SIZE];
   datetime m_time[HFT_BUF_SIZE];
   int      m_head;      // next write slot
   int      m_count;     // filled slots (<= HFT_BUF_SIZE)

   // Config
   ENUM_TIMEFRAMES m_tf;
   int      m_intervalMs;
   int      m_windowSec;
   int      m_minSamples;
   double   m_entryZ;
   double   m_slAtrMult;
   double   m_rewardRatio;
   double   m_maxSpreadAtr;
   int      m_cooldownMs;
   bool     m_momentumConfirm;
   bool     m_enabled;

   string   m_symbol;
   int      m_fortunaMode;
   ENUM_TIMEFRAMES m_signalTF;
   ENUM_TIMEFRAMES m_trendTF;
   int      m_rsiHandle;
   int      m_stochHandle;
   int      m_rsiPeriod;
   int      m_stochK;
   int      m_stochD;
   int      m_stochSlowing;
   double   m_rsiBuy;
   double   m_rsiSell;
   double   m_stochOversold;
   double   m_stochOverbought;
   int      m_emaPeriod;
   bool     m_useTrendFilter;
   bool     m_candleConfirm;
   double   m_fortunaSlAtrMult;
   double   m_fortunaRewardRatio;
   int      m_swingEvery;
   double   m_swingRewardMult;
   double   m_swingSlAtrMult;
   int      m_signalSeq;
   bool     m_dailyLock;
   double   m_dailyTargetPct;
   double   m_dailyLossPct;
   int      m_maxTradesPerDay;
   bool     m_useVisionBias;
   int      m_visionBiasDir;

   // Runtime / diagnostics
   uint     m_lastEvalMs;
   uint     m_lastSignalMs;
   string   m_lastDiag;
   datetime m_lastDiagTime;
   double   m_lastZ;
   int      m_lastSamples;
   datetime m_dayStamp;
   int      m_tradesToday;
   int      m_prevPosCount;
   bool     m_forceClose;
   double   m_dayPnl;
   uint     m_dayPnlMs;      // last DailyPnlNow() scan (throttled 1x/s)

   // Wilder ATR over the context timeframe (price units).
   double Atr(MqlRates &r[], int period, int shift)
   {
      int n = ArraySize(r);
      if(n - shift < period + 1) return 0.0;
      double atr = r[n - 1].high - r[n - 1].low;
      for(int i = n - 2; i >= shift; i--)
      {
         double hl = r[i].high - r[i].low;
         double hc = MathAbs(r[i].high - r[i + 1].close);
         double lc = MathAbs(r[i].low  - r[i + 1].close);
         double tr = MathMax(hl, MathMax(hc, lc));
         atr = atr + (tr - atr) / (double)period;
      }
      return atr;
   }

   void SetDiag(const string text)
   {
      m_lastDiag     = "HFT " + text;
      m_lastDiagTime = TimeCurrent();
   }

public:
   CHftScalpStrategyEngine(IMarketDataProvider *market)
   {
      m_market          = market;
      m_biasAI          = NULL;
      m_head            = 0;
      m_count           = 0;
      m_tf              = PERIOD_M1;
      m_intervalMs      = 250;
      m_windowSec       = 20;
      m_minSamples      = 12;
      m_entryZ          = 1.5;
      m_slAtrMult       = 0.35;
      m_rewardRatio     = 1.0;
      m_maxSpreadAtr    = 0.80;
      m_cooldownMs      = 1500;
      m_momentumConfirm = true;
      m_enabled         = false;
      m_lastEvalMs      = 0;
      m_lastSignalMs    = 0;
      m_lastDiag        = "";
      m_lastDiagTime    = 0;
      m_lastZ           = 0.0;
      m_lastSamples     = 0;

      m_symbol          = "";
      m_fortunaMode     = 0;
      m_signalTF        = PERIOD_M5;
      m_trendTF         = PERIOD_M15;
      m_rsiHandle       = INVALID_HANDLE;
      m_stochHandle     = INVALID_HANDLE;
      m_rsiPeriod       = 14;
      m_stochK          = 5;
      m_stochD          = 3;
      m_stochSlowing    = 3;
      m_rsiBuy          = 35.0;
      m_rsiSell         = 65.0;
      m_stochOversold   = 30.0;
      m_stochOverbought = 70.0;
      m_emaPeriod       = 50;
      m_useTrendFilter  = false;
      m_candleConfirm   = false;
      m_fortunaSlAtrMult   = 1.2;
      m_fortunaRewardRatio = 1.5;
      m_swingEvery      = 3;
      m_swingRewardMult = 3.0;
      m_swingSlAtrMult  = 1.5;
      m_signalSeq       = 0;
      m_dailyLock       = false;
      m_dailyTargetPct  = 0.5;
      m_dailyLossPct    = 1.0;
      m_maxTradesPerDay = 6;
      m_useVisionBias   = false;
      m_visionBiasDir   = 0;
      m_dayStamp        = 0;
      m_tradesToday     = 0;
       m_prevPosCount    = 0;
       m_forceClose      = false;
       m_dayPnl          = 0.0;
       m_dayPnlMs        = 0;
    }

   ~CHftScalpStrategyEngine()
   {
      if(m_rsiHandle != INVALID_HANDLE)
      {
         IndicatorRelease(m_rsiHandle);
         m_rsiHandle = INVALID_HANDLE;
      }
      if(m_stochHandle != INVALID_HANDLE)
      {
         IndicatorRelease(m_stochHandle);
         m_stochHandle = INVALID_HANDLE;
      }
   }

   void SetParameters(int intervalMs, ENUM_TIMEFRAMES tf, int windowSec, int minSamples,
                      double entryZ, double slAtrMult, double rewardRatio,
                      double maxSpreadAtr, int cooldownMs, bool momentumConfirm,
                      bool enabled)
   {
      m_tf              = tf;
      m_intervalMs      = (int)MathMax(50, intervalMs);
      m_windowSec       = (int)MathMax(1, windowSec);
      m_minSamples      = (int)MathMax(5, minSamples);
      m_entryZ          = MathMax(0.1, entryZ);
      m_slAtrMult       = MathMax(0.01, slAtrMult);
      m_rewardRatio     = MathMax(0.3, rewardRatio);
      m_maxSpreadAtr    = MathMax(0.05, maxSpreadAtr);
      m_cooldownMs      = (int)MathMax(0, cooldownMs);
      m_momentumConfirm = momentumConfirm;
      m_enabled         = enabled;
   }

   void SetVisionBias(IAIDecisionLayer *ai, const bool enabled)
   {
      m_biasAI = ai;
      m_useVisionBias = enabled && (ai != NULL);
   }

   void SetFortunaParameters(const string symbol, ENUM_TIMEFRAMES signalTF,
                             ENUM_TIMEFRAMES trendTF, int mode,
                             int rsiPeriod, double rsiBuy, double rsiSell,
                             int stochK, int stochD, int stochSlowing,
                             double stochOversold, double stochOverbought,
                             int emaPeriod, bool useTrendFilter, bool candleConfirm,
                             double slAtrMult, double rewardRatio,
                             bool dailyLock, double dailyTargetPct,
                             double dailyLossPct, int maxTradesPerDay,
                             int swingEvery, double swingRewardMult,
                             double swingSlAtrMult)
   {
      m_symbol            = (symbol != "") ? symbol : m_market.Symbol();
      m_signalTF          = signalTF;
      m_trendTF           = trendTF;
      m_fortunaMode       = (int)MathMax(0, MathMin(2, mode));
      m_rsiPeriod         = (int)MathMax(2, rsiPeriod);
      m_rsiBuy            = rsiBuy;
      m_rsiSell           = rsiSell;
      m_stochK            = (int)MathMax(1, stochK);
      m_stochD            = (int)MathMax(1, stochD);
      m_stochSlowing      = (int)MathMax(1, stochSlowing);
      m_stochOversold     = stochOversold;
      m_stochOverbought   = stochOverbought;
      m_emaPeriod         = (int)MathMax(2, emaPeriod);
      m_useTrendFilter    = useTrendFilter;
      m_candleConfirm     = candleConfirm;
      m_fortunaSlAtrMult  = MathMax(0.01, slAtrMult);
      m_fortunaRewardRatio = MathMax(0.1, rewardRatio);
      m_dailyLock         = dailyLock;
      m_dailyTargetPct    = MathMax(0.01, dailyTargetPct);
      m_dailyLossPct      = MathMax(0.01, dailyLossPct);
      m_maxTradesPerDay   = (int)MathMax(1, maxTradesPerDay);
      m_swingEvery        = (int)MathMax(2, swingEvery);
      m_swingRewardMult   = MathMax(1.01, swingRewardMult);
      m_swingSlAtrMult    = MathMax(0.01, swingSlAtrMult);

      if(m_rsiHandle != INVALID_HANDLE)
         IndicatorRelease(m_rsiHandle);
      if(m_stochHandle != INVALID_HANDLE)
         IndicatorRelease(m_stochHandle);
      m_rsiHandle   = INVALID_HANDLE;
      m_stochHandle = INVALID_HANDLE;
      if(m_fortunaMode != 0)
      {
         m_rsiHandle = iRSI(m_symbol, m_signalTF, m_rsiPeriod, PRICE_CLOSE);
         m_stochHandle = iStochastic(m_symbol, m_signalTF, m_stochK, m_stochD,
                                     m_stochSlowing, MODE_SMA, STO_LOWHIGH);
      }
      ResetDailyState();
   }

   bool IsEnabled() const { return m_enabled; }
   void SetEnabled(const bool enabled) { m_enabled = enabled; }
   bool ShouldCloseAll() const { return m_forceClose; }
   int  TradesToday() const { return m_tradesToday; }
   double DayPnl() const { return m_dayPnl; }
   double LastZ() const { return m_lastZ; }
   int LastSamples() const { return m_lastSamples; }

   bool GetLastDiag(string &text, datetime &t) const
   {
      if(m_lastDiag == "")
         return false;
      text = m_lastDiag;
      t    = m_lastDiagTime;
      return true;
   }

   int CountHftPositions() const
   {
      int n = 0;
      const string sym = m_market.Symbol();
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket == 0)
            continue;
         if(PositionGetString(POSITION_SYMBOL) != sym)
            continue;
         if(!IsHftMagic(PositionGetInteger(POSITION_MAGIC)))
            continue;
         n++;
      }
      return n;
   }

   double DailyPnlNow() const
   {
      const string sym = m_market.Symbol();
      datetime start = StringToTime(TimeToString(TimeCurrent(), TIME_DATE));
      double pnl = 0.0;
      if(HistorySelect(start, TimeCurrent() + 60))
      {
         for(int i = 0; i < HistoryDealsTotal(); i++)
         {
            ulong ticket = HistoryDealGetTicket(i);
            if(ticket == 0)
               continue;
            if(HistoryDealGetString(ticket, DEAL_SYMBOL) != sym)
               continue;
            if(!IsHftMagic(HistoryDealGetInteger(ticket, DEAL_MAGIC)))
               continue;
            pnl += HistoryDealGetDouble(ticket, DEAL_PROFIT)
                 + HistoryDealGetDouble(ticket, DEAL_SWAP)
                 + HistoryDealGetDouble(ticket, DEAL_COMMISSION);
         }
      }
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket == 0)
            continue;
         if(PositionGetString(POSITION_SYMBOL) != sym)
            continue;
         if(!IsHftMagic(PositionGetInteger(POSITION_MAGIC)))
            continue;
         pnl += PositionGetDouble(POSITION_PROFIT)
              + PositionGetDouble(POSITION_SWAP);
      }
      return pnl;
   }

    void ResetDailyState()
    {
       m_dayStamp = 0;
       m_tradesToday = 0;
       m_prevPosCount = CountHftPositions();
       m_forceClose = false;
       m_dayPnl = 0.0;
       m_dayPnlMs = 0;
    }

    void RefreshDailyState()
    {
       datetime today = StringToTime(TimeToString(TimeCurrent(), TIME_DATE));
       if(today != m_dayStamp)
       {
          m_dayStamp = today;
          m_tradesToday = 0;
          m_prevPosCount = CountHftPositions();
          m_forceClose = false;
          m_dayPnlMs = 0;      // new day: rescan immediately
       }
       int cnt = CountHftPositions();
       if(cnt > m_prevPosCount)
          m_tradesToday += cnt - m_prevPosCount;
       m_prevPosCount = cnt;

       if(!m_dailyLock)
          return;
       // DailyPnlNow() scans today's deals + open positions: throttle the
       // history scan to at most once a second (this runs per tick).
       uint nowMs = GetTickCount();
       if(m_dayPnlMs != 0 && nowMs - m_dayPnlMs < 1000)
          return;
       m_dayPnlMs = nowMs;
       m_dayPnl = DailyPnlNow();
      double bal = AccountInfoDouble(ACCOUNT_BALANCE);
      if(bal <= 0.0)
         return;
      if(m_dayPnl >= bal * m_dailyTargetPct / 100.0)
      {
         if(!m_forceClose)
            Print("[HFT] DAILY TARGET LOCKED dayPnl=", DoubleToString(m_dayPnl, 2));
         m_forceClose = true;
      }
      else if(m_dayPnl <= -(bal * m_dailyLossPct / 100.0))
      {
         if(!m_forceClose)
            Print("[HFT] DAILY STOP dayPnl=", DoubleToString(m_dayPnl, 2));
         m_forceClose = true;
      }
   }

   int FortunaDirection()
   {
      if(m_rsiHandle == INVALID_HANDLE || m_stochHandle == INVALID_HANDLE)
         return 0;
      double rsi[], k[], d[];
      ArraySetAsSeries(rsi, true);
      ArraySetAsSeries(k, true);
      ArraySetAsSeries(d, true);
      if(CopyBuffer(m_rsiHandle, 0, 1, 1, rsi) < 1)
         return 0;
      if(CopyBuffer(m_stochHandle, 0, 1, 1, k) < 1)
         return 0;
      if(CopyBuffer(m_stochHandle, 1, 1, 1, d) < 1)
         return 0;

      bool buy  = (rsi[0] < m_rsiBuy && k[0] < m_stochOversold && d[0] < m_stochOversold);
      bool sell = (rsi[0] > m_rsiSell && k[0] > m_stochOverbought && d[0] > m_stochOverbought);
      if(buy == sell)
         return 0;

      if(m_candleConfirm)
      {
         MqlRates sig[];
         if(!m_market.GetRates(m_signalTF, sig, 5) || ArraySize(sig) < 3)
            return 0;
         if(buy && !(sig[1].close > sig[1].open))
            return 0;
         if(sell && !(sig[1].close < sig[1].open))
            return 0;
      }

      if(m_useTrendFilter)
      {
         MqlRates tr[];
         if(!m_market.GetRates(m_trendTF, tr, m_emaPeriod + 5) || ArraySize(tr) < m_emaPeriod + 2)
            return 0;
         double ema = tr[ArraySize(tr) - 1].close;
         for(int i = ArraySize(tr) - 2; i >= 1; i--)
            ema = (tr[i].close * 2.0 + ema * (m_emaPeriod - 1)) / (m_emaPeriod + 1.0);
         if(buy && tr[1].close <= ema)
            return 0;
         if(sell && tr[1].close >= ema)
            return 0;
      }
      return buy ? 1 : -1;
   }

   //+------------------------------------------------------------------+
   //| Capture the tick mid into the ring buffer (call on every tick).  |
   //+------------------------------------------------------------------+
   void Observe(const double bid, const double ask)
   {
      if(bid <= 0.0 || ask <= 0.0 || ask < bid)
         return;
      RefreshDailyState();
      m_mid[m_head]  = 0.5 * (bid + ask);
      m_time[m_head] = TimeCurrent();
      m_head = (m_head + 1) % HFT_BUF_SIZE;
      if(m_count < HFT_BUF_SIZE)
         m_count++;
   }

   //+------------------------------------------------------------------+
   //| Throttle gate: true at most once per InpHftIntervalMs.            |
   //+------------------------------------------------------------------+
   bool Ready()
   {
      if(!m_enabled)
         return false;
      uint now = GetTickCount();
      if(m_lastEvalMs != 0 && (now - m_lastEvalMs) < (uint)m_intervalMs)
         return false;
      m_lastEvalMs = now;
      return true;
   }

   //+------------------------------------------------------------------+
   //| IEntryStrategy: Evaluate the micro setup                          |
   //+------------------------------------------------------------------+
   TradeSignal Evaluate() override
   {
      TradeSignal s;
      s.type = SIGNAL_NONE; s.entryPrice = 0.0; s.stopLoss = 0.0;
      s.takeProfit = 0.0; s.rrRatio = 0.0; s.highProb = false;
      s.confidence = 0; s.reason = "";
      if(!m_enabled)
         return s;

      RefreshDailyState();
      if(m_forceClose)
      {
         SetDiag("daily lock dayPnl=" + DoubleToString(m_dayPnl, 2));
         return s;
      }
      if(m_dailyLock && m_tradesToday >= m_maxTradesPerDay)
      {
         SetDiag("max trades " + IntegerToString(m_tradesToday));
         return s;
      }

      int fortunaDir = 0;
      if(m_fortunaMode != 0)
         fortunaDir = FortunaDirection();

      double bid = m_market.Bid();
      double ask = m_market.Ask();
      if(bid <= 0.0 || ask <= 0.0 || ask < bid)
         return s;

      string symbol = m_market.Symbol();
      double point  = SymbolInfoDouble(symbol, SYMBOL_POINT);
      if(point <= 0.0)
         return s;
      int digits = (int)SymbolInfoInteger(symbol, SYMBOL_DIGITS);

      MqlRates rates[];
      if(!m_market.GetRates(m_tf, rates, 100))
      {
         SetDiag("no rates");
         return s;
      }
      if(ArraySize(rates) < 20)
      {
         SetDiag("rates warmup");
         return s;
      }
      double atr = Atr(rates, 14, 1);
      if(atr <= 0.0)
      {
         SetDiag("atr=0");
         return s;
      }

      double spreadPrice = ask - bid;
      if(spreadPrice > atr * m_maxSpreadAtr)
      {
         SetDiag(StringFormat("spread %.3f > %.3f (%.0f%% ATR)",
                              spreadPrice, atr * m_maxSpreadAtr,
                              100.0 * spreadPrice / atr));
         return s;
      }

      //--- Collect mid samples within the micro window (newest -> oldest)
      datetime cutoff = TimeCurrent() - m_windowSec;
      int    n = 0;
      double sum = 0.0;
      double lastMid = 0.0, prevMid = 0.0;
      int idx = (m_head - 1 + HFT_BUF_SIZE) % HFT_BUF_SIZE;
      for(int k = 0; k < m_count; k++)
      {
         if(m_time[idx] < cutoff)
            break;
         double v = m_mid[idx];
         if(n == 0)
            lastMid = v;
         else if(n == 1)
            prevMid = v;
         sum += v;
         n++;
         idx = (idx - 1 + HFT_BUF_SIZE) % HFT_BUF_SIZE;
      }
      m_lastSamples = n;
      if(n < m_minSamples)
      {
         SetDiag(StringFormat("warmup %d/%d", n, m_minSamples));
         return s;
      }

      double mean = sum / n;
      double var  = 0.0;
      idx = (m_head - 1 + HFT_BUF_SIZE) % HFT_BUF_SIZE;
      for(int k = 0; k < n; k++)
      {
         double d = m_mid[idx] - mean;
         var += d * d;
         idx = (idx - 1 + HFT_BUF_SIZE) % HFT_BUF_SIZE;
      }
      double std = MathSqrt(var / (double)n);
      if(std <= point * 0.1)
      {
         SetDiag("flat market");
         return s;
      }

      double mid = 0.5 * (bid + ask);
      double z   = (mid - mean) / std;
      m_lastZ    = z;

      if(m_fortunaMode != 1 && z > -m_entryZ && z < m_entryZ)
      {
         SetDiag(StringFormat("z=%.2f n=%d fort=%d", z, n, fortunaDir));
         return s;
      }

      int zDir = (z <= -m_entryZ) ? 1 : ((z >= m_entryZ) ? -1 : 0);
      int dir = 0;
      if(m_fortunaMode == 0)
         dir = zDir;
      else if(m_fortunaMode == 1)
         dir = fortunaDir;
      else
      {
         if(fortunaDir == 0 || zDir != fortunaDir)
         {
            SetDiag(StringFormat("no confluence z=%d fort=%d", zDir, fortunaDir));
            return s;
         }
         dir = fortunaDir;
      }
      m_visionBiasDir = 0;
      if(m_useVisionBias && m_biasAI != NULL)
      {
         AISignal bias;
         if(m_biasAI.GetSignal(bias) && bias.valid && bias.direction != 0)
            m_visionBiasDir = (bias.direction > 0) ? 1 : -1;
      }
      if(dir == 0)
      {
         SetDiag(StringFormat("no signal z=%.2f n=%d fort=%d vb=%d", z, n, fortunaDir, m_visionBiasDir));
         return s;
      }
      if(m_useVisionBias && m_visionBiasDir != 0 && dir != m_visionBiasDir)
      {
         SetDiag(StringFormat("vision bias blocks dir=%d vb=%d z=%.2f", dir, m_visionBiasDir, z));
         return s;
      }

      uint now = GetTickCount();
      if(m_lastSignalMs != 0 && (now - m_lastSignalMs) < (uint)m_cooldownMs)
      {
         SetDiag(StringFormat("cooldown z=%.2f", z));
         return s;
      }

      bool buy  = (dir > 0);
      bool sell = (dir < 0);

      if(m_momentumConfirm && m_fortunaMode != 1)
      {
         if(buy && !(lastMid >= prevMid))
         {
            SetDiag(StringFormat("no turn z=%.2f", z));
            return s;
         }
         if(sell && !(lastMid <= prevMid))
         {
            SetDiag(StringFormat("no turn z=%.2f", z));
            return s;
         }
      }

      m_signalSeq++;
      bool swing = (m_signalSeq % m_swingEvery == 0);
      double baseRr = (m_fortunaMode == 0) ? m_rewardRatio : m_fortunaRewardRatio;
      double slMult = swing ? m_swingSlAtrMult
                            : ((m_fortunaMode == 0) ? m_slAtrMult : m_fortunaSlAtrMult);
      double rr     = swing ? baseRr * m_swingRewardMult : baseRr;
      double slPrice = MathMax(atr * slMult, spreadPrice * 2.0 + point * 5.0);
      double tpPrice = MathMax(slPrice * rr, spreadPrice * 3.0 + point * 10.0);

      double entry = buy ? ask : bid;
      double sl = buy ? (entry - slPrice) : (entry + slPrice);
      double tp = buy ? (entry + tpPrice) : (entry - tpPrice);

      s.type       = buy ? SIGNAL_BUY : SIGNAL_SELL;
      s.entryPrice = NormalizeDouble(entry, digits);
      s.stopLoss   = NormalizeDouble(sl, digits);
      s.takeProfit = NormalizeDouble(tp, digits);
      s.rrRatio    = (slPrice > 0.0) ? (tpPrice / slPrice) : 0.0;
      s.confidence = (int)MathMin(7.0, 4.0 + MathAbs(z) + (m_fortunaMode != 0 ? 1.0 : 0.0));
      s.highProb   = swing;
      s.reason     = StringFormat("HFT F%d %s %s z=%.2f n=%d atr=%.3f spr=%.3f sl=%.3f tp=%.3f vb=%d",
                                  m_fortunaMode, swing ? "SWING" : "SCALP",
                                  buy ? "LONG" : "SHORT", z, n, atr,
                                  spreadPrice, slPrice, tpPrice, m_visionBiasDir);

      m_lastSignalMs = now;
      SetDiag(StringFormat("SIGNAL F%d %s %s z=%.2f vb=%d", m_fortunaMode,
                           swing ? "SWING" : "SCALP", buy ? "LONG" : "SHORT", z, m_visionBiasDir));
      return s;
   }
};

#endif   // HFT_SCALP_STRATEGY_ENGINE_MQH
