//+------------------------------------------------------------------+
//|                                               FileLogger.mqh     |
//|                     Logging — CSV/JSON File-Based Logger          |
//+------------------------------------------------------------------+
// Writes structured CSV rows per event. Supports JSON event formatting.
// Prepares for log rotation and async-ready architecture.
//+------------------------------------------------------------------+

#property strict

#include "..\Core\Types\Types.mqh"

//+------------------------------------------------------------------+
//| Class: CFileLogger                                               |
//+------------------------------------------------------------------+
class CFileLogger
{
private:
   string m_baseName;
   string m_logPath;
   int    m_fileHandle;
   bool   m_enabled;

public:
   //+------------------------------------------------------------------+
   //| Constructor                                                      |
   //+------------------------------------------------------------------+
   CFileLogger(const string baseName)
   {
      m_baseName   = baseName;
      m_logPath    = "";
      m_fileHandle = INVALID_HANDLE;
      m_enabled    = false;
   }
   
   //+------------------------------------------------------------------+
   //| Destructor                                                       |
   //+------------------------------------------------------------------+
   ~CFileLogger()
   {
      Close();
   }
   
   //+------------------------------------------------------------------+
   //| Initialize log file                                              |
   //+------------------------------------------------------------------+
   bool Initialize()
   {
      m_logPath = m_baseName + "_" + TimeToString(TimeCurrent(), TIME_DATE) + ".csv";
      StringReplace(m_logPath, ":", "-");
      StringReplace(m_logPath, ".", "-");
      
      m_fileHandle = FileOpen(m_logPath, FILE_WRITE | FILE_CSV | FILE_ANSI, ',');
      if(m_fileHandle == INVALID_HANDLE)
      {
         Print("[FileLogger] ERROR: Cannot open log file: ", m_logPath);
         return false;
      }
      
      // Write CSV header
      FileWrite(m_fileHandle,
         "timestamp", "event_type", "symbol", "direction",
         "price", "sl", "tp", "lots",
         "spread_pips", "atr", "slippage_pips", "exec_ms",
         "reason", "equity", "balance");
      
      m_enabled = true;
      Print("[FileLogger] Initialized: ", m_logPath);
      return true;
   }
   
   //+------------------------------------------------------------------+
   //| Log a structured event                                           |
   //+------------------------------------------------------------------+
   void Log(LogEventType type, const string &symbol, const string &payload)
   {
      if(!m_enabled || m_fileHandle == INVALID_HANDLE)
         return;
      
      string timestamp = TimeToString(TimeCurrent(), TIME_DATE|TIME_SECONDS);
      string eventType = LogEventTypeToString(type);
      
      FileWrite(m_fileHandle,
         timestamp, eventType, symbol, "",
         "", "", "", "",
         "", "", "", "",
         payload, "", "");
   }
   
   //+------------------------------------------------------------------+
   //| Log a trade signal with full context                             |
   //+------------------------------------------------------------------+
   void LogTradeSignal(const TradeSignal &signal, const string &reason)
   {
      if(!m_enabled || m_fileHandle == INVALID_HANDLE)
         return;
      
      string timestamp = TimeToString(TimeCurrent(), TIME_DATE|TIME_SECONDS);
      string direction = SignalTypeToString(signal.type);
      
      FileWrite(m_fileHandle,
         timestamp, "SIGNAL_DETECTED", "", direction,
         DoubleToString(signal.entryPrice, 5),
         DoubleToString(signal.stopLoss, 5),
         DoubleToString(signal.takeProfit, 5), "",
         "", "", "", "",
         reason,
         DoubleToString(AccountInfoDouble(ACCOUNT_EQUITY), 2),
         DoubleToString(AccountInfoDouble(ACCOUNT_BALANCE), 2));
   }
   
   //+------------------------------------------------------------------+
   //| Log a risk decision                                              |
   //+------------------------------------------------------------------+
   void LogRiskDecision(const RiskDecision &decision)
   {
      if(!m_enabled || m_fileHandle == INVALID_HANDLE)
         return;
      
      string timestamp = TimeToString(TimeCurrent(), TIME_DATE|TIME_SECONDS);
      string status = decision.approved ? "APPROVED" : "BLOCKED";
      
      FileWrite(m_fileHandle,
         timestamp, "RISK_DECISION", "", "",
         "", "", DoubleToString(decision.approvedLotSize, 2),
         "", "", "", "",
         status + ": " + decision.blockReason,
         DoubleToString(AccountInfoDouble(ACCOUNT_EQUITY), 2),
         DoubleToString(AccountInfoDouble(ACCOUNT_BALANCE), 2));
   }
   
   //+------------------------------------------------------------------+
   //| Flush buffer to disk                                             |
   //+------------------------------------------------------------------+
   void Flush()
   {
      if(m_fileHandle != INVALID_HANDLE)
         FileFlush(m_fileHandle);
   }
   
   //+------------------------------------------------------------------+
   //| Close log file                                                   |
   //+------------------------------------------------------------------+
   void Close()
   {
      if(m_fileHandle != INVALID_HANDLE)
      {
         FileClose(m_fileHandle);
         m_fileHandle = INVALID_HANDLE;
      }
      m_enabled = false;
   }

private:
   //+------------------------------------------------------------------+
   //| Convert LogEventType to string                                   |
   //+------------------------------------------------------------------+
   string LogEventTypeToString(LogEventType type)
   {
      switch(type)
      {
         case EVENT_SIGNAL_DETECTED:    return "SIGNAL_DETECTED";
         case EVENT_ORDER_PLACED:       return "ORDER_PLACED";
         case EVENT_ORDER_FILLED:       return "ORDER_FILLED";
         case EVENT_SL_HIT:             return "SL_HIT";
         case EVENT_TP_HIT:             return "TP_HIT";
         case EVENT_TRAIL_MOVED:        return "TRAIL_MOVED";
         case EVENT_BREAKEVEN:          return "BREAKEVEN";
         case EVENT_PARTIAL_CLOSE:      return "PARTIAL_CLOSE";
         case EVENT_RISK_BLOCK:         return "RISK_BLOCK";
         case EVENT_FILTER_BLOCK:       return "FILTER_BLOCK";
         case EVENT_STRUCTURE_BLOCK:    return "STRUCTURE_BLOCK";
         case EVENT_EMERGENCY_SHUTDOWN: return "EMERGENCY_SHUTDOWN";
         case EVENT_ERROR:              return "ERROR";
         case EVENT_HEARTBEAT:          return "HEARTBEAT";
         case EVENT_AI_GATE:            return "AI_GATE";
         case EVENT_AI_PAUSED:          return "AI_PAUSED";
         default:                       return "UNKNOWN";
      }
   }
   
   //+------------------------------------------------------------------+
   //| Convert SignalType to string                                     |
   //+------------------------------------------------------------------+
   string SignalTypeToString(SignalType type)
   {
      switch(type)
      {
         case SIGNAL_BUY:  return "BUY";
         case SIGNAL_SELL: return "SELL";
         default:          return "NONE";
      }
   }
};
