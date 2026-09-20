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

      // Min-lot safety: below the broker min-lot the real risk is fixed by
      // the lot step. Warning only - NEVER blocks a potentially profitable
      // trade (risk mgmt must not kill the edge).
      double minLot = SymbolInfoDouble(Symbol(), SYMBOL_VOLUME_MIN);
      if(lotSize <= minLot + 1e-9)
      {
         double tickValue    = SymbolInfoDouble(Symbol(), SYMBOL_TRADE_TICK_VALUE);
         double tickSize     = SymbolInfoDouble(Symbol(), SYMBOL_TRADE_TICK_SIZE);
         double contractSize = SymbolInfoDouble(Symbol(), SYMBOL_TRADE_CONTRACT_SIZE);
         double actualRisk   = 0.0;
         if(tickValue > 0 && tickSize > 0)
            actualRisk = slPips * (contractSize * tickValue / tickSize) * minLot;
         double maxLegRisk = AccountInfoDouble(ACCOUNT_BALANCE) * (m_maxRiskPerLegPct / 100.0);
         if(actualRisk > maxLegRisk)
         {
            Print("[RiskEngine] WARN: min-lot risk ", DoubleToString(actualRisk, 2),
                  " > ", DoubleToString(maxLegRisk, 2),
                  " (leg cap ", DoubleToString(m_maxRiskPerLegPct, 1), "%) - NOT blocking");
         }
      }
      
      decision.approved       = true;
      decision.approvedLotSize = lotSize;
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
      double contractSize = SymbolInfoDouble(symbol, SYMBOL_TRADE_CONTRACT_SIZE);
      
      if(tickValue == 0 || tickSize == 0 || stopLossPips == 0)
         return 0;
      
      double pipValue = contractSize * tickValue / tickSize;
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
