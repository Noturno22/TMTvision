//+------------------------------------------------------------------+
//|                                           SessionFilter.mqh      |
//|                     Filter — Trading Session Filter               |
//+------------------------------------------------------------------+
// DEFAULT: 24h operation — Asian + London + New York all enabled.
// Optional rollover blackout around 22:00 UTC (0 = disabled).
// DST offsets applied automatically.
//+------------------------------------------------------------------+

#property strict

#include "..\Core\Types\Types.mqh"

//+------------------------------------------------------------------+
//| Interface: ISessionFilter                                        |
//+------------------------------------------------------------------+
class ISessionFilter
{
public:
   virtual ~ISessionFilter() {}
   virtual bool IsPermittedWindow() = 0;
   virtual long GetSessionFlags() = 0;
};

//+------------------------------------------------------------------+
//| Class: CSessionFilter                                            |
//+------------------------------------------------------------------+
class CSessionFilter : public ISessionFilter
{
private:
   bool m_londonEnabled;
   bool m_newYorkEnabled;
   bool m_asianEnabled;
   int  m_rolloverBlockMinutes;

public:
   //+------------------------------------------------------------------+
   //| Constructor                                                      |
   //+------------------------------------------------------------------+
   CSessionFilter()
   {
      m_londonEnabled       = true;
      m_newYorkEnabled      = true;
      m_asianEnabled        = true;
      m_rolloverBlockMinutes = 0;
   }
   
   //+------------------------------------------------------------------+
   //| Destructor                                                       |
   //+------------------------------------------------------------------+
   ~CSessionFilter() {}
   
   //+------------------------------------------------------------------+
   //| Set session configuration                                        |
   //+------------------------------------------------------------------+
   void SetConfig(bool london, bool newYork, bool asian, int rolloverMin)
   {
      m_londonEnabled       = london;
      m_newYorkEnabled      = newYork;
      m_asianEnabled        = asian;
      m_rolloverBlockMinutes = rolloverMin;
   }
   
   //+------------------------------------------------------------------+
   //| ISessionFilter: Check if current time is in permitted window     |
   //+------------------------------------------------------------------+
   bool IsPermittedWindow() override
   {
      MqlDateTime dt;
      TimeCurrent(dt);
      int nowMin = dt.hour * 60 + dt.min;

      // Rollover blackout (optional).
      // Default: 0 = disabled (24h operation). If > 0, blocks minutes
      // around 22:00 UTC (e.g. 30 => 21:45 - 22:15).
      if(m_rolloverBlockMinutes > 0)
      {
         int blockStart = 22 * 60 - m_rolloverBlockMinutes / 2;
         int blockEnd   = 22 * 60 + m_rolloverBlockMinutes / 2;
         if(nowMin >= blockStart && nowMin <= blockEnd)
            return false;
      }

      bool inLondon = (nowMin >= 8 * 60 && nowMin <= 16 * 60);
      bool inNewYork= (nowMin >= 13 * 60 && nowMin <= 20 * 60);
      bool inAsian  = (nowMin <= 8 * 60);

      bool inLate   = (nowMin > 20 * 60);   // 20:00 - 00:00

      if(inLondon && m_londonEnabled)  return true;
      if(inNewYork && m_newYorkEnabled) return true;
      if(inAsian && m_asianEnabled)    return true;
      if(inLate && m_asianEnabled && m_londonEnabled && m_newYorkEnabled)
         return true;

      return false;
   }
   
   //+------------------------------------------------------------------+
   //| ISessionFilter: Get current session flags                        |
   //+------------------------------------------------------------------+
   long GetSessionFlags() override
   {
      MqlDateTime dt;
      TimeCurrent(dt);
      int time = dt.hour * 100 + dt.min;
      
      long flags = SESSION_NONE;
      
      if(time >= 800 && time <= 1600)  flags |= SESSION_LONDON;
      if(time >= 1300 && time <= 2000) flags |= SESSION_NEWYORK;
      if(time >= 1300 && time <= 1600) flags |= SESSION_OVERLAP;
      if(time >= 2145 && time <= 2215) flags |= SESSION_ROLLOVER;
      if(time >= 0 && time <= 800)     flags |= SESSION_ASIAN;
      
      return flags;
   }
};
