//+------------------------------------------------------------------+
//|                                             ControlChannel.mqh   |
//|              Dashboard bridge — files inside MQL5/Files          |
//+------------------------------------------------------------------+
// Two flat files, both inside the terminal data folder (MQL5/Files):
//   quan5_control.json  — written by the Python backend, read by the
//                         EA (Poll). Flat JSON, prefix keys:
//                           flag_*  -> RuntimeFlags override
//                           param_* -> RuntimeParams override
//                         plus revision / commandId / command.
//   quan5_status.json   — written by the EA (BuildStatusJson + Commit),
//                         read by the Python backend.
//
// Ack protocol: every control write carries a unique commandId; the EA
// echoes the last processed id in the status file (lastCommandId) so
// the UI can show "applied".
//+------------------------------------------------------------------+

#property strict

#include "MiniJson.mqh"

#define Q5_CONTROL_FILE   "quan5_control.json"
#define Q5_STATUS_FILE    "quan5_status.json"

//+------------------------------------------------------------------+
//| Effective runtime flags (defaults = EA inputs, set in OnInit)     |
//+------------------------------------------------------------------+
struct RuntimeFlags
{
   bool entriesEnabled;        // master switch for new entries
   bool hftEnabled;            // HFT scalp engine on/off (runtime)
   bool confluenceEnabled;     // L3 confluence OR-gate path
   bool structureGateEnabled;  // Wyckoff ACC/DIST hard gate
   bool strictObGate;          // OB mitigated + trade side
   bool strictMaTouchGate;     // trigger touches SMA(P1)/SMA(P2)
   bool strictMaCrossGate;     // fresh SMA21x9 / SMA21x3 cross
   bool strictM1HhGate;        // final M1 HH / LL structure
   bool managementEnabled;     // BE + trailing + partial close
   bool offScheduleEnabled;    // automatic off window (server time)
   bool maCrossEnabled;        // standalone MA-cross strategy
   bool maCrossAsConfluence;   // MA-cross as BOOM confluence signal

   // run per strategy (independent execution)
   bool runBoom;
   bool runMaCross;
   bool runMeanRev;
   bool runHft;
   bool runAurum;
   bool runPullback;
   bool runGann;
   bool runVisionMap;
   // use strategy as confluence voter in combo mode
   bool confBoom;
   bool confMaCross;
   bool confMeanRev;
   bool confHft;
   bool confAurum;
   bool confPullback;
   bool confGann;
   bool confVisionMap;
   // combo: 0=OFF (each runs alone), 1=AND, 2=OR, 3=N_OF_M
   int  comboMode;
   int  comboMin;
   bool paperMode;
   bool aiPaused;
   bool aiEnabled;       // gate da IA em runtime (semente = InpAIEnabled)
};

//+------------------------------------------------------------------+
//| Effective runtime params (defaults = EA inputs, set in OnInit)    |
//+------------------------------------------------------------------+
struct RuntimeParams
{
   double riskPerTradePct;
   double maxDailyDrawdownPct;
   double maxWeeklyDrawdownPct;
   int    maxConsecLosses;
   int    cooldownMinutes;
   double stopEquityPct;
   double maxRiskPerLegPct;
   double marginBuffer;

   double boomMinRR;
   int    boomWindowMin;
   int    boomWindowMax;
   int    boomHoldbackMin;
   double boomMinSlAtrMult;
   int    boomSweepMinutes;
   double boomVolExpansionMult;
   int    boomMinConfluence;
   int    boomMinQuality;

   int    maTouchP1;
   int    maTouchP2;
   int    maTouchBars;
   int    m1HhBars;

   // MA cross (standalone/confluence)
   int    maCrossFast;
   int    maCrossSlow;
   int    maCrossTouchPeriod;
   int    maCrossLookback;
   double maCrossMinRR;
   double maCrossSlAtrMult;

   // off por horǭrio (minutos desde a meia-noite, horǭrio do servidor)
   int    offStartMin;
   int    offEndMin;

   int    structMinTouches;
   double structRangeAtrMult;
   double structBreakoutAtrMult;
   int    structBreakoutBars;

   double beTriggerATR;
   double trailingATR;
   double trailMinStepATR;
   double partialCloseRatio;
};

//+------------------------------------------------------------------+
//| Commands issued by the dashboard                                  |
//+------------------------------------------------------------------+
enum ControlCommand
{
   CMD_NONE       = 0,
   CMD_APPLY      = 1,   // flags/params changed -> re-apply to engines
   CMD_CLOSE_ALL  = 2,   // close every BOOM position on this symbol
   CMD_RESET_BLOCK= 3,   // clear risk cooldown/block (never emergency)
   CMD_PAUSE_AI   = 4,
   CMD_RESUME_AI  = 5
};

