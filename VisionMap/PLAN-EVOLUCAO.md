# PLAN-EVOLUCAO — VisionMap: de mapas lidos a sistema auto-aprimorável

> Criado em 2026-12-17. Complementa `PLAN-MASTER.md`, `fase3-live-mt5.md`,
> `fase2-model.md` e os handoffs de status.
> Objetivo: fechar o laço **conhecimento humano → passado → modelo → presente →
> resultado → novo aprendizado**, com risco local como última autoridade.

## 0. Estado atual (linha de base)

- Fases 0 e 1 concluídas; Fase 2 com gate estatístico passado
  (`PLAN-MASTER.md:4-13`).
- Modelo ativo: `VisionMap/python/artifacts/latest.json` → `zone_model_v2`;
  tarefa binária `REJECT` vs `NONE`, `BREAK` fora do alvo
  (`artifacts/zone_model_v2.meta.json`).
- Já existem, em disco: `score_one.py`, `scoreboard.py`, `retrain.py` e testes
  correspondentes. `pytest VisionMap/python/tests/` → **60 passed** em 2026-12-17.
- Integração MT5 implementada: `POST /ai/score`, `schemas.py`,
  `test_contracts.py`, `CPythonBridgeAI.mqh` e os inputs `InpAIEnabled`,
  `InpAIEndpoint`, `InpAIScoreMin`, `InpAITimeoutMs` em Quan5/Quan6.
- Gate AI implementado em todos os engines (`Quan5.mq5:1225-1240`, idem Quan6)
  e fail-mode `InpAIFailMode=STUB|BLOCK` (D20).
- Ainda pendente: medição de latência em MT5, 1 semana em demo e compilação
  MetaEditor 0 erros (`metaeditor.exe` ausente neste ambiente).
- O `ZoneMap` já é consumido offline por `zone_sources.py:157-245`,
  `zone_walker.py:50-108`, `backtest_compare.py:149-304` e `model.py`; `verticals`
  e `zones` ainda são apenas visão/contexto (`zone_sources.py:10-11`).

**Frase-guia:** acurácia não é lucro. Só entra em produção o que sobreviver a
walk-forward com embargo, backtest econômico com custos, paper trading e
guardrails de risco.

---

## 1. Arquitetura alvo

```text
CONHECIMENTO (passado)
  mapa desenhado pelo humano
    → zone_extractor.py → ZoneMap JSON (visionmap.zonemap.v1)
    → zone_sources.py + feature_builder.py → dataset (22 features)
    → labels.py (N=40 barras, só no treino)
    → model.py (walk-forward + embargo) → artifacts/zone_model_vN.*
    → latest.json (ponteiro ativo / rollback)

PRESENTE (ao vivo)
  EA Quan5/Quan6 (nova barra M15)
    → snapshot mínimo → POST /ai/score
    → servidor busca rates + monta features (mesmo código da Fase 1)
    → score_one.py → p_reject / p_none / score_setup / model_version
    → log append-only em zone_scores (features_hash, decisão, latência)
    → IAIDecisionLayer (gate AI)
    → RiskEngine (autoridade final) → ExecuteLeg

DEPOIS (feedback)
  N barras depois → outcome preenchido por labels.resolve_label
    → scoreboard por zona + drift
    → retrain.py semanal (walk-forward + gate estatístico + gate econômico)
    → promoção protegida via latest.json, ou rollback
```

### 1.1 Fontes de verdade

| Contrato | Onde vive | Quem consome |
|---|---|---|
| `visionmap.zonemap.v1` | `architecture/data-contracts.md:8-74`, `zone_extractor.py:521-540` | `zone_sources.py`, overlay, Fase 4 |
| Dataset + 22 features | `feature_builder.py:29-36`, `data-contracts.md:77-126` | `model.py`, `/ai/score` |
| Modelo ativo | `artifacts/latest.json` (`data-contracts.md:151-157`) | `score_one.py:19-27`, `/ai/score` |
| Score ao vivo | `data-contracts.md:160-214` | EA via bridge |
| Scoreboard/outcomes | `data-contracts.md:216-241` | drift, retreino, auditoria |
| Risco final | `RiskEngine.mqh` + `RobotConfig.mqh` | `Quan5.mq5:1213`, `Quan6.mq5:1213` |

