//+------------------------------------------------------------------+
//|                                          VolumeProfile.mqh       |
//|                 Indicator — Session Volume Profile (M5)           |
//+------------------------------------------------------------------+
// Mirrors PythonAI/strategies/boom/confluence.py poc_mitigated():
// accumulates volume by price bucket (width 0.25) over the closed M5
// tail belonging to the current session (since 00:00) and returns the
// price of the most-traded bucket (POC). The engine decides the side by
// comparing the decision-bar close against the POC.
// Input rates are in series order (index 0 = newest, 1 = newest closed).
// Stateless: every call re-scans, so it cross-checks the Python
// replicator exactly.
//+------------------------------------------------------------------+

#ifndef VOLUME_PROFILE_MQH
#define VOLUME_PROFILE_MQH

#property strict

#define VOLUME_PROFILE_BUCKET      0.25   // price bucket width in $
#define VOLUME_PROFILE_WINDOW_BARS 40     // session tail scanned (DETECT_BARS parity)
#define VOLUME_PROFILE_M5_SECONDS  300

//+------------------------------------------------------------------+
//| Class: CVolumeProfile                                            |
//+------------------------------------------------------------------+
class CVolumeProfile
{
private:
   double m_bucket;
   int    m_windowBars;

public:
   //+------------------------------------------------------------------+
   //| Constructor                                                      |
   //+------------------------------------------------------------------+
   CVolumeProfile(void) : m_bucket(VOLUME_PROFILE_BUCKET),
                          m_windowBars(VOLUME_PROFILE_WINDOW_BARS) {}

   //+------------------------------------------------------------------+
   //| Session POC price over the closed M5 tail as of `now`. Returns   |
   //| <= 0.0 when there is no tradable session volume (mirror of NaN). |
   //+------------------------------------------------------------------+
   double SessionPOC(const MqlRates &rates[], const int total,
                     const datetime now) const;
};

//+------------------------------------------------------------------+
//| Most-traded price bucket since 00:00                              |
//+------------------------------------------------------------------+
double CVolumeProfile::SessionPOC(const MqlRates &rates[], const int total,
                                  const datetime now) const
{
   int n = MathMin(m_windowBars, total - 1);
   if(n < 1)
      return 0.0;

   MqlDateTime t;
   TimeToStruct(now, t);
   t.hour = 0; t.min = 0; t.sec = 0;
   datetime dayStart = StructToTime(t);

   //--- accumulate volume by bucket over the today tail (series 1..n)
   long   bucketIdx[];
   double bucketVol[];
   int    nBuckets = 0;
   double totalVol = 0.0;

   for(int s = 1; s <= n; s++)
   {
      if(rates[s].time < dayStart)
         continue;
      if(rates[s].time + VOLUME_PROFILE_M5_SECONDS > now)
         continue;
      totalVol += (double)rates[s].tick_volume;
   }
   if(totalVol <= 0.0)
      return 0.0;

   for(int s = 1; s <= n; s++)
   {
      if(rates[s].time < dayStart)
         continue;
      if(rates[s].time + VOLUME_PROFILE_M5_SECONDS > now)
         continue;

      double mid = (rates[s].high + rates[s].low) / 2.0;
      long   b   = (long)MathRound(mid / m_bucket);

      bool found = false;
      for(int k = 0; k < nBuckets; k++)
         if(bucketIdx[k] == b)
         {
            bucketVol[k] += (double)rates[s].tick_volume;
            found = true;
            break;
         }
      if(!found)
      {
         ArrayResize(bucketIdx, nBuckets + 1);
         ArrayResize(bucketVol, nBuckets + 1);
         bucketIdx[nBuckets] = b;
         bucketVol[nBuckets] = (double)rates[s].tick_volume;
         nBuckets++;
      }
   }

   double best = DBL_MIN;
   long   bestBucket = 0;
   for(int k = 0; k < nBuckets; k++)
      if(bucketVol[k] > best)
      {
         best       = bucketVol[k];
         bestBucket = bucketIdx[k];
      }
   if(bestBucket == 0)
      return 0.0;
   return (double)bestBucket * m_bucket;
}

#endif   // VOLUME_PROFILE_MQH