class CControlChannel
{
private:
   CMiniJson       m_json;
   RuntimeFlags    m_flags;
   RuntimeParams   m_params;

   long            m_revision;          // last revision we processed
   string          m_lastCommandId;     // ack: id echoed in status
   string          m_lastCommand;       // ack: command name
   datetime        m_lastCommandAt;     // ack: when we processed it
   bool            m_dirtyConfig;       // consume: re-apply engines
    bool            m_pendingCloseAll;   // consume: run close-all
    bool            m_pendingResetBlock; // consume: clear risk block
    bool            m_pendingPauseAi;
    bool            m_pendingResumeAi;

   //+------------------------------------------------------------------+
   //| Merge one flag_* key from the parsed control file                |
   //+------------------------------------------------------------------+
   void MergeFlag(const string key, const string field)
   {
      if(!m_json.Has(key))
         return;
      const bool v = m_json.Bool(key, false);
      if(field == "entriesEnabled")        m_flags.entriesEnabled        = v;
      else if(field == "hftEnabled")            m_flags.hftEnabled            = v;
      else if(field == "confluenceEnabled")     m_flags.confluenceEnabled     = v;
      else if(field == "structureGateEnabled")  m_flags.structureGateEnabled  = v;
      else if(field == "strictObGate")          m_flags.strictObGate          = v;
      else if(field == "strictMaTouchGate")     m_flags.strictMaTouchGate     = v;
      else if(field == "strictMaCrossGate")     m_flags.strictMaCrossGate     = v;
      else if(field == "strictM1HhGate")        m_flags.strictM1HhGate        = v;
      else if(field == "managementEnabled")     m_flags.managementEnabled     = v;
      else if(field == "offScheduleEnabled")    m_flags.offScheduleEnabled    = v;
      else if(field == "maCrossEnabled")        m_flags.maCrossEnabled        = v;
      else if(field == "maCrossAsConfluence")   m_flags.maCrossAsConfluence   = v;
      else if(field == "runBoom")        m_flags.runBoom        = v;
      else if(field == "runMaCross")     m_flags.runMaCross     = v;
      else if(field == "runMeanRev")     m_flags.runMeanRev     = v;
      else if(field == "runHft")         m_flags.runHft         = v;
      else if(field == "runAurum")       m_flags.runAurum       = v;
      else if(field == "runPullback")    m_flags.runPullback    = v;
      else if(field == "runGann")        m_flags.runGann        = v;
      else if(field == "runVisionMap")   m_flags.runVisionMap   = v;
      // confBoom do dashboard = filtro de confluência do BOOM (OB+MA+HH).
      // confBoom como votante de combo só existe com comboMode!=0; o usuário
      // liga/desliga "Confluencia" no card do BOOM e espera o filtro real
      // mudar — por isso os dois campos andam juntos (bug de 16/12: o toggle
      // só mexia em confBoom e o filtro continuava ligado).
      else if(field == "confBoom")       { m_flags.confBoom = v; m_flags.confluenceEnabled = v; }
      else if(field == "confMaCross")    m_flags.confMaCross    = v;
      else if(field == "confMeanRev")    m_flags.confMeanRev    = v;
      else if(field == "confHft")        m_flags.confHft        = v;
      else if(field == "confAurum")      m_flags.confAurum      = v;
      else if(field == "confPullback")   m_flags.confPullback   = v;
      else if(field == "confGann")       m_flags.confGann       = v;
      else if(field == "confVisionMap")  m_flags.confVisionMap  = v;
      else if(field == "paperMode")      m_flags.paperMode      = v;
      else if(field == "aiPaused")       m_flags.aiPaused       = v;
      else if(field == "aiEnabled")      m_flags.aiEnabled      = v;
   }

