#property strict

#include "..\Core\Interfaces\IAIDecisionLayer.mqh"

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

   string BuildBody(MarketSnapshot &snap, TrendContext &trend)
   {
      double price = (snap.bid + snap.ask) / 2.0;
      string zones = "";
      if(trend.ema20 > 0.0)
         zones += (zones == "" ? "" : ",") + ZoneJson("ema20", "ema", trend.ema20, trend.ema20);
      if(trend.ema50 > 0.0)
         zones += (zones == "" ? "" : ",") + ZoneJson("ema50", "ema", trend.ema50, trend.ema50);
      if(trend.ema200 > 0.0)
         zones += (zones == "" ? "" : ",") + ZoneJson("ema200", "ema", trend.ema200, trend.ema200);
      if(zones == "")
         zones = ZoneJson("mid", "signal", price, price);

      string body = "{\"$schema\":\"https://quan5.local/schemas/visionmap.score_request.v1.json\",";
      body += "\"symbol\":\"" + JsonEscape(_Symbol) + "\",\"timeframe\":\"M15\",";
      body += "\"bar_time\":\"" + JsonEscape(TimeToString(snap.barTime, TIME_DATE|TIME_MINUTES|TIME_SECONDS)) + "\",";
      body += "\"price\":" + DoubleToString(price, 8) + ",\"atr14\":" + DoubleToString(snap.atr14, 8) + ",";
      body += "\"model\":\"latest\",\"min_score\":" + DoubleToString(m_minScore, 8) + ",";
      body += "\"features\":{\"h1_bias\":" + IntegerToString(BiasValue(trend.htfBias)) +
              ",\"session\":\"" + SessionName(snap.barTime) + "\",\"vol_ratio\":1.0," +
              "\"bar_range_atr\":0.0,\"confluence_count\":0,\"in_range\":0},";
      body += "\"zones\":[" + zones + "]}";
      return body;
   }

   bool RequestScore(MarketSnapshot &snap, TrendContext &trend)
   {
      m_lastError = "";
      m_lastStatus = 0;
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
      m_lastStatus = status;
      string payload = CharArrayToString(reply, 0, WHOLE_ARRAY, CP_UTF8);
      if(status != 200)
      {
         m_lastError = "http_" + IntegerToString(status);
         m_cachedApprove = true;
         m_cachedScore = 0.5;
         m_cachedPred = "NONE";
         m_cachedModel = "fallback";
         m_hasScore = true;
         return false;
      }

      m_cachedApprove = JsonBool(payload, "approve", true);
      m_cachedScore = JsonNumber(payload, "p_reject", 0.5);
      m_cachedPred = JsonString(payload, "pred", "NONE");
      m_cachedModel = JsonString(payload, "model_version", "unknown");
      m_lastError = JsonString(payload, "error", "");
      m_hasScore = true;
      return true;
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
                   const int timeout_ms = 190, const bool enabled = true)
   {
      m_endpoint = endpoint;
      m_minScore = min_score;
      m_timeoutMs = timeout_ms;
      m_enabled = enabled;
      m_cachedBar = 0;
      m_hasScore = false;
      m_cachedApprove = true;
      m_cachedScore = 0.5;
      m_cachedPred = "NONE";
      m_cachedModel = "unknown";
      m_cachedLatency = 0.0;
      m_lastError = "";
      m_lastStatus = 0;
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

   string LastError() const { return m_lastError; }
   int LastStatus() const { return m_lastStatus; }
   double LastLatencyMs() const { return m_cachedLatency; }
   string LastModel() const { return m_cachedModel; }
   string LastPrediction() const { return m_cachedPred; }
};
