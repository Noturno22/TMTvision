# PLAN-MASTER — VisionMap

> Roadmap completo, ordem de execução, marcos e critérios de "pronto" por fase.
> Data de criação: 2026-12-16. Status: **Fases 0, 1 e 2 CONCLUÍDAS;
> Fase 3 IMPLEMENTADA (falta validação em demo)**.
> - Fase 1: dataset 12m OK + gate labels OK + critério §7 PASSOU
>   (B-heur R1 ≥ A) + auditoria 20/20 OK.
> - Fase 2: decisão B (REJECT vs NONE; BREAK fora do alvo), v2 **gate PASSOU**
>   (7 folds, margin min +15,1pp, F1(REJECT) 0,68 ±3,0pp), scoreboard e
>   re-treino implementados.
> - Fase 3: `POST /ai/score` + `CPythonBridgeAI` em Quan5/Quan6, gate AI em
>   todos os engines, log de score/latência, fail-mode `STUB|BLOCK` e rollback
>   por `InpAIEnabled`. Pendem: medição de latência em MT5, 1 semana demo e
>   compilação MetaEditor (não instalado neste ambiente).
> - Suíte `VisionMap/python/tests/`: **60 passed** (2026-12-17).
> Ver `Docs/status/HANDOFF-VISIONMAP-FASE1-2026-12-17.md`,
> `Docs/status/HANDOFF-VISIONMAP-FASE2-2026-12-17.md` e
> `Docs/status/BACKTEST-COMPARE-20261217.md`.**

## Visão de longo prazo

Transformar os mapas desenhados à mão (conhecimento humano) + histórico de preço
num sistema que:
1. **Veja** todas as zonas de um mapa (visão computacional)
2. **Aprenda** com o que o preço fez nas zonas no passado (ML supervisionado)
3. **Execute** no futuro com base nesse aprendizado (integração MT5)

## Ordem de execução

```
Fase 0 → Fase 1 → [checkpoint: dataset validado] → Fase 2 → [checkpoint: modelo walk-forward OK]
        → Fase 3 → [checkpoint: ao vivo em demo] → Fase 4 (opcional)
```

**Regra:** não avançar de fase sem passar no critério de "pronto" da fase anterior.

---

## Fase 0 — Extrator de zonas por visão

**Objetivo:** PNG → `ZoneMap` JSON validado (sem alucinação).

| Item | Detalhe |
|---|---|
| Código | `VisionMap/python/zone_extractor.py` (novo) + testes |
| Input | PNGs de `magic/`, `ChartScreenShot()` MT5, screenshot Playwright |
| Output | `ZoneMap` JSON (contrato em `architecture/data-contracts.md`) |
| Dependência | `pip install opencv-python` |
| Prazo estimado | 1-2 sessões |

**Critério de "pronto":**
- [x] Extrai os 26 `REF_LEVELS` de `test_gann_map.py:13-19` a partir de `magic/mapa até 21 dez.png` com erro < meia-step — **24/26 = 92,3%** (gate D10: ≥70%; os 2 faltantes não estão desenhados no mapa)
- [x] Detecta diagonais (fans X) com ângulo consistente, sem linhas fantasma — D=14, `discarded_candidates=0`
- [x] Detecta zonas rosadas (retângulos verticais) por cor — Z=6 (inclui a banda larga via exceção D11)
- [x] Testes pytest verdes (`VisionMap/python/tests/test_zone_extractor.py`) — **8 passed**
- [x] Nenhuma linha no output sem pixels correspondentes na imagem (gate) — `line_quality()` D12 + `support_px`

**Riscos:** OCR do eixo de preço impreciso → mitigar com calibração por known-price;
ângulos errados em imagens de baixa resolução → threshold adaptativo por ATR.

---

## Fase 1 — Walker + features (1º ENTREGÁVEL)

**Objetivo:** percorrer o histórico e gerar o dataset de treino.

| Item | Detalhe |
|---|---|
| Código | `VisionMap/python/zone_walker.py` (novo) + `feature_builder.py` |
| Input | OHLCV (MT5 via `api/mt5_client.py::copy_rates`) + `ZoneMap` |
| Output | Dataset CSV/parquet → `VisionMap/python/datasets/` + relatório de backtest |
| Dependência | já instalado (numpy, pandas) |
| Prazo estimado | 2-3 sessões |

