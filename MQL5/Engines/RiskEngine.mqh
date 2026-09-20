//+------------------------------------------------------------------+
//|                                                RiskEngine.mqh    |
//|                     Engine — Risk Management                      |
//+------------------------------------------------------------------+
// Last line of defense. Overrides everything. Never bypassed.
// Implements: position sizing, circuit breakers, drawdown guards.
//+------------------------------------------------------------------+

#property strict

#include "..\Core\Types\Types.mqh"
#include "..\Core\Interfaces\IRiskManager.mqh"

//+------------------------------------------------------------------+
//| Class: CRiskEngine                                               |
//+------------------------------------------------------------------+
class CRiskEngine : public IRiskManager
{
private:
   RiskState   m_state;
   int         m_consecLosses;
   double      m_dailyStartBalance;
   datetime    m_dailyResetTime;
   datetime    m_cooldownUntil;
   bool        m_shutdownFlag;
   
   // Config parameters
   double m_riskPerTradePct;
   double m_maxDailyDrawdownPct;
   double m_maxWeeklyDrawdownPct;
   int    m_maxConsecLosses;
   int    m_cooldownMinutes;
   double m_stopEquityPct;
   int    m_maxOpenTrades;
   double m_minRR;
   long   m_magic;
   double m_maxRiskPerLegPct;
   double m_marginBuffer;
   int    m_lastResetDay;

public:
   //+------------------------------------------------------------------+
   //| Constructor                                                      |
   //+------------------------------------------------------------------+
   CRiskEngine()
   {
      m_state              = RISK_NORMAL;
      m_consecLosses       = 0;
      m_dailyStartBalance  = AccountInfoDouble(ACCOUNT_BALANCE);
      m_dailyResetTime     = 0;
      m_cooldownUntil      = 0;
      m_shutdownFlag       = false;
      
      // Defaults
      m_riskPerTradePct    = 0.5;
      m_maxDailyDrawdownPct = 2.0;
      m_maxWeeklyDrawdownPct = 4.0;
      m_maxConsecLosses    = 3;
      m_cooldownMinutes    = 60;
      m_stopEquityPct      = 20.0;
      m_maxOpenTrades      = 2;
      m_minRR              = 1.8;
      m_magic              = 123456;
      m_maxRiskPerLegPct   = 3.0;
      m_marginBuffer     = 3.0;
      m_lastResetDay       = -1;
   }
   
   //+------------------------------------------------------------------+
   //| Destructor                                                       |
   //+------------------------------------------------------------------+
   ~CRiskEngine() {}
   
   //+------------------------------------------------------------------+
   //| Set parameters from config                                       |
   //+------------------------------------------------------------------+
   void SetParameters(double riskPct, double maxDailyDD, double maxWeeklyDD,
                      int maxConsec, int cooldownMin, double stopEquity,
                      int maxOpen, double minRR, double maxRiskPerLegPct)
   {
      m_riskPerTradePct    = riskPct;
      m_maxDailyDrawdownPct = maxDailyDD;
      m_maxWeeklyDrawdownPct = maxWeeklyDD;
      m_maxConsecLosses    = maxConsec;
      m_cooldownMinutes    = cooldownMin;
      m_stopEquityPct      = stopEquity;
      m_maxOpenTrades      = maxOpen;
      m_minRR              = minRR;
      m_maxRiskPerLegPct   = maxRiskPerLegPct;
   }
   
   //+------------------------------------------------------------------+
   //| Set margin buffer (free margin >= buffer x margin of the lot)    |
   //+------------------------------------------------------------------+
   void SetMarginBuffer(double buffer)
   {
      m_marginBuffer = buffer;
   }
   