   //+------------------------------------------------------------------+
   //| Merge one param_* key from the parsed control file               |
   //+------------------------------------------------------------------+
   void MergeParam(const string key, const string field)
   {
      if(!m_json.Has(key))
         return;

      if(field == "riskPerTradePct")         m_params.riskPerTradePct     = (double)m_json.Num(key, m_params.riskPerTradePct);
      else if(field == "maxDailyDrawdownPct")  m_params.maxDailyDrawdownPct  = (double)m_json.Num(key, m_params.maxDailyDrawdownPct);
      else if(field == "maxWeeklyDrawdownPct") m_params.maxWeeklyDrawdownPct = (double)m_json.Num(key, m_params.maxWeeklyDrawdownPct);
      else if(field == "maxConsecLosses")      m_params.maxConsecLosses      = (int)m_json.Int(key, m_params.maxConsecLosses);
      else if(field == "cooldownMinutes")      m_params.cooldownMinutes      = (int)m_json.Int(key, m_params.cooldownMinutes);
      else if(field == "stopEquityPct")        m_params.stopEquityPct        = (double)m_json.Num(key, m_params.stopEquityPct);
      else if(field == "maxRiskPerLegPct")     m_params.maxRiskPerLegPct     = (double)m_json.Num(key, m_params.maxRiskPerLegPct);
      else if(field == "marginBuffer")         m_params.marginBuffer         = (double)m_json.Num(key, m_params.marginBuffer);

      else if(field == "boomMinRR")            m_params.boomMinRR            = (double)m_json.Num(key, m_params.boomMinRR);
      else if(field == "boomWindowMin")        m_params.boomWindowMin        = (int)m_json.Int(key, m_params.boomWindowMin);
      else if(field == "boomWindowMax")        m_params.boomWindowMax        = (int)m_json.Int(key, m_params.boomWindowMax);
      else if(field == "boomHoldbackMin")      m_params.boomHoldbackMin      = (int)m_json.Int(key, m_params.boomHoldbackMin);
      else if(field == "boomMinSlAtrMult")     m_params.boomMinSlAtrMult     = (double)m_json.Num(key, m_params.boomMinSlAtrMult);
      else if(field == "boomSweepMinutes")     m_params.boomSweepMinutes     = (int)m_json.Int(key, m_params.boomSweepMinutes);
      else if(field == "boomVolExpansionMult") m_params.boomVolExpansionMult = (double)m_json.Num(key, m_params.boomVolExpansionMult);
      else if(field == "boomMinConfluence")    m_params.boomMinConfluence    = (int)m_json.Int(key, m_params.boomMinConfluence);
      else if(field == "boomMinQuality")       m_params.boomMinQuality       = (int)m_json.Int(key, m_params.boomMinQuality);

      else if(field == "maTouchP1")            m_params.maTouchP1            = (int)m_json.Int(key, m_params.maTouchP1);
      else if(field == "maTouchP2")            m_params.maTouchP2            = (int)m_json.Int(key, m_params.maTouchP2);
      else if(field == "maTouchBars")          m_params.maTouchBars          = (int)m_json.Int(key, m_params.maTouchBars);
      else if(field == "m1HhBars")             m_params.m1HhBars             = (int)m_json.Int(key, m_params.m1HhBars);

      else if(field == "maCrossFast")          m_params.maCrossFast          = (int)m_json.Int(key, m_params.maCrossFast);
      else if(field == "maCrossSlow")          m_params.maCrossSlow          = (int)m_json.Int(key, m_params.maCrossSlow);
      else if(field == "maCrossTouchPeriod")   m_params.maCrossTouchPeriod   = (int)m_json.Int(key, m_params.maCrossTouchPeriod);
      else if(field == "maCrossLookback")      m_params.maCrossLookback      = (int)m_json.Int(key, m_params.maCrossLookback);
      else if(field == "maCrossMinRR")         m_params.maCrossMinRR         = (double)m_json.Num(key, m_params.maCrossMinRR);
      else if(field == "maCrossSlAtrMult")     m_params.maCrossSlAtrMult     = (double)m_json.Num(key, m_params.maCrossSlAtrMult);

      else if(field == "offStartMin")          m_params.offStartMin          = (int)m_json.Int(key, m_params.offStartMin);
      else if(field == "offEndMin")            m_params.offEndMin            = (int)m_json.Int(key, m_params.offEndMin);

      else if(field == "structMinTouches")     m_params.structMinTouches     = (int)m_json.Int(key, m_params.structMinTouches);
      else if(field == "structRangeAtrMult")   m_params.structRangeAtrMult   = (double)m_json.Num(key, m_params.structRangeAtrMult);
      else if(field == "structBreakoutAtrMult")m_params.structBreakoutAtrMult= (double)m_json.Num(key, m_params.structBreakoutAtrMult);
      else if(field == "structBreakoutBars")   m_params.structBreakoutBars   = (int)m_json.Int(key, m_params.structBreakoutBars);

      else if(field == "beTriggerATR")         m_params.beTriggerATR         = (double)m_json.Num(key, m_params.beTriggerATR);
      else if(field == "trailingATR")          m_params.trailingATR          = (double)m_json.Num(key, m_params.trailingATR);
      else if(field == "trailMinStepATR")      m_params.trailMinStepATR      = (double)m_json.Num(key, m_params.trailMinStepATR);
      else if(field == "partialCloseRatio")    m_params.partialCloseRatio    = (double)m_json.Num(key, m_params.partialCloseRatio);
   }

public:
   //+------------------------------------------------------------------+
   //| Constructor — defaults are filled by Init() from the EA inputs   |
   //+------------------------------------------------------------------+
   CControlChannel()
   {
      m_revision         = 0;
      m_lastCommandId    = "";
      m_lastCommand      = "";
      m_lastCommandAt    = 0;
      m_dirtyConfig      = false;
      m_pendingCloseAll  = false;
      m_pendingResetBlock= false;
      m_pendingPauseAi   = false;
      m_pendingResumeAi  = false;
      m_flags.entriesEnabled       = true;
      m_flags.hftEnabled           = true;
      m_flags.confluenceEnabled    = true;
      m_flags.structureGateEnabled = true;
      m_flags.strictObGate         = true;
      m_flags.strictMaTouchGate    = true;
      m_flags.strictMaCrossGate    = true;
      m_flags.strictM1HhGate       = true;
      m_flags.managementEnabled    = true;
      m_flags.offScheduleEnabled   = false;
      m_flags.maCrossEnabled       = false;
      m_flags.maCrossAsConfluence  = false;
       m_flags.runBoom = true; m_flags.runMaCross=false; m_flags.runMeanRev=false;
       m_flags.runHft=false; m_flags.runAurum=false; m_flags.runPullback=false;
       m_flags.runGann=false; m_flags.runVisionMap=false;
       m_flags.confBoom=true; m_flags.confMaCross=false; m_flags.confMeanRev=false;
       m_flags.confHft=false; m_flags.confAurum=false; m_flags.confPullback=false;
       m_flags.confGann=false; m_flags.confVisionMap=false;
      m_flags.comboMode = 0; m_flags.comboMin = 2;
      m_flags.paperMode = false; m_flags.aiPaused = false;
      m_flags.aiEnabled = true;
   }