**Contrato no-look-ahead (obrigatório):**
- Só usa barras fechadas; `gmap.last_pos == i` (padrão existente em `map.py:201` / `GannStrategyEngine.mqh`)
- Label de uma zona na barra `i` só olha barras `i+1..i+N` (N fixo, ex: 20 barras M15)

**Features por zona×barra** (lista completa em `fase1-walker-features.md`):
distância/ATR, nº de toques, recência, confluência, sessão, H1 bias, volume, ângulo próximo…

**Labels:** `REJECT` / `BREAK` / `NONE` (definição em `fase1-walker-features.md`)

**Critério de "pronto":**
- [x] Dataset gerado para ≥ 6 meses de M15 — **12 meses, 207.616 linhas**
  (`zone_dataset_20261217.csv`, 2025-12-15→2026-12-15)
- [x] Distribuição de labels razoável (nenhum label < 5% nem > 80%) —
  **REJECT 36,7% · BREAK 16,2% · NONE 47,1%** (N=40 + filtro 6·ATR, D7/D14)
- [x] Backtest comparativo: regras atuais (`reaction()` fixo) vs features → relatório
  — **§7 PASSOU** (`Docs/status/BACKTEST-COMPARE-20261217.md`): B-heurística R1
  (dist≤1·ATR, toque≤12 barras, + `reaction`) **PF 1,07 / +131,51R** ≥ A
  (PF 1,00 / −1,69R); B-teto +764R prova teto p/ Fase 2
- [x] Testes pytest: no look-ahead, labels corretos em casos sintéticos conhecidos
  — **35 passed**
- [x] Sample auditado manualmente: 20 zonas×barra conferidas à mão
  — **20/20 OK** (`VisionMap/python/audit_samples.py`, seed 20261217)

---

## Fase 2 — Modelo + validação

**Objetivo:** LightGBM que prevê `P(REJECT|NONE)` por zona (decisão B —
BREAK não é separável com as features atuais; ver handoff Fase 2).

| Item | Detalhe |
|---|---|
| Código | `VisionMap/python/model.py` (substitui stub `PythonAI/ml/setup_classifier.py`) |
| Input | Dataset da Fase 1 |
| Output | Modelo serializado + métricas walk-forward + rotina de re-treino |
| Dependência | `pip install lightgbm` |
| Prazo estimado | 2 sessões |

**Validação walk-forward (obrigatório):**
```
fold 1: treina meses 1-6, testa mês 7
fold 2: treina meses 1-7, testa mês 8
... nunca treinar com dados futuros do teste
```

**Critério de "pronto":**
- [x] Accuracy > baseline (maioria) em todos os folds com margem ≥ 10pp
  — **v2 PASS:** margin min +15,1pp (7 folds); `class_weight=None`.
  v1 3-classes reprovou (+3,0pp); tensão documentada em
  `Docs/status/HANDOFF-VISIONMAP-FASE2-2026-12-17.md`
- [x] Precision/recall por classe reportados (REJECT e NONE — BREAK fora do
  alvo por decisão B) — `artifacts/zone_model_v2.metrics.json` (7 folds);
  F1(REJECT) médio 0,680, desvio máx 3,0pp (≤5pp)
- [x] Feature importance estável entre folds (sem feature dominante artefactual)
  — **PASS:** max 39,8% (`bars_since_touch`, <40%) · `dist_atr` 32,3% (2º)
- [x] Scoreboard por zona funcionando — `VisionMap/python/scoreboard.py`:
  decisões append-only em `zone_decisions.csv` + agregado `zone_scores.json/.csv`
  (`test_scoreboard.py`, `test_scoreboard_contract.py`)
- [x] Script de re-treino: `python -m VisionMap.python.retrain`
  (promoção protegida, `--dry-run`, auditoria; `test_retrain.py`)
- [x] pytest de `model.py` (walkforward/embargo/no_shuffle/tiny/feature_order)
  — suíte `VisionMap/python/tests/`: **60 passed**

---

## Fase 3 — Integração ao vivo (MT5)

**Objetivo:** score do modelo entra no pipeline de decisão do EA.