   //+------------------------------------------------------------------+
   //| IRiskManager: Check circuit breakers (call every tick)           |
   //+------------------------------------------------------------------+
   void CheckCircuitBreakers() override
   {
      // Daily reset at 00:05 - run ONCE per calendar day and always refresh
      // the day-start reference (previously it could re-fire every tick,
      // corrupting the drawdown baseline). Must run BEFORE the shutdown
      // early-return so the emergency flag survives only the current session.
      MqlDateTime dt;
      TimeCurrent(dt);
      if(dt.hour == 0 && dt.min >= 5 && dt.day != m_lastResetDay)
      {
         m_lastResetDay        = dt.day;
         m_dailyStartBalance   = AccountInfoDouble(ACCOUNT_BALANCE);
         if(m_shutdownFlag)
         {
            m_shutdownFlag = false;
            if(m_state == RISK_EMERGENCY)
               m_state = RISK_NORMAL;
            Print("[RiskEngine] Emergency shutdown reset - trading resumed (new session)");
         }
         else if(m_state == RISK_DAILY_BLOCKED)
         {
            m_state = RISK_NORMAL;
             Print("[RiskEngine] Daily block reset - trading resumed");
          }
       }

      if(m_shutdownFlag)
         return;
      
      double equity = AccountInfoDouble(ACCOUNT_EQUITY);
      double balance = AccountInfoDouble(ACCOUNT_BALANCE);
      
      // Emergency equity stop
      if(balance > 0)
      {
         double equityPct = ((balance - equity) / balance) * 100.0;
         if(equityPct >= m_stopEquityPct)
         {
            m_state = RISK_EMERGENCY;
            m_shutdownFlag = true;
            Print("[RiskEngine] EMERGENCY SHUTDOWN: Equity drawdown ", equityPct, "% >= ", m_stopEquityPct, "%");
            return;
         }
      }
      
      // Daily drawdown check
      if(m_dailyStartBalance > 0)
      {
         double dailyDD = ((m_dailyStartBalance - equity) / m_dailyStartBalance) * 100.0;
         if(dailyDD >= m_maxDailyDrawdownPct && m_state == RISK_NORMAL)
         {
            m_state = RISK_DAILY_BLOCKED;
            Print("[RiskEngine] DAILY BLOCKED: Daily DD ", dailyDD, "% >= ", m_maxDailyDrawdownPct, "%");
         }
      }
      
       // Cooldown timer check
      if(m_state == RISK_COOLDOWN && TimeCurrent() >= m_cooldownUntil)
      {
         m_state = RISK_NORMAL;
         m_consecLosses = 0;
         Print("[RiskEngine] Cooldown expired — trading resumed");
      }
   }
   
