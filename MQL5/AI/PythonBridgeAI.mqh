#property strict

#include "..\Core\Interfaces\IAIDecisionLayer.mqh"

// Ponte de score por arquivos — o Strategy Tester NAO executa WebRequest
// (docs oficiais MQL5: retorna -1/4014). Mesmo canal de arquivos do
// control channel, que ja funciona no tester (provado nos logs 18/12).
// Lado Python: PythonAI/api/score_bridge.py (poller na lifespan da API).
#define Q5_SCORE_REQ_FILE "quan5_score_req.json"
#define Q5_SCORE_RES_FILE "quan5_score_res.json"

//+------------------------------------------------------------------+
//| Escrita atomica (tmp + rename) — espelha ControlChannel           |
//+------------------------------------------------------------------+
bool WriteScoreFileAtomic(const string name, const string text)
{
   const string tmp = name + ".tmp";
   int h = FileOpen(tmp, FILE_WRITE | FILE_BIN | FILE_ANSI);
   if(h == INVALID_HANDLE)
      return false;
   FileWriteString(h, text);
   FileClose(h);
   if(FileMove(tmp, 0, name, FILE_REWRITE))
      return true;
   h = FileOpen(name, FILE_WRITE | FILE_BIN | FILE_ANSI);
   if(h == INVALID_HANDLE)
   {
      FileDelete(tmp);
      return false;
   }
   FileWriteString(h, text);
   FileClose(h);
   FileDelete(tmp);
   return true;
}

//+------------------------------------------------------------------+
//| Le um arquivo de texto ("" se ausente/ilegivel)                   |
//+------------------------------------------------------------------+
string ReadScoreFileText(const string name)
{
   if(!FileIsExist(name))
      return "";
   int h = FileOpen(name, FILE_READ | FILE_BIN | FILE_ANSI);
   if(h == INVALID_HANDLE)
      return "";
   const ulong size = FileSize(h);
   string text = "";
   if(size > 0 && size < 262144)
      text = FileReadString(h, (int)size);
   FileClose(h);
   return text;
}


string JsonEscape(const string value)
{
   string out = value;
   StringReplace(out, "\\", "\\\\");
   StringReplace(out, "\"", "\\\"");
   StringReplace(out, "\n", "\\n");
   StringReplace(out, "\r", "\\r");
   return out;
}

string SessionName(const datetime bar_time)
{
   MqlDateTime dt;
   TimeToStruct(bar_time, dt);
   if(dt.hour >= 7 && dt.hour <= 12)
      return "london";
   if(dt.hour >= 13 && dt.hour <= 21)
      return "ny";
   return "asia";
}

int BiasValue(const TrendBias bias)
{
   if(bias == BIAS_BULL)
      return 1;
   if(bias == BIAS_BEAR)
      return -1;
   return 0;
}

string FindJsonKey(const string body, const string key)
{
   string needle = "\"" + key + "\":";
   int pos = StringFind(body, needle);
   if(pos < 0)
      return "";
   return StringSubstr(body, pos + StringLen(needle));
}

double JsonNumber(const string body, const string key, const double fallback)
{
   string tail = FindJsonKey(body, key);
   if(tail == "")
      return fallback;
   int start = 0;
   int len = StringLen(tail);
   while(start < len && StringGetCharacter(tail, start) == ' ')
      start++;
   int end = start;
   while(end < len)
   {
      int ch = StringGetCharacter(tail, end);
      if((ch >= '0' && ch <= '9') || ch == '-' || ch == '+' || ch == '.' || ch == 'e' || ch == 'E')
         end++;
      else
         break;
   }
   if(end <= start)
      return fallback;
   return StringToDouble(StringSubstr(tail, start, end - start));
}

string JsonString(const string body, const string key, const string fallback)
{
   string tail = FindJsonKey(body, key);
   if(tail == "")
      return fallback;
   int quote = StringFind(tail, "\"");
   if(quote < 0)
      return fallback;
   string rest = StringSubstr(tail, quote + 1);
   int end = StringFind(rest, "\"");
   if(end < 0)
      return fallback;
   return StringSubstr(rest, 0, end);
}

bool JsonBool(const string body, const string key, const bool fallback)
{
   string tail = FindJsonKey(body, key);
   if(tail == "")
      return fallback;
   if(StringFind(tail, "true") == 0)
      return true;
   if(StringFind(tail, "false") == 0)
      return false;
   return fallback;
}