### 1.2 Decisões de arquitetura a congelar

- **D17 — Quem monta features:** Python, não MQL5. O EA envia snapshot; o servidor
  usa `feature_builder.py` e `mt5_client.copy_rates`. Evita divergência de ATR,
  swings e sessão entre Python e EA (`fase3-live-mt5.md:48-65`).
- **D18 — IA recomenda, risco decide:** `/ai/score` devolve probabilidades e
  recomendação; `InpAIScoreMin` e `RiskEngine.Approve()` têm a palavra final.
  Nunca execute ordem diretamente da rota ou do browser.
- **D19 — Contrato binário v2:** o modelo ativo não prevê `BREAK`; `p_break`
  deve ser `null` e `model_version` deve ser string do meta (ex.: `"2"`).
  `data-contracts.md:187-195` ainda mostra `v3`/`p_break` numérico e precisa ser
  corrigido antes de implementar a rota (`score_one.py:49-57`).
- **D20 — Fail mode configurável:** manter fallback stub apenas como modo de
  rollback; em live, usar `InpAIFailMode=block` para ausência de modelo/API.
- **D21 — Promoção protegida:** novo modelo só substitui `latest.json` se passar
  no gate estatístico **e** no gate econômico; rollback é trocar o ponteiro.
- **D22 — Papel do paper mode:** nenhuma ordem real até paper/demo approve.

---

## 2. Priorização

| Prioridade | Item | Por que primeiro | Depende de |
|---|---|---|---|
| **P0.1** | Corrigir contratos (`schemas.py`, `test_contracts.py`, v2 binary) | Sem contrato congelado, API e EA vão divergir | — |
| **P0.2** | Walk-forward com **embargo** e gate econômico | Hoje o split só garante `test.min > train.max` (`model.py:84-112`); rótulos de 40 barras podem vazar para o teste | labels.py:24 |
| **P0.3** | Scoreboard append-only + outcomes | Sem log não há learning loop nem drift | P0.1 |
| **P0.4** | `POST /ai/score` + cache do modelo | É a porta de entrada da IA no EA | P0.1, P0.3 |
| **P0.5** | `PythonBridgeAI` + switch em Quan5/Quan6 | Fecha a integração ao vivo | P0.4 |
| **P0.6** | Guardrails AI-specific + paper mode | Impede que modelo ruim/operação falha gere dano | P0.5 |
| **P1.1** | Retreino semanal automático com auditoria | Transforma scoreboard em melhoria contínua | P0.2, P0.3 |
| **P1.2** | Modo C no backtest: decisões do modelo | Prova lucro líquido antes de live | P0.2 |
| **P1.3** | ~~Calibração de probabilidade e limiar por regime~~ **OK 2026-12-17** | `score_setup=p_reject` cru pode estar mal calibrado | P1.2 |
| **P2.1** | Fase 4 — web watcher (leitura de mapas) | Atualiza conhecimento humano automaticamente | P0.5 estável |
| **P2.2** | Auto-peso por zona/drift | Aprende com zonas onde erra sistematicamente | P1.1 |
| **P2.3** | Dashboard de IA (score, drift, modelo ativo) | Observabilidade humana | P0.4 |

Sequência recomendada: **P0.1 → P0.2 → P0.3 → P0.4 → P0.5 → P0.6 → demo 1 semana → P1.1/P1.2 → P2.1 → live**.

---

## 3. Detalhamento executável

### P0.1 — Contratos e schemas