   //+------------------------------------------------------------------+
   //| Seed effective state from the compiled inputs (OnInit)           |
   //+------------------------------------------------------------------+
   void Init(const RuntimeFlags &flags, const RuntimeParams &params)
   {
      m_flags  = flags;
      m_params = params;
   }

   //+------------------------------------------------------------------+
   //| Poll the control file (call from OnTimer). Cheap: one small file |
   //| per second; work only happens when commandId changes.            |
   //+------------------------------------------------------------------+
   void Poll()
   {
      if(!FileIsExist(Q5_CONTROL_FILE))
         return;

      int h = FileOpen(Q5_CONTROL_FILE, FILE_READ | FILE_BIN | FILE_ANSI);
      if(h == INVALID_HANDLE)
         return;
      const ulong size = FileSize(h);
      string text = "";
      if(size > 0 && size < 65536)
         text = FileReadString(h, (int)size);
      FileClose(h);

      if(text == "" || !m_json.Parse(text))
      {
         Print("[Control] WARN: control file unreadable/malformed");
         return;
      }

      const string commandId = m_json.Str("commandId", "");
      if(commandId == "" || commandId == m_lastCommandId)
         return;   // nothing new

      const long  rev     = m_json.Int("revision", m_revision);
      const string command = m_json.Str("command", "apply");

      bool anyConfig = false;

      // flags
      const string flagKeys[] = {
         "entriesEnabled", "confluenceEnabled", "structureGateEnabled",
         "strictObGate", "strictMaTouchGate", "strictMaCrossGate",
         "strictM1HhGate", "managementEnabled", "offScheduleEnabled",
          "maCrossEnabled", "maCrossAsConfluence", "hftEnabled",
           "runBoom","runMaCross","runMeanRev","runHft","runAurum","runPullback","runGann","runVisionMap",
           "confBoom","confMaCross","confMeanRev","confHft","confAurum","confPullback","confGann","confVisionMap",
           "paperMode","aiPaused","aiEnabled"
        };
      for(int i = 0; i < ArraySize(flagKeys); i++)
      {
         const string k = "flag_" + flagKeys[i];
         if(m_json.Has(k))
         {
            MergeFlag(k, flagKeys[i]);
            anyConfig = true;
         }
      }
      if(m_json.Has("flag_comboMode")) { m_flags.comboMode = (int)m_json.Int("flag_comboMode", m_flags.comboMode); anyConfig=true; }
      if(m_json.Has("flag_comboMin"))  { m_flags.comboMin  = (int)m_json.Int("flag_comboMin",  m_flags.comboMin);  anyConfig=true; }

      // params
      const string paramKeys[] = {
         "riskPerTradePct", "maxDailyDrawdownPct", "maxWeeklyDrawdownPct",
         "maxConsecLosses", "cooldownMinutes", "stopEquityPct",
         "maxRiskPerLegPct", "marginBuffer",
         "boomMinRR", "boomWindowMin", "boomWindowMax", "boomHoldbackMin",
         "boomMinSlAtrMult", "boomSweepMinutes", "boomVolExpansionMult",
         "boomMinConfluence", "boomMinQuality",
          "maTouchP1", "maTouchP2", "maTouchBars", "m1HhBars",
          "maCrossFast", "maCrossSlow", "maCrossTouchPeriod", "maCrossLookback",
          "maCrossMinRR", "maCrossSlAtrMult",
          "offStartMin", "offEndMin",
         "structMinTouches", "structRangeAtrMult", "structBreakoutAtrMult",
         "structBreakoutBars",
         "beTriggerATR", "trailingATR", "trailMinStepATR", "partialCloseRatio"
      };
      for(int i = 0; i < ArraySize(paramKeys); i++)
      {
         const string k = "param_" + paramKeys[i];
         if(m_json.Has(k))
         {
            MergeParam(k, paramKeys[i]);
            anyConfig = true;
         }
      }

      // acknowledge FIRST so the status file already carries the id even
      // if applying the config triggers a Print storm
      m_revision      = rev;
      m_lastCommandId = commandId;
      m_lastCommand   = command;
      m_lastCommandAt = TimeCurrent();

      if(anyConfig || command == "apply")
         m_dirtyConfig = true;
      if(command == "closeAll")
         m_pendingCloseAll = true;
      if(command == "resetBlock")
         m_pendingResetBlock = true;
      if(command == "pauseAI")
      {
         m_flags.aiPaused = true;
         m_pendingPauseAi = true;
         m_dirtyConfig = true;
      }
      if(command == "resumeAI")
      {
         // "ligar" força o gate on mesmo quando o EA subiu com InpAIEnabled=false
         m_flags.aiEnabled = true;
         m_flags.aiPaused = false;
         m_pendingResumeAi = true;
         m_dirtyConfig = true;
      }

      Print("[Control] command '", command, "' id=", commandId,
            " rev=", rev, anyConfig ? " (config)" : "");
   }