| Item | Detalhe |
|---|---|
| Código | rota `POST /ai/score` (FastAPI) + `PythonBridgeAI` (MQL5) |
| Substitui | `MQL5/AI/AIDecisionStub.mqh` → bridge real |
| Plugar no | loop `Quan5.mq5:1170-1239` (hoje só `EntryStrategyEngine` consulta o AI) |
| Prazo estimado | 2-3 sessões |

**Fluxo:**
```
OnTick → nova M15 → ZoneMap atual + features → POST /ai/score
  → {score, approve, confidence} → IAIDecisionLayer → risk.Approve → ExecuteLeg
```

**Critério de "pronto":**
- [x] `/ai/score` implementado (`api/routes/ai.py`, cache do modelo, 503/422);
  `latency_ms` gravada no scoreboard (medição em demo pendente)
- [x] Stub substituído em Quan5/Quan6 por `CPythonBridgeAI` com
  `InpAIEnabled/InpAIEndpoint/InpAIScoreMin/InpAITimeoutMs/InpAIFailMode`
- [x] Gate AI no loop de candidatos (`Quan5.mq5:1225-1240`) para **todos**
  os engines, antes de `risk.Approve`; evento `EVENT_AI_GATE` no log
- [x] Log de input→score (`features_json`/hash + score + `latency_ms` + modelo)
  no scoreboard; `outcome`/`correct` preenchidos depois pelo walker
- [x] Fail-mode configurável (D20): `InpAIFailMode=STUB|BLOCK`; `BLOCK` barra
  entradas se API/modelo indisponível (usar em live)
- [ ] 1 semana em **demo** sem erros, circuit breakers ativos
- [x] Rollback implementado: `InpAIEnabled=false` → EA nasce com o gate off;
  virou flag de runtime (`aiEnabled`, semeado pelo input) — o toggle do
  dashboard liga/desliga a qualquer momento via `pauseAI`/`resumeAI`
  (validação em demo pendente)
- [ ] MetaEditor compila 0 erros (Quan5 e Quan6) — **não executado**:
  `metaeditor.exe` não existe neste ambiente

---

## Fase 4 — Leitura ao vivo da web (opcional)

**Objetivo:** ver mapas desenhados em TradingView/Exness em tempo real.

| Item | Detalhe |
|---|---|
| Código | `VisionMap/python/web_watcher.py` (Playwright) |
| Fluxo | screenshot periódico → Fase 0 → features → score → Fase 3 (EA executa) |
| Dependência | `pip install playwright` + `playwright install chromium` |
| Prazo estimado | 2 sessões |

**Critério de "pronto":**
- [ ] Screenshot periódico (ex: 1/min) de gráfico TradingView com mapa
- [ ] Extração de zonas do screenshot ≥ 90% das zonas do mapa original
- [ ] **Nunca** envia ordem via browser — só lê (decisão em `DECISIONS.md`)
- [ ] Falhas de web não derrubam o EA (fonte de score alternativa = ZoneMap local)

---

## Marcos globais

| Marco | Fases | Significado |
|---|---|---|
| **M1 — Dataset** | 0+1 | Pipeline de extração + walker validados |
| **M2 — Modelo** | 2 | LightGBM beat baseline walk-forward |
| **M3 — Demo** | 3 | EA usando score do modelo em demo |
| **M4 — Web** | 4 | Leitura de mapas da web ao vivo |
| **M5 — Live** | 3+ | Capital real (após 2+ semanas demo estável) |

## Fora de escopo (por enquanto)

- Modelo generativo/LLM para "ler" o gráfico (alucina — ver `DECISIONS.md`)
- Execução de ordens via browser (frágil, ToS — ver `DECISIONS.md`)
- Retreino automático intradiário (será batch, ex: semanal)
- RL / agentes autônomos (futuro v3 do roadmap geral)

## Perguntas abertas para quando iniciarmos

1. Timeframe do walker: M15 (padrão do Gann) ou multi-TF?
2. N do label (horizonte de barras para REJECT/BREAK): começar com 20?
3. Dataset: CSV ou parquet? (CSV já basta no início)
4. Zonas do mapa: usar só o ZoneMap extraído, ou grid automático do GannMap como fallback?