string ZoneJson(const string id, const string kind, const double price, const double price_at_bar)
{
   return "{\"id\":\"" + JsonEscape(id) + "\",\"kind\":\"" + JsonEscape(kind) +
          "\",\"price\":" + DoubleToString(price, 8) +
          ",\"price_at_bar\":" + DoubleToString(price_at_bar, 8) + "}";
}

// bar_time no formato aceito pelo pydantic (ISO); TimeToString gera "YYYY.MM.DD HH:MM:SS"
string IsoBarTime(const datetime t)
{
   MqlDateTime dt;
   TimeToStruct(t, dt);
   return StringFormat("%04d-%02d-%02dT%02d:%02d:%02d",
                       dt.year, dt.mon, dt.day, dt.hour, dt.min, dt.sec);
}

class CPythonBridgeAI : public IAIDecisionLayer
{
private:
   string            m_endpoint;
   double            m_minScore;
   int               m_timeoutMs;
   bool              m_enabled;
   datetime          m_cachedBar;
   bool              m_hasScore;
   bool              m_cachedApprove;
   double            m_cachedScore;
   string            m_cachedPred;
   string            m_cachedModel;
   double            m_cachedLatency;
   string            m_lastError;
   int               m_lastStatus;
   bool              m_failBlock;
   string            m_modelPin;
   bool              m_guardBlock;
   AISignal          m_signal;      // entrada gerada pelo servidor (R1)
   int               m_scoreSeq;    // seq do requestId da ponte por arquivo

   //+------------------------------------------------------------------+
   //| Extrai o objeto `signal` do payload; "" se ausente ou null       |
   //+------------------------------------------------------------------+
   string SignalObject(const string payload)
   {
      const int pos = StringFind(payload, "\"signal\":");
      if(pos < 0)
         return "";
      int i = pos + 9;
      const int n = StringLen(payload);
      while(i < n)
      {
         ushort ch = StringGetCharacter(payload, i);
         if(ch != ' ' && ch != '\t' && ch != '\r' && ch != '\n')
            break;
         i++;
      }
      if(i >= n || StringGetCharacter(payload, i) != '{')
         return "";                       // "signal":null ou malformado
      int depth = 0;
      const int start = i;
      for(int j = i; j < n; j++)
      {
         const ushort ch = StringGetCharacter(payload, j);
         if(ch == '{') depth++;
         else if(ch == '}')
         {
            depth--;
            if(depth == 0)
               return StringSubstr(payload, start, j - start + 1);
         }
      }
      return "";
   }

   //+------------------------------------------------------------------+
   //| Zera o sinal (sem setup / servico desligado / falha)             |
   //+------------------------------------------------------------------+
   void ClearSignal()
   {
      m_signal.valid     = false;
      m_signal.direction = 0;
      m_signal.entry     = 0.0;
      m_signal.sl        = 0.0;
      m_signal.tp        = 0.0;
      m_signal.rr        = 0.0;
      m_signal.level     = 0.0;
      m_signal.zoneId    = "";
      m_signal.source    = "";
      m_signal.entryBar  = -1;
   }

   //+------------------------------------------------------------------+
   //| Le `signal` do payload; so aceita geometria consistente           |
   //+------------------------------------------------------------------+
   void ParseSignal(const string payload)
   {
      ClearSignal();
      const string obj = SignalObject(payload);
      if(obj == "")
         return;
      const string side = JsonString(obj, "side", "");
      int dir = (int)JsonNumber(obj, "direction", 0);
      if(side == "buy")       dir = 1;
      else if(side == "sell") dir = -1;
      if(dir == 0)
         return;
      const double entry = JsonNumber(obj, "entry", 0.0);
      const double sl    = JsonNumber(obj, "sl", 0.0);
      const double tp    = JsonNumber(obj, "tp", 0.0);
      const double rr    = JsonNumber(obj, "rr", 0.0);
      if(!(entry > 0.0 && sl > 0.0 && tp > 0.0 && rr > 0.0))
         return;
      if(dir > 0 && !(tp > entry && entry > sl)) return;
      if(dir < 0 && !(tp < entry && entry < sl)) return;

      m_signal.valid     = true;
      m_signal.direction = dir;
      m_signal.entry     = entry;
      m_signal.sl        = sl;
      m_signal.tp        = tp;
      m_signal.rr        = rr;
      m_signal.level     = JsonNumber(obj, "level", 0.0);
      m_signal.zoneId    = JsonString(obj, "zone_id", "");
      m_signal.source    = JsonString(obj, "source", "");
      m_signal.entryBar  = (long)JsonNumber(obj, "entry_bar", -1.0);
   }


