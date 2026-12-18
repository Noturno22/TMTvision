//+------------------------------------------------------------------+
//|                                               InfoPanel.mqh       |
//|                     UI — Professional On-Chart HUD                 |
//+------------------------------------------------------------------+
// Structured on-chart dashboard built from OBJ_RECTANGLE_LABEL
// (panel + header band + risk status chip + dividers + section ticks)
// and OBJ_LABEL rows. Typography uses Segoe UI for readability and a
// monospaced value column with ledger-style leader lines so numbers
// align like a terminal dashboard. Also visible in the Strategy Tester
// visual mode.
//+------------------------------------------------------------------+

#property strict

//+------------------------------------------------------------------+
//| Panel palette (deep slate + gold, low saturation)                |
//+------------------------------------------------------------------+
#define PANEL_BG C'11,15,22'
#define PANEL_BG_HOT C'22,15,15'
#define PANEL_HEADER C'17,23,36'
#define PANEL_BORDER C'38,51,80'
#define PANEL_BORDER_HOT C'107,49,49'
#define PANEL_DIVIDER C'26,36,51'
#define PANEL_LINE C'33,45,66'
#define PANEL_GOLD C'223,181,109'
#define PANEL_ACCENT C'110,155,255'
#define PANEL_SECTION C'159,178,216'
#define PANEL_TITLE C'237,242,248'
#define PANEL_SUB C'122,134,153'
#define PANEL_OK C'73,217,155'
#define PANEL_NEG C'255,107,107'
#define PANEL_WARN C'240,176,76'
#define PANEL_TEXT C'255,255,255'

#define PANEL_MAX_ROWS 40

//+------------------------------------------------------------------+
//| Row kinds                                                         |
//+------------------------------------------------------------------+
enum EPanelRowKind
{
   P_ROW_TITLE,     // bold white main header text
   P_ROW_SUB,       // dim subtitle text
   P_ROW_DIVIDER,   // thin horizontal rule
   P_ROW_SECTION,   // uppercase section heading with accent tick
   P_ROW_ROW,       // key (left) : value (right-aligned, ledgers)
   P_ROW_RAW        // single full-width monospaced line
};

struct PanelRow
{
   EPanelRowKind kind;
   string        key;
   string        val;
   color         clr;
   int           y;
};

//+------------------------------------------------------------------+
//| Class: CInfoPanel                                                |
//+------------------------------------------------------------------+
class CInfoPanel
{
private:
   string  m_prefix;
   string  m_fontUI;      // Segoe UI          (labels / keys)
   string  m_fontUIBold;  // Segoe UI Bold     (title / sections / chip)
   string  m_fontNum;     // Consolas          (values, tabular)
   int     m_fontTitle;
   int     m_fontSize;
   int     m_fontVal;
   int     m_lineH;
   int     m_lineHTitle;
   int     m_x;
   int     m_y0;
   int     m_padX;
   int     m_padY;
   int     m_minW;

   PanelRow m_rows[PANEL_MAX_ROWS];
   int      m_n;

   // Text metrics per row (measured on every Commit)
   int   m_keyW[PANEL_MAX_ROWS];
   int   m_keyH[PANEL_MAX_ROWS];
   int   m_valW[PANEL_MAX_ROWS];
   int   m_valH[PANEL_MAX_ROWS];

   // Layout results (recomputed on every Commit)
   int   m_panelW;
   int   m_panelH;
   int   m_keyX;
   int   m_valColX;
   int   m_headerH;
   bool  m_hasHeader;
   color m_ledClr;

   // Object-name bookkeeping: names drawn in the previous frame (m_live)
   // and in the current frame (m_frame). Commit deletes only names that
   // are no longer drawn — never ObjectsDeleteAll per frame.
   string m_live[];
   string m_frame[];

   //+------------------------------------------------------------------+
   //| Measure text size with a specific font (fallback = estimate)     |
   //+------------------------------------------------------------------+
   void Measure(const string text, const string font, const int size,
                int &w, int &h)
   {
      TextSetFont(font, size);
      uint uw = 0;
      uint uh = 0;
      if(TextGetSize(text, uw, uh))
      {
         w = (int)uw;
         h = (int)uh;
      }
      else
      {
         w = StringLen(text) * (size + 2);
         h = size + 3;
      }
   }