**Arquivos**
- criar `VisionMap/python/schemas.py`
- criar `VisionMap/python/tests/test_contracts.py`
- atualizar `VisionMap/architecture/data-contracts.md:160-214`
- atualizar `VisionMap/fase3-live-mt5.md:66-100`

**O que fazer**
1. Pydantic: `Zone`, `ScoreRequest`, `ScoreResponse`, `Decision`, `ScoreEvent`.
2. Exemplos do contrato viram testes: request válido, response v2, versão
   desconhecida rejeitada, `p_break=None`, ausência de `BREAK`.
3. Congelar semântica de `score_setup`: `p_reject` quando a zona apoia a
   direção candidata; caso contrário, `1 - p_reject` é informação, não aprovação.
   `approve` na response é **recomendação**; threshold real fica no EA.
4. `global.approve`: `any(decision.approve)` com `best_score = max(score_setup)`;
   sem decisões → `false`.

**Aceite**
- `test_contracts.py` verde e nenhum exemplo de `v3`/`p_break` numérico no doc.
- `score_one.score_features()` (`score_one.py:30-58`) satisfaz o mesmo schema.

### P0.2 — Walk-forward honesto e gate econômico

**Arquivos**
- `VisionMap/python/model.py:84-112` (`walkforward_splits`)
- `VisionMap/python/model.py:254-362` (summary/gate)
- `VisionMap/python/backtest_compare.py`
- `VisionMap/python/tests/test_model.py`, `tests/test_no_lookahead.py`

**O que fazer**
1. Adicionar `EMBARGO_BARS = N_LABEL_BARS + 1` (hoje `N_LABEL_BARS = 40`,
   `labels.py:24`) e recuar o fim do treino antes do teste.
2. Gravar `embargo_bars` no meta/metrics; teste sintético garante nenhuma
   sobreposição de `[barra âncora, barra âncora + 40]` entre treino e teste.
3. Manter gates atuais (`model.py:303-351`): margem ≥10pp em todos os folds,
   F1(REJECT) estável ≤5pp, `dist_atr` no top5, nenhuma feature >40%.
4. Adicionar gate econômico por fold:
   - `net_r_sum > 0`
   - `profit_factor >= 1.10`
   - `max_drawdown_r <= limite configurável`
   - `n_trades >= 50` (ou fold marcado como "inconclusivo")
   - custos/spread/slippage aplicados quando disponíveis
5. `gate_pass` final = `stat_gate and econ_gate`.

**Aceite**
- Teste de embargo falha se `EMBARGO_BARS=0` com dados sintéticos.
- Relatório por fold com accuracy, F1, `netR`, PF, DD, n_trades.
- Nenhum modelo promovido com `netR <= 0`.

### P0.3 — Scoreboard com outcomes

**Arquivos**
- `VisionMap/python/scoreboard.py`
- `VisionMap/python/zone_walker.py`
- criar `PythonAI/db/migrations/0002_zone_scores.sql`
- `VisionMap/python/tests/test_scoreboard.py`
- `VisionMap/architecture/data-contracts.md:216-241`

**O que fazer**
1. Escrever `decisions.jsonl` (append-only) por decisão da API:
   `ts`, `symbol`, `bar_time`, `zone_id`, `zone_kind`, `zone_price`,
   `model_version`, `features_hash`, `p_reject`, `p_none`, `p_break`,
   `action`, `score_setup`, `approve`, `latency_ms`, `fail_mode`.
2. `features_hash` = SHA-256 do vetor canônico de 22 features + `model_version`;
   garante auditoria sem logar dados sensíveis.
3. Após `N_LABEL_BARS=40`, preencher `outcome` com o mesmo
   `labels.resolve_label()` usado no treino; nunca reimplementar em MQL5.
4. `correct` = (`action == REJECT` e `outcome == REJECT`) ou
   (`action == NONE` e `outcome != REJECT`).
