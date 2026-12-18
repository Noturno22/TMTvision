//+------------------------------------------------------------------+
//|                                                  GannMap.mqh     |
//|             Geometric price/time map (GANN) - grid + diagonals   |
//| Mirror of PythonAI/strategies/gann/map.py                        |
//+------------------------------------------------------------------+
#property strict

#ifndef GANN_MAP_MQH
#define GANN_MAP_MQH

//~15 dias de M15 p/ ancora (range da referencia: 25 nov - 9 dez 2026;
//~1920 apanhava o pico 3891 de 17 nov e desalinava do mapa desenhado)
#define GANN_LOOKBACK_BARS      1440
#define GANN_TIME_STEP_BARS     192      // 2 dias de M15 por linha vertical
#define GANN_N_CELLS            24       // celulas entre low->high (ref: 25 niveis)
#define GANN_TOUCH_TOL_ATR_MULT 0.25     // tolerancia de toque (x ATR15)
#define GANN_ANGLE_COUNT        5
#define GANN_MAX_LINES          64

enum GannTouchState
{
   GANN_TS_NONE = 0,
   GANN_TS_APPROACH,
   GANN_TS_TOUCH,
   GANN_TS_REJECT,
   GANN_TS_BREAK
};

class CGannMap
{
private:
   int      m_lookback;
   int      m_timeStep;
   int      m_nCells;
   double   m_priceStepInput;
   double   m_touchTolAtrMult;
   double   m_angleRatio[GANN_ANGLE_COUNT];
   string   m_angleName[GANN_ANGLE_COUNT];

   bool     m_valid;
   int      m_topPos, m_botPos, m_basePos;
   double   m_topPrice, m_botPrice, m_priceStep, m_atr15;
   int      m_lastPos;
   double   m_lastClose;
   datetime m_times[];          // coords cronologicas (0 = mais antiga)
   int      m_count;

   long     m_chartId;
   string   m_prefix;
   bool     m_draw;

   //--- ATR14 (espelho do ewm alpha=1/14 do pandas; array cronologico)
   double Atr14(const MqlRates &c[], const int n) const
   {
      if(n < 15)
         return 0.0;
      double atr = c[0].high - c[0].low;
      for(int i = 1; i < n; i++)
      {
         double tr = MathMax(c[i].high - c[i].low,
                    MathMax(MathAbs(c[i].high - c[i-1].close),
                            MathAbs(c[i].low  - c[i-1].close)));
         atr += (tr - atr) / 14.0;
      }
      return atr;
   }

   double LevelInternal(const int k) const
   {
      return m_botPrice + k * m_priceStep;
   }

public:
   CGannMap(void)
   {
      m_lookback        = GANN_LOOKBACK_BARS;
      m_timeStep        = GANN_TIME_STEP_BARS;
      m_nCells          = GANN_N_CELLS;
      m_priceStepInput  = 0.0;
      m_touchTolAtrMult = GANN_TOUCH_TOL_ATR_MULT;
      // ratios: 4x1=0.25, 2x1=0.5, 1x1=1, 1x2=2, 1x4=4
      m_angleRatio[0] = 0.25; m_angleName[0] = "4x1";
      m_angleRatio[1] = 0.5;  m_angleName[1] = "2x1";
      m_angleRatio[2] = 1.0;  m_angleName[2] = "1x1";
      m_angleRatio[3] = 2.0;  m_angleName[3] = "1x2";
      m_angleRatio[4] = 4.0;  m_angleName[4] = "1x4";
      m_valid     = false;
      m_topPos    = 0;
      m_botPos    = 0;
      m_basePos   = 0;
      m_topPrice  = 0.0;
      m_botPrice  = 0.0;
      m_priceStep = 0.0;
      m_atr15     = 0.0;
      m_lastPos   = -1;
      m_lastClose = 0.0;
      m_count     = 0;
      m_chartId   = 0;
      m_prefix    = "Q5_GANN_";
      m_draw      = true;
   }

   void Configure(const int lookback, const int timeStep, const int nCells,
                  const double priceStep, const double tolAtrMult,
                  const long chartId = 0, const bool draw = true)
   {
      m_lookback        = MathMax(60, lookback);
      m_timeStep        = MathMax(2, timeStep);
      m_nCells          = MathMax(4, nCells);
      m_priceStepInput  = MathMax(0.0, priceStep);
      m_touchTolAtrMult = MathMax(0.05, tolAtrMult);
      m_chartId         = chartId;
      m_draw            = draw;
   }