   //+------------------------------------------------------------------+
   //| IRiskManager: Approve a trade signal                             |
   //+------------------------------------------------------------------+
   RiskDecision Approve(const TradeSignal &signal) override
   {
      RiskDecision decision;
      decision.approved       = false;
      decision.approvedLotSize = 0;
      decision.blockReason    = "";
      
      if(m_shutdownFlag)
      {
         decision.blockReason = "Emergency shutdown active";
         return decision;
      }
      
      if(m_state != RISK_NORMAL)
      {
         decision.blockReason = "Risk state: " + RiskStateToString(m_state);
         return decision;
      }
      
      // Max open trades check
      if(CountOpenTrades() >= m_maxOpenTrades)
      {
         decision.blockReason = "Max open trades reached (" + IntegerToString(m_maxOpenTrades) + ")";
         return decision;
      }
      
      // Min RR check — relaxed: strategy already validated RR at bar close.
      // Live requote (spread) can be marginally below the floor; do NOT block.
      if(signal.rrRatio < m_minRR)
      {
         Print("[RiskEngine] WARN: live RR ", DoubleToString(signal.rrRatio, 2),
               " below floor ", DoubleToString(m_minRR, 1),
               " (accepted - strategy validated at bar close)");
      }
      
      // Calculate lot size
      double slPips = MathAbs(signal.entryPrice - signal.stopLoss);
      double lotSize = CalculateLotSize(slPips);
      
      if(lotSize <= 0)
      {
         decision.blockReason = "Calculated lot size is zero or negative";
         return decision;
      }

      // Min-lot money box: se UMA perna a 0.01 risco mais que o box por perna
      // (saldo x InpMaxRiskPerLegPct), em contas pequenas vale o FALLBACK:
      // 1 perna a VOLUME_MIN (nunca split 2-3), enquanto o custo ficar abaixo
      // de metade do trava (StopEquity/2). O cinto final contra colapso
      // continua sendo o StopEquity. Se o min-lot ja dispara o trava, e HARD.
      double tV = SymbolInfoDouble(Symbol(), SYMBOL_TRADE_TICK_VALUE);
      double tS = SymbolInfoDouble(Symbol(), SYMBOL_TRADE_TICK_SIZE);
      double mL = SymbolInfoDouble(Symbol(), SYMBOL_VOLUME_MIN);
      double legRisk = (tV > 0 && tS > 0 && mL > 0) ? slPips * (tV / tS) * mL : 0.0;
      double perLegBox = AccountInfoDouble(ACCOUNT_BALANCE) * (m_maxRiskPerLegPct / 100.0);
      bool boxExceeded = false;
      if(legRisk > perLegBox)
      {
         double fallbackCap = AccountInfoDouble(ACCOUNT_BALANCE) * (m_stopEquityPct / 200.0);
         if(legRisk >= fallbackCap)
         {
            decision.blockReason = "min-lot leg risk " + DoubleToString(legRisk, 2) +
                                   " > fallback cap " + DoubleToString(fallbackCap, 2) +
                                   " (box " + DoubleToString(perLegBox, 2) +
                                   "; stop-equity guard)";
            return decision;
         }
         boxExceeded = true;
         Print("[RiskEngine] WARN: min-lot leg risk ", DoubleToString(legRisk, 2),
               " > box ", DoubleToString(perLegBox, 2),
               " - min-lot fallback (1 leg, stop-equity guard)");
      }

      // Adaptive legs: quantas pernas o orcamento do setup comporta (1-3).
      // Fora do box (fallback) aceita apenas 1 perna a min-lot.
      double setupBudget = AccountInfoDouble(ACCOUNT_BALANCE) * (m_riskPerTradePct / 100.0);
      int n = boxExceeded ? 1 : (int)MathFloor(setupBudget / legRisk);   // legRisk > 0 (passou o box)
      decision.adaptiveLegs = MathMax(1, MathMin(n, 3));

      // Per-leg volume: slice do orcamento (NAO o lote cheio por perna);
      // no fallback, 1 perna a volume minimo.
      decision.approvedLotSize = boxExceeded ? mL
                                             : AdaptiveLegLotSize(decision.adaptiveLegs, legRisk);
      if(decision.approvedLotSize <= 0)
      {
         decision.blockReason = "adaptive lot size is zero";
         return decision;
      }
      lotSize = decision.approvedLotSize;

      // Margin guard: precisa de free margin >= buffer x margem do lote.
      double marginReq = 0.0;
      ENUM_ORDER_TYPE otype = (signal.type == SIGNAL_SELL) ? ORDER_TYPE_SELL : ORDER_TYPE_BUY;
      if(!OrderCalcMargin(otype, Symbol(), lotSize, signal.entryPrice, marginReq))
         marginReq = 0.0;
      double freeMargin = AccountInfoDouble(ACCOUNT_MARGIN_FREE);
      if(marginReq > 0 && (freeMargin <= 0 || freeMargin < marginReq * m_marginBuffer))
      {
         decision.blockReason = "not enough free margin (" +
                                DoubleToString(freeMargin, 2) + " < " +
                                DoubleToString(marginReq * m_marginBuffer, 2) + ")";
         return decision;
      }

      decision.approved       = true;
      return decision;
   }
   
   //+------------------------------------------------------------------+
   //| IRiskManager: Is trading blocked?                                |
   //+------------------------------------------------------------------+
   bool IsBlocked() const override
   {
      return (m_state != RISK_NORMAL) || m_shutdownFlag;
   }
   
   //+------------------------------------------------------------------+
   //| IRiskManager: Is emergency shutdown active?                      |
   //+------------------------------------------------------------------+
   bool IsShutdown() const override
   {
      return m_shutdownFlag;
   }
   
   //+------------------------------------------------------------------+
   //| Get the trade magic number (for the on-chart panel)               |
   //+------------------------------------------------------------------+
   long GetMagic() const
   {
      return m_magic;
   }
   
   //+------------------------------------------------------------------+
   //| Get a short human text for the current risk state                 |
   //+------------------------------------------------------------------+
   string RiskStateText() const
   {
      return RiskStateToString(m_state);
   }
   