5. `score_rows()` (`scoreboard.py:36-68`) passa a consumir o log enriquecido;
   manter saída CSV/JSON em `VisionMap/output/scoreboard/`.
6. Criar a migração SQL e espelhar o CSV nela quando o DB estiver disponível.
   Se não houver DB, o CSV é a fonte de verdade — nunca perder decisão.

**Aceite**
- 100% das decisões da API geram uma linha; 0 duplicatas por
  `(symbol, bar_time, zone_id, model_version)`.
- Outcomes preenchidos em até 41 barras; cobertura ≥99% em demo.
- Teste com linhas sintéticas valida `hit_rate`, `reject_precision` e
  `reject_coverage`.

### P0.4 — Rota `POST /ai/score`

**Arquivos**
- criar `PythonAI/api/routes/ai.py`
- `PythonAI/api/app.py:61-66` (registrar router)
- `PythonAI/api/context.py:12-33` (cache do modelo)
- criar `PythonAI/tests/test_ai_route.py`

**O que fazer**
1. `router = APIRouter(prefix="/ai", tags=["ai"])` com `@router.post("/score")`
   (`fase3-live-mt5.md:156-169`).
2. No `lifespan` (`app.py:27-40`), carregar `score_one.load_active_model()` uma
   vez em `ctx.ai`; trocar `latest.json` invalida o cache.
3. Buscar histórico via `PythonAI/api/mt5_client.py::copy_rates`, montar features
   com `feature_builder.build_row()` e pontuar cada zona com
   `score_one.score_features()`.
4. Erros: `422` automático; `503 {"detail":"model_not_loaded"}`; timeout interno
   logado. Nunca derrubar a API por falha de inferência.
5. Medir `latency_ms` fim a fim e registrar em `zone_scores`.
6. Testes com TestClient: 200, 422, 503, contrato v2, mapeamento de decisões.

**Aceite**
- p95 < 200ms em M15 com modelo carregado; p99 < 500ms.
- Sem MT5 disponível, rota responde `503` ou usa snapshot já passado, nunca
   inventa preço (`data-contracts.md:65-69`).

### P0.5 — Bridge MQL5

**Arquivos**
- criar `MQL5/AI/PythonBridgeAI.mqh`
- `MQL5/Core/Interfaces/IAIDecisionLayer.mqh`
- `MQL5/Config/RobotConfig.mqh`
- `MQL5/Quan5.mq5` e `MQL5/Quan6.mq5` (espelhar)
- `MQL5/Core/Types/Types.mqh`, `PythonAI/api/events.py`

**O que fazer**
1. `CPythonBridgeAI : IAIDecisionLayer` com `WebRequest` para
   `http://127.0.0.1:8000/ai/score`, timeout configurável e parse de JSON.
2. Inputs novos em `RobotConfig.mqh`: `InpAIEnabled=false`,
   `InpAIEndpoint`, `InpAITimeoutMs=500`, `InpAIScoreMin`,
   `InpAIFailMode` (`stub|block`), `InpAIPaperMode=false`.
3. Trocar `CAIDecisionStub *g_ai` (`Quan5.mq5:52`, `Quan6.mq5:52`) por
   `IAIDecisionLayer *g_ai`; instanciar bridge ou stub em `:818`.
4. Inserir gate central entre o loop de candidatos e `g_risk.Approve`
   (`Quan5.mq5:1211-1213`, `Quan6.mq5:1211-1213`). Uma chamada por barra/lote,
   não uma por estratégia.
5. Adicionar eventos no fim de `Types.mqh:32-48` e `events.py:15-30`:
   `EVENT_AI_SCORE`, `EVENT_AI_REJECTED`, `EVENT_AI_FALLBACK`.
   Corrigir também o `EVENT_HEARTBEAT=14` que hoje existe só no lado MQL5.