   bool Valid(void)        const { return m_valid; }
   double PriceStep(void)  const { return m_priceStep; }
   double Atr15(void)      const { return m_atr15; }
   int    LastPos(void)    const { return m_lastPos; }
   int    CellCount(void)  const { return m_nCells; }
   int    TimeStep(void)   const { return m_timeStep; }
   double TopPrice(void)   const { return m_topPrice; }
   double BotPrice(void)   const { return m_botPrice; }

   double Level(const int k) const
   {
      if(!m_valid || k < 0 || k > m_nCells)
         return 0.0;
      return LevelInternal(k);
   }

   datetime TimeAt(const int pos) const
   {
      if(pos < 0 || pos >= m_count)
         return 0;
      return m_times[pos];
   }

   //--- indice cronologico de um tempo; -1 se fora da janela
   int PosOf(const datetime t) const
   {
      for(int i = 0; i < m_count; i++)
         if(m_times[i] == t)
            return i;
      return -1;
   }

   //--- nivel horizontal mais proximo acima (+1) ou abaixo (-1)
   void NearestLevel(const double price, const int dir,
                     double &level, double &dist) const
   {
      level = 0.0; dist = 1e300;
      if(!m_valid) return;
      for(int k = 0; k <= m_nCells; k++)
      {
         double lv = LevelInternal(k);
         if(dir > 0 && lv > price + 1e-9)
         {
            if(lv - price < dist) { dist = lv - price; level = lv; }
         }
         else if(dir < 0 && lv < price - 1e-9)
         {
            if(price - lv < dist) { dist = price - lv; level = lv; }
         }
      }
      if(level == 0.0) dist = 1e300;
   }

   //--- preco da diagonal na barra pos ('top' desce, 'bottom' sobe)
   double DiagonalPrice(const int pos, const int side, const double ratio) const
   {
      if(!m_valid) return 0.0;
      if(side > 0) // top fan (descendente)
         return m_topPrice - ratio * m_priceStep * (pos - m_topPos) / m_timeStep;
      return m_botPrice + ratio * m_priceStep * (pos - m_botPos) / m_timeStep;
   }

   //--- todas as linhas (25 horizontais + 10 diagonais) na barra pos
   int LinesAt(const int pos, double &prices[], string &names[]) const
   {
      int n = 0;
      if(!m_valid) return 0;
      ArrayResize(prices, GANN_MAX_LINES);
      ArrayResize(names, GANN_MAX_LINES);
      for(int k = 0; k <= m_nCells && n < GANN_MAX_LINES; k++)
      {
         prices[n] = LevelInternal(k);
         names[n]  = "H" + IntegerToString(k);
         n++;
      }
      for(int a = 0; a < GANN_ANGLE_COUNT; a++)
      {
         if(n + 2 > GANN_MAX_LINES) break;
         prices[n] = DiagonalPrice(pos, +1, m_angleRatio[a]);
         names[n]  = "D" + m_angleName[a] + "T";
         n++;
         prices[n] = DiagonalPrice(pos, -1, m_angleRatio[a]);
         names[n]  = "D" + m_angleName[a] + "B";
         n++;
      }
      return n;
   }

   //--- linha mais proxima acima (+1) ou abaixo (-1)
   void NearestLine(const double price, const int pos, const int dir,
                    double &level, double &dist, string &name) const
   {
      level = 0.0; dist = 1e300; name = "";
      double prices[GANN_MAX_LINES]; string names[GANN_MAX_LINES];
      int n = LinesAt(pos, prices, names);
      for(int i = 0; i < n; i++)
      {
         double d = 0.0;
         if(dir > 0 && prices[i] > price + 1e-9)       d = prices[i] - price;
         else if(dir < 0 && prices[i] < price - 1e-9)   d = price - prices[i];
         else continue;
         if(d < dist) { dist = d; level = prices[i]; name = names[i]; }
      }
      if(level == 0.0) dist = 1e300;
   }

   //--- primeira linha alem de price na direcao dir (alvo min RR)
   void LineBeyond(const double price, const int pos, const int dir,
                   double &level, double &dist, string &name) const
   {
      level = 0.0; dist = 1e300; name = "";
      double prices[GANN_MAX_LINES]; string names[GANN_MAX_LINES];
      int n = LinesAt(pos, prices, names);
      for(int i = 0; i < n; i++)
      {
         double d = 0.0;
         if(dir > 0 && prices[i] >= price - 1e-9)       d = prices[i] - price;
         else if(dir < 0 && prices[i] <= price + 1e-9)   d = price - prices[i];
         else continue;
         if(d < dist) { dist = d; level = prices[i]; name = names[i]; }
      }
      if(level == 0.0) dist = 1e300;
   }

