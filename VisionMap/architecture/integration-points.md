# integration-points — Pontos de integração reais (file:line)

> Referências verificadas no código do repo (Quan5) em 2026-12-16.
> Para a Fase 3 — onde o VisionMap se conecta no sistema existente.

---

## 1. Camada AI existente (stub → bridge)

### `MQL5/Core/Interfaces/IAIDecisionLayer.mqh`
Contrato puro — **não alterar**:
```cpp
virtual bool   Approve(MarketSnapshot&, TrendContext&, TradeSignal&) = 0;
virtual double ScoreSetup(MarketSnapshot&, TrendContext&) = 0;      // 0.0..1.0
virtual double PredictVolatilityRegime(MarketSnapshot&) = 0;
```
Comentário do próprio arquivo: *"Defines the contract for future AI/ML integration."*

### `MQL5/AI/AIDecisionStub.mqh`
Implementação atual (pass-through, zero inteligência):
- `Approve` → sempre `true`
- `ScoreSetup` → sempre `0.5`
- `PredictVolatilityRegime` → sempre `1.0`
- Comentário: *"Future: Replace with PythonBridgeAI for ML integration."*

**Ação Fase 3:** criar `MQL5/AI/PythonBridgeAI.mqh` implementando a mesma interface.

### Onde é instanciado — `MQL5/Quan5.mq5`
- `:35` — `#include "AI\AIDecisionStub.mqh"`
- `:52` — declaração do ponteiro global `g_ai`
- `:818` — `g_ai = new CAIDecisionStub();` (em `OnInit`)

**Ação:** trocar por switch com input `InpAIEnabled`:
```cpp
g_ai = InpAIEnabled ? (IAIDecisionLayer*)new CPythonBridgeAI()
                    : (IAIDecisionLayer*)new CAIDecisionStub();
```
⚠️ `MQL5/Quan6.mq5` é gêmeo idêntico — **mesma mudança nos dois** (manter sincronia).

### Único consumidor hoje — `MQL5/Engines/EntryStrategyEngine.mqh:109`
```cpp
if(!m_ai.Approve(snap, trend, signal)) return signal;
```
Só este engine consulta. BOOM/GANN/AURUM/HFT **não** consultam.

**Ação:** plugar o gate no loop central (ver §3).

---

## 2. Loop de decisão do EA — `MQL5/Quan5.mq5 OnTick` (linha ~1000)

Fluxo real (linhas aproximadas):

| Linha | O que acontece |
|---|---|
| `1003` | `g_market.Update()` — cache bid/ask/ATR/timeframes |
| `1025` | `g_risk.CheckCircuitBreakers()` — DD diário/semanal, perdas consecutivas |
| `1040` | `g_trade.ManageOpenPositions()` — BE/trailing/partial |
| `1057` | `g_gannMap.Update()` + `DrawObjects()` — a cada nova M15 |
| `1077` | gates: `entriesEnabled`, `OffSchedule`, `risk.IsBlocked()` |
| `1103-1148` | `Evaluate()` por strategy (BOOM:1118; MA_CROSS/MEAN_REVERSION/AURUM/PULLBACK/HFT/GANN:1144-1148) |
| `1176` | combo/confluence voting (comboMode) |
| `1196-1211` | Gann map veto (`InpGannBlockIntoResistance`) + `+1` confluence bonus |
| **`1213`** | **`g_risk.Approve(signal)` → RiskDecision** ← inserir gate AI AQUI |
| `1236` | `g_trade.ExecuteLeg(signal, lot, magic)` |
| `1238` | FileLogger `EVENT_ORDER_PLACED` + DBLogger TCP |

**Inserção Fase 3 (pseudocódigo entre 1211 e 1213):**
```cpp
if(InpAIEnabled) {
   if(!g_ai.Approve(snap, trend, signal)) {
      FileLogger("EVENT_AI_REJECTED", ...);
      continue;   // descarta candidato
   }
   if(g_ai.ScoreSetup(snap, trend) >= 0.7) signal.confidence += 1;
}
g_risk.Approve(signal);   // linha 1213 existente
```

---

## 3. Bridge EA↔Python existentes