6. Publicar bloco `ai` em `BuildStatusJson()` (`Quan5.mq5:571-758`):
   `enabled`, `endpoint`, `failMode`, `lastModelVersion`, `lastLatencyMs`,
   `lastFallbackAt`, `paperMode`.

**Aceite**
- `InpAIEnabled=false` volta exatamente ao comportamento atual (rollback).
- Timeout/422/503 → `EVENT_AI_FALLBACK`; em `block`, nenhuma ordem é enviada.
- MetaEditor compila **0 erros** em Quan5 e Quan6; arquivos mantidos em sincronia.

### P0.6 — Guardrails de risco e paper mode

**Arquivos**
- `MQL5/Engines/RiskEngine.mqh`
- `MQL5/Engines/TradeEngine.mqh`
- `MQL5/Control/ControlChannel.mqh`
- `MQL5/Config/RobotConfig.mqh`
- `MQL5/Quan5.mq5`, `MQL5/Quan6.mq5`

**Guardrails existentes a preservar**
- `RISK_EMERGENCY` por `StopEquityPct` (`RiskEngine.mqh:150-164`).
- Bloqueio diário por `MaxDailyDrawdownPct` (`:166-175`) e cooldown por perdas
  consecutivas (`:177-183`, `:492-508`).
- `maxOpenTrades`, margem, min-lot fallback e HFT daily lock
  (`:189-296`, `Quan5.mq5:1042-1058`).
- `closeAll` / `resetBlock` pelo dashboard (`ControlChannel.mqh:367-376`).

**Guardrails novos**

| Guardrail | Implementação | Fail-safe |
|---|---|---|
| `paperMode` | flag em `RuntimeFlags`; `TradeEngine.ExecuteLeg` registra ordem simulada sem `OrderSend` | status mostra `PAPER` |
| Kill AI | comando `PAUSE_AI` em `ControlChannel`; persistido em `Files/` | desliga gate AI sem desligar risco local |
| Fail mode | `block` em live, `stub` só no rollback | ausência de API nunca cria ordem em live |
| Rate limit | contador ordens/min e ordens/barra no `RiskEngine` | excedeu → `RISK_BLOCK` + reason |
| DD semanal | enforcement de `InpMaxWeeklyDrawdownPct` (hoje só armazenado, `RobotConfig.mqh:201`) | bloqueia entradas até reset semanal |
| Staleness | modelo com `created_at` > 14 dias ou scoreboard sem outcomes → desliga IA | log `EVENT_AI_FALLBACK` |
| Drift | `hit_rate` rolling 100 < piso medido no walk-forward → `PAUSE_AI` + pedido de retreino | não promove modelo novo automaticamente |
| Version pin | response com `model_version` diferente de `latest.json` local é rejeitada | evita score de modelo desatualizado |

**Aceite**
- Teste manual em demo: matar API → `block` não opera; `stub` opera como hoje.
- `paperMode` gera log de ordem com `executed=false` e nenhuma posição nova.
- `PAUSE_AI`, `closeAll`, `resetBlock` e kill por DD testados um a um.

### P1.1 — Retreino automático (semanal, batch)

**Arquivos**
- `VisionMap/python/retrain.py` (já existe)
- `VisionMap/python/artifacts/retrain_audit.jsonl`
- novo `VisionMap/python/run_weekly_retrain.py` (orquestrador)

**Fluxo semanal**
1. Atualizar dataset: rodar Fase 1 com novas barras + outcomes do scoreboard.
2. Rodar `retrain.py --dry-run`; salvar auditoria com métricas estatísticas e
   econômicas.
3. Se `gate_pass`, sem regressão (`retrain.py:30-52`) **e** econ gate passar:
   salvar `zone_model_v{n+1}`, atualizar `latest.json`, marcar `promoted=true`.
4. Se falhar: manter ativo atual, escrever motivo no audit, abrir aviso.
5. Sempre rodar 24-48h em paper antes de virar score de live.

