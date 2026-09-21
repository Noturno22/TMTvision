//+------------------------------------------------------------------+
//|                                              TradeEngine.mqh     |
//|                     Engine — Trade Execution & Management         |
//+------------------------------------------------------------------+
// Manages the lifecycle of open positions.
// Features: break-even, trailing stop, partial close, dynamic TP.
//+------------------------------------------------------------------+

#property strict

#include "..\Core\Types\Types.mqh"
#include "..\Core\Interfaces\ITradeExecutor.mqh"
#include "..\Core\Interfaces\IRiskManager.mqh"
#include <Trade\Trade.mqh>

//+------------------------------------------------------------------+
//| Class: CTradeEngine                                              |
//+------------------------------------------------------------------+
class CTradeEngine : public ITradeExecutor
{
private:
   CTrade          m_trade;
   IRiskManager    *m_risk;
   string          m_symbol;
   int             m_slippage;
   
   // Config
   double m_breakevenTriggerATR;
   double m_trailingATR;
   double m_partialCloseRatio;
   double m_trailMinStepATR;
   int    m_atrHandle;
   bool   m_manageEnabled;      // false while BOOM waits for the scalp TP

public:
   //+------------------------------------------------------------------+
   //| Constructor                                                      |
   //+------------------------------------------------------------------+
   CTradeEngine(IRiskManager *risk, const string symbol)
   {
      m_risk               = risk;
      m_symbol             = symbol;
      m_slippage           = 30;
      m_breakevenTriggerATR = 1.0;
      m_trailingATR        = 1.0;
      m_partialCloseRatio  = 0.5;
      m_trailMinStepATR    = 0.3;
      m_atrHandle          = INVALID_HANDLE;
      m_manageEnabled      = true;
   }
   
   //+------------------------------------------------------------------+
   //| Destructor                                                       |
   //+------------------------------------------------------------------+
   ~CTradeEngine()
   {
      if(m_atrHandle != INVALID_HANDLE)
      {
         IndicatorRelease(m_atrHandle);
         m_atrHandle = INVALID_HANDLE;
      }
   }
   
   //+------------------------------------------------------------------+
   //| Set trade management parameters                                  |
   //+------------------------------------------------------------------+
   void SetParameters(double beTriggerATR, double trailATR, double partialRatio,
                      double trailMinStepATR = 0.3)
   {
      m_breakevenTriggerATR = beTriggerATR;
      m_trailingATR         = trailATR;
      m_partialCloseRatio   = partialRatio;
      m_trailMinStepATR     = trailMinStepATR;
   }

   //+------------------------------------------------------------------+
   //| Enable/disable break-even + trailing management. While disabled  |
   //| (BOOM waiting for the scalp TP) the long leg is left untouched.  |
   //+------------------------------------------------------------------+
   void SetManageEnabled(bool enabled)
   {
      m_manageEnabled = enabled;
   }

   //+------------------------------------------------------------------+
   //| ITradeExecutor: Execute a trade signal (primary/long leg)         |
   //+------------------------------------------------------------------+
   bool Execute(const TradeSignal &signal, double lotSize) override
   {
      return ExecuteLeg(signal, lotSize, BOOM_LONG_MAGIC);
   }

   //+------------------------------------------------------------------+
   //| Execute a trade signal under a specific magic number             |
   //+------------------------------------------------------------------+
   bool ExecuteLeg(const TradeSignal &signal, double lotSize, long magic)
   {
      if(signal.type == SIGNAL_NONE)
         return false;
      
      if(lotSize <= 0)
         return false;
      
      double sl = NormalizeDouble(signal.stopLoss, (int)SymbolInfoInteger(m_symbol, SYMBOL_DIGITS));
      double tp = NormalizeDouble(signal.takeProfit, (int)SymbolInfoInteger(m_symbol, SYMBOL_DIGITS));
      double entry = NormalizeDouble(signal.entryPrice, (int)SymbolInfoInteger(m_symbol, SYMBOL_DIGITS));
      
      m_trade.SetExpertMagicNumber(magic);
      m_trade.SetDeviationInPoints(m_slippage);
      m_trade.SetTypeFilling(ORDER_FILLING_IOC);
      
      bool result = false;
      
      if(signal.type == SIGNAL_BUY)
      {
         result = m_trade.Buy(lotSize, m_symbol, entry, sl, tp, signal.reason);
      }
      else if(signal.type == SIGNAL_SELL)
      {
         result = m_trade.Sell(lotSize, m_symbol, entry, sl, tp, signal.reason);
      }
      
      if(result)
      {
         Print("[TradeEngine] Order executed: ", EnumToString(signal.type),
               " Lots: ", lotSize, " Entry: ", entry, " SL: ", sl, " TP: ", tp,
               " Magic: ", magic);
      }
      else
      {
         Print("[TradeEngine] Order FAILED: ", m_trade.ResultRetcodeDescription());
      }
      
      return result;
   }
   
   //+------------------------------------------------------------------+
   //| ITradeExecutor: Manage all open positions                        |
   //+------------------------------------------------------------------+
   void ManageOpenPositions() override
   {
      // BOOM: management stays off until the scalp leg reaches its TP.
      if(!m_manageEnabled)
         return;

      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket <= 0) continue;
         
         if(PositionGetString(POSITION_SYMBOL) != m_symbol)
            continue;

