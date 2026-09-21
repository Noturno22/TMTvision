//+------------------------------------------------------------------+
//|                                   StructureContext.mqh           |
//|             Wyckoff phase gate + LTB/LTA trendlines (BOOM)        |
//| Mirror of PythonAI/strategies/boom/structure_context.py           |
//+------------------------------------------------------------------+
#property strict

#ifndef STRUCTURE_CONTEXT_MQH
#define STRUCTURE_CONTEXT_MQH

enum STRUCTURE_PHASE
{
   PHASE_UNKNOWN     = 0,
   PHASE_DECLINE,
   PHASE_ACCUMULATION,
   PHASE_DISTRIBUTION,
   PHASE_MARKUP,
   PHASE_MARKDOWN
};

#define STRUCTURE_LAG_BARS            2
#define STRUCTURE_SLOPE_FLAT_ATR_MULT 0.02
#define STRUCTURE_TOUCH_TOL_ATR_MULT  0.25
#define STRUCTURE_RANGE_ATR_MULT      1.5
#define STRUCTURE_EVENT_MIN_BARS      24
#define STRUCTURE_SC_RANGE_MULT       1.5
#define STRUCTURE_VOL_SPIKE_MULT      1.5
#define STRUCTURE_VOL_LOOKBACK        10
#define STRUCTURE_ATR14_PERIOD        14
#define STRUCTURE_ATR5_PERIOD         5
#define STRUCTURE_BREAKOUT_ATR_MULT   0.3
#define STRUCTURE_BREAKOUT_BARS       2

class CStructureContext
{
private:
   int      m_minTouches;
   double   m_rangeAtrMult;
   double   m_breakoutAtrMult;
   int      m_breakoutBars;

   int      m_phase;
   int      m_breakDir;
   int      m_breakCount;
   double   m_ltaBasePos, m_ltaBasePrice, m_ltaSlope, m_ltaTouches;
   double   m_ltbBasePos, m_ltbBasePrice, m_ltbSlope, m_ltbTouches;
   bool     m_linesValid;
   double   m_rangeTop, m_rangeBot;
   int      m_curBar;
   datetime m_curTime, m_baseTime;
   datetime m_ltaBaseTime, m_ltbBaseTime;

   double AtrWilder(const MqlRates &rates[], const int n, const int period, const int rev) const
   {
      if(n - rev < period)
         return 0.0;
      int i0 = n - 1 - rev;
      double sum = 0.0;
      for(int i = i0 - period + 1; i <= i0; i++)
      {
         double tr = MathMax(rates[i].high - rates[i].low,
                    MathMax(MathAbs(rates[i].high - rates[i-1].close),
                            MathAbs(rates[i].low  - rates[i-1].close)));
         sum += tr;
      }
      return sum / period;
   }

   double LevelAt(const double basePos, const double basePrice, const double slope, const int pos) const
   {
      return basePrice + slope * (pos - basePos);
   }

   double VolMeanLast(const MqlRates &rates[], const int upto, const int look) const
   {
      if(upto <= 0)
         return 0.0;
      int from = MathMax(0, upto - look);
      double s = 0.0;
      for(int k = from; k < upto; k++)
         s += (double)rates[k].tick_volume;
      return s / (upto - from);
   }

   bool SpikeAt(const MqlRates &rates[], const int i) const
   {
      double mv = VolMeanLast(rates, i, STRUCTURE_VOL_LOOKBACK);
      if(mv <= 0.0)
         return (rates[i].tick_volume > 0.0);
      return (rates[i].tick_volume >= STRUCTURE_VOL_SPIKE_MULT * mv);
   }

   void BuildLines(const int &pHiPos[], const double &pHiLvl[], const int nHi,
                   const int &pLoPos[], const double &pLoLvl[], const int nLo,
                   double &ltaBP, double &ltaPr, double &ltaSl, double &ltbBP,
                   double &ltbPr, double &ltbSl, bool &okLta, bool &okLtb) const
   {
      okLta = okLtb = false;
      if(nLo >= 2)
      {
         if(pLoPos[nLo-1] > pLoPos[nLo-2] && pLoLvl[nLo-1] >= pLoLvl[nLo-2])
         {
            ltaBP = pLoPos[nLo-2]; ltaPr = pLoLvl[nLo-2];
            ltaSl = (pLoLvl[nLo-1] - pLoLvl[nLo-2]) / (pLoPos[nLo-1] - pLoPos[nLo-2]);
            okLta = true;
         }
      }
      if(nHi >= 2)
      {
         if(pHiPos[nHi-1] > pHiPos[nHi-2] && pHiLvl[nHi-1] <= pHiLvl[nHi-2])
         {
            ltbBP = pHiPos[nHi-2]; ltbPr = pHiLvl[nHi-2];
            ltbSl = (pHiLvl[nHi-1] - pHiLvl[nHi-2]) / (pHiPos[nHi-1] - pHiPos[nHi-2]);
            okLtb = true;
         }
      }
   }

