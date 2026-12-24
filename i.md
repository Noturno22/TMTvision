# i.md — Plano completo de implementação (Quan5) — para continuar sem reler o projeto

> Objetivo deste arquivo: ser **auto-suficiente**. Quem retomar não precisa reabrir todos os
> arquivos para descobrir o que fazer. Todos os caminhos, símbolos, linhas aproximadas, patches
> propostos e armadilhas estão aqui.
>
> Origem da tarefa: `i.txt` + `Docs/status/HANDOFF-2026-12-14.md`.
> Pedido: continuar o handoff, implementar **R1 → R4 → R2 → R3 → R5**, criar **reversão à média**
> (mean reversion) e **reativar as estratégias de tendência em runtime** (MA Cross / pullback),
> que hoje estão dormentes (build BOOM-only).

---

## 0. Estado atual (o que já foi feito nesta sessão)

- **Baseline compila**: `Result: 0 errors, 16 warnings` (ver comando na seção 9).
- `MQL5\Quan5.mq5` estava em **UTF-16LE** (o tool de leitura falhava). Foi **convertido para
  UTF-8 com BOM** para permitir `read`/`edit`. MetaEditor lê UTF-8 BOM sem problema.
  - Outros arquivos já estão UTF-8. Apenas `MQL5\Engines\BoomManager.mqh` é UTF-8 BOM.
- `build.log` na raiz está **velho/corrompido** (mostra 13 erros de uma versão quebrada).
  **NÃO confiar nele.** Sempre compilar para um log novo (`compile_base.log`, etc.).
- **ÚNICA alteração de código já aplicada**:
  - `MQL5\Core\Types\Types.mqh` → struct `TradeSignal` ganhou o campo:
    ```cpp
    int confidence; // 0..N confluence/quality score (sizing, no hard veto)
    ```
    (Ainda não é usado por nenhum engine; é a base do R4/R5.)

> Depois de qualquer mudança de código MQL5, recompilar. Baseline de warnings = 16.

---

## 1. Ambiente / caminhos

- Workspace (working dir):
  `C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Experts\Advisors\Quan5`
- Compilador MetaEditor:
  `C:\Program Files\MetaTrader 5 EXNESS\MetaEditor64.exe`