**Aceite**
- `--dry-run` nunca escreve artifacts nem `latest.json`.
- Rollback testado: apontar `latest.json` para `zone_model_v2` e reiniciar API.
- Auditoria contém dataset, versão atual, candidato, deltas e decisão.

### P1.2 — Backtest econômico com o modelo

**Arquivos**
- `VisionMap/python/backtest_compare.py`
- `Docs/status/BACKTEST-COMPARE-*.md`

**O que fazer**
- Novo modo C: `decisões do modelo` usando `score_one.score_features()` no
  ponto da barra, com o mesmo `InpAIScoreMin` do EA.
- Comparar A (regras fixas), B-heur R1 e C-modelo nas mesmas barras e execução.
- Reportar `netR`, PF, DD, win rate, n_trades, custos e distribuição por regime.
- Só promover C se C ≥ B-heur em `netR` e DD não piorar.

### P1.3 — Calibração  [IMPLEMENTADO 2026-12-17]

- **`VisionMap/python/calibration.py`**: `reliability_bins`, 
  `expected_calibration_error` (10 bins), `fit_calibrator` (Platt/isotônica),
  `apply_calibration`, `sweep_thresholds`, `recommend_threshold`.
- Fit **nunca no fold de teste**: só na fatia `tr_val` do treino (early
  stopping), com escolha do método em holdout temporal 70/30 dessa fatia —
  candidato só entra se melhorar ECE no holdout; refit na fatia completa.
- ECE por fold reportado em `metrics.json` (`calibration.ece_raw` /
  `ece_calibrated` + reliability bruto/calibrado); agregado no `summary`
  (`ece_raw_mean/max`, `ece_calibrated_mean/max`).
- Calibrator versionado no artifact: `meta["calibration"]` (último fold =
  modelo salvo); `score_one.score_features` aplica via `meta["calibration"]`
  (ausente/`none` = identidade — v2 atual continua igual).
- **Freeze do `InpAIScoreMin`**: varredura OOF 0.30–0.70 (passo 0.02) em
  `summary["threshold_sweep"]` + `meta["score_min_recommended"]`.
  Medido 2026-12-17: **recomendado 0.36–0.38** (F1 máx) vs 0.5 atual
  (F1 0.682→0.702, precision 0.728→0.636). **Input do MQL5 não alterado**
  — mudança de limiar é decisão do usuário.
- Medido: ECE bruto médio **0.030** / máx 0.043 (< 0.05 em todos os folds);
  6/7 folds `none`, 1 fitou platt (teste 0.020→0.039, ainda < 0.05).
- Gates: suíte **86 passed** (+18 em `test_calibration.py`);
  `model --no-perm` **GATE PASS**; `retrain --dry-run` gate PASS;
  `PythonAI/tests` **189 passed**.

- Gerar curvas de confiabilidade por fold com `p_reject`.
- Se ECE > 0.05, ajustar limiar ou calibração (Platt/isotônica) e versionar como
  parte do artifact; nunca calibrar no fold de teste.
- Congelar `InpAIScoreMin` no config após varredura em walk-forward.

### P2.1 — Fase 4 — leitura ao vivo da web

**Arquivos**
- criar `VisionMap/python/web_watcher.py`
- `zone_extractor.py`, `zone_sources.py`, `data-contracts.md:1-74`

**Fluxo**
```text
screenshot TradingView/Exness (1/min)
  → zone_extractor.py
  → gate REF ≥ 0.7 + passed=true
  → ZoneMap versionado por hash
  → /ai/score / EA
```
- Browser **somente lê**; nenhuma ordem é enviada por ele
  (`PLAN-MASTER.md:169-173`).
- Falha de web → último ZoneMap válido ou `grid_auto`; nunca mapa inválido.
- Mapa antigo (> 7 dias) ou `passed=false` é marcado `stale` no status.