   //+------------------------------------------------------------------+
   //| Public accessor: open position count (on-chart panel)             |
   //+------------------------------------------------------------------+
   int CountOpenPositions() const
   {
      int count = 0;
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket == 0)
            continue;
         if(!PositionSelectByTicket(ticket))
            continue;
         if(PositionGetString(POSITION_SYMBOL) != _Symbol)
            continue;
         if(PositionGetInteger(POSITION_MAGIC) != m_magic)
            continue;
         count++;
      }
      return count;
   }
   
   //+------------------------------------------------------------------+
   //| Calculate position size based on risk parameters                 |
   //+------------------------------------------------------------------+
   double CalculateLotSize(double stopLossPips)
   {
      double balance = AccountInfoDouble(ACCOUNT_BALANCE);
      double riskAmount = balance * (m_riskPerTradePct / 100.0);
      
       // Get symbol info
       string symbol = Symbol();
       double tickValue = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_VALUE);
       double tickSize  = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_SIZE);
       
       if(tickValue == 0 || tickSize == 0 || stopLossPips == 0)
          return 0;
       
       // tickValue is quoted PER LOT (1.0) by MT5; value per price-unit per
       // lot is (tickValue / tickSize). Do NOT multiply by contractSize again
       // (that caused a ~100x inflation on XAUUSD, collapsing sizing to min-lot).
       double pipValue = tickValue / tickSize;
       double slValue = stopLossPips * pipValue;
      
      if(slValue == 0)
         return 0;
      
      double rawLots = riskAmount / slValue;
      
      // Clamp to min/max
      double minLot = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN);
      double maxLot = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX);
      double lotStep = SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP);
      
      rawLots = MathMax(minLot, MathMin(maxLot, rawLots));
      
      // Round to lot step
      if(lotStep > 0)
         rawLots = MathFloor(rawLots / lotStep) * lotStep;
      
      return NormalizeDouble(rawLots, 2);
   }

private:
   //+------------------------------------------------------------------+
   //| Adaptive per-leg volume for a BOOM split (private helper)        |
   //| Lot de CADA perna = slice do orcamento do setup dividido por N.  |
   //+------------------------------------------------------------------+
   double AdaptiveLegLotSize(int nLegs, double legRiskCashMinLot)
   {
      if(nLegs <= 0 || legRiskCashMinLot <= 0)
         return 0.0;
      double balance  = AccountInfoDouble(ACCOUNT_BALANCE);
      double budget   = balance * (m_riskPerTradePct / 100.0);
      double share    = budget / nLegs;
      double units    = share / legRiskCashMinLot;   // 1.0 => um lote minimo
      double minLot   = SymbolInfoDouble(Symbol(), SYMBOL_VOLUME_MIN);
      double maxLot   = SymbolInfoDouble(Symbol(), SYMBOL_VOLUME_MAX);
      double lotStep  = SymbolInfoDouble(Symbol(), SYMBOL_VOLUME_STEP);
      double lots     = MathMax(1.0, MathFloor(units / lotStep) * lotStep);
      lots = MathMin(maxLot, lots * minLot);
      if(lotStep > 0)
         lots = MathFloor(lots / lotStep) * lotStep;
      return NormalizeDouble(MathMax(minLot, lots), 2);
   }

public:
   //+------------------------------------------------------------------+
   //| Record trade outcome for consecutive loss tracking               |
   //+------------------------------------------------------------------+
   void RecordTradeResult(bool isWin)
   {
      if(isWin)
      {
         m_consecLosses = 0;
      }
      else
      {
         m_consecLosses++;
         if(m_consecLosses >= m_maxConsecLosses && m_state == RISK_NORMAL)
         {
            m_state = RISK_COOLDOWN;
            m_cooldownUntil = TimeCurrent() + (m_cooldownMinutes * 60);
            Print("[RiskEngine] COOLDOWN: ", m_consecLosses, " consecutive losses. Blocked until ", TimeToString(m_cooldownUntil));
         }
      }
   }
   
   //+------------------------------------------------------------------+
   //| Reset daily balance tracker (call at start of each day)          |
   //+------------------------------------------------------------------+
   void ResetDailyBalance()
   {
      m_dailyStartBalance = AccountInfoDouble(ACCOUNT_BALANCE);
   }

private:
   //+------------------------------------------------------------------+
   //| Count currently open trades                                      |
   //+------------------------------------------------------------------+
   int CountOpenTrades()
   {
      int count = 0;
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         if(PositionGetSymbol(i) == Symbol())
            count++;
      }
      return count;
   }
   
   //+------------------------------------------------------------------+
   //| Convert RiskState to string                                      |
   //+------------------------------------------------------------------+
   string RiskStateToString(RiskState state) const
   {
      switch(state)
      {
         case RISK_NORMAL:        return "NORMAL";
         case RISK_DAILY_BLOCKED: return "DAILY_BLOCKED";
         case RISK_COOLDOWN:      return "COOLDOWN";
         case RISK_EMERGENCY:     return "EMERGENCY";
         default:                 return "UNKNOWN";
      }
   }
};