   bool IsGuardDetail(const string detail)
   {
      return (StringFind(detail, "model_stale") >= 0 ||
              StringFind(detail, "no_outcomes") >= 0 ||
              StringFind(detail, "ai_drift") >= 0 ||
              StringFind(detail, "version_pin_mismatch") >= 0);
   }

   void ApplyGuardBlock(const string detail)
   {
      m_guardBlock = true;
      m_cachedApprove = false;
      m_cachedScore = 0.0;
      m_cachedPred = "BLOCK";
      m_cachedModel = "guard_block";
      m_lastError = detail;
      m_hasScore = true;
   }

   string BuildBody(MarketSnapshot &snap, TrendContext &trend)
   {
      double price = (snap.bid + snap.ask) / 2.0;
      // Opção A (data-contracts §4): zonas e features são do SERVIDOR
      // (zonemap + FeatureBuilder). O EA manda só o snapshot.
      string requestedModel = (m_modelPin == "" ? "latest" : m_modelPin);
      string body = "{\"$schema\":\"visionmap.score_request.v1\",";
      body += "\"symbol\":\"" + JsonEscape(_Symbol) + "\",\"timeframe\":\"M15\",";
      body += "\"bar_time\":\"" + JsonEscape(IsoBarTime(snap.barTime)) + "\",";
      body += "\"price\":" + DoubleToString(price, 8) + ",\"atr14\":" + DoubleToString(snap.atr14, 8) + ",";
      body += "\"model\":\"" + JsonEscape(requestedModel) + "\",\"model_pin\":\"" + JsonEscape(m_modelPin) + "\",\"min_score\":" + DoubleToString(m_minScore, 8) + ",";
      body += "\"zones\":[]}";
      return body;
   }

   //+------------------------------------------------------------------+
   //| Falha de request (http/timeout/escrita): fail_block ou fallback  |
   //+------------------------------------------------------------------+
   void ApplyFailFallback(const string error)
   {
      m_lastError = error;
      if(m_failBlock)
      {
         m_cachedApprove = false;
         m_cachedScore = 0.0;
         m_cachedPred = "BLOCK";
         m_cachedModel = "fail_block";
      }
      else
      {
         m_cachedApprove = true;
         m_cachedScore = 0.5;
         m_cachedPred = "NONE";
         m_cachedModel = "fallback";
      }
      m_hasScore = true;
   }

   //+------------------------------------------------------------------+
   //| Caminho comum WebRequest/ponte de arquivos apos obter             |
   //| (status, payload). errorPrefix: "http_" ou "file_http_".         |
   //+------------------------------------------------------------------+
   bool FinalizeScore(const int status, const string payload, const string errorPrefix)
   {
      m_lastStatus = status;
      string detail = JsonString(payload, "detail", "");
      if(detail != "" && IsGuardDetail(detail))
      {
         ApplyGuardBlock(detail);
         return false;
      }
      if(status != 200)
      {
         ApplyFailFallback(errorPrefix + IntegerToString(status));
         return false;
      }

      if(m_failBlock && StringFind(payload, "\"approve\"") < 0)
      {
         m_lastError = "invalid_response";
         m_cachedApprove = false;
         m_cachedScore = 0.0;
         m_cachedPred = "BLOCK";
         m_cachedModel = "fail_block";
         m_hasScore = true;
         return false;
      }

      m_cachedApprove = JsonBool(payload, "approve", true);
      m_cachedScore = JsonNumber(payload, "p_reject", 0.5);
      m_cachedPred = JsonString(payload, "pred", "NONE");
      m_cachedModel = JsonString(payload, "model_version", "unknown");
      m_lastError = JsonString(payload, "error", "");
      if(m_modelPin != "" && m_cachedModel != "" && m_cachedModel != m_modelPin)
      {
         ApplyGuardBlock("version_pin_mismatch");
         return false;
      }
      ParseSignal(payload);
      m_hasScore = true;
      return true;
   }

