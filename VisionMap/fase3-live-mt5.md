# FASE 3 — Integração ao vivo (MT5)

> **Objetivo:** o score do modelo entra no pipeline de decisão do EA Quan5.
> Substituir o `AIDecisionStub` por um bridge real consultando o modelo Python.
> **Decisões:** D3 (agir no MT5), D5 (lógica em Python, EA só consome contrato).
> **Código:** rota FastAPI `POST /ai/score` + `MQL5/AI/PythonBridgeAI.mqh`

---

## 1. Pontos de integração existentes (reais)

| Ponto | Arquivo:linha | Papel hoje | Papel VisionMap |
|---|---|---|---|
| Interface AI | `MQL5/Core/Interfaces/IAIDecisionLayer.mqh` | contrato `Approve/ScoreSetup/PredictVolatilityRegime` | **inalterado** — implementação nova |
| Stub | `MQL5/AI/AIDecisionStub.mqh` | retorna `true`/`0.5`/`1.0` sempre | **substituído por** `PythonBridgeAI` |
| Instanciação | `MQL5/Quan5.mq5:52, 818` | `g_ai = new CAIDecisionStub()` | `new CPythonBridgeAI()` (input switch) |
| Único consumidor | `MQL5/Engines/EntryStrategyEngine.mqh:109` | `m_ai.Approve(...)` | idem + **plugar nos demais engines** |
| Loop de candidatos | `MQL5/Quan5.mq5:1170-1239` | roda strategies → risk → ExecuteLeg | **novo:** consultar `g_ai` antes de risk |
| Bridge EA↔Python | `MQL5/Logging/DBLogger.mqh` (TCP 127.0.0.1:9876) | log events → `api/events.py` | reaproveitar canal ou socket dedicado |
| Bridge arquivo | `MQL5/Control/ControlChannel.mqh` + `MiniJson.mqh` | params runtime ↔ `api/bridge.py` | alternativa para score (arquivo) |
| FastAPI app | `PythonAI/api/app.py` + `routes/` | 8 rotas (sem /ai) | **nova rota** `routes/ai.py` |
| Docs previstos | `MT5_Robot_Architecture.md:328-341` | "quando ML pronto, stub → PythonBridgeAI" | **é exatamente este plano** |

Detalhes em `architecture/integration-points.md`.

## 2. Arquitetura do score ao vivo

```
┌─ MT5 EA (Quan5.mq5 OnTick) ───────────────────────────────┐
│ 1. nova M15 bar? → Atualizar ZoneMap local (grid ou json)  │
│ 2. montar features (port mínimo em MQL5 OU via Python)     │
│ 3. POST /ai/score  {features:[...], model:"latest"}        │
│ 4. receber {approve, score_setup, confidence, model_ver}   │
│ 5. g_ai.Approve(snap, trend, signal) → true/false          │
│ 6. se aprovado → risk.Approve → ExecuteLeg (já existe)     │
└────────────────────────────────────────────────────────────┘
         │ TCP/HTTP
         ▼
┌─ PythonAI FastAPI ─────────────────────────────────────────┐
│ routes/ai.py::score                                        │
│  → carrega latest.json (cache em memória)                  │
│  → score_one.py prevê (≈ms)                                │
│  → log para scoreboard (zone_scores)                       │
│  → retorna JSON                                            │
└────────────────────────────────────────────────────────────┘
```

## 3. Decisão de design: quem monta as features?

**Opção A — Python monta tudo (recomendado):**
EA manda apenas `{zone_id, snapshot mínimo}` → Python busca histórico via
`mt5_client.copy_rates`, monta features com `feature_builder.py` (mesmo código da Fase 1),
prevê.
- ✅ Mesmo código fonte (D5), zero divergência Python/MQL5
- ✅ EA fino
- ❌ latência: busca de históricos (~10-50ms) — aceitável em M15 (não é HFT)

**Opção B — MQL5 monta features:**
Port de `feature_builder` para MQL5.
- ✅ Sem ida ao Python para features
- ❌ risco de divergência de cálculo (ATR, swings) — o repo já sofre com ports manuais

**Escolha: Opção A.** Latência M15 é folgada. Só o snapshot vem do EA;
features e modelo ficam em Python.

## 4. Contrato da API `POST /ai/score`

Detalhado em `architecture/data-contracts.md`. Resumo:

**Request:**
```json
{
  "symbol": "XAUUSD",
  "timeframe": "M15",
  "bar_time": "2026-12-16T12:00:00Z",
  "zones": [
    {"id": "H12", "kind": "horizontal", "price": 3641.01},
    {"id": "D3",  "kind": "diagonal",   "price_at_bar": 3655.2, "ratio": 1.0}
  ],
  "price": 3696.3,
  "atr14": 12.5,
  "model": "latest"
}
```

**Response:**
```json
{
  "$schema": "visionmap.score_response.v2",
  "decisions": [
    {"zone_id": "H12", "pred": "REJECT", "p_reject": 0.71, "p_break": null, "p_none": 0.29,
     "score_setup": 0.71, "approve": true}
  ],
  "global": {"approve": true, "best_score": 0.71},
  "model_version": "2",
  "latency_ms": 12
}
```