   //+------------------------------------------------------------------+
   //| Create/update a rectangle object                                 |
   //+------------------------------------------------------------------+
   void SetRect(const string name, const int x, const int y, const int w, const int h,
                const color bg, const color border, const bool back)
   {
      TrackName(name);
      if(ObjectFind(0, name) < 0)
      {
         ObjectCreate(0, name, OBJ_RECTANGLE_LABEL, 0, 0, 0);
         ObjectSetInteger(0, name, OBJPROP_CORNER, CORNER_LEFT_UPPER);
         ObjectSetInteger(0, name, OBJPROP_SELECTABLE, false);
         ObjectSetInteger(0, name, OBJPROP_HIDDEN, true);
         ObjectSetInteger(0, name, OBJPROP_BACK, back);
         ObjectSetInteger(0, name, OBJPROP_BORDER_TYPE, BORDER_FLAT);
      }
      ObjectSetInteger(0, name, OBJPROP_XDISTANCE, x);
      ObjectSetInteger(0, name, OBJPROP_YDISTANCE, y);
      ObjectSetInteger(0, name, OBJPROP_XSIZE, w);
      ObjectSetInteger(0, name, OBJPROP_YSIZE, h);
      ObjectSetInteger(0, name, OBJPROP_BGCOLOR, bg);
      ObjectSetInteger(0, name, OBJPROP_COLOR, border);
      ObjectSetInteger(0, name, OBJPROP_STYLE, STYLE_SOLID);
      ObjectSetInteger(0, name, OBJPROP_WIDTH, 1);
   }

   //+------------------------------------------------------------------+
   //| Create/update a label object. fontName "" -> default UI font     |
   //+------------------------------------------------------------------+
   void SetLabel(const string name, const string text, const int x, const int y,
                 const color clr, const int anchor, const int fsize, const bool bold,
                 const string fontName = "")
   {
      TrackName(name);
      string font = fontName;
      if(font == "")
         font = bold ? m_fontUIBold : m_fontUI;

      if(ObjectFind(0, name) < 0)
      {
         ObjectCreate(0, name, OBJ_LABEL, 0, 0, 0);
         ObjectSetInteger(0, name, OBJPROP_CORNER, CORNER_LEFT_UPPER);
         ObjectSetInteger(0, name, OBJPROP_ANCHOR, anchor);
         ObjectSetInteger(0, name, OBJPROP_SELECTABLE, false);
         ObjectSetInteger(0, name, OBJPROP_HIDDEN, true);
         ObjectSetInteger(0, name, OBJPROP_BACK, false);
         ObjectSetInteger(0, name, OBJPROP_FONTSIZE, fsize);
         ObjectSetString(0, name, OBJPROP_FONT, font);
      }
      ObjectSetInteger(0, name, OBJPROP_XDISTANCE, x);
      ObjectSetInteger(0, name, OBJPROP_YDISTANCE, y);
      ObjectSetInteger(0, name, OBJPROP_COLOR, clr);
      ObjectSetString(0, name, OBJPROP_TEXT, text);
   }

   void AddRow(const EPanelRowKind kind, const string key, const string val, const color clr)
   {
      if(m_n >= PANEL_MAX_ROWS)
         return;
      m_rows[m_n].kind = kind;
      m_rows[m_n].key  = key;
      m_rows[m_n].val  = val;
      m_rows[m_n].clr  = clr;
      m_rows[m_n].y    = 0;
      m_n++;
   }

   //+------------------------------------------------------------------+
   //| Record an object name drawn in the current frame                  |
   //+------------------------------------------------------------------+
   void TrackName(const string name)
   {
      const int n = ArraySize(m_frame);
      ArrayResize(m_frame, n + 1);
      m_frame[n] = name;
   }

public:
   //+------------------------------------------------------------------+
   //| Constructor                                                      |
   //+------------------------------------------------------------------+
   CInfoPanel()
   {
      m_prefix     = "Quan5Info_";
      m_fontUI     = "Segoe UI";
      m_fontUIBold = "Segoe UI Bold";
      m_fontNum    = "Consolas";
      m_fontTitle  = 10;
      m_fontSize   = 8;
      m_fontVal    = 9;
      m_lineH      = 19;
      m_lineHTitle = 22;
      m_x          = 12;
      m_y0         = 22;
      m_padX       = 12;
      m_padY       = 6;
      m_minW       = 300;
      m_n          = 0;
      m_ledClr     = PANEL_OK;
   }

   //+------------------------------------------------------------------+
   //| Destructor (removes chart objects)                               |
   //+------------------------------------------------------------------+
   ~CInfoPanel()
   {
      ObjectsDeleteAll(0, m_prefix);
   }

   //+------------------------------------------------------------------+
   //| Start a new frame; `led` = risk status light                      |
   //+------------------------------------------------------------------+
   void Begin(const color led = PANEL_OK)
   {
      m_n      = 0;
      m_ledClr = led;
   }