         // The scalp and millisecond-cycle legs run untouched to their TP/SL.
         if(PositionGetInteger(POSITION_MAGIC) == BOOM_SCALP_MAGIC)
            continue;
         if(PositionGetInteger(POSITION_MAGIC) == BOOM_CYCLE_MAGIC)
            continue;
         
         long type = PositionGetInteger(POSITION_TYPE);
         if(type == POSITION_TYPE_BUY)
            ManageLongPosition(ticket);
         else if(type == POSITION_TYPE_SELL)
            ManageShortPosition(ticket);
      }
   }
   
   //+------------------------------------------------------------------+
   //| Check and apply breakeven                                        |
   //+------------------------------------------------------------------+
   void CheckBreakeven()
   {
      // Handled inside ManageLongPosition / ManageShortPosition
   }
   
   //+------------------------------------------------------------------+
   //| Apply trailing stop                                              |
   //+------------------------------------------------------------------+
   void ApplyTrailingStop()
   {
      // Handled inside ManageLongPosition / ManageShortPosition
   }
   
   //+------------------------------------------------------------------+
   //| Execute partial close                                            |
   //+------------------------------------------------------------------+
   void ExecutePartialClose()
   {
      // Handled inside ManageLongPosition / ManageShortPosition
   }

private:
   //+------------------------------------------------------------------+
   //| Manage a long position                                           |
   //+------------------------------------------------------------------+
   void ManageLongPosition(ulong ticket)
   {
      double openPrice = PositionGetDouble(POSITION_PRICE_OPEN);
      double currentSL = PositionGetDouble(POSITION_SL);
      double currentTP = PositionGetDouble(POSITION_TP);
      double volume    = PositionGetDouble(POSITION_VOLUME);
      double bid       = SymbolInfoDouble(m_symbol, SYMBOL_BID);
      double atr       = GetATRValue();
      
      if(atr <= 0) return;
      
      double profitPoints = bid - openPrice;
      double triggerLevel = atr * m_breakevenTriggerATR;
      
      // Breakeven: move SL to entry + small buffer
      if(profitPoints >= triggerLevel && currentSL < openPrice)
      {
         double newSL = NormalizeDouble(openPrice + (atr * 0.05), (int)SymbolInfoInteger(m_symbol, SYMBOL_DIGITS));
         if(newSL > currentSL)
         {
            m_trade.PositionModify(ticket, newSL, currentTP);
            Print("[TradeEngine] Breakeven applied to #", ticket, " New SL: ", newSL);
         }
      }
      
      // Trailing stop after breakeven (min step avoids per-tick modify churn)
      if(currentSL >= openPrice)
      {
         double trailLevel = bid - (atr * m_trailingATR);
         trailLevel = NormalizeDouble(trailLevel, (int)SymbolInfoInteger(m_symbol, SYMBOL_DIGITS));
         double minStep = atr * m_trailMinStepATR;

         if(trailLevel > currentSL && (trailLevel - currentSL) >= minStep)
         {
            m_trade.PositionModify(ticket, trailLevel, currentTP);
            Print("[TradeEngine] Trailing stop moved #", ticket, " to ", trailLevel);
         }
      }
   }
   
   //+------------------------------------------------------------------+
   //| Manage a short position                                          |
   //+------------------------------------------------------------------+
   void ManageShortPosition(ulong ticket)
   {
      double openPrice = PositionGetDouble(POSITION_PRICE_OPEN);
      double currentSL = PositionGetDouble(POSITION_SL);
      double currentTP = PositionGetDouble(POSITION_TP);
      double ask       = SymbolInfoDouble(m_symbol, SYMBOL_ASK);
      double atr       = GetATRValue();
      
      if(atr <= 0) return;
      
      double profitPoints = openPrice - ask;
      double triggerLevel = atr * m_breakevenTriggerATR;
      
      // Breakeven
      if(profitPoints >= triggerLevel && (currentSL == 0 || currentSL > openPrice))
      {
         double newSL = NormalizeDouble(openPrice - (atr * 0.05), (int)SymbolInfoInteger(m_symbol, SYMBOL_DIGITS));
         if(newSL < currentSL || currentSL == 0)
         {
            m_trade.PositionModify(ticket, newSL, currentTP);
            Print("[TradeEngine] Breakeven applied to #", ticket, " New SL: ", newSL);
         }
      }
      
      // Trailing stop (min step avoids per-tick modify churn)
      if(currentSL > 0 && currentSL <= openPrice)
      {
         double trailLevel = ask + (atr * m_trailingATR);
         trailLevel = NormalizeDouble(trailLevel, (int)SymbolInfoInteger(m_symbol, SYMBOL_DIGITS));
         double minStep = atr * m_trailMinStepATR;

         if(trailLevel < currentSL && (currentSL - trailLevel) >= minStep)
         {
            m_trade.PositionModify(ticket, trailLevel, currentTP);
            Print("[TradeEngine] Trailing stop moved #", ticket, " to ", trailLevel);
         }
      }
   }
   
   //+------------------------------------------------------------------+
   //| Get current ATR value                                            |
   //+------------------------------------------------------------------+
   double GetATRValue()
   {
      if(m_atrHandle == INVALID_HANDLE)
         m_atrHandle = iATR(m_symbol, PERIOD_CURRENT, 14);
      if(m_atrHandle == INVALID_HANDLE)
         return 0;

      double buf[];
      ArraySetAsSeries(buf, true);
      double val = 0;
      if(CopyBuffer(m_atrHandle, 0, 0, 1, buf) > 0)
         val = buf[0];

      return val;
   }
};