Contrato v2: `BREAK` fora do alvo, `p_break=null`; a decisão final usa
`InpAIScoreMin` no EA, não o `approve` da resposta.

**Erros:** 503 se modelo não carregado; 422 se schema inválido.
**Timeout EA:** 500ms — se estourar, EA usa fallback `approve=true` (stub behavior)
e loga WARN (nunca bloquear trading por timeout).

## 5. Novo MQL5: `PythonBridgeAI.mqh`

```cpp
// MQL5/AI/PythonBridgeAI.mqh  (esboço)
class CPythonBridgeAI : public IAIDecisionLayer {
   string m_endpoint;   // http://127.0.0.1:8000/ai/score
   bool   m_fallback;   // true = comportamento stub em caso de falha
public:
   bool   Approve(MarketSnapshot &s, TrendContext &t, TradeSignal &sig) override;
   double ScoreSetup(MarketSnapshot &s, TrendContext &t) override;
   double PredictVolatilityRegime(MarketSnapshot &s) override; // pode continuar 1.0 na v1
};
```

- Usa `WebRequest` (MQL5 nativo) para POST JSON
- Timeout curto; falha → fallback stub + log `EVENT_AI_FALLBACK`
- Input do EA: `InpAIEnabled` (bool), `InpAIEndpoint` (string) — em `RobotConfig.mqh`

## 6. Plugar nos engines (além do EntryStrategyEngine)

Hoje só `EntryStrategyEngine.mqh:109` chama `m_ai.Approve`.
**Adicionar consulta no loop do `Quan5.mq5:1170-1239`** (após combo voting,
antes de `risk.Approve` em 1213):

```
// pseudocódigo
if(InpAIEnabled) {
   if(!g_ai.Approve(snap, trend, signal)) {
      log EVENT_AI_REJECTED; continue;   // descarta candidato
   }
   signal.confidence += g_ai.ScoreSetup(snap, trend) >= 0.7 ? 1 : 0;
}
g_risk.Approve(signal) ...
```

Assim **todos** os strategies (BOOM, GANN, AURUM…) passam pelo gate,
não só EntryStrategy.

## 7. Logging → re-treino

Cada score emitido vira linha no scoreboard (Fase 2 §8):
- input features hash + predição + modelo
- N barras depois, walker preenche `outcome`/`correct`
- alimenta `retrain.py`

## 8. Rollback e segurança

| Mecanismo | Como |
|---|---|
| Kill switch | `InpAIEnabled=false` → EA **nasce** com o gate off (semente do flag `aiEnabled`); o dashboard pode ligar depois via `resumeAI` |
| Fallback timeout | resposta não chega em 500ms → stub + WARN |
| Modelo ruim | `latest.json` aponta versão anterior (Fase 2 §7) |
| Demo primeiro | 1+ semana em conta demo antes de real (M3) |

## 9. Arquivos a criar/modificar

**Novos:**
```
PythonAI/api/routes/ai.py          # POST /ai/score
MQL5/AI/PythonBridgeAI.mqh
```

**Modificados:**
```
PythonAI/api/app.py                # incluir router ai
MQL5/Quan5.mq5                     # input switch + plugar no loop 1170-1239
MQL5/Config/RobotConfig.mqh        # InpAIEnabled, InpAIEndpoint
MQL5/Quan6.mq5                     # gêmeo — mesma mudança (manter sincronia!)
```

**Testes:**
```
PythonAI/tests/test_ai_route.py     # schema, fallback, latência
MQL5: compilar MetaEditor 0 erros (padrão do repo)
```

## 10. Critério de "pronto" (copiar de PLAN-MASTER)

- [x] `/ai/score` implementado em `PythonAI/api/routes/ai.py` (cache do modelo,
  422/503); `latency_ms` gravada no scoreboard — medir < 200ms em MT5/demo
- [x] Stub substituído por `CPythonBridgeAI` em Quan5/Quan6 com `InpAIFailMode`
- [x] Todos os engines passam pelo gate: `g_ai.Approve` no loop
  `Quan5.mq5:1225-1240`, antes de `risk.Approve`; rejeição grava `EVENT_AI_GATE`
- [x] Log input→score implementado (`features_json`/hash, score, `latency_ms`,
  modelo em `zone_decisions.csv`); `outcome`/`correct` preenchidos pelo walker
- [x] Fail-mode (D20): `AI_FAIL_STUB` (default) ou `AI_FAIL_BLOCK`; em `BLOCK`,
  HTTP≠200/resposta sem `approve` → `approve=false` (nenhuma entrada)
- [ ] 1 semana demo sem erros, circuit breakers OK
- [x] Rollback implementado via `InpAIEnabled=false`; validação em demo pendente
- [ ] MetaEditor compila 0 erros (Quan5 e Quan6) — não executado:
  `metaeditor.exe` não existe neste ambiente