### TCP socket (logs) — `MQL5/Logging/DBLogger.mqh`
- `SocketCreate` / `SocketConnect` → `127.0.0.1:9876`
- Python recebe em `PythonAI/api/events.py`
- **Uso atual:** eventos de log, não request/response de score

### Arquivo — `MQL5/Control/ControlChannel.mqh` + `MiniJson.mqh`
- grava/lê `quan5_control.json` ↔ `PythonAI/api/bridge.py`
- params runtime bidirecional
- **Alternativa para score:** EA grava pedido, lê resposta (mais lento que HTTP, mas já testado)

### HTTP nativo MQL5 — `WebRequest`
- para `POST /ai/score` (recomendado Fase 3, ver `fase3-live-mt5.md` §2)
- requer "Allow WebRequest" no terminal para `127.0.0.1`

---

## 4. FastAPI — `PythonAI/api/`

- `app.py` — instancia routers
- `routes/` existentes: `analytics, config, control, history, logs, source, status, trades`
- **Não existe** rota `/ai` — criar `routes/ai.py`

**Ação Fase 3:**
```python
# PythonAI/api/routes/ai.py
router = APIRouter(prefix="/ai", tags=["ai"])
@router.post("/score")   # → score_one.py → modelo latest
```
Registrar em `app.py` (seguir padrão dos routers existentes).

---

## 5. Pipeline de dados para features

| Dado | Fonte já existente |
|---|---|
| OHLCV | `PythonAI/api/mt5_client.py:107` `copy_rates` |
| ATR14 | port em `PythonAI/strategies/gann/map.py:105-107` (EWM Wilder) |
| H1 bias | `PythonAI/strategies/boom/engine.py` `compute_bias_series` (SMA 21/210) |
| Grid automático | `PythonAI/strategies/gann/map.py` (source of truth) + espelho `MQL5/Indicators/GannMap.mqh` |
| Confluência | `map.py:196-199` `confluence()` |
| Zonas OTE/FVG | `PythonAI/strategies/aurum/structure.py` |

---

## 6. Scoreboard / governance (aprender com o passado)

| Arquivo | Papel | Extensão VisionMap |
|---|---|---|
| `PythonAI/validation/scoreboard.py` | scoring de técnicas | + tabela `zone_scores` |
| `PythonAI/db/migrations/0001_gann_scoreboard.sql` | schema `gann_technique_scores` | migration `0002_zone_scores.sql` |
| `PythonAI/strategies/boom/verdict.py` | outcome hit/miss/na | padrão para label outcome |
| `William/arquitetura-gann-agentes-v2.md` §8 | governance: pesos por técnica | zona vira "técnica" com peso |

---

## 7. Referências de contrato / no-look-ahead

| Conceito | Onde está |
|---|---|
| `gmap.last_pos == i` (barra fechada) | `map.py:201` / `GannStrategyEngine.mqh` |
| ATR causal (sem olhar futuro) | `map.py:105-107` |
| Sem LLM no veredito | `strategies/boom/verdict.py:40` |
| Roadmap AI (previsto) | `MT5_Robot_Architecture.md:328-341, 507` |
| Roadmap PT | `README.md:37, 357, 616` |
| GANN plan parado (Fase 1) | `Docs/notes/GANN-PRO-PLAN.md` |

---

## 8. Checklist de toque na Fase 3

- [ ] `MQL5/AI/PythonBridgeAI.mqh` criado (implementa `IAIDecisionLayer`)
- [ ] `MQL5/Quan5.mq5:35,52,818` — include + switch de instanciação
- [ ] `MQL5/Quan6.mq5` — idem (gêmeo)
- [ ] `MQL5/Quan5.mq5:~1211` — gate `g_ai.Approve` antes de `risk.Approve:1213`
- [ ] `MQL5/Config/RobotConfig.mqh` — `InpAIEnabled`, `InpAIEndpoint`, `InpAITimeoutMs`
- [ ] `PythonAI/api/routes/ai.py` criado + registrado em `app.py`
- [ ] `PythonAI/tests/test_ai_route.py`
- [ ] Compilar Quan5/Quan6: MetaEditor 0 erros
- [ ] Rollback: `InpAIEnabled=false` → comportamento stub idêntico ao atual
