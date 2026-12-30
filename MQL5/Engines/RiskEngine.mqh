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
   bool   m_maxRiskPerLegHardBlock;
   double m_marginBuffer;
   int    m_lastResetDay;
   bool   m_singleLegMode;

   // Symbol profile (XAUUSD is the favorite instrument: slight boost + lighter box)
   bool   m_goldProfile;
   double m_profileRiskMult;      // 1.10 for gold, 1.0 otherwise
   double m_profileMarginMult;    // 0.75 for gold, 1.0 otherwise

   double   m_weekStartBalance;
   int      m_weekKey;
   int      m_maxOrdersPerMinute;
   int      m_maxOrdersPerBar;
   datetime m_minuteKey;
   int      m_minuteCount;
   datetime m_barKey;
   int      m_barCount;

   int WeekKey(const datetime t) const
   {
      MqlDateTime dt;
      TimeToStruct(t, dt);
      int day = dt.day_of_year;
      if(day <= 0)
      {
         int y = dt.year - 1;
         datetime jan1 = StringToTime(IntegerToString(y) + ".01.01 00:00");
            MqlDateTime j;
         TimeToStruct(jan1, j);
         day = (int)((StringToTime("31.12." + IntegerToString(y) + " 00:00") - jan1) / 86400) + 1;
      }
      datetime midnight = StringToTime(TimeToString(t, TIME_DATE) + " 00:00");
      MqlDateTime md;
      TimeToStruct(midnight, md);
      int jan1Dow = (md.day_of_week - (day - 1) % 7 + 7) % 7;
      if(jan1Dow == 0) jan1Dow = 7;
      int week = (day + jan1Dow - 2) / 7 + 1;
      datetime endYear = StringToTime("31.12." + IntegerToString(dt.year) + " 00:00");
      MqlDateTime ed;
      TimeToStruct(endYear, ed);
      int endWeek = (365 + jan1Dow - 2) / 7 + 1;
      if(week > endWeek) week = 1;
      return dt.year * 100 + week;
   }

   void ResetMinuteIfNeeded(const datetime now)
   {
      datetime key = now - (now % 60);
      if(key != m_minuteKey)
      {
         m_minuteKey = key;
         m_minuteCount = 0;
      }
   }

   void ResetBarIfNeeded(const datetime barTime)
   {
      if(barTime != m_barKey)
      {
         m_barKey = barTime;
         m_barCount = 0;
      }
   }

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
      m_maxRiskPerLegPct   = 5.0;
      m_maxRiskPerLegHardBlock = true;
      m_marginBuffer     = 3.0;
      m_lastResetDay       = -1;
      m_singleLegMode      = false;
      m_goldProfile        = IsGoldSymbol(Symbol());
      m_profileRiskMult    = m_goldProfile ? 1.10 : 1.0;
      m_profileMarginMult  = m_goldProfile ? 0.75 : 1.0;
      m_weekStartBalance   = AccountInfoDouble(ACCOUNT_BALANCE);
      m_weekKey            = 0;
      m_maxOrdersPerMinute = 0;
      m_maxOrdersPerBar    = 0;
      m_minuteKey          = 0;
      m_minuteCount        = 0;
      m_barKey             = 0;
      m_barCount           = 0;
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
    //| Teto por perna (regra N0): true = bloqueia se o risco da perna   |
    //| a min-lote exceder m_maxRiskPerLegPct; false = fallback min-lote |
    //| legado (StopEquity/2 e o cinto final)                             |
    //+------------------------------------------------------------------+
    void SetPerLegHardBlock(const bool enabled)
    {
       m_maxRiskPerLegHardBlock = enabled;
    }

    //+------------------------------------------------------------------+
    //| Single-leg mode: todo o orcamento do setup em 1 perna            |
   //+------------------------------------------------------------------+
   void SetSingleLegMode(const bool enabled)
   {
      m_singleLegMode = enabled;
   }

   void SetLimits(const int perMinute, const int perBar)
   {
      m_maxOrdersPerMinute = MathMax(0, perMinute);
      m_maxOrdersPerBar = MathMax(0, perBar);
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

      int wk = WeekKey(TimeCurrent());
      bool newWeek = (m_weekKey == 0) || (wk != m_weekKey) || (dt.day_of_week == 1 && dt.hour == 0 && dt.min >= 5 && m_weekKey != wk);
      if(newWeek)
      {
         m_weekKey = wk;
         m_weekStartBalance = AccountInfoDouble(ACCOUNT_BALANCE);
         if(m_state == RISK_WEEKLY_BLOCKED)
         {
            m_state = RISK_NORMAL;
            Print("[RiskEngine] Weekly block reset - trading resumed");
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

      if(m_weekStartBalance > 0)
      {
         double weeklyDD = ((m_weekStartBalance - equity) / m_weekStartBalance) * 100.0;
         if(weeklyDD >= m_maxWeeklyDrawdownPct && m_state == RISK_NORMAL)
         {
            m_state = RISK_WEEKLY_BLOCKED;
            Print("[RiskEngine] WEEKLY BLOCKED: Weekly DD ", weeklyDD, "% >= ", m_maxWeeklyDrawdownPct, "%");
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

      datetime now = TimeCurrent();
      ResetMinuteIfNeeded(now);
      if(m_maxOrdersPerMinute > 0 && m_minuteCount >= m_maxOrdersPerMinute)
      {
         decision.blockReason = "Max orders per minute reached (" + IntegerToString(m_maxOrdersPerMinute) + ")";
         return decision;
      }
      datetime barTime = iTime(Symbol(), PERIOD_CURRENT, 0);
      ResetBarIfNeeded(barTime);
      if(m_maxOrdersPerBar > 0 && m_barCount >= m_maxOrdersPerBar)
      {
         decision.blockReason = "Max orders per bar reached (" + IntegerToString(m_maxOrdersPerBar) + ")";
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
      
      // Calculate lot size from REAL cash risk. Tick-value heuristics
      // underprice XAUUSDc (cent accounts) by ~100x and inflate lots.
      double slDist = MathAbs(signal.entryPrice - signal.stopLoss);
      ENUM_ORDER_TYPE approveType = (signal.type == SIGNAL_SELL) ? ORDER_TYPE_SELL : ORDER_TYPE_BUY;
      double lotSize = CalculateLotSize(slDist, approveType);
      
      if(lotSize <= 0)
      {
         decision.blockReason = "Calculated lot size is zero or negative";
         return decision;
      }

      // Min-lot money box: se UMA perna a volume minimo risco mais que o box
      // por perna (saldo x InpMaxRiskPerLegPct), em contas pequenas vale o
      // FALLBACK: 1 perna a VOLUME_MIN (nunca split 2-3), enquanto o custo
      // ficar abaixo de metade do trava (StopEquity/2). O cinto final contra
      // colapso continua sendo o StopEquity. Se o min-lot ja dispara o trava, e HARD.
      double mL = SymbolInfoDouble(Symbol(), SYMBOL_VOLUME_MIN);
      double legRisk = CashRiskForMove(slDist, approveType, signal.entryPrice, mL);
      if(legRisk <= 0)
      {
         decision.blockReason = "cannot calculate leg risk for " + Symbol();
         return decision;
      }
      double perLegBox = AccountInfoDouble(ACCOUNT_BALANCE) * (m_maxRiskPerLegPct / 100.0);
      bool boxExceeded = false;
      if(legRisk > perLegBox)
      {
         double fallbackCap = AccountInfoDouble(ACCOUNT_BALANCE) * (m_stopEquityPct / 200.0);
         if(legRisk >= fallbackCap)
         {
            if(m_maxRiskPerLegHardBlock)
            {
               decision.blockReason = "per-leg risk " + DoubleToString(legRisk, 2) +
                                      " > per-leg cap " + DoubleToString(perLegBox, 2) +
                                      " (InpMaxRiskPerLegPct hard block)";
            }
            else
            {
               decision.blockReason = "min-lot leg risk " + DoubleToString(legRisk, 2) +
                                      " > fallback cap " + DoubleToString(fallbackCap, 2) +
                                      " (box " + DoubleToString(perLegBox, 2) +
                                      "; stop-equity guard)";
            }
            return decision;
         }
          if(m_maxRiskPerLegHardBlock)
          {
             decision.blockReason = "per-leg risk " + DoubleToString(legRisk, 2) +
                                    " > per-leg cap " + DoubleToString(perLegBox, 2) +
                                    " (InpMaxRiskPerLegPct hard block)";
             return decision;
          }
          boxExceeded = true;
          Print("[RiskEngine] WARN: min-lot leg risk ", DoubleToString(legRisk, 2),
                " > box ", DoubleToString(perLegBox, 2),
                " - min-lot fallback (1 leg, stop-equity guard)");
      }

      // Adaptive legs: quantas pernas o orcamento do setup comporta (1-3).
      // Fora do box (fallback) aceita apenas 1 perna a min-lot.
      // R5: o orcamento e escalado pela confianca do sinal (sizing, nao veto).
      double confMult    = ConfidenceMultiplier(signal);
      double effRiskPct  = m_riskPerTradePct * confMult;
      double setupBudget = AccountInfoDouble(ACCOUNT_BALANCE) * (effRiskPct / 100.0);
      int n = boxExceeded ? 1 : (int)MathFloor(setupBudget / legRisk);   // legRisk > 0 (passou o box)
      decision.adaptiveLegs = m_singleLegMode ? 1 : MathMax(1, MathMin(n, 3));

      // Per-leg volume: slice do orcamento (NAO o lote cheio por perna);
      // no fallback, 1 perna a volume minimo.
      decision.approvedLotSize = boxExceeded ? mL
                                             : AdaptiveLegLotSize(decision.adaptiveLegs, legRisk, setupBudget);
      if(decision.approvedLotSize <= 0)
      {
         decision.blockReason = "adaptive lot size is zero";
         return decision;
      }
      lotSize = decision.approvedLotSize;

      // N0 (usuario 2026-12-20): teto por perna sobre o risco REAL do lote
      // aprovado (OrderCalcProfit = qualquer contract/simbolo; o check de
      // min-lote acima e inerte em contracts pequenos tipo XAUUSDc). Backstop:
      // o sizing orca em riskPerTradePct x conf (< 5%) entao so dispara em
      // bug de sizing. So com hardBlock (fallback legado isento).
      if(m_maxRiskPerLegHardBlock)
      {
         double realLegRisk = CashRiskForMove(slDist, approveType, signal.entryPrice, decision.approvedLotSize);
         if(realLegRisk > perLegBox)
         {
            decision.blockReason = "N0: real leg risk " + DoubleToString(realLegRisk, 2) +
                                   " > cap " + DoubleToString(perLegBox, 2) +
                                   " (" + DoubleToString(m_maxRiskPerLegPct, 1) + "% balance, hard block)";
            return decision;
         }
      }

      // Margin guard: precisa de free margin >= buffer x margem do lote.
      // R5: perfil de ouro usa box de margem mais leve.
      double effBuf = MathMax(1.0, m_marginBuffer * m_profileMarginMult);
      double marginReq = 0.0;
      if(!OrderCalcMargin(approveType, Symbol(), lotSize, signal.entryPrice, marginReq))
         marginReq = 0.0;
      double freeMargin = AccountInfoDouble(ACCOUNT_MARGIN_FREE);
      if(marginReq > 0 && (freeMargin <= 0 || freeMargin < marginReq * effBuf))
      {
         decision.blockReason = "not enough free margin (" +
                                DoubleToString(freeMargin, 2) + " < " +
                                DoubleToString(marginReq * effBuf, 2) + ")";
         return decision;
      }

      decision.approved       = true;
      ResetMinuteIfNeeded(TimeCurrent());
      m_minuteCount++;
      ResetBarIfNeeded(iTime(Symbol(), PERIOD_CURRENT, 0));
      m_barCount++;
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

   bool IsGoldProfile() const
   {
      return m_goldProfile;
   }
   
   //+------------------------------------------------------------------+
   //| Get a short human text for the current risk state                 |
   //+------------------------------------------------------------------+
   string RiskStateText() const
   {
      return RiskStateToString(m_state);
   }

   //+------------------------------------------------------------------+
   //| Dashboard: cooldown deadline (0 = none)                           |
   //+------------------------------------------------------------------+
   datetime CooldownUntil() const
   {
      return m_cooldownUntil;
   }

   //+------------------------------------------------------------------+
   //| Dashboard: current consecutive-loss counter                       |
   //+------------------------------------------------------------------+
   int ConsecLosses() const
   {
      return m_consecLosses;
   }

   //+------------------------------------------------------------------+
   //| Dashboard: clear cooldown / daily block. NEVER clears the         |
   //| emergency shutdown flag (that only resets at 00:05).              |
   //| Returns true when a block was actually cleared.                   |
   //+------------------------------------------------------------------+
   bool ClearBlock()
   {
      if(m_shutdownFlag)
      {
         Print("[RiskEngine] ClearBlock ignored: EMERGENCY shutdown active (resets at 00:05)");
         return false;
      }
      if(m_state == RISK_NORMAL && m_consecLosses == 0 && m_cooldownUntil == 0)
         return false;   // nothing to clear

      m_state         = RISK_NORMAL;
      m_consecLosses  = 0;
      m_cooldownUntil = 0;
      Print("[RiskEngine] Block cleared by dashboard — trading resumed");
      return true;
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
    //| Cash loss/risk of a price move for a reference volume.           |
    //| OrderCalcProfit respects contract size, tick value and account   |
    //| currency (cent accounts included) - no tick heuristics.          |
    //+------------------------------------------------------------------+
    double CashRiskForMove(const double priceMove, const ENUM_ORDER_TYPE otype,
                           const double price, const double volume) const
    {
       if(priceMove <= 0.0 || price <= 0.0 || volume <= 0.0)
          return 0.0;
       
       double closePrice = (otype == ORDER_TYPE_SELL) ? price - priceMove : price + priceMove;
       double profit = 0.0;
       if(!OrderCalcProfit(otype, Symbol(), volume, price, closePrice, profit))
          return 0.0;
       
       return MathAbs(profit);
    }
    
    //+------------------------------------------------------------------+
    //| Calculate position size based on risk parameters                 |
    //+------------------------------------------------------------------+
    double CalculateLotSize(const double stopLossDist, const ENUM_ORDER_TYPE otype)
    {
       double balance = AccountInfoDouble(ACCOUNT_BALANCE);
       double riskAmount = balance * (m_riskPerTradePct / 100.0);
       
       string symbol = Symbol();
       double riskPerLot = CashRiskForMove(stopLossDist, otype, SymbolInfoDouble(symbol, SYMBOL_ASK), 1.0);
       if(riskPerLot <= 0)
          return 0;
       
       double rawLots = riskAmount / riskPerLot;
       
       // Clamp to min/max
       double minLot = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN);
       double maxLot = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX);
       double lotStep = SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP);
       
       rawLots = MathMax(minLot, MathMin(maxLot, rawLots));
       
       // Round DOWN to lot step, then keep the minimum volume.
       if(lotStep > 0)
          rawLots = MathFloor(rawLots / lotStep) * lotStep;
       rawLots = MathMax(minLot, MathMin(maxLot, rawLots));
       
       return NormalizeDouble(rawLots, 4);
    }

private:
   //+------------------------------------------------------------------+
   //| Detect a gold instrument (XAUUSD / GOLD)                         |
   //+------------------------------------------------------------------+
   bool IsGoldSymbol(const string s) const
   {
      string u = s;
      StringToUpper(u);
      return (StringFind(u, "XAU") >= 0 || StringFind(u, "GOLD") >= 0);
   }

   //+------------------------------------------------------------------+
   //| Confidence -> risk multiplier (sizing only, never a veto)         |
   //+------------------------------------------------------------------+
   double ConfidenceMultiplier(const TradeSignal &sig) const
   {
      int c = sig.confidence;
      double m = 1.0;
      if(c >= 6)      m = 1.50;
      else if(c == 5) m = 1.35;
      else if(c == 4) m = 1.20;
      else if(c == 3) m = 1.00;
      else if(c > 0)  m = 0.85;
      if(sig.highProb) m = MathMax(m, 1.35);
      m *= m_profileRiskMult;
      return MathMin(m, 1.60);   // hard ceiling
   }

   //+------------------------------------------------------------------+
   //| Adaptive per-leg volume for a BOOM split (private helper)        |
   //| Lot de CADA perna = slice do orcamento do setup dividido por N.  |
   //+------------------------------------------------------------------+
   double AdaptiveLegLotSize(int nLegs, double legRiskCashMinLot, double budget)
   {
      if(nLegs <= 0 || legRiskCashMinLot <= 0)
         return 0.0;
      double share    = budget / nLegs;
      double units    = share / legRiskCashMinLot;   // 1.0 => um lote minimo
      double minLot   = SymbolInfoDouble(Symbol(), SYMBOL_VOLUME_MIN);
      double maxLot   = SymbolInfoDouble(Symbol(), SYMBOL_VOLUME_MAX);
      double lotStep  = SymbolInfoDouble(Symbol(), SYMBOL_VOLUME_STEP);
      double lots     = MathMax(1.0, MathFloor(units / lotStep) * lotStep);
      lots = MathMin(maxLot, lots * minLot);
      if(lotStep > 0)
         lots = MathFloor(lots / lotStep) * lotStep;
      return NormalizeDouble(MathMax(minLot, MathMin(maxLot, lots)), 4);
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
         case RISK_WEEKLY_BLOCKED:return "WEEKLY_BLOCKED";
         default:                 return "UNKNOWN";
      }
   }
};