   void Title(const string s)  { AddRow(P_ROW_TITLE,  s, "", PANEL_TITLE); }
   void Sub(const string s)    { AddRow(P_ROW_SUB,    s, "", PANEL_SUB); }
   void Divider()              { AddRow(P_ROW_DIVIDER, "", "", PANEL_DIVIDER); }
   void Section(const string s){ AddRow(P_ROW_SECTION, s, "", PANEL_SECTION); }
   void Row(const string key, const string val, const color clr = PANEL_TEXT)
   { AddRow(P_ROW_ROW, key, val, clr); }
   void Raw(const string s, const color clr = PANEL_TEXT)
   { AddRow(P_ROW_RAW, s, "", clr); }

   //+------------------------------------------------------------------+
   //| Lay out and draw the whole panel                                  |
   //+------------------------------------------------------------------+
   void Commit()
   {
      if(m_n == 0)
         return;

      // Start a fresh frame bookkeeping list; stale names are pruned below.
      ArrayResize(m_frame, 0);

      //--- Pass 1: vertical layout -----------------------------------
      int cursor = m_y0 + m_padY;
      int rowH   = m_lineH;
      m_hasHeader = false;
      m_headerH = 0;
      for(int i = 0; i < m_n; i++)
      {
         bool isHeaderRow = (m_rows[i].kind == P_ROW_TITLE || m_rows[i].kind == P_ROW_SUB);
         if(i == 0 && isHeaderRow)
            m_hasHeader = true;

         switch(m_rows[i].kind)
         {
            case P_ROW_TITLE:
               rowH = m_lineHTitle;
               break;
            case P_ROW_SUB:
               rowH = m_lineH - 2;
               break;
            case P_ROW_SECTION:
            case P_ROW_ROW:
            case P_ROW_RAW:
               rowH = m_lineH;
               break;
            case P_ROW_DIVIDER:
               rowH = 9;
               break;
         }

         m_rows[i].y = cursor;

         if(m_hasHeader && !isHeaderRow && m_headerH == 0)
            m_headerH = m_rows[i].y + m_padY - m_y0;

         cursor += rowH;
      }
      m_panelH = cursor + m_padY - m_y0 + 1;

      //--- Pass 2: width measurement ----------------------------------
      int maxRowW = 0;
      for(int i = 0; i < m_n; i++)
      {
         if(m_rows[i].kind == P_ROW_ROW)
         {
            Measure(m_rows[i].key, m_fontUI, m_fontSize, m_keyW[i], m_keyH[i]);
            Measure(m_rows[i].val, m_fontNum, m_fontVal, m_valW[i], m_valH[i]);
            int rowW = m_keyW[i] + m_valW[i] + 18;   // + ledger gap
            if(rowW > maxRowW)
               maxRowW = rowW;
         }
         else
         {
            Measure(m_rows[i].key,
                    (m_rows[i].kind == P_ROW_TITLE || m_rows[i].kind == P_ROW_SECTION) ?
                    m_fontUIBold : (m_rows[i].kind == P_ROW_SUB ? m_fontUI : m_fontNum),
                    (m_rows[i].kind == P_ROW_TITLE) ? m_fontTitle :
                    (m_rows[i].kind == P_ROW_RAW ? m_fontVal : m_fontSize),
                    m_keyW[i], m_keyH[i]);
            if(m_keyW[i] > maxRowW)
               maxRowW = m_keyW[i];
            m_valW[i] = 0;
            m_valH[i] = 0;
         }
      }

      m_panelW = m_minW;
      if(maxRowW + 2 * m_padX + 8 > m_panelW)
         m_panelW = maxRowW + 2 * m_padX + 8;

      m_keyX    = m_x + m_padX + 3;
      m_valColX = m_x + m_panelW - m_padX - 3;

      //--- Pass 3: draw ------------------------------------------------
      color bodyBg = PANEL_BG;
      color border = PANEL_BORDER;
      color accent = PANEL_GOLD;
      if(m_ledClr == PANEL_NEG)
      {
         bodyBg = PANEL_BG_HOT;
         border = PANEL_BORDER_HOT;
         accent = PANEL_NEG;
      }
      else if(m_ledClr == PANEL_WARN)
         accent = PANEL_WARN;

      SetRect(m_prefix + "bg", m_x, m_y0, m_panelW, m_panelH, bodyBg, border, true);

      //--- Header band + gold accent strip ----------------------------
      if(m_hasHeader && m_headerH > 0)
      {
         SetRect(m_prefix + "hdr", m_x, m_y0, m_panelW, m_headerH, PANEL_HEADER,
                 PANEL_HEADER, true);
         SetRect(m_prefix + "acc", m_x, m_y0 + m_headerH - 2, m_panelW, 2, accent,
                 accent, true);
      }

      for(int i = 0; i < m_n; i++)
      {
         string nm = m_prefix + IntegerToString(i);
         switch(m_rows[i].kind)
         {
            case P_ROW_DIVIDER:
               SetRect(nm, m_x + m_padX, m_rows[i].y + 4, m_panelW - 2 * m_padX, 1,
                       PANEL_DIVIDER, PANEL_DIVIDER, true);
               break;
            case P_ROW_TITLE:
               SetLabel(nm, m_rows[i].key, m_keyX,
                        m_rows[i].y + (m_lineHTitle - m_keyH[i]) / 2,
                        PANEL_TITLE, ANCHOR_LEFT_UPPER, m_fontTitle, true);
               break;
            case P_ROW_SUB:
               SetLabel(nm, m_rows[i].key, m_keyX,
                        m_rows[i].y + ((m_lineH - 2) - m_keyH[i]) / 2,
                        PANEL_SUB, ANCHOR_LEFT_UPPER, m_fontSize, false);
               break;
            case P_ROW_SECTION:
               SetRect(nm + "s", m_x + m_padX - 7, m_rows[i].y + 3, 3, m_lineH - 6,
                       PANEL_ACCENT, PANEL_ACCENT, true);
               {
                  string sec = m_rows[i].key;
                  StringToUpper(sec);
                  SetLabel(nm, sec, m_x + m_padX,
                           m_rows[i].y + (m_lineH - m_keyH[i]) / 2,
                           PANEL_SECTION, ANCHOR_LEFT_UPPER, m_fontSize, true);
               }
               break;
            case P_ROW_ROW:
               {
                  int yC = m_rows[i].y + (m_lineH - m_keyH[i]) / 2;
                  SetLabel(nm + "k", m_rows[i].key, m_keyX, yC, PANEL_SUB,
                           ANCHOR_LEFT_UPPER, m_fontSize, false);
                  SetLabel(nm + "v", m_rows[i].val, m_valColX, yC, m_rows[i].clr,
                           ANCHOR_RIGHT_UPPER, m_fontVal, false, m_fontNum);
                  //--- ledger leader line ------------------------------
                  int lx = m_keyX + m_keyW[i] + 6;
                  int rx = m_valColX - m_valW[i] - 6;
                  if(rx - lx >= 8)
                     SetRect(nm + "l", lx, m_rows[i].y + (m_lineH - 1) / 2,
                             rx - lx, 1, PANEL_LINE, PANEL_LINE, true);
               }
               break;
            case P_ROW_RAW:
               SetLabel(nm, m_rows[i].key, m_keyX,
                        m_rows[i].y + (m_lineH - m_keyH[i]) / 2,
                        m_rows[i].clr, ANCHOR_LEFT_UPPER, m_fontVal, false, m_fontNum);
               break;
         }
      }

      //--- Risk status chip (header, right-aligned) --------------------
      if(m_hasHeader && m_headerH > 0)
      {
         string chipText = (m_ledClr == PANEL_NEG) ? "RISK" :
                           (m_ledClr == PANEL_WARN) ? "CAUTION" : "ACTIVE";
         int chipTxtW = 0;
         int chipTxtH = 0;
         Measure(chipText, m_fontUIBold, 7, chipTxtW, chipTxtH);
         const int chipH   = 17;
         const int chipLed = 8;
         const int chipPad = 6;
         int chipW   = chipPad + chipLed + 5 + chipTxtW + chipPad;
         int chipX   = m_x + m_panelW - m_padX - chipW;
         int chipY   = m_y0 + (m_headerH - chipH) / 2;

         SetRect(m_prefix + "chip", chipX, chipY, chipW, chipH,
                 PANEL_HEADER, m_ledClr, false);
         SetRect(m_prefix + "led", chipX + chipPad,
                 chipY + (chipH - chipLed) / 2, chipLed, chipLed,
                 m_ledClr, m_ledClr, false);
         SetLabel(m_prefix + "ledtx", chipText,
                  chipX + chipPad + chipLed + 5, chipY + (chipH - chipTxtH) / 2,
                  m_ledClr, ANCHOR_LEFT_UPPER, 7, true);
      }

      //--- Prune stale objects (drawn last frame, not this one) --------
      // Replaces the old ObjectsDeleteAll(0, m_prefix) + full rebuild:
      // only vanished names (row indices >= m_n, header/chip removed...)
      // are deleted; everything else is updated in place above.
      for(int li = 0; li < ArraySize(m_live); li++)
      {
         bool stillDrawn = false;
         for(int fi = 0; fi < ArraySize(m_frame); fi++)
         {
            if(m_frame[fi] == m_live[li]) { stillDrawn = true; break; }
         }
         if(!stillDrawn)
            ObjectDelete(0, m_live[li]);
      }
      const int nLive = ArraySize(m_frame);
      ArrayResize(m_live, nLive);
      for(int ci = 0; ci < nLive; ci++)
         m_live[ci] = m_frame[ci];

      ChartRedraw(0);
   }
};