   int TouchCount(const int &pPos[], const double &pLvl[], const int nP,
                  const double basePos, const double basePrice, const double slope,
                  const double tol) const
   {
      int cnt = 0;
      for(int i = 0; i < nP - 2; i++)
      {
         double target = LevelAt(basePos, basePrice, slope, pPos[i]);
         if(MathAbs(pLvl[i] - target) <= tol)
            cnt++;
      }
      return cnt;
   }

   long   m_chartId;
   string m_prefix;

public:
   CStructureContext(void)
   {
      m_minTouches      = 2;
      m_rangeAtrMult    = STRUCTURE_RANGE_ATR_MULT;
      m_breakoutAtrMult = STRUCTURE_BREAKOUT_ATR_MULT;
      m_breakoutBars    = STRUCTURE_BREAKOUT_BARS;
      m_phase           = PHASE_UNKNOWN;
      m_breakDir        = 0;
      m_breakCount      = 0;
      m_linesValid      = false;
      m_rangeTop        = 0.0;
      m_rangeBot        = 0.0;
      m_curBar          = 0;
      m_curTime         = 0;
      m_baseTime        = 0;
      m_ltaBaseTime     = 0;
      m_ltbBaseTime     = 0;
      m_chartId         = 0;
      m_prefix          = "Q5_";
   }

   void Configure(const int minTouches = 2, const double rangeAtrMult = STRUCTURE_RANGE_ATR_MULT,
                  const double breakoutAtrMult = STRUCTURE_BREAKOUT_ATR_MULT,
                  const int breakoutBars = STRUCTURE_BREAKOUT_BARS,
                  const long chartId = 0, const string prefix = "Q5_")
   {
      m_minTouches      = minTouches;
      m_rangeAtrMult    = rangeAtrMult;
      m_breakoutAtrMult = breakoutAtrMult;
      m_breakoutBars    = breakoutBars;
      m_chartId         = chartId;
      m_prefix          = prefix;
   }

   void SetChart(const long chartId, const string prefix) { m_chartId = chartId; m_prefix = prefix; }

   int  Phase(void)              const { return m_phase; }
   bool IsEntryBlocked(void)     const { return (m_phase == PHASE_ACCUMULATION || m_phase == PHASE_DISTRIBUTION); }
   bool LinesValid(void)         const { return m_linesValid; }
   double LtaLevel(const int pos) const
   {
      return m_linesValid ? LevelAt(m_ltaBasePos, m_ltaBasePrice, m_ltaSlope, pos) : 0.0;
   }
   double LtbLevel(const int pos) const
   {
      return m_linesValid ? LevelAt(m_ltbBasePos, m_ltbBasePrice, m_ltbSlope, pos) : 0.0;
   }

   void Update(const MqlRates &m15[], const MqlRates &m5[], const int n15, const int n5);
   void DrawObjects(void);
};

