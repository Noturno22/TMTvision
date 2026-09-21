//+------------------------------------------------------------------+
//|                                                DBLogger.mqh      |
//|                     Logging — Socket-Based DB Log Forwarding      |
//+------------------------------------------------------------------+
// Forwards structured JSON to Python API over local TCP socket.
// Falls back to file-only on socket failure with retry queue.
//+------------------------------------------------------------------+

#property strict

#include "..\Core\Types\Types.mqh"

//+------------------------------------------------------------------+
//| Class: CDBLogger                                                 |
//+------------------------------------------------------------------+
class CDBLogger
{
private:
   string m_host;
   int    m_port;
   int    m_socketHandle;
   bool   m_enabled;
   string m_retryQueue[];
   int    m_retryCount;

public:
   //+------------------------------------------------------------------+
   //| Constructor                                                      |
   //+------------------------------------------------------------------+
   CDBLogger(const string host, int port)
   {
      m_host         = host;
      m_port         = port;
      m_socketHandle = INVALID_HANDLE;
      m_enabled      = false;
      m_retryCount   = 0;
      ArrayResize(m_retryQueue, 0);
   }
   
   //+------------------------------------------------------------------+
   //| Destructor                                                       |
   //+------------------------------------------------------------------+
   ~CDBLogger()
   {
      Close();
   }
   
   //+------------------------------------------------------------------+
   //| Initialize socket connection                                     |
   //+------------------------------------------------------------------+
   bool Initialize()
   {
      m_socketHandle = SocketCreate();
      if(m_socketHandle == INVALID_HANDLE)
      {
         Print("[DBLogger] ERROR: Cannot create socket");
         return false;
      }
      
      // Connection attempt (non-blocking, 1 second timeout)
      if(!SocketConnect(m_socketHandle, m_host, m_port, 1000))
      {
         Print("[DBLogger] WARNING: Cannot connect to ", m_host, ":", m_port, " — retry queue enabled");
         m_enabled = false;
         return false;
      }
      
      m_enabled = true;
      Print("[DBLogger] Connected to ", m_host, ":", m_port);
      return true;
   }
   
   //+------------------------------------------------------------------+
   //| Send a structured event to the Python API                        |
   //+------------------------------------------------------------------+
   bool Send(LogEventType type, const string &jsonPayload)
   {
      if(!m_enabled || m_socketHandle == INVALID_HANDLE)
      {
         // Queue for retry
         ArrayResize(m_retryQueue, m_retryCount + 1);
         m_retryQueue[m_retryCount] = jsonPayload;
         m_retryCount++;
         return false;
      }
      
      string message = "{\"type\": " + IntegerToString(type) + ", \"data\": " + jsonPayload + "}\n";
      uchar buffer[];
      int size = StringToCharArray(message, buffer, 0, StringLen(message));
      int bytesSent = SocketSend(m_socketHandle, buffer, size);
      
      if(bytesSent <= 0)
      {
         Print("[DBLogger] Socket send failed — queuing message");
         m_enabled = false;
         ArrayResize(m_retryQueue, m_retryCount + 1);
         m_retryQueue[m_retryCount] = jsonPayload;
         m_retryCount++;
         return false;
      }
      
      return true;
   }
   
   //+------------------------------------------------------------------+
   //| Retry failed sends                                               |
   //+------------------------------------------------------------------+
   void ProcessRetryQueue()
   {
      if(m_retryCount == 0)
         return;
      
      if(!m_enabled)
      {
         // Try to reconnect
         if(m_socketHandle == INVALID_HANDLE)
            m_socketHandle = SocketCreate();
         
         if(m_socketHandle != INVALID_HANDLE)
         {
            if(SocketConnect(m_socketHandle, m_host, m_port, 1000))
            {
               m_enabled = true;
               Print("[DBLogger] Reconnected — processing retry queue (", m_retryCount, " items)");
            }
         }
      }
      
      if(!m_enabled)
         return;
      
      // Send queued messages
      for(int i = 0; i < m_retryCount; i++)
      {
         string message = m_retryQueue[i] + "\n";
         uchar buffer[];
         int size = StringToCharArray(message, buffer, 0, StringLen(message));
         int bytesSent = SocketSend(m_socketHandle, buffer, size);
         if(bytesSent <= 0)
         {
            Print("[DBLogger] Retry failed at item ", i);
            m_enabled = false;
            break;
         }
      }
      
      // Clear queue
      ArrayFree(m_retryQueue);
      m_retryCount = 0;
   }
   
   //+------------------------------------------------------------------+
   //| Close socket connection                                          |
   //+------------------------------------------------------------------+
   void Close()
   {
      if(m_socketHandle != INVALID_HANDLE)
      {
         SocketClose(m_socketHandle);
         m_socketHandle = INVALID_HANDLE;
      }
      m_enabled = false;
   }
};