   int Confluence(const double price, const int pos, const double tol) const
   {
      if(!m_valid) return 0;
      int cnt = 0;
      double prices[GANN_MAX_LINES]; string names[GANN_MAX_LINES];
      int n = LinesAt(pos, prices, names);
      for(int i = 0; i < n; i++)
         if(MathAbs(prices[i] - price) <= tol)
            cnt++;
      return cnt;
   }

   int TouchState(const double price, const int pos, const double tol) const
   {
      if(!m_valid) return GANN_TS_NONE;
      double lv, d; string nm;
      NearestLine(price, pos, +1, lv, d, nm);
      double dUp = d;
      NearestLine(price, pos, -1, lv, d, nm);
      double dist = MathMin(dUp, d);
      if(dist <= tol)     return GANN_TS_TOUCH;
      if(dist <= 2.0*tol) return GANN_TS_APPROACH;
      return GANN_TS_NONE;
   }

   //--- True se ha linha do mapa CONTRA a direcao do trade dentro da tolerancia
   bool Blocked(const int dir, const double price, const int pos,
                const double tol = -1.0) const
   {
      if(!m_valid) return false;
      const double t = (tol > 0.0) ? tol : m_touchTolAtrMult * m_atr15;
      double lv, d; string nm;
      NearestLine(price, pos, dir, lv, d, nm);
      return d <= t;
   }

   //--- vela de reacao na linha: piercing + fecho de volta (espelho Python)
   static bool Reaction(const MqlRates &bar, const double level,
                        const int dir, const double tol)
   {
      if(dir > 0)
         return (bar.low <= level + tol && bar.close > level && bar.close >= bar.open);
      return (bar.high >= level - tol && bar.close < level && bar.close <= bar.open);
   }

   //+------------------------------------------------------------------+
   //| Update: reancora na janela (series[]: idx0 = mais recente)        |
   //+------------------------------------------------------------------+
   bool Update(const MqlRates &series[], const int count)
   {
      m_valid   = false;
      m_lastPos = -1;
      m_count   = 0;
      if(count < 60)
         return false;

      //--- converte para ordem cronologica (espelho do c15[] do StructureContext)
      const int n = count;
      MqlRates c[];
      ArrayResize(c, n);
      for(int i = 0; i < n; i++)
         c[i] = series[(n - 1) - i];

      const double atr15 = Atr14(c, n);
      if(atr15 <= 0.0)
         return false;

      const int start = MathMax(0, n - m_lookback);
      int hi = start, lo = start;
      for(int i = start + 1; i < n; i++)
      {
         if(c[i].high > c[hi].high) hi = i;
         if(c[i].low  < c[lo].low)  lo = i;
      }
      const double topPrice = c[hi].high;
      const double botPrice = c[lo].low;
      if(topPrice <= botPrice)
         return false;
      const double step = (m_priceStepInput > 0.0) ? m_priceStepInput
                                                  : (topPrice - botPrice) / m_nCells;
      if(step <= 0.0)
         return false;

      m_topPos    = hi;
      m_botPos    = lo;
      m_basePos   = MathMin(hi, lo);
      m_topPrice  = topPrice;
      m_botPrice  = botPrice;
      m_priceStep = step;
      m_atr15     = atr15;
      m_valid     = true;
      m_lastPos   = n - 1;
      m_lastClose = c[n - 1].close;

      ArrayResize(m_times, n);
      for(int i = 0; i < n; i++)
         m_times[i] = c[i].time;
      m_count = n;
      return true;
   }

   //+------------------------------------------------------------------+
   //| Desenho no grafico (H horizontais, V verticais, D diagonais)      |
   //+------------------------------------------------------------------+
   void DrawObjects(void)
   {
      if(!m_valid || !m_draw)
      {
         DeleteObjects();
         return;
      }
      const long chart = m_chartId;
      const int  digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);

      //--- horizontais (full width, como a referencia)
      for(int k = 0; k <= m_nCells; k++)
      {
         const string nm = m_prefix + "H" + IntegerToString(k);
         if(!ObjectCreate(chart, nm, OBJ_HLINE, 0, 0, LevelInternal(k)))
            ObjectMove(chart, nm, 0, 0, LevelInternal(k));
         ObjectSetInteger(chart, nm, OBJPROP_COLOR, clrDodgerBlue);
         ObjectSetInteger(chart, nm, OBJPROP_STYLE, STYLE_DOT);
         ObjectSetInteger(chart, nm, OBJPROP_WIDTH, 1);
         ObjectSetInteger(chart, nm, OBJPROP_BACK, true);
         ObjectSetString(chart, nm, OBJPROP_TEXT,
                         DoubleToString(LevelInternal(k), digits));
      }