   //+------------------------------------------------------------------+
   //| Ponte por arquivo (tester): escreve quan5_score_req.json e       |
   //| espera quan5_score_res.json com o mesmo requestId.               |
   //+------------------------------------------------------------------+
   bool RequestScoreViaFile(MarketSnapshot &snap, TrendContext &trend)
   {
      const string body = BuildBody(snap, trend);
      m_scoreSeq++;
      const string requestId = IntegerToString(GetTickCount()) + "-" + IntegerToString(m_scoreSeq);
      const string req = "{\"requestId\":\"" + requestId + "\",\"body\":" + body + "}";
      if(!WriteScoreFileAtomic(Q5_SCORE_REQ_FILE, req))
      {
         ApplyFailFallback("file_write_failed");
         return false;
      }

      // timeout generoso: o poller da API roda a 50ms + inferencia; o
      // InpAITimeoutMs (<=1000) foi calibrado p/ WebRequest local.
      const int timeoutMs = (int)MathMax(m_timeoutMs, 1000);
      const uint started = GetTickCount();
      string payload = "";
      int status = 0;
      while(GetTickCount() - started < (uint)timeoutMs)
      {
         const string res = ReadScoreFileText(Q5_SCORE_RES_FILE);
         if(res != "" && JsonString(res, "requestId", "") == requestId)
         {
            status = (int)JsonNumber(res, "httpStatus", 200.0);
            payload = res;
            break;
         }
         Sleep(10);
      }
      m_cachedLatency = (double)(GetTickCount() - started);
      if(payload == "")
      {
         ApplyFailFallback("file_timeout");
         return false;
      }
      return FinalizeScore(status, payload, "file_http_");
   }

   bool RequestScore(MarketSnapshot &snap, TrendContext &trend)
   {
      m_lastError = "";
      m_lastStatus = 0;
      m_guardBlock = false;
      ClearSignal();          // sem sinal novo = sem entrada (nao reaproveita o anterior)
      if(!m_enabled)
      {
         m_cachedApprove = true;
         m_cachedScore = 0.5;
         m_cachedPred = "NONE";
         m_cachedModel = "disabled";
         m_cachedLatency = 0.0;
         m_hasScore = true;
         return true;
      }

      // no Strategy Tester o WebRequest nao existe (docs MQL5) — usa a
      // ponte de arquivos; ao vivo o caminho HTTP continua igual.
      if(MQLInfoInteger(MQL_TESTER))
         return RequestScoreViaFile(snap, trend);

      string body = BuildBody(snap, trend);
      char post[];
      char reply[];
      string response_headers = "";
      StringToCharArray(body, post, 0, WHOLE_ARRAY, CP_UTF8);
      if(ArraySize(post) > 0)
         ArrayResize(post, ArraySize(post) - 1);

      uint started = GetTickCount();
      int status = WebRequest("POST", m_endpoint, "Content-Type: application/json\r\nAccept: application/json\r\n",
                              m_timeoutMs, post, reply, response_headers);
      m_cachedLatency = (double)(GetTickCount() - started);
      string payload = CharArrayToString(reply, 0, WHOLE_ARRAY, CP_UTF8);
      return FinalizeScore(status, payload, "http_");
   }

   bool EnsureScore(MarketSnapshot &snap, TrendContext &trend)
   {
      if(m_hasScore && m_cachedBar == snap.barTime)
         return true;
      m_cachedBar = snap.barTime;
      return RequestScore(snap, trend);
   }

public:
   CPythonBridgeAI(const string endpoint, const double min_score = 0.5,
                   const int timeout_ms = 190, const bool enabled = true,
                   const bool fail_block = false,
                   const string model_pin = "")
   {
      m_endpoint = endpoint;
      m_minScore = min_score;
      m_timeoutMs = timeout_ms;
      m_enabled = enabled;
      m_failBlock = fail_block;
      m_modelPin = model_pin;
      m_guardBlock = false;
      m_scoreSeq = 0;
      m_cachedBar = 0;
      m_hasScore = false;
      m_cachedApprove = true;
      m_cachedScore = 0.5;
      m_cachedPred = "NONE";
      m_cachedModel = "unknown";
      m_cachedLatency = 0.0;
       m_lastError = "";
       m_lastStatus = 0;
       ClearSignal();
    }

    bool GetSignal(AISignal &out) const override
    {
       out = m_signal;
       return m_signal.valid;
    }

    void SetEnabled(const bool enabled) override
   {
      m_enabled = enabled;
   }

   bool GetEnabled() const override
   {
      return m_enabled;
   }

   bool Approve(MarketSnapshot &snap, TrendContext &trend, TradeSignal &signal) override
   {
      EnsureScore(snap, trend);
      return m_cachedApprove;
   }

   double ScoreSetup(MarketSnapshot &snap, TrendContext &trend) override
   {
      EnsureScore(snap, trend);
      return m_cachedScore;
   }

   double PredictVolatilityRegime(MarketSnapshot &snap) override
   {
      return 1.0;
   }

   string LastError() const override { return m_lastError; }
   int LastStatus() const { return m_lastStatus; }
   double LastLatencyMs() const override { return m_cachedLatency; }
   string LastModel() const override { return m_cachedModel; }
   double LastScore() const override { return m_cachedScore; }
   string LastPrediction() const { return m_cachedPred; }
};