- Entry point do EA: `MQL5\Quan5.mq5` (NÃO é `MQL5\MT5Robot.mq5`; este último é o baseline antigo).
- Arquivos-chave (não precisa reabrir se usar este doc):
  - `MQL5\Quan5.mq5` (wiring/runtime)
  - `MQL5\Config\RobotConfig.mqh` (inputs + enum StrategyMode)
  - `MQL5\Core\Types\Types.mqh` (structs, magics, enums)
  - `MQL5\Control\ControlChannel.mqh` (RuntimeFlags/RuntimeParams + bridge dashboard)
  - `MQL5\Engines\BoomStrategyEngine.mqh` (L1/L2/L2'/confluência)
  - `MQL5\Engines\BoomManager.mqh` (pós-boom: add-on/retreat/reverse/ciclo)
  - `MQL5\Engines\MACrossStrategyEngine.mqh` (MA cross standalone + confluência)
  - `MQL5\Engines\EntryStrategyEngine.mqh` (pullback legado — trend following)
  - `MQL5\Engines\TrendEngine.mqh` (EMA20/50/200 + BOS; usado pelo pullback)
  - `MQL5\Engines\RiskEngine.mqh` (lote/circuit breakers)
  - `MQL5\Engines\TradeEngine.mqh` (execução + gestão)
  - `MQL5\Indicators\SweepDetector.mqh` (liquidez/sweep)
  - `MQL5\Filters\BoomClock.mqh` (marcas CLOCK + janelas)
  - `Dashboard\src\screens\StrategyScreen.tsx`, `Dashboard\src\lib\types.ts`

---

## 2. Resumo do problema (por que está dormente)

- `MQL5\Quan5.mq5` linha ~69:
  ```cpp
  const StrategyMode g_strategyMode = STRATEGY_BOOM; // BOOM-only
  ```
  → `InpStrategyMode` é ignorado; `STRATEGY_AURUM`, `STRATEGY_PULLBACK`, `STRATEGY_MA_CROSS`
  existem no enum/input mas não são usados.
- `CMACrossStrategyEngine` existe e funciona, mas **não é instanciado/ligado** no runtime.
- `CTrendEngine` + `CEntryStrategyEngine` (pullback/trend) existem, mas só seriam usados se
  `g_strategyMode != BOOM`, o que nunca acontece.
- Mean reversion **não existe** como engine.
- Confluência hoje **cancela** o trade (`signals < m_minConfluence`) em vez de virar score.
- L1 (CLOCK pós-boom) é **sempre obrigatório** (`EvaluateInternal(true, ...)`).
- RiskEngine é conservador e não tem perfil específico XAUUSD.

---

## 3. Ordem de trabalho (sugerida)

1. **R1** (pequeno) — L1 condicional.
2. **R4** (médio) — confluência vira score/confiança + liquidez alta/baixa.
3. **R2** (médio/grande) — mean reversion + wiring MA Cross/pullback + `g_strategyMode` selecionável.
4. **R3** (pequeno) — manter rigor do structure gate (sem regressão).
5. **R5** (médio) — RiskEngine lucrativo + tuning XAUUSD + sizing por confiança.
6. **Build** (`0 errors`), depois dashboard (opcional).

Sempre compilar entre etapas para isolar erros.

---

## 4. R1 — L1 CLOCK só obrigatório quando BOOM está ativo

### Arquivo: `MQL5\Engines\BoomStrategyEngine.mqh`

Estados atuais relevantes:
- `Evaluate()` (~linha 352) chama:
  ```cpp
  EvaluateInternal(true, "", signal);
  ```
- `EvaluateInternal(const bool requirePreBoom, const string forceDirection, TradeSignal &signal)`
  (~linha 395) usa `if(requirePreBoom) { ... IsPostBoomWindowUntilNextMark ... }`.
- `EvaluateNow()` chama `EvaluateInternal(false, ...)` (add-ons/reverse não exigem clock).

### Patch proposto
1. Adicionar membros no `private:` (junto aos demais):
   ```cpp
   bool m_requireClock;     // L1 só é obrigatório quando BOOM é a estratégia ativa
   int  m_minQuality;       // piso mínimo de qualidade (R4, separado da confluência)
   int  m_lastConfidence;   // último score de confiança (R4)
   ```
2. No construtor (init list manual) definir:
   ```cpp
   m_requireClock   = true;
   m_minQuality     = 2;
   m_lastConfidence = 0;
   ```
3. Adicionar setter público:
   ```cpp
   void SetClockRequired(const bool required) { m_requireClock = required; }
   int  LastConfidence(void) const { return m_lastConfidence; }
   ```
4. Em `Evaluate()`:
   ```cpp
   EvaluateInternal(m_requireClock, "", signal);
   ```
5. Em `EvaluateInternal`, antes/depois do bloco `if(requirePreBoom)`:
   ```cpp
   if(!requirePreBoom)
      SetDiag(StringFormat("L1 clock not required (BOOM inactive) @%s",
                           TimeToString(decisionClose, TIME_MINUTES)));
   ```
   (Não retornar; só registrar. O restante L2-L4 continua.)

### Config / runtime
- `MQL5\Config\RobotConfig.mqh`: adicionar input:
  ```cpp
  input bool InpBoomRequireClock = true; // L1 CLOCK obrigatório só se BOOM ativo
  ```
- `MQL5\Quan5.mq5` (`InitRuntimeConfig`/`ApplyRuntimeConfig`/`OnInit`):
  ```cpp
  bool requireClock = (g_strategyMode == STRATEGY_BOOM) && InpBoomRequireClock;
  if(g_boomEntry != NULL) g_boomEntry.SetClockRequired(requireClock);
  ```
  Chamar depois de criar o boom e no `ApplyRuntimeConfig()`.

**Critério de aceite:** com modo != BOOM, o engine BOOM (se existir como confluência) não bloqueia
por L1; com modo BOOM, comportamento atual preservado.

---

## 5. R4 — Confluência = score de confiança (não veto) + liquidez alta/baixa

### 5.1 `MQL5\Indicators\SweepDetector.mqh`

Hoje há só `bool SweepRecent(rates,total,now,lookbackMinutes)` que testa **ambos** os lados
(pivô de alta varrido para baixo **ou** pivô de baixa varrido para cima).

Adicionar detecção por lado, reaproveitando a lógica:
```cpp
private:
   bool SweepSide(const MqlRates &rates[], const int total, const datetime now,
                  const int lookbackMinutes, const bool highSide) const;

public:
   bool SweepRecent(...) const { return SweepSide(rates,total,now,lookbackMinutes,true)
                                      || SweepSide(rates,total,now,lookbackMinutes,false); }
   bool SweepHighRecent(...) const { return SweepSide(..., true); }   // liquidez de alta
   bool SweepLowRecent(...)  const { return SweepSide(..., false); }  // liquidez de baixa
```
`SweepSide` = versão do corpo atual limitada a `pivotHiPos` (highSide=true) ou `pivotLoPos`
(highSide=false). Manter `Chronological()` e constantes.

> Semântica: high pivot varrido para baixo (close < level) = buy-side liquidity tomada →
> combustível **short**. Low pivot varrido para cima (close > level) = sell-side tomada →
> combustível **long**.

### 5.2 `MQL5\Engines\BoomStrategyEngine.mqh` — `EvaluateConfluence()`

Estado atual (`~linhas 1253-1490`):
- `signals` conta 4 sinais OR (sweep, POC, vol, OB) + `maDir` opcional.
- Veto duro:
  ```cpp
  if(signals < m_minConfluence) { ... return false; }
  ```
- `signal.highProb = (signals >= 4);`
- Gates estritos (OB / MA touch / MA cross / M1 HH) continuam como gates.

### Patch
1. Após calcular `signals` (antes do veto), calcular confiança:
   ```cpp
   // Liquidez alta/baixa (R4): analisa os dois lados sempre.
   bool liqHigh = SweepSignalHigh(m15, n15, decisionClose, sweepMinutes);
   bool liqLow  = SweepSignalLow (m15, n15, decisionClose, sweepMinutes);
   int liqAligned = 0;
   if(candDir == "long"  && liqLow)  liqAligned = 1;
   if(candDir == "short" && liqHigh) liqAligned = 1;

   // MA cross como peso, não veto (já soma em `signals` opcionalmente;
   // manter assim e também marcar presença para o score).
   int maAlign = 0;
   if(m_maCrossAsConfluence && m_maCross != NULL && m_maCross.IsEnabled())
   {
      int maDir = m_maCross.DirectionSignal();
      if((candDir == "long" && maDir == 1) || (candDir == "short" && maDir == -1))
         maAlign = 1;
   }

   int confidence = signals + maAlign + liqAligned; // 0..6
   m_lastConfidence = confidence;
   ```
   > Cuidado para **não** somar `maAlign` duas vezes em `signals` (o bloco atual já faz
   > `signals++`). Escolher UMA forma: ou mantém o `signals++` e usa `confidence = signals + liqAligned`,
   > ou remove o `signals++` e usa `confidence = signals + maAlign + liqAligned`. Recomendado:
   > **remover** o `signals++` do MA e usar `confidence` separado (mais limpo).
2. Substituir o veto de confluência por piso de qualidade separado:
   ```cpp
   if(confidence < m_minQuality)
   {
      SetDiag(StringFormat("quality %d/%d (confluence floor) @%s",
                           confidence, m_minQuality,
                           TimeToString(decisionClose, TIME_MINUTES)));
      return false;
   }
   ```
   (NÃO usar mais `signals < m_minConfluence` para cancelar. `m_minConfluence` pode ficar como
   parâmetro legado/telemetria.)
3. Publicar no sinal:
   ```cpp
   signal.highProb   = (confidence >= 5);
   signal.confidence = confidence;
   m_lastHighProb    = (confidence >= 5);
   ```
4. `signal.reason` incluir `conf=%d` e `liqH/L`.
5. Adicionar helpers privados:
   ```cpp
   bool SweepSignalHigh(MqlRates &rates[], int n, datetime t, int mins)
   { return m_sweep.SweepHighRecent(rates, n, t, mins); }
   bool SweepSignalLow(MqlRates &rates[], int n, datetime t, int mins)
   { return m_sweep.SweepLowRecent(rates, n, t, mins); }
   ```
6. Caminhos **EMA-cross** e **FVG clássico**: definir confiança simples para o R5 ter input:
   - FVG clássico: `signal.confidence = 3;`
   - EMA-cross: `signal.confidence = highProb ? 4 : 3;`

### Config
- `RobotConfig.mqh`:
  ```cpp
  input int InpBoomMinQuality = 2; // piso mínimo do score de qualidade (não-veto de confluência)
  ```
- `ControlChannel.mqh` → `RuntimeParams`:
  - adicionar `int boomMinQuality;`
  - default/merge/param key `boomMinQuality`.
- `BoomStrategyEngine`:
  ```cpp
  void SetQualityFloor(const int floor) { m_minQuality = (floor < 1) ? 1 : floor; }
  ```
  Chamar em `InitRuntimeConfig`/`ApplyRuntimeConfig` (via `g_boomEntry.SetQualityFloor(...)`).
- Status JSON: adicionar `boomMinQuality`.

**Critério de aceite:** confluência deixa de cancelar por `signals < min`; ela vira
`confidence` 0..6 que liga `highProb` e alimenta lot sizing; liquidez de alta e baixa é
analisada em ambos os lados.

---

## 6. R2 — Reversão à média (nova engine) + MA Cross/Pullback em runtime

### 6.1 Novo arquivo: `MQL5\Engines\MeanReversionStrategyEngine.mqh`

Criar classe `CMeanReversionStrategyEngine : public IEntryStrategy` (mesmo padrão de
`MACrossStrategyEngine.mqh`). Includes:
```cpp
#include "..\Core\Types\Types.mqh"
#include "..\Core\Interfaces\IEntryStrategy.mqh"
#include "..\Core\Interfaces\IMarketDataProvider.mqh"
```

Membros/inputs:
```cpp
IMarketDataProvider *m_market;
ENUM_TIMEFRAMES m_tf;        // default PERIOD_M5
int    m_period;             // média (SMA), default 50
int    m_lookback;           // extremos recentes p/ SL, default 20
double m_devAtrMult;         // afastamento mínimo da média (x ATR), default 2.0
int    m_rsiPeriod;          // default 14
double m_osLevel;            // oversold, default 30
double m_obLevel;            // overbought, default 70
double m_slAtrMult;          // buffer SL (x ATR), default 1.0
double m_minRR;              // default 1.2
bool   m_enabled;
double m_lastStretch;        // telemetria
int    m_lastRsi;
```

Helpers privados: `Sma(rates,period,shift)`, `Atr(rates,period,shift)` (Wilder),
`Rsi(rates,period,shift)` (mesmo algoritmo de `BoomManager::Rsi14Value`, parametrizado).

`Evaluate()`:
```cpp
TradeSignal s; s.type=SIGNAL_NONE; s.entryPrice=0; s.stopLoss=0; s.takeProfit=0;
s.rrRatio=0; s.highProb=false; s.confidence=0; s.reason="";
if(!m_enabled) return s;
MqlRates r[]; if(!m_market.GetRates(m_tf,r,400)) return s;
if(ArraySize(r) < MathMax(m_period, m_rsiPeriod+2) + 2) return s;

double atr = Atr(r,14,1); if(atr <= 0) return s;
double sma = Sma(r,m_period,1); if(sma <= 0) return s;
double close = r[1].close;
double dev = close - sma;
double stretch = MathAbs(dev)/atr;
m_lastStretch = stretch;
if(stretch < m_devAtrMult) return s;              // mercado não esticado

double rsi = Rsi(r,m_rsiPeriod,1); m_lastRsi = (int)rsi;

bool longSetup  = (dev < 0 && rsi <= m_osLevel && r[1].close > r[1].open);
bool shortSetup = (dev > 0 && rsi >= m_obLevel && r[1].close < r[1].open);
if(!longSetup && !shortSetup) return s;

// extremo recente p/ SL
double extreme = longSetup ? r[1].low : r[1].high;
for(int k=2; k<=m_lookback && k<ArraySize(r); k++)
{
   if(longSetup)  extreme = MathMin(extreme, r[k].low);
   else           extreme = MathMax(extreme, r[k].high);
}
double buffer = atr * m_slAtrMult;
double entry = longSetup ? m_market.Ask() : m_market.Bid();
double sl = longSetup ? (extreme - buffer) : (extreme + buffer);
double risk = longSetup ? (entry - sl) : (sl - entry);
if(risk <= 0) return s;

double tp = sma;                                  // alvo = retorno à média
double rr = longSetup ? (tp - entry)/risk : (entry - tp)/risk;
if(rr < m_minRR) return s;

s.type = longSetup ? SIGNAL_BUY : SIGNAL_SELL;
s.entryPrice = entry; s.stopLoss = sl; s.takeProfit = tp; s.rrRatio = rr;
s.confidence = (int)MathMin(6, 3 + (int)((stretch - m_devAtrMult) * 2.0));
s.highProb = (stretch >= m_devAtrMult * 1.5);
s.reason = StringFormat("MEAN_REV %s dev=%.2f ATR rsi=%.0f rr=%.2f",
                        longSetup?"LONG":"SHORT", stretch, rsi, rr);
return s;
```
Também `SetParameters(...)`, `IsEnabled()`, `LastStretch()`, `LastRsi()`.

> Observação: o TP na média pode dar RR baixo se o desvio for pequeno; por isso o floor
> `m_minRR` + exigência de `stretch >= m_devAtrMult` (2 ATR) evita lixo.

### 6.2 `MQL5\Config\RobotConfig.mqh`

1. Enum:
   ```cpp
   enum StrategyMode
   {
      STRATEGY_PULLBACK = 0,
      STRATEGY_AURUM    = 1,
      STRATEGY_BOOM     = 2,
      STRATEGY_MA_CROSS = 3,
      STRATEGY_MEAN_REVERSION = 4
   };
   ```
2. Inputs novos:
   ```cpp
   input group "=== Mean Reversion Strategy ==="
   input ENUM_TIMEFRAMES InpMeanRevTF        = PERIOD_M5;
   input int    InpMeanRevPeriod             = 50;
   input int    InpMeanRevLookback           = 20;
   input double InpMeanRevDevAtrMult         = 2.0;
   input int    InpMeanRevRsiPeriod          = 14;
   input double InpMeanRevOversold           = 30.0;
   input double InpMeanRevOverbought         = 70.0;
   input double InpMeanRevSlAtrMult          = 1.0;
   input double InpMeanRevMinRR              = 1.2;
   input bool   InpBoomRequireClock          = true; // R1
   input int    InpBoomMinQuality            = 2;    // R4
   ```
3. `ValidateConfig()`: validar `period>=5`, `lookback>=2`, `devAtrMult>0`, `os<ob`,
   `slAtrMult>0`, `minRR>=1.0`, `MinQuality>=1`.

### 6.3 `MQL5\Quan5.mq5` — o coração do R2

#### Globais
```cpp
#include "Engines\MeanReversionStrategyEngine.mqh"

CMACrossStrategyEngine      *g_maCross  = NULL;
CMeanReversionStrategyEngine *g_meanRev = NULL;

// remover o `const`:
StrategyMode g_strategyMode = STRATEGY_BOOM;
```
Adicionar helper:
```cpp
string StrategyName(const StrategyMode m)
{
   switch(m)
   {
      case STRATEGY_PULLBACK:       return "PULLBACK";
      case STRATEGY_AURUM:          return "AURUM";
      case STRATEGY_MA_CROSS:       return "MA_CROSS";
      case STRATEGY_MEAN_REVERSION: return "MEAN_REVERSION";
      default:                      return "BOOM";
   }
}
```

#### `InitRuntimeConfig()`
```cpp
g_rtFlags.maCrossEnabled      = InpMaCrossEnabled || (g_strategyMode == STRATEGY_MA_CROSS);
g_rtFlags.maCrossAsConfluence = InpMaCrossAsConfluence;
g_rtParams.boomMinQuality     = InpBoomMinQuality;
```

#### `ApplyRuntimeConfig()`
- `maxOpen`/`minRR` por modo: incluir `STRATEGY_MEAN_REVERSION` (usar `InpMaxOpenTrades` / `InpMeanRevMinRR`
  no cálculo de minRR ou `InpMinRR`).
- `g_risk.SetParameters(...)` como hoje (sempre).
- `if(g_boomEntry != NULL)` bloco atual +:
  ```cpp
  g_boomEntry.SetClockRequired((g_strategyMode == STRATEGY_BOOM) && InpBoomRequireClock);
  g_boomEntry.SetQualityFloor(p.boomMinQuality);
  g_boomEntry.SetMACrossConfluence(g_maCross, f.maCrossAsConfluence);
  ```
- `if(g_boomMan != NULL)` mantém.
- `if(g_maCross != NULL)`:
  ```cpp
  bool maEnabled = (g_strategyMode == STRATEGY_MA_CROSS) ? f.maCrossEnabled
                                                         : f.maCrossAsConfluence;
  g_maCross.SetParameters(InpMaCrossTF, p.maCrossFast, p.maCrossSlow,
                          p.maCrossTouchPeriod, p.maCrossLookback,
                          p.maCrossMinRR, p.maCrossSlAtrMult, maEnabled);
  ```
- `g_trade.SetParameters(...)` mantém.

#### `OnInit()`
Remover o bloco "BOOM-only enforcement" (linhas ~611-617) e fazer:
```cpp
g_strategyMode = InpStrategyMode;
Print("[EA] Strategy mode: ", StrategyName(g_strategyMode));
```
Criação de engines:
```cpp
if(g_strategyMode == STRATEGY_BOOM)
{
   CBoomStrategyEngine *boom = new CBoomStrategyEngine(g_market);
   ... (config atual) ...
   g_entry = boom; g_boomEntry = boom;
}
else if(g_strategyMode == STRATEGY_MA_CROSS)
{
   g_maCross = new CMACrossStrategyEngine(g_market);
   g_maCross.SetParameters(InpMaCrossTF, InpMaCrossFast, InpMaCrossSlow,
                           InpMaCrossTouchPeriod, InpMaCrossLookback,
                           InpMaCrossMinRR, InpMaCrossSlAtrMult, true);
   g_entry = g_maCross;
}
else if(g_strategyMode == STRATEGY_MEAN_REVERSION)
{
   g_meanRev = new CMeanReversionStrategyEngine(g_market);
   g_meanRev.SetParameters(InpMeanRevTF, InpMeanRevPeriod, InpMeanRevLookback,
                           InpMeanRevDevAtrMult, InpMeanRevRsiPeriod,
                           InpMeanRevOversold, InpMeanRevOverbought,
                           InpMeanRevSlAtrMult, InpMeanRevMinRR, true);
   g_entry = g_meanRev;
}
else if(g_strategyMode == STRATEGY_AURUM) { ... igual atual ... }
else { ... CEntryStrategyEngine (PULLBACK/trend) ... }

// MA cross como confluência do BOOM (engine separado, NÃO g_entry):
if(g_strategyMode == STRATEGY_BOOM &&
   (InpMaCrossAsConfluence || InpMaCrossEnabled))
{
   g_maCross = new CMACrossStrategyEngine(g_market);
   g_maCross.SetParameters(InpMaCrossTF, InpMaCrossFast, InpMaCrossSlow,
                           InpMaCrossTouchPeriod, InpMaCrossLookback,
                           InpMaCrossMinRR, InpMaCrossSlAtrMult,
                           InpMaCrossEnabled || InpMaCrossAsConfluence);
   g_boomEntry.SetMACrossConfluence(g_maCross, InpMaCrossAsConfluence);
}
```
`g_boomMan` só no modo BOOM (como hoje). Chamar `SetClockRequired` e `SetQualityFloor` ao final.

#### `OnTick()` — cadência e caminho genérico
1. Cadência por modo (substituir o bloco atual `if(BOOM||AURUM) ... else if(!IsNewBar)`):
```cpp
ENUM_TIMEFRAMES cadenceTF;
switch(g_strategyMode)
{
   case STRATEGY_BOOM:           cadenceTF = InpBoomEntryTF;  break;
   case STRATEGY_AURUM:          cadenceTF = PERIOD_M5;       break;
   case STRATEGY_MA_CROSS:       cadenceTF = InpMaCrossTF;    break;
   case STRATEGY_MEAN_REVERSION: cadenceTF = InpMeanRevTF;    break;
   default:                      cadenceTF = PERIOD_M5;       break; // PULLBACK
}
datetime barTime = g_market.BarOpen(cadenceTF);
if(barTime == g_lastM5BarTime) return;
g_lastM5BarTime = barTime;
RefreshClosedStats();
DrawInfoPanel();
if(g_strategyMode == STRATEGY_BOOM && g_boomEntry != NULL) g_boomEntry.RefreshStructure();
```
2. Manter blocos BOOM (boomMan, split, protection) **guardados** por
   `g_strategyMode == STRATEGY_BOOM` (já estão).
3. Antes de `TradeSignal signal = g_entry.Evaluate();`:
   ```cpp
   if(g_strategyMode == STRATEGY_MA_CROSS && g_ctrl != NULL &&
      !g_ctrl.Flags().maCrossEnabled)
      return;
   ```
4. Execução: o caminho `InpBoomSplitEntry` só entra em BOOM. Nos outros modos cai no `else`
   `g_trade.Execute(signal, rd.approvedLotSize)` (já existe). Em `g_strategyMode == BOOM` sem split,
   mantém `OnEntry()`.
   - Todos usam `BOOM_LONG_MAGIC` via `Execute` → status/gestão/closeAll continuam funcionando.
5. `DrawInfoPanel()`: trocar título fixo "BOOM" por `StrategyName(g_strategyMode)` e
   `panelTF` conforme o switch acima. Remover `forced`.

#### `BuildStatusJson()`
- `json += JS("strategy", StrategyName(g_strategyMode))`.
- `strategiesJson` dinâmico (mínimo):
  ```cpp
  string strategiesJson = "[" + StrategyEntry("BOOM", g_strategyMode==STRATEGY_BOOM, "CBoomStrategyEngine", posBoom)
     + "," + StrategyEntry("MA_CROSS", g_strategyMode==STRATEGY_MA_CROSS, "CMACrossStrategyEngine", posActive)
     + "," + StrategyEntry("MEAN_REVERSION", g_strategyMode==STRATEGY_MEAN_REVERSION, "CMeanReversionStrategyEngine", posActive)
     + "," + StrategyEntry("AURUM", g_strategyMode==STRATEGY_AURUM, "CAurumStrategyEngine", posActive)
     + "," + StrategyEntry("PULLBACK", g_strategyMode==STRATEGY_PULLBACK, "CEntryStrategyEngine", posActive)
     + "]";
  ```
  Onde `posActive` = número de posições abertas no símbolo (as do BOOM magics já calculadas).
  Implementar helper `StrategyEntry(name, enabled, engine, positions)`.

#### `OnDeinit()` — ownership (evitar double free)
```cpp
if(g_maCross != NULL)
{
   if(g_strategyMode != STRATEGY_MA_CROSS) { delete g_maCross; }
   g_maCross = NULL;   // no modo MA_CROSS é o próprio g_entry
}
if(g_meanRev != NULL)
{
   if(g_strategyMode != STRATEGY_MEAN_REVERSION) { delete g_meanRev; }
   g_meanRev = NULL;   // no modo MEAN_REVERSION é o próprio g_entry
}
if(g_boomMan != NULL) { delete g_boomMan; g_boomMan = NULL; }
if(g_boomEntry != NULL) { g_boomEntry = NULL; } // owned via g_entry
if(g_entry != NULL) { delete g_entry; g_entry = NULL; }
```

#### `MQL5\Engines\EntryStrategyEngine.mqh` e `MACrossStrategyEngine.mqh`
- Inicializar explicitamente `signal.highProb = false; signal.confidence = 0;` (ou 3) para
  evitar lixo e alimentar o R5.
- `CMACrossStrategyEngine::Evaluate()`: `signal.confidence = 3;` (ou 4 se `highProb`).

---

## 7. R3 — L2' Wyckoff rigoroso quando ON (não afrouxar)

Estado atual (`BoomStrategyEngine.mqh` ~465-477):
```cpp
m_structureBlockedLast = false;
m_structureBlockReason = "";
if(m_structureGate)
{
   m_structure.Update(analysis, context, ...);
   m_structure.DrawObjects();
   if(m_structure.IsEntryBlocked())
   {
      m_structureBlockedLast = true;
      m_structureBlockReason = (Phase()==PHASE_ACCUMULATION) ? "ACCUMULATION" : "DISTRIBUTION";
      SetDiag(...);
      return false;   // veto duro
   }
}
```
**Ação:** manter o veto duro. Só garantir:
- o bloco só roda com `m_structureGate == true` (já correto);
- `SetStructureConfig()` já recebe `f.structureGateEnabled` no `ApplyRuntimeConfig` (correto);
- adicionar log/diag ao **pass** do gate (opcional): `Print("[BOOM-DIAG] L2' structure pass")`.
Não alterar a semântica. Nenhuma mudança grande necessária.

---

## 8. R5 — RiskEngine menos conservador, lucrativo, XAUUSD favorito

### Arquivo: `MQL5\Engines\RiskEngine.mqh`

1. Detectar perfil do símbolo no construtor:
   ```cpp
   bool   m_goldProfile;
   double m_profileRiskMult;      // 1.10 para XAU, 1.0 demais
   double m_profileMarginMult;    // 0.75 para XAU, 1.0 demais
   ```
   ```cpp
   m_goldProfile      = IsGoldSymbol(Symbol());
   m_profileRiskMult  = m_goldProfile ? 1.10 : 1.0;
   m_profileMarginMult= m_goldProfile ? 0.75 : 1.0;
   ```
   ```cpp
   bool IsGoldSymbol(const string s) const
   {
      string u = s; StringToUpper(u);
      return (StringFind(u,"XAU") >= 0 || StringFind(u,"GOLD") >= 0);
   }
   ```
2. Multiplicador por confiança (novo):
   ```cpp
   double ConfidenceMultiplier(const TradeSignal &sig) const
   {
      int c = sig.confidence;
      double m = 1.0;
      if(c >= 6)      m = 1.50;
      else if(c == 5) m = 1.35;
      else if(c == 4) m = 1.20;
      else if(c == 3) m = 1.00;
      else if(c > 0)  m = 0.85;
      if(sig.highProb) m = MathMax(m, 1.35);
      m *= m_profileRiskMult;
      return MathMin(m, 1.60); // teto duro
   }
   ```
3. Em `Approve()`:
   - Calcular `confMult`.
   - `double effRiskPct = m_riskPerTradePct * confMult;`
   - `double setupBudget = AccountInfoDouble(ACCOUNT_BALANCE) * (effRiskPct/100.0);`
     (substituir o uso atual de `m_riskPerTradePct` no `setupBudget`; `CalculateLotSize()` pode
     continuar usando `m_riskPerTradePct` para o lote base, mas o adaptive leg usa o budget).
   - `AdaptiveLegLotSize()` hoje recalcula `budget = balance * m_riskPerTradePct/100`;
     **passar o budget já ajustado** (ex.: novo parâmetro `double budget`) para o boost valer.
   - Margem: `double effBuf = MathMax(1.0, m_marginBuffer * m_profileMarginMult);`
     usar `effBuf` no `freeMargin < marginReq * effBuf`.
4. Manter circuit breakers intactos: daily/weekly/cooldown/stopEquity/emergency.
5. Manter o "min-lot money box" e o `fallbackCap` (proteção real). Só o perfil/confiança
   mudam o dimensionamento.
6. Opcional: expor `bool IsGoldProfile()` para o status.

> Cálculo de ouro: `tickValue/tickSize` já está correto (corrigido antes; não multiplicar por
> contract size de novo). Apenas o perfil e o confMult ajustam.

### Config relacionada (opcional)
- Ajustar defaults para "mais lucrativo" se desejado (ex.: `InpRiskPerTradePct` 1.5 → 2.0,
  `InpRiskMarginBuffer` 3.0 → 2.0). **Não obrigatório**; o confMult/perfil já entrega o pedido.
  Se mudar, atualizar `RuntimeParams` seed automaticamente (já vem de `Inp*`).

---

## 9. Build / validação (usar SEMPRE caminho absoluto)

```powershell
$me='C:\Program Files\MetaTrader 5 EXNESS\MetaEditor64.exe'
$src=(Resolve-Path 'MQL5\Quan5.mq5').Path
$log=(Join-Path (Get-Location) 'compile.log')
& $me "/compile:$src" "/log:$log" | Out-Null
Get-Content $log -Tail 8
```
Esperado: `Result: 0 errors, N warnings` (baseline 16 warnings). MetaEditor pode retornar
`EXIT:1` com `0 errors`; **conferir o tail do log**, não o exit code.

Checagens recomendadas:
```powershell
Select-String -Path build.log -Pattern 'error'       # não usar build.log velho
Select-String -Path compile.log -Pattern 'error|warning' | Select-Object -First 40
```
Se houver erro de UTF-16 em algum arquivo, converter:
```powershell
$p='MQL5\Arquivo.mq5'
$t=[System.IO.File]::ReadAllText($p,[System.Text.Encoding]::Unicode)
[System.IO.File]::WriteAllText($p,$t,(New-Object System.Text.UTF8Encoding($true)))
```

Dashboard (opcional, depois do EA compilar):
```powershell
cd Dashboard; npm run build   # ou: npx tsc -b
```

Teste manual (Strategy Tester MT5) por modo:
- `InpStrategyMode = STRATEGY_BOOM` → split entry/boom manager como hoje.
- `InpStrategyMode = STRATEGY_MA_CROSS` + `InpMaCrossEnabled=true` → entradas MA cross.
- `InpStrategyMode = STRATEGY_MEAN_REVERSION` → entradas de reversão à média.
- `InpStrategyMode = STRATEGY_PULLBACK` → trend/pullback legado.

---

## 10. Dashboard (opcional / baixo risco)

### `Dashboard\src\screens\StrategyScreen.tsx`
Adicionar ao `STRATEGY_META`:
```ts
MA_CROSS: { label:'MA CROSS', desc:'SMA cross + toque — trend following em runtime', engine:'CMACrossStrategyEngine' },
MEAN_REVERSION: { label:'MEAN REVERSION', desc:'Reversão à média (stretch ATR + RSI)', engine:'CMeanReversionStrategyEngine' },
```
- `deriveStrategies()` fallback list: `['BOOM','MA_CROSS','MEAN_REVERSION','AURUM','PULLBACK']`.
- Atualizar o texto "este build é BOOM-only" para indicar que o modo é escolhido pelo input.
- Grid: `sm:grid-cols-3` → talvez `sm:grid-cols-2 lg:grid-cols-3` para 5 cards.

### `Dashboard\src\lib\types.ts`
- Adicionar `boomMinQuality` em `PARAM_KEYS` se o status passar a expor.
- (Só necessário se quiser controlar pelo dashboard; o modo em si é input, não flag.)

---

## 11. Armadilhas conhecidas (ler antes de editar)

1. **NÃO confiar em `build.log`** — está velho. Gerar log novo.
2. `MQL5\Quan5.mq5` era UTF-16LE; agora UTF-8 BOM. Evitar re-salvar em ANSI (perde acentos).
3. `g_strategyMode` hoje é `const` — remover o `const`, senão não compila ao atribuir em `OnInit`.
4. `StrategyMode` enum: adicionar `STRATEGY_MEAN_REVERSION = 4` **antes** de usar no switch.
5. `TradeSignal` ganhou `confidence` — **todo engine** que cria `TradeSignal` deve inicializar
   (Buy/Sell/None) para não propagar lixo. MQL5 costuma zerar structs locais, mas seja explícito.
6. `g_entry` pode ser o mesmo objeto que `g_maCross`/`g_meanRev`/`g_boomEntry`. No `OnDeinit`,
   seguir a regra da seção 6.3 para não dar **double free**.
7. `m_maCrossAsConfluence` + `signals` → não contar o MA cross **duas vezes** no score.
8. `RiskEngine::CountOpenTrades()` conta por símbolo (não por magic) — todos os modos usam
   `BOOM_LONG_MAGIC` via `CTradeEngine::Execute`, então o limite continua funcionando.
9. `CloseAllPositions()` e `status.positions` filtram magics BOOM (LONG/SCALP/CYCLE). Como o
   modo genérico usa `BOOM_LONG_MAGIC`, tudo continua visível/fechável.
10. Não trocar o modo com posição aberta (recomendação operacional do handoff); `entriesEnabled=false` antes.
11. `IsPostBoomWindowUntilNextMark` tem 2 overloads; o de 4 args (wait, max, marks) é o usado no BOOM.
12. `m_minConfluence` deixa de ser veto no R4; se mantiver o input, documentar que virou telemetria/
    compatibilidade (ou redirecionar para `m_minQuality`).
13. `build-ea.ps1`: passar `/compile:"..."` e `/log:"..."` com aspas — sem aspas o
    MetaEditor não gera log quando o workspace tem espaço (`Nova pasta`).

---

## 12. Checklist final

- [ ] R1: `SetClockRequired` + input `InpBoomRequireClock`; `Evaluate()` usa `m_requireClock`.
- [ ] R4: `SweepHighRecent`/`SweepLowRecent`; `EvaluateConfluence` usa `confidence` + `m_minQuality`;
      `signal.confidence` setado em todos os paths.
- [ ] `MeanReversionStrategyEngine.mqh` criado e configurado (inputs + validação).
- [ ] R2: `g_strategyMode` não-const, enum `MEAN_REVERSION`, criação/wiring de MA Cross, mean rev,
      pullback; `OnTick` cadência + caminho genérico; status `strategies[]` dinâmico; deinit seguro.
- [ ] R3: structure gate intacto (veto duro quando ON).
- [ ] R5: perfil XAU + `ConfidenceMultiplier` + budget adaptativo + margin buffer ajustado;
      circuit breakers intactos.
- [ ] Build `0 errors` (log novo).
- [ ] (Opcional) Dashboard metadata/nota; `npm run build`.
- [ ] Smoke test no Strategy Tester por modo.

---

## 13. Frase para retomar em outro chat

> "Leia `i.md` e continue a implementação exatamente na ordem R1 → R4 → R2 → R3 → R5. Já foi
> feito só o campo `confidence` em `Types.mqh`. Compile com caminho absoluto do MetaEditor e
> gere log novo (não use `build.log`). Não releia o projeto inteiro: use o `i.md`."