   //+------------------------------------------------------------------+
   //| Consumers (call once after Poll)                                 |
   //+------------------------------------------------------------------+
   bool ConsumeApply()
   {
      const bool v = m_dirtyConfig;
      m_dirtyConfig = false;
      return v;
   }
   bool ConsumeCloseAll()
   {
      const bool v = m_pendingCloseAll;
      m_pendingCloseAll = false;
      return v;
   }
    bool ConsumeResetBlock()
    {
       const bool v = m_pendingResetBlock;
       m_pendingResetBlock = false;
       return v;
    }
    bool ConsumePauseAi()
    {
       const bool v = m_pendingPauseAi;
       m_pendingPauseAi = false;
       return v;
    }
    bool ConsumeResumeAi()
    {
       const bool v = m_pendingResumeAi;
       m_pendingResumeAi = false;
       return v;
    }

   //+------------------------------------------------------------------+
   //| Accessors used by the status builder                             |
   //+------------------------------------------------------------------+
   RuntimeFlags  Flags()  const { return m_flags;  }
   RuntimeParams Params() const { return m_params; }
   long       Revision()       const { return m_revision; }
   string     LastCommandId()  const { return m_lastCommandId; }
   string     LastCommand()    const { return m_lastCommand; }
   datetime   LastCommandAt()  const { return m_lastCommandAt; }

   //+------------------------------------------------------------------+
   //| Write the status JSON built by the EA (atomic-ish: temp + rename)|
   //+------------------------------------------------------------------+
   bool CommitStatus(const string json)
   {
      const string tmp = Q5_STATUS_FILE + ".tmp";
      int h = FileOpen(tmp, FILE_WRITE | FILE_BIN | FILE_ANSI);
      if(h == INVALID_HANDLE)
      {
         Print("[Control] ERROR: cannot write ", tmp);
         return false;
      }
      FileWriteString(h, json);
      FileClose(h);

      // FileMove replaces the destination on modern builds
      if(!FileMove(tmp, 0, Q5_STATUS_FILE, FILE_REWRITE))
      {
         // fallback: direct overwrite
         h = FileOpen(Q5_STATUS_FILE, FILE_WRITE | FILE_BIN | FILE_ANSI);
         if(h == INVALID_HANDLE)
            return false;
         FileWriteString(h, json);
         FileClose(h);
         FileDelete(tmp);
      }
      return true;
   }
};