      //--- verticais de tempo (bar index + projecao p/ fora da janela)
      const int back = 8, fwd = 32;
      for(int kk = -back; kk <= fwd; kk++)
      {
         const int idx = m_basePos + kk * m_timeStep;
         datetime t;
         if(idx >= 0 && idx < m_count)
            t = m_times[idx];
         else if(idx < 0)
            t = m_times[0] + idx * PeriodSeconds(PERIOD_M15);
         else
            t = m_times[m_count - 1] + (idx - (m_count - 1)) * PeriodSeconds(PERIOD_M15);
         const string nm = m_prefix + "V" + IntegerToString(kk + back);
         if(!ObjectCreate(chart, nm, OBJ_VLINE, 0, t, 0))
            ObjectMove(chart, nm, 0, t, 0);
         ObjectSetInteger(chart, nm, OBJPROP_COLOR, clrGray);
         ObjectSetInteger(chart, nm, OBJPROP_STYLE, STYLE_DOT);
         ObjectSetInteger(chart, nm, OBJPROP_WIDTH, 1);
         ObjectSetInteger(chart, nm, OBJPROP_BACK, true);
      }

      //--- diagonais (ray right = projecao como na referencia)
      const datetime tTop  = m_times[m_topPos];
      const datetime tBot  = m_times[m_botPos];
      const datetime tLast = m_times[m_count - 1];
      for(int a = 0; a < GANN_ANGLE_COUNT; a++)
      {
         const string nT = m_prefix + "DT" + m_angleName[a];
         const double yT0 = m_topPrice;
         const double yT1 = DiagonalPrice(m_lastPos, +1, m_angleRatio[a]);
         if(!ObjectCreate(chart, nT, OBJ_TREND, 0, tTop, yT0, tLast, yT1))
         {
            ObjectMove(chart, nT, 0, tTop, yT0);
            ObjectMove(chart, nT, 1, tLast, yT1);
         }
         ObjectSetInteger(chart, nT, OBJPROP_COLOR, clrTomato);
         ObjectSetInteger(chart, nT, OBJPROP_WIDTH, 1);
         ObjectSetInteger(chart, nT, OBJPROP_RAY_RIGHT, true);
         ObjectSetInteger(chart, nT, OBJPROP_BACK, true);

         const string nB = m_prefix + "DB" + m_angleName[a];
         const double yB0 = m_botPrice;
         const double yB1 = DiagonalPrice(m_lastPos, -1, m_angleRatio[a]);
         if(!ObjectCreate(chart, nB, OBJ_TREND, 0, tBot, yB0, tLast, yB1))
         {
            ObjectMove(chart, nB, 0, tBot, yB0);
            ObjectMove(chart, nB, 1, tLast, yB1);
         }
         ObjectSetInteger(chart, nB, OBJPROP_COLOR, clrMediumSeaGreen);
         ObjectSetInteger(chart, nB, OBJPROP_WIDTH, 1);
         ObjectSetInteger(chart, nB, OBJPROP_RAY_RIGHT, true);
         ObjectSetInteger(chart, nB, OBJPROP_BACK, true);
      }

      //--- rotulo de estado
      const string lbl = m_prefix + "LBL";
      if(!ObjectCreate(chart, lbl, OBJ_LABEL, 0, 0, 0))
         ObjectSetInteger(chart, lbl, OBJPROP_TIME, 0);
      ObjectSetInteger(chart, lbl, OBJPROP_CORNER, CORNER_RIGHT_UPPER);
      ObjectSetInteger(chart, lbl, OBJPROP_XDISTANCE, 15);
      ObjectSetInteger(chart, lbl, OBJPROP_YDISTANCE, 20);
      ObjectSetString(chart, lbl, OBJPROP_TEXT,
                      StringFormat("GANN MAP %s/%s step=%s",
                                   DoubleToString(m_topPrice, digits),
                                   DoubleToString(m_botPrice, digits),
                                   DoubleToString(m_priceStep, digits)));
      ObjectSetString(chart, lbl, OBJPROP_FONT, "Arial");
      ObjectSetInteger(chart, lbl, OBJPROP_FONTSIZE, 9);
      ObjectSetInteger(chart, lbl, OBJPROP_COLOR, clrYellow);
   }

   void DeleteObjects(void)
   {
      ObjectsDeleteAll(m_chartId, m_prefix);
   }
};

#endif