**Aceite**
- ≥90% das zonas do mapa original extraídas em 10 capturas.
- 0 ordens originadas do browser; 100% dos erros degradam para fonte local.

---

## 4. Marcos e critérios de "pronto"

| Marco | Conteúdo | Gate de entrada no próximo |
|---|---|---|
| **M2.5 — Honestidade** | P0.1 + P0.2 | contratos verde, embargo verde, econ gate no model |
| **M3 — Demo** | P0.3 + P0.4 + P0.5 + P0.6 | 1 semana em demo, 0 erros não tratados, logs 100%, rollback testado |
| **M4 — Aprendizado fechado** | P1.1 + P1.2 + P1.3 | retreino semanal auditado, C ≥ B-heur em netR, calibração congelada |
| **M5 — Web** | P2.1 | watcher estável 1 semana sem ordens do browser |
| **M6 — Live** | capital real, pequeno | 2+ semanas demo estáveis, DD dentro do limite, humano aprova lotes |

---

## 5. Comandos de verificação

```powershell
# suíte VisionMap
.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests/ -q

# extrator / overlays (big view confirmado como perfeito)
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.zone_extractor "magic\mapa big view.png" --out $env:TEMP\zm_big.json
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.debug_diagonals "magic\mapa big view.png"

# modelo e retreino
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.model --no-perm
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.retrain --dry-run

# API (após P0.4)
.\PythonAI\.venv\Scripts\python.exe -m pytest PythonAI/tests/test_ai_route.py -q
```

---

## 6. Arquivos a criar/modificar (visão consolidada)

**Novos**
```text
VisionMap/python/schemas.py
VisionMap/python/tests/test_contracts.py
VisionMap/python/run_weekly_retrain.py
VisionMap/python/web_watcher.py
PythonAI/api/routes/ai.py
PythonAI/tests/test_ai_route.py
PythonAI/db/migrations/0002_zone_scores.sql
MQL5/AI/PythonBridgeAI.mqh
```

**Modificados**
```text
VisionMap/architecture/data-contracts.md
VisionMap/fase3-live-mt5.md
VisionMap/fase2-model.md
VisionMap/PLAN-MASTER.md
VisionMap/python/model.py
VisionMap/python/retrain.py
VisionMap/python/scoreboard.py
VisionMap/python/zone_walker.py
VisionMap/python/backtest_compare.py
PythonAI/api/app.py
PythonAI/api/context.py
MQL5/Config/RobotConfig.mqh
MQL5/Core/Types/Types.mqh
MQL5/Engines/RiskEngine.mqh
MQL5/Engines/TradeEngine.mqh
MQL5/Control/ControlChannel.mqh
MQL5/Quan5.mq5
MQL5/Quan6.mq5
PythonAI/api/events.py
```

---

## 7. Fora de escopo deste plano

- LLM/agente generativo "lendo" o gráfico — alucina e quebra o gate anti-alucinação
  (`PLAN-MASTER.md:187-192`).
- Retreino intradiário — começa semanal/batch.
- Ordem via browser — watcher é somente leitura.
- RL/autonomous agent — futuro v3.
- Aumento automático de lote/capital — sempre decisão humana.

---

## 8. Primeira ação recomendada

Fechar a validação da Fase 3 em demo: medir a latência do `/ai/score` em MT5,
rodar 1 semana sem erros com log completo de decisões e rollback testado, e
compilar Quan5/Quan6 no MetaEditor com 0 erros (o compilador não está instalado
neste ambiente).

Já implementados e verdes: P0.1 (contrato v2), P0.2 (embargo de 41 barras),
P0.3-P0.5 (scoreboard, rota, bridge), gate AI em todos os engines,
`InpAIFailMode` (D23), P1.1 (`run_weekly_retrain`), P1.2 (modo C) e
**P1.3 (calibração ECE/Platt-isotônica + sweep do InpAIScoreMin — 2026-12-17)**.
Não refazer.