//+------------------------------------------------------------------+
//| Single closed-bar update (mirror of StructureContext.update)      |
//+------------------------------------------------------------------+
void CStructureContext::Update(const MqlRates &m15[], const MqlRates &m5[], const int n15, const int n5)
{
   int prev = m_phase;               // guarda fase anterior (histerese)
   m_phase = PHASE_UNKNOWN;
   m_linesValid = false;
   if(n15 < 20 || n5 < 6)
      return;

   //--- chronological closed bars (series order: index0 = forming)
   MqlRates c15[]; MqlRates c5[];
   int v15 = n15 - 1; ArrayResize(c15, v15);
   for(int i = 0; i < v15; i++)
      c15[i] = m15[(n15 - 1) - i];   // closed bars only (skip series idx 0)
   int v5 = n5 - 1; ArrayResize(c5, v5);
   for(int i = 0; i < v5; i++)
      c5[i] = m5[(n5 - 1) - i];

   double atr15 = AtrWilder(c15, v15, STRUCTURE_ATR14_PERIOD, 0);
   double atr5  = AtrWilder(c5,  v5,  STRUCTURE_ATR5_PERIOD, 0);
   if(atr15 <= 0.0)
      return;

   //--- tail for pivots: exclude last LAG closed bars
   int tl = v15 - STRUCTURE_LAG_BARS;
   if(tl < 6)
      return;

   int pHiPos[]; double pHiLvl[]; int pLoPos[]; double pLoLvl[];
   for(int i = 2; i < tl - 2; i++)
   {
      double hi = c15[i].high;
      double lo = c15[i].low;
      bool isHi = (hi >= c15[i-2].high && hi >= c15[i-1].high
                && hi >= c15[i+1].high && hi >= c15[i+2].high
                && c15[i-1].high < hi && c15[i+1].high < hi);
      bool isLo = (lo <= c15[i-2].low && lo <= c15[i-1].low
                && lo <= c15[i+1].low && lo <= c15[i+2].low
                && c15[i-1].low > lo && c15[i+1].low > lo);
      if(isHi) { int c = ArraySize(pHiPos); ArrayResize(pHiPos, c+1); ArrayResize(pHiLvl, c+1); pHiPos[c] = i; pHiLvl[c] = hi; }
      if(isLo) { int c = ArraySize(pLoPos); ArrayResize(pLoPos, c+1); ArrayResize(pLoLvl, c+1); pLoPos[c] = i; pLoLvl[c] = lo; }
   }

   bool okLta, okLtb;
   double ltaBP, ltaPr, ltaSl, ltbBP, ltbPr, ltbSl;
   BuildLines(pHiPos, pHiLvl, ArraySize(pHiPos), pLoPos, pLoLvl, ArraySize(pLoPos),
              ltaBP, ltaPr, ltaSl, ltbBP, ltbPr, ltbSl, okLta, okLtb);

   double tol = STRUCTURE_TOUCH_TOL_ATR_MULT * atr15;
   int ltaT = okLta ? TouchCount(pLoPos, pLoLvl, ArraySize(pLoPos), ltaBP, ltaPr, ltaSl, tol) : 0;
   int ltbT = okLtb ? TouchCount(pHiPos, pHiLvl, ArraySize(pHiPos), ltbBP, ltbPr, ltbSl, tol) : 0;

   //--- events (ACUMULACAO / DISTRIBUICAO) over the full closed bars
   int win_lo = MathMax(0, v15 - STRUCTURE_EVENT_MIN_BARS);

   int scPos = -1, arPos = -1; double bestRng = 0.0;
   int buPos = -1; double buRng = 0.0;
   for(int i = win_lo; i < v15; i++)
   {
      double hi = c15[i].high, lo = c15[i].low, op = c15[i].open, cl = c15[i].close;
      double rng = hi - lo;
      if(cl < op && rng >= STRUCTURE_SC_RANGE_MULT * atr15 && SpikeAt(c15, i) && rng > bestRng)
      { scPos = i; bestRng = rng; }
      if(cl > op && rng >= STRUCTURE_SC_RANGE_MULT * atr15 && SpikeAt(c15, i) && rng > buRng)
      { buPos = i; buRng = rng; }
   }
   if(scPos >= 0)
   {
      int e = MathMin(v15, scPos + 11); double mh = c15[scPos].high; arPos = scPos;
      for(int i = scPos; i < e; i++) if(c15[i].high > mh) { mh = c15[i].high; arPos = i; }
   }

   bool stHit = false, spring = false;
   for(int i = MathMax(win_lo, arPos + 1); i < v15; i++)
   {
      double hi = c15[i].high, lo = c15[i].low, cl = c15[i].close;
      double rng = hi - lo;
      if(scPos >= 0 && !stHit && MathAbs(lo - c15[scPos].low) <= 0.5 * atr15
         && rng <= 0.75 * atr15 && !SpikeAt(c15, i))
         stHit = true;
      if(scPos >= 0 && lo < c15[scPos].low && cl > c15[scPos].low + 0.1 * atr15)
         spring = true;
   }

   //--- range boundaries: post-SC segment (exclui as 2 barras de rompimento)
   int nTop = v15 - STRUCTURE_LAG_BARS;
   int rs0 = win_lo;
   int rs1 = MathMax(win_lo + 1, nTop);
   if(scPos >= 0)
   {
      rs0 = scPos + 1;
      rs1 = MathMin(v15, MathMax(scPos + 2, nTop));
      if(rs0 >= rs1)   // climax on the newest closed bar: no post-climax segment yet
      {
         scPos = -1;
         arPos = -1;
         rs0 = win_lo;
         rs1 = MathMax(win_lo + 1, nTop);
      }
   }
   double rangeTop = -DBL_MAX, rangeBot = DBL_MAX;
   for(int i = rs0; i < rs1; i++)
   {
      if(c15[i].high > rangeTop) rangeTop = c15[i].high;
      if(c15[i].low  < rangeBot) rangeBot = c15[i].low;
   }

   bool sos = false, utad = false, sow = false;
   if(arPos >= 0)
      for(int i = MathMax(win_lo, arPos + 1); i < v15; i++)
         if(c15[i].close > rangeTop) { sos = true; break; }
   int uStart = (arPos >= 0) ? MathMax(win_lo, arPos + 1) : win_lo;
   for(int i = uStart; i < v15; i++)
      if(c15[i].high > rangeTop && c15[i].close <= rangeTop) { utad = true; break; }
   sow = (c15[v15-1].close < rangeBot + 0.25 * atr15);

   int cur = tl - 1;                     // tail coords (mirror python cur)
   double closeM5 = c5[v5 - 1].close;

   //--- valid range?
   double topNow = LevelAt(ltbBP, ltbPr, ltbSl, cur);
   double botNow = LevelAt(ltaBP, ltaPr, ltaSl, cur);
   bool rvalid = okLta && okLtb
              && MathAbs(ltaSl) <= STRUCTURE_SLOPE_FLAT_ATR_MULT * atr15
              && MathAbs(ltbSl) <= STRUCTURE_SLOPE_FLAT_ATR_MULT * atr15
              && ltaT >= m_minTouches && ltbT >= m_minTouches
              && (topNow - botNow) > 0.0 && (topNow - botNow) <= m_rangeAtrMult * atr15;

   //--- LTA/LTB ficam guardadas sempre que existem swings validos, para que o
   //    desenho mostre as linhas tambem em tendencia (nao so no range).
   if(okLta && okLtb && ltaT >= m_minTouches && ltbT >= m_minTouches)
   {
      m_linesValid  = true;
      m_ltaBasePos  = ltaBP; m_ltaBasePrice = ltaPr; m_ltaSlope = ltaSl; m_ltaTouches = ltaT;
      m_ltbBasePos  = ltbBP; m_ltbBasePrice = ltbPr; m_ltbSlope = ltbSl; m_ltbTouches = ltbT;
      m_curBar      = cur;
      m_curTime     = c15[cur].time;
      m_ltaBaseTime = c15[(int)m_ltaBasePos].time;
      m_ltbBaseTime = c15[(int)m_ltbBasePos].time;
      m_baseTime    = (m_ltaBaseTime < m_ltbBaseTime) ? m_ltaBaseTime : m_ltbBaseTime;
   }

   if(!rvalid)
   {
      bool declining = (okLta && okLtb && ltbSl <= 0.0 && ltaSl <= 0.0 && closeM5 < topNow);
      m_phase = declining ? PHASE_DECLINE : PHASE_UNKNOWN;
      m_breakDir = 0; m_breakCount = 0;
      return;
   }

   //--- classify ACC vs DIST (eventos + regra de posicao)
   double mid = (rangeTop + rangeBot) / 2.0;
   bool acc;
   if(scPos >= 0 && buPos < 0)      acc = true;
   else if(buPos >= 0 && scPos < 0) acc = false;
   else if(scPos >= 0 && buPos >= 0) acc = (scPos >= buPos);
   else acc = ((topNow + botNow) / 2.0 <= mid);

   m_phase = acc ? PHASE_ACCUMULATION : PHASE_DISTRIBUTION;
   m_linesValid = true;
   m_rangeTop = topNow; m_rangeBot = botNow;

   //--- histerese: N closes M5 alem da linha + evento
   bool upIntent = sos && (closeM5 >= botNow + m_breakoutAtrMult * atr5);
   bool downIntent = sow && (closeM5 <= topNow - m_breakoutAtrMult * atr5);
   int dir = upIntent ? 1 : (downIntent ? -1 : 0);
   if(dir == m_breakDir)
      m_breakCount++;
   else
   { m_breakDir = dir; m_breakCount = (dir != 0 ? 1 : 0); }
   if(dir == 1 && m_breakCount >= m_breakoutBars)
      m_phase = PHASE_MARKUP;
   else if(dir == -1 && m_breakCount >= m_breakoutBars)
      m_phase = PHASE_MARKDOWN;
   else if(dir == 0 && (prev == PHASE_MARKUP || prev == PHASE_MARKDOWN))
      m_phase = prev;
}

