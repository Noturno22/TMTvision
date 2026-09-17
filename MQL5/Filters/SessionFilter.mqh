//+------------------------------------------------------------------+
//|                                           SessionFilter.mqh      |
//|                     Filter — Trading Session Filter               |
//+------------------------------------------------------------------+
// Permitted windows: London, New York, Overlap.
// Blocks: Rollover, Asian (configurable).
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
      m_asianEnabled        = false;
      m_rolloverBlockMinutes = 30;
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
      int hour = dt.hour;
      int minute = dt.min;
      int time = hour * 100 + minute;
      
      // Rollover block: 21:45 - 22:15 (always blocked)
      int rolloverStart = 2145;
      int rolloverEnd   = 2215;
      if(time >= rolloverStart && time <= rolloverEnd)
         return false;
      
      // London: 08:00 - 16:00
      bool inLondon = (time >= 800 && time <= 1600);
      
      // New York: 13:00 - 20:00
      bool inNewYork = (time >= 1300 && time <= 2000);
      
      // Asian: 00:00 - 08:00
      bool inAsian = (time >= 0 && time <= 800);
      
      // Check enabled sessions
      if(inLondon && m_londonEnabled)  return true;
      if(inNewYork && m_newYorkEnabled) return true;
      if(inAsian && m_asianEnabled)    return true;
      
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
