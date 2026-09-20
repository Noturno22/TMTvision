//+------------------------------------------------------------------+
//|                                               BoomClock.mqh      |
//|                   Filter - CLOCK.md marks + boom windows          |
//+------------------------------------------------------------------+
// Centralizes the 32 boom marks from CLOCK.md (45-min grid).
// Provides circular (midnight-wrap) time helpers shared by the BOOM
// entry engine (post-boom gate) and the post-boom manager.
// Mirror of PythonAI/strategies/boom/clock.py
//+------------------------------------------------------------------+

#property strict

#define BOOM_MARKS_COUNT  32
#define BOOM_MINUTES_DAY  1440

// CLOCK.md stores the boom marks in ANGOLA local time (UTC+1). This
// terminal/PC runs GMT+0, so the matching server minute-of-day is
// ANGOLA - 1h. The offset is applied while copying the marks so that
// `MinuteOfDay(server bar time)` lines up with the real boom instants.
#define BOOM_CLOCK_ANGOLA_TO_MT5_MIN  60

//+------------------------------------------------------------------+
//| Copy the 32 CLOCK.md marks (Angola local) into marks[] as        |
//| MT5 server-time minutes-of-day                                   |
//+------------------------------------------------------------------+
void BoomMarks(int &marks[])
{
   ArrayResize(marks, BOOM_MARKS_COUNT);
   int src[BOOM_MARKS_COUNT] =
   {
      0*60+30, 1*60+15, 2*60+0,  2*60+45, 3*60+30, 4*60+15, 5*60+0,  5*60+45,
      6*60+30, 7*60+15, 8*60+0,  8*60+45, 9*60+30, 10*60+15,11*60+0,  11*60+45,
      12*60+30,13*60+15,14*60+0, 14*60+45,15*60+30,16*60+15,17*60+0,  17*60+45,
      18*60+30,19*60+15,20*60+0, 20*60+45,21*60+30,22*60+15,23*60+0,  23*60+45
   };
   for(int i = 0; i < BOOM_MARKS_COUNT; i++)
   {
      int v = src[i] - BOOM_CLOCK_ANGOLA_TO_MT5_MIN;   // UTC+1 -> GMT+0
      if(v < 0)
         v += BOOM_MINUTES_DAY;
      marks[i] = v;
   }
}

//+------------------------------------------------------------------+
//| Minutes that t is after midnight                                 |
//+------------------------------------------------------------------+
int MinuteOfDay(const datetime t)
{
   MqlDateTime dt;
   TimeToStruct(t, dt);
   return dt.hour * 60 + dt.min;
}

//+------------------------------------------------------------------+
//| Circular minutes from `cur` forward to the next mark             |
//| (0 means exactly at a mark)                                      |
//+------------------------------------------------------------------+
int MinutesUntilNextMark(const int cur, const int &marks[])
{
   int best = BOOM_MINUTES_DAY;
   for(int i = 0; i < BOOM_MARKS_COUNT; i++)
   {
      int d = marks[i] - cur;
      int dist = d % BOOM_MINUTES_DAY;
      if(dist < 0)
         dist += BOOM_MINUTES_DAY;
      if(dist < best)
         best = dist;
   }
   return best;
}

//+------------------------------------------------------------------+
//| Smallest circular distance from `cur` to any mark                |
//+------------------------------------------------------------------+
int CircularDistToMark(const int cur, const int &marks[])
{
   int best = BOOM_MINUTES_DAY;
   for(int i = 0; i < BOOM_MARKS_COUNT; i++)
   {
      int d = MathAbs(cur - marks[i]);
      int wrap = BOOM_MINUTES_DAY - d;
      if(wrap < d)
         d = wrap;
      if(d < best)
         best = d;
   }
   return best;
}

//+------------------------------------------------------------------+
//| Is t within circular tolerance of any mark?                      |
//+------------------------------------------------------------------+
bool IsClockBeat(const datetime t, const int toleranceMinutes, const int &marks[])
{
   return (CircularDistToMark(MinuteOfDay(t), marks) <= toleranceMinutes);
}

//+------------------------------------------------------------------+
//| Minutes since the most recent mark (0 means exactly at a mark)   |
//+------------------------------------------------------------------+
int MinutesSinceLastMark(const int cur, const int &marks[])
{
   int best = BOOM_MINUTES_DAY;
   for(int i = 0; i < BOOM_MARKS_COUNT; i++)
   {
      int d = cur - marks[i];
      int dist = d % BOOM_MINUTES_DAY;
      if(dist < 0)
         dist += BOOM_MINUTES_DAY;
      if(dist < best)
         best = dist;
   }
   return best;
}

//+------------------------------------------------------------------+
//| Bar close qualifies when the next mark is in [holdback, window]  |
//+------------------------------------------------------------------+
bool IsPreBoomWindow(const datetime barCloseTime, const int windowMinutes,
                     const int holdbackMinutes, const int &marks[])
{
   int until = MinutesUntilNextMark(MinuteOfDay(barCloseTime), marks);
   return (until >= holdbackMinutes && until <= windowMinutes);
}

//+------------------------------------------------------------------+
//| Bar close qualifies when it is has fired and we have waited       |
//| waitMinutes, and we are still within windowEnd of the mark        |
//| (post-boom entry: wait for the boom to hit, then react).          |
//+------------------------------------------------------------------+
bool IsPostBoomWindow(const datetime barCloseTime, const int waitMinutes,
                      const int windowEndMinutes, const int &marks[])
{
   int since = MinutesSinceLastMark(MinuteOfDay(barCloseTime), marks);
   return (since >= waitMinutes && since <= windowEndMinutes);
}

//+------------------------------------------------------------------+
//| Post-boom window: after waiting waitMinutes, keep accepting until  |
//| the next mark arrives (used by EMA-cross confirmation mode).       |
//+------------------------------------------------------------------+
bool IsPostBoomWindowUntilNextMark(const datetime barCloseTime, const int waitMinutes,
                                   const int &marks[])
{
   int since = MinutesSinceLastMark(MinuteOfDay(barCloseTime), marks);
   int until = MinutesUntilNextMark(MinuteOfDay(barCloseTime), marks);
   return (since >= waitMinutes && until > 0);
}

//+------------------------------------------------------------------+
//| Post-boom window with an optional cap: when maxWindowMinutes > 0, |
//| accept only [wait, maxWindowMinutes) after the last mark (a       |
//| bounded post-boom slice); when <= 0 it falls back to accepting    |
//| until the next mark (full cycle).                                 |
//+------------------------------------------------------------------+
bool IsPostBoomWindowUntilNextMark(const datetime barCloseTime, const int waitMinutes,
                                   const int maxWindowMinutes, const int &marks[])
{
   if(maxWindowMinutes <= 0)
      return IsPostBoomWindowUntilNextMark(barCloseTime, waitMinutes, marks);

   int since = MinutesSinceLastMark(MinuteOfDay(barCloseTime), marks);
   return (since >= waitMinutes && since < maxWindowMinutes);
}