void CStructureContext::DrawObjects(void)
{
   const long chart = (m_chartId == 0 ? 0 : m_chartId);

   //--- LTA/LTB sao desenhadas SEMPRE que existem (range OU tendencia),
   //    para que o operador veja a estrutura usada nas entradas.
   if(m_linesValid)
   {
      bool trending = (m_phase == PHASE_MARKUP || m_phase == PHASE_MARKDOWN
                       || m_phase == PHASE_DECLINE);
      int  style    = trending ? STYLE_SOLID : STYLE_DOT;
      int  width    = trending ? 2 : 1;
      bool ray      = trending;

      double botNow  = LtaLevel(m_curBar);
      double topNow  = LtbLevel(m_curBar);
      double botBase = LtaLevel((int)m_ltaBasePos);
      double topBase = LtbLevel((int)m_ltbBasePos);

      ObjectCreate(chart, m_prefix + "STR_LTA", OBJ_TREND, 0, m_ltaBaseTime, botBase, m_curTime, botNow);
      ObjectSetInteger(chart, m_prefix + "STR_LTA", OBJPROP_COLOR, clrSteelBlue);
      ObjectSetInteger(chart, m_prefix + "STR_LTA", OBJPROP_STYLE, style);
      ObjectSetInteger(chart, m_prefix + "STR_LTA", OBJPROP_WIDTH, width);
      ObjectSetInteger(chart, m_prefix + "STR_LTA", OBJPROP_RAY_RIGHT, ray);

      ObjectCreate(chart, m_prefix + "STR_LTB", OBJ_TREND, 0, m_ltbBaseTime, topBase, m_curTime, topNow);
      ObjectSetInteger(chart, m_prefix + "STR_LTB", OBJPROP_COLOR, clrTomato);
      ObjectSetInteger(chart, m_prefix + "STR_LTB", OBJPROP_STYLE, style);
      ObjectSetInteger(chart, m_prefix + "STR_LTB", OBJPROP_WIDTH, width);
      ObjectSetInteger(chart, m_prefix + "STR_LTB", OBJPROP_RAY_RIGHT, ray);

      //--- zona (retangulo) apenas quando ha range ACC/DIST
      if(m_phase == PHASE_ACCUMULATION || m_phase == PHASE_DISTRIBUTION)
      {
         ObjectCreate(chart, m_prefix + "STR_ZONE", OBJ_RECTANGLE, 0, m_baseTime, m_rangeTop, m_curTime, m_rangeBot);
         ObjectSetInteger(chart, m_prefix + "STR_ZONE", OBJPROP_COLOR, clrGray);
         ObjectSetInteger(chart, m_prefix + "STR_ZONE", OBJPROP_STYLE, STYLE_SOLID);
         ObjectSetInteger(chart, m_prefix + "STR_ZONE", OBJPROP_BACK, true);
         ObjectSetInteger(chart, m_prefix + "STR_ZONE", OBJPROP_FILL, true);
      }
      else
         ObjectDelete(chart, m_prefix + "STR_ZONE");

      string lbl = m_prefix + "STR_LBL";
      ObjectCreate(chart, lbl, OBJ_LABEL, 0, 0, 0);
      ObjectSetInteger(chart, lbl, OBJPROP_CORNER, CORNER_LEFT_UPPER);
      ObjectSetInteger(chart, lbl, OBJPROP_XDISTANCE, 15);
      ObjectSetInteger(chart, lbl, OBJPROP_YDISTANCE, 40);
      string txt = "STRUCTURE: UNKNOWN (LTA/LTB)";
      if(m_phase == PHASE_ACCUMULATION)      txt = "STRUCTURE: ACCUMULATION (LTA/LTB)";
      else if(m_phase == PHASE_DISTRIBUTION) txt = "STRUCTURE: DISTRIBUTION (LTA/LTB)";
      else if(m_phase == PHASE_MARKUP)       txt = "STRUCTURE: MARKUP (LTA/LTB)";
      else if(m_phase == PHASE_MARKDOWN)     txt = "STRUCTURE: MARKDOWN (LTA/LTB)";
      else if(m_phase == PHASE_DECLINE)      txt = "STRUCTURE: DECLINE (LTA/LTB)";
      ObjectSetString(chart, lbl, OBJPROP_TEXT, txt);
      ObjectSetInteger(chart, lbl, OBJPROP_COLOR, clrYellow);
      ObjectSetInteger(chart, lbl, OBJPROP_FONTSIZE, 9);
      ObjectSetString(chart, lbl, OBJPROP_FONT, "Arial");
   }
   else
   {
      ObjectDelete(chart, m_prefix + "STR_LTA");
      ObjectDelete(chart, m_prefix + "STR_LTB");
      ObjectDelete(chart, m_prefix + "STR_ZONE");
      ObjectDelete(chart, m_prefix + "STR_LBL");
   }
}

#endif
