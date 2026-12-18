//+------------------------------------------------------------------+
//|                                                  MiniJson.mqh    |
//|              Minimal flat-JSON reader for the control channel    |
//+------------------------------------------------------------------+
// Reads a FLAT JSON object: {"key":value,...} where value is a
// number, true/false, null or a quoted string. Nested objects/arrays
// sent by mistake are skipped (not stored). Written for the dashboard
// control file — not a general-purpose JSON library.
//+------------------------------------------------------------------+

#property strict

class CMiniJson
{
private:
   string m_keys[];
   string m_vals[];
   int    m_count;

   //+------------------------------------------------------------------+
   //| Linear key lookup (files are tiny — no need for a map)           |
   //+------------------------------------------------------------------+
   int FindKey(const string key) const
   {
      for(int i = 0; i < m_count; i++)
         if(m_keys[i] == key)
            return i;
      return -1;
   }

   //+------------------------------------------------------------------+
   //| Skip whitespace in place                                         |
   //+------------------------------------------------------------------+
   static void SkipWs(const string s, int &p)
   {
      const int n = StringLen(s);
      while(p < n)
      {
         const ushort c = StringGetCharacter(s, p);
         if(c == ' ' || c == '\t' || c == '\r' || c == '\n')
            p++;
         else
            break;
      }
   }

   //+------------------------------------------------------------------+
   //| Read a quoted string (with escapes). p points at the opening ".  |
   //+------------------------------------------------------------------+
   static bool ReadString(const string s, int &p, string &out)
   {
      const int n = StringLen(s);
      if(p >= n || StringGetCharacter(s, p) != '"')
         return false;
      p++;
      out = "";
      while(p < n)
      {
         const ushort c = StringGetCharacter(s, p);
         if(c == '"')
         {
            p++;
            return true;
         }
         if(c == '\\')
         {
            p++;
            if(p >= n)
               return false;
            const ushort e = StringGetCharacter(s, p);
            switch(e)
            {
               case '"':  out += "\""; break;
               case '\\': out += "\\"; break;
               case '/':  out += "/";  break;
               case 'n':  out += "\n"; break;
               case 't':  out += "\t"; break;
               case 'r':  out += "\r"; break;
               case 'b':  out += ShortToString(8);  break;   // backspace
               case 'f':  out += ShortToString(12); break;   // form feed
               case 'u':
                  if(p + 4 < n)
                     p += 4;
                  out += "?";
                  break;
               default:
                  out += ShortToString(e);
                  break;
            }
            p++;
            continue;
         }
         out += ShortToString(c);
         p++;
      }
      return false;
   }

   //+------------------------------------------------------------------+
   //| Skip a balanced {} or [] block (structural values are ignored)   |
   //+------------------------------------------------------------------+
   static bool SkipStructured(const string s, int &p)
   {
      const int n = StringLen(s);
      if(p >= n)
         return false;
      const ushort open = StringGetCharacter(s, p);
      const ushort close = (open == '{') ? '}' : ']';
      int depth = 0;
      bool inStr = false;
      while(p < n)
      {
         const ushort c = StringGetCharacter(s, p);
         if(inStr)
         {
            if(c == '\\')
               p++;
            else if(c == '"')
               inStr = false;
         }
         else
         {
            if(c == '"')
               inStr = true;
            else if(c == open || c == '{' || c == '[')
               depth++;
            else if(c == close || c == '}' || c == ']')
            {
               depth--;
               if(depth <= 0)
               {
                  p++;
                  return true;
               }
            }
         }
         p++;
      }
      return false;
   }

   //+------------------------------------------------------------------+
   //| Read one value. Returns raw text for scalars, decoded for        |
   //| strings, "" for skipped structures.                              |
   //+------------------------------------------------------------------+
   static bool ReadValue(const string s, int &p, string &out)
   {
      const int n = StringLen(s);
      if(p >= n)
         return false;
      const ushort c = StringGetCharacter(s, p);
      if(c == '"')
         return ReadString(s, p, out);
      if(c == '{' || c == '[')
         return SkipStructured(s, p);
      // bare token: true / false / null / number — until , } ] or ws
      out = "";
      while(p < n)
      {
         const ushort t = StringGetCharacter(s, p);
         if(t == ',' || t == '}' || t == ']' || t == ' ' || t == '\t' ||
            t == '\r' || t == '\n')
            break;
         out += ShortToString(t);
         p++;
      }
      return out.Length() > 0;
   }

public:
   //+------------------------------------------------------------------+
   //| Constructor                                                       |
   //+------------------------------------------------------------------+
   CMiniJson() : m_count(0) {}

   //+------------------------------------------------------------------+
   //| Parse a flat JSON object. Returns false on malformed input.      |
   //+------------------------------------------------------------------+
   bool Parse(const string text)
   {
      m_count = 0;
      ArrayResize(m_keys, 0);
      ArrayResize(m_vals, 0);

      int p = 0;
      SkipWs(text, p);
      if(p >= StringLen(text) || StringGetCharacter(text, p) != '{')
         return false;
      p++;
      SkipWs(text, p);
      if(p < StringLen(text) && StringGetCharacter(text, p) == '}')
         return true;

      while(p < StringLen(text))
      {
         SkipWs(text, p);
         if(p >= StringLen(text) || StringGetCharacter(text, p) != '"')
            return false;
         string key;
         if(!ReadString(text, p, key))
            return false;
         SkipWs(text, p);
         if(p >= StringLen(text) || StringGetCharacter(text, p) != ':')
            return false;
         p++;
         SkipWs(text, p);
         string val;
         if(!ReadValue(text, p, val))
            return false;

         m_count++;
         ArrayResize(m_keys, m_count);
         ArrayResize(m_vals, m_count);
         m_keys[m_count - 1] = key;
         m_vals[m_count - 1] = val;

         SkipWs(text, p);
         if(p >= StringLen(text))
            return false;
         const ushort c = StringGetCharacter(text, p);
         if(c == ',')
         {
            p++;
            continue;
         }
         if(c == '}')
            return true;
         return false;
      }
      return false;
   }

   //+------------------------------------------------------------------+
   //| Accessors (def returned when the key is absent)                  |
   //+------------------------------------------------------------------+
   int Count() const { return m_count; }

   bool Has(const string key) const { return FindKey(key) >= 0; }

   double Num(const string key, const double def) const
   {
      const int i = FindKey(key);
      return (i < 0) ? def : StringToDouble(m_vals[i]);
   }

   long Int(const string key, const long def) const
   {
      const int i = FindKey(key);
      return (i < 0) ? def : StringToInteger(m_vals[i]);
   }

   bool Bool(const string key, const bool def) const
   {
      const int i = FindKey(key);
      if(i < 0)
         return def;
      if(m_vals[i] == "true")
         return true;
      if(m_vals[i] == "false")
         return false;
      return def;
   }

   string Str(const string key, const string def) const
   {
      const int i = FindKey(key);
      return (i < 0) ? def : m_vals[i];
   }
};
