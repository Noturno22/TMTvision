# HANDOFF — Paridade R1 (cadência + score + lookahead) — 2026-12-19 (sessão 3)

> Para continuar em outro chat: leia este arquivo + `AGENTS.md` +
> `Colaboradores/CEO/README.md`.
> Sessão 2 = ponte de score por arquivo (`HANDOFF-VALIDACAO-R1-20261218.md`).
> Esta sessão: **análise de paridade (passos 1–3 do usuário) — zero código
> alterado, zero commit**. Runs A/B e wiring KEEP **não rodaram**.
> `dica.txt` NÃO foi escrito (instrução do usuário no handoff da sessão 2
> continua valendo).

## 1. Contexto / o que o usuário pediu

O usuário apontou (1) que o BOOM EURUSDm nov/2026 perdeu (`STATUS-BACKTEST-EURUSDM-2026-12-16.md`:
10k→9.540,52, PF 0.17), (2) que a comparação "Python atraente × MT5" era
de coisas diferentes, e listou 4 passos: A/B BOOM justo · run com score
solto (`InpAIScoreMin=0.0`) · checar paridade de cadência sinal Python ×
servidor · wiring dos KEEP. Depois: "vamos resolver tudo isso".

## 2. Paridade de cadência — CONFIRMADA (o "60×" era artefato)

| | Python baseline (B-heur) | MT5 run (01–18 dez, log `20261218.log` + CSV `MT5Robot_2026-12-01-csv`) |
|---|---|---|
| Sinais R1 brutos | **591** (meta `BACKTEST-COMPARE-ZONEMAP`) | **593** = 505 AI REJECT + 5 APPROVE + 83 Gann-block |
| Janela real | **25 nov → 15 dez (20 dias)** — todos os 169 trades nas barras 32058–33335; os "17 meses" são só o dataset (zonemap_ref cobre só 25nov–20dez; nota "o mapa cobre só o fim da amostra" no relatório) | 17 dias; recorte 01–15 dez = **466 sinais** |
| Cadência | ≈ 29,6 sinais/dia | ≈ 33/dia (recorte) |

- Recorte apertado 01–15 dez, reexecutado offline nesta sessão: **500
  sinais (35,2/dia) vs 466 do MT5** → paridade OK.
- O "60×" comparava **trades executados** do Python (169, sem gate de
  score, 1 posição/time-stop) com **sinais brutos** do MT5. Comparação
  certa: 591↔593 sinais; 169 trades ↔ 3 trades (estes com filtros
  diferentes — ver §3).
- O "363" citado pelo usuário não bate com o log; números reais acima.
- Funil do run final (21:55–22:08): 593 sinais → 83 bloqueados pelo Gann
  (`Quan5.mq5:1293-1304`, `InpGannBlockIntoResistance=true` mesmo com
  GANN desligado) → 510 ao gate de score → 5 APPROVE → 3 ORDER_PLACED
  (+1 `Max open trades reached` + 1 **`Order FAILED: invalid stops`** em
  09/12 19:00, score 0.613) → 3 trades, todos perdedores.

## 3. Paridade do score — numérica EXATA; gate aponta para a ZONA ERRADA

Script (temp, não commitado): `C:\Users\Noturno\AppData\Local\Temp\opencode\parity_score_r1.py`
(+ dump `parity_score_r1.csv`). Usa `LiveFeatureService` + `score_one`
(mesmo modelo `zone_model_v2` do `/ai/score`) sobre `dataset/XAUUSD_M15.csv`
+ `zonemap_ref.json`, janela 25 nov–15 dez, `bar_time` = open da própria
barra (semântica do tester).

- **Numérico: paridade exata** — bar 09/12 23:30, zona H3: live log
  `score=0.648` = offline `0.6479517`. Modelo/features idênticos.
- **Wiring errado:** o EA aprova por `payload["approve"]` =
  `ScoreResponse.approve` = `decisions[0]` (`routes/ai.py:366,380`) — a
  **primeira zona da barra na ordem do mapa**, não a zona do sinal R1 (o
  EA manda `"zones":[]`, `PythonBridgeAI.mqh:302`). Pass@0.5 por zona:

  | zona usada no gate | pass@0.5 (654 sinais) | mediana |
  |---|---|---|
  | `decisions[0]` (EA atual) | **8/654 = 1,2%** ≈ live 5/510 = 1% ✓ | 0.139 |
  | **zona do sinal R1** | **654/654 = 100%** | 0.930 |
  | `global_approve` (qualquer) | 654/654 = 100% | 0.951 |

- **Conclusão:** os 99% de REJECT são **ruído de zona errada**. Com o
  gate na zona certa, o modelo v2 **aprova 100% dos setups R1** (touch +
  reação → p_reject alto) → **gate de score sobre a R1 é no-op hoje**.
  O "C-modelo 197/591 = 33%" do relatório é outra seleção (zona mais
  próxima, sem exigir toque/reação) — comparação também não era justa.
- Decisão de produto pendente (§6): manter como confidence bonus /
  retrain do modelo / remover gate da R1.

## 4. BUG novo encontrado — lookahead no TESTER (CORRIGIDO por opção B em 2026-12-19)

- **Prova:** em 09/12 23:30:10 (barra 23:30 ainda formando, fecha 23:45)
  o servidor logou `score=0.648` = p da barra 23:30 **completa**; a barra
  fechada 23:15 daria `0.456` (medido). O teste executou usando OHLC
  futuro de até 15 min.
- **Causa:** no tester a API (`Mt5BarsProvider`) busca histórico REAL do
  terminal (a barra "em formação" do sim já existe fechada) + cache TTL
  serve esse frame; `resolve_closed_index` (`live_features.py:63`,
  `searchsorted right - 1`) devolve a própria barra quando `bar_time`
  (open da barra em formação, `iTime(...,0)` via `MarketDataEngine.mqh:232`)
  existe no índice. `drop_forming_bar` usa relógio de parede → não remove
  nada no tester.
- **Vivo NÃO é afetado** (frame de lá tem a formação removida → resolve
  devolve a fechada anterior = comportamento causal correto).
- **Cadência NÃO é afetada** (o conjunto de sinais usa OHLC completo de
  qualquer forma — por isso a paridade do §2 bate); afeta **preço/timing
  de execução dos trades** (entra na abertura da barra sabendo o fecho).
- **Opções de fix (análise feita, NÃO decidida):**
  - **(A)** EA passa `bar_time = iTime(M15,1)` (última fechada) — corrige
    tester+vivo p/ `resolve` atual; testes do servidor não mudam; mexe em
    `MQL5/**` (snapshot `barTime`; checar usos de `m_cachedBar`/session).
  - **(B)** `resolve_closed_index` estrito (`open < bar_time`) — corrige
    tudo no servidor; **quebra** `test_live_features.py:227-228` e a
    semântica de `r1_signal(bar_time=index[-1])` em
    `test_signal_r1.py:213` (essas 2 chamadas tratam `bar_time` como
    "barra fechada"; contrato precisa ser escolhido e documentado).
  - **(C)** truncar o frame em barras fechadas em `bar_time` — mesmo
    conflito de semântica do (B).
- **RESOLUÇÃO (2026-12-19, decisão do usuário: manter B):** opção B
  aplicada no working tree — `resolve_closed_index` estrito
  (`searchsorted side="left" - 1`, `live_features.py:75`) + docstring,
  testes reajustados (`test_live_features.py`, `test_signal_r1.py`) e
  contrato de `bar_time` documentado em
  `VisionMap/architecture/data-contracts.md` §4. Corrige também o
  off-by-one da âncora do label em `resolve_outcomes.py`. Vivo inalterado
  (semântica já era causal lá).

## 5. Runs pendentes (não rodaram — como rodar)

Ambiente no fim da sessão: **API morta** (porta 8000 fechada), **MT5
fechado**, Agents Manager aberto (fechar antes — usuário, ver §8 da
sessão 2), `activeSource: "tester"`, INI existe em
`$env:TEMP\opencode\score_bridge_tester.ini` (UTF-16 LE; recriar do zero
se sumir — ver §4 do `HANDOFF-VALIDACAO-R1-20261218.md`).

- **Run A — R1 crua:** mesmo INI + `InpAIScoreMin=0.0` (o default é 0.5;
  `InpAIEnabled=true`, `InpStrategyMode=7`, `Model=1`, XAUUSDm,
  01–18 dez). API em cima com `activeSource: tester`. ~13 min. Lê o
  funil no `Agent-127.0.0.1-3000\logs\*.log` + `MT5Robot_*-csv`
  (esperado: conversão ~nível do Python ≈ 29% dos sinais sem score gate;
  aí comparar PF/trades com baseline 169/1.21).
- **Run B — A/B BOOM:** `InpStrategyMode=2` (BOOM), mesma janela/símbolo,
  `InpAIEnabled=false` (referência BOOM nunca teve gate de score), demais
  defaults como o run EURUSDm (confluence + structure + split). ~13 min.
- Ordem sugerida: consertar lookahead (§6.1) **antes** dos runs, senão os
  trades têm execução com lookahead e a comparação com o Python fica
  favorável ao MT5.

## 6. Próximos passos (ordem)

1. ~~Decidir/aplicar fix do lookahead (§4)~~ — **FEITO (opção B, 2026-12-19)**;
2. **Run A** (`InpAIScoreMin=0.0`) e **Run B** (BOOM) — §5; anunciar
   teste >10 min em `dica.txt` **se** a instrução "não gravar mais nada"
   tiver sido revogada pelo usuário (perguntar).
3. **Gate de score na R1 (§3)** — decisão de produto → entrada nova em
   `VisionMap/DECISIONS.md` (**reler o FIM antes**: outra sessão deixou
   D30/D31 no working tree; próximo livre pode ser D32+).
4. **Wiring dos KEEP** (`ma_cross ∧ ltf`) na R1 — sweep conjunto, ainda
   não começou (`HEUR-GATES` §próxima ação).
5. **Pendências da sessão 2** (continuam): 4 testes do cache
   (`HANDOFF-VALIDACAO-R1-20261218.md` §6) + 3 commits separados (§7
   do mesmo) — nada disso foi commitado até aqui.
6. **Fase C parte 2 / payoff Fase 5** — outra linha da stream
   (`Colaboradores/CEO/README.md`); walker da Fase 5 **terminou**
   (19/12 01:00): `VisionMap/python/datasets/fase5/zone_dataset_20261219.csv`
   (114 MB) — checar se o processo seguinte (merge/retrain) rodou ou
   precisa ser retomado.

## 7. Status git

**Nada commitado nesta sessão.** Working tree = estado da sessão 2
(`PythonBridgeAI.mqh`, `PythonAI/api/app.py`+`score_bridge.py`+testes,
`VisionMap/python/live_features.py`, handoff 20261218, `zone_decisions.csv`
+2867) **+** sujo de outras sessões (`VisionMap/DECISIONS.md` D30/D31,
`auto_zonemap.py`, `magic/*.png|jpeg`, `dica.txt`) — não tocar, não
"limpar". Commits só com pedido do usuário (§3.7).

## 10. Sessão 14:20 (salva para «minha vez») — lentidão corrigida, A/B pendente

**Diagnóstico (concluído).** O run GUI das 12:45 rodou em `XAUUSDc` (não
`XAUUSDm`) e travou: `Agent-127.0.0.1-3000\logs\20261219.log` registra
`tester forced to stop`, `infinite Sleep loop detected while testing in
'Quan5.mq5' (1,1)` e **0 linhas `[AI]`**. A ponte por arquivo respondeu, mas
em ~10 s: `quan5_score_res.json` com `latency_ms=10028.105`, 9 zonas
`H11`–`H19`, incrementos ~20.8/827.6/1790.8/2533.7/3109.1/... ms.
Causa: `PythonAI/api/routes/ai.py::_score_row` chama
`scoreboard.append_decision` **por zona**; `VisionMap/python/scoreboard.py::
ensure_columns()` lia o CSV inteiro antes de cada append. Medido no venv:
CSV 13,3 MB / 15.789 linhas → `ensure_columns: 951.0 ms`,
`full read: 770.9 ms`. 9 × 951 ms ≈ 8,5 s por request.

**Fix aplicado (medido).** `ensure_columns` passou a ler **só o header**
quando ele já é `DECISION_FIELDS`, mantendo a migração atômica de header
antigo (`tmp` + `os.replace`). Novo benchmark: **0,39 ms**. Teste de
regressão `test_ensure_columns_reads_only_header_when_current` em
`VisionMap/python/tests/test_scoreboard_contract.py` (monkeypatch em
`csv.reader` conta 1 linha consumida). Suíte:
`.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q`
→ **252 passed in 26.78s**. API reiniciada; log
`api_fix.err.log`: `Started server process [13440]`,
`Application startup complete`, porta 8000 listening.

**Ambiente agora:** API ON (`activeSource=tester`, PID 13440, `$env:TEMP\
opencode\api_fix.out.log|err.log`); nenhum `terminal64`/`metatester64` aberto.

**Bloqueio de execução:** CLI `/config:` deste build Exness **não inicia o
tester** — testado INI UTF-16 LE com BOM (absoluto, relativo, aspas),
caminho ASCII sem BOM, `/portable` e `metatester64.exe`. O terminal abre a
conta real e encerra sem gravar no Agent. Documentado em `dica.txt`.
Run A/B só pela GUI do usuário.

**Próximo passo (retomar exatamente aqui):**
1. GUI: Run A = `InpStrategyMode=7`, `InpAIEnabled=true`,
   `InpAIScoreMin=0.0`; Run B = `InpStrategyMode=2`,
   `InpAIEnabled=false`; XAUUSDm M15, Model=1 (1-min OHLC), 01→18/dez,
   sem visual. INIs prontos em `$env:TEMP\opencode\runA_score0.ini` e
   `runB_boom.ini`.
2. Conferir no Agent log que agora há linhas `[AI]` e latência ~centenas de
   ms (não 10 s), e que o símbolo é XAUUSDm.
3. Comparar funil/PF/trades dos CSVs `MT5Robot_2026-12-01-csv*` com
   `BACKTEST-COMPARE-REFONLY-20261219.md`.
4. Decisão do gate de score → `VisionMap/DECISIONS.md` (**reler FIM antes**:
   D30/D31 sujos de outra sessão; próximo livre pode ser D32+). Depois
   wiring/sweep conjunto `ma_cross ∧ ltf`.

**Ressalvas abertas:** (a) lookahead do tester (§4) **corrigido por B**
(em 2026-12-19, decisão do usuário — commits da Fase 1 do
`PLANO-VISIONMAP-TUDO-20261219.md`); (b) decisões do tester antigas
(sem proveniência) estão em `zone_decisions.csv` — mitigado pelo
backfill `source="tester"` (§12) e roteamento por proveniência (§11); (c) `WinError 5`
intermitente no `os.replace` do resolver (`[resolve] failed ... .tmp ->
... .csv`), ocorreu 1× hoje, não corrigido; (d) nada commitado — meus
arquivos sujos: `scoreboard.py`, `test_scoreboard_contract.py`, `dica.txt`,
`Colaboradores/CEO/README.md`, este handoff. Intacto o sujo das outras
sessões.

## 11. Proveniência de decisões (decisão do usuário: "profissional e escalável")

**Problema.** `routes/ai.py::_score_row` gravava **todas** as decisões em
`zone_decisions.csv`, inclusive as do tester (lookahead §4). Esse CSV alimenta
scoreboard, guard de drift e retrain — o tester poluía o loop de ensino.
Além disso, fazia 9 `append_decision` por request, cada um com `ensure_columns`
(já corrigido em §10 para ler só o header).

**Alternativas:** (1) `if` pontual suprimindo tester — simples, mas perde
auditoria; (2) campo `source` + filtro em cada um dos 4 leitores — arriscado
esquecer um; **(3) rotear por proveniência para CSV separado + escrita em
lote — escolhida**: loop de ensino imune por construção, auditoria mantida,
um único ponto de decisão, O(1) por request.

**Mudanças (código, sem commit):**
- `VisionMap/python/schemas.py`: `ScoreRequest.source: str = "live"`.
- `PythonAI/api/score_bridge.py`: `poll_once(files_dir, source=None)` injeta
  `source="tester"` quando o `activeSource` do ctx é tester (`terminal`→`live`).
- `PythonAI/api/app.py`: passa `ctx.cfg["activeSource"]` ao poll.
- `PythonAI/api/routes/ai.py`: `_score_row` acumula a linha em `log_rows`;
  `_flush_decisions` faz **uma** escrita por request no destino da
  proveniência (`decisions_path_for`).
- `VisionMap/python/scoreboard.py`: `DECISION_FIELDS` ganha `source`;
  `decisions_path_for(source, base)` → `zone_decisions_tester.csv` para tester,
  base para live/legacy; `append_decisions(rows)` (1 `ensure_columns` +
  1 `open` para N linhas); `append_decision` delega ao batch.
- Testes: `test_decisions_path_for_routes_tester_separately`,
  `test_append_decisions_batches_single_ensure`, `test_decisions_include_source`
  (VisionMap); `test_poll_injects_tester_provenance`,
  `test_poll_maps_terminal_to_live_provenance` (PythonAI);
  `test_score_routes_tester_decisions_to_separate_csv` (rota /ai/score).

**Verificação:** `pytest VisionMap/python/tests -q` → **258 passed**;
`pytest PythonAI/tests -q` → **203 passed**. API reiniciada (PID 18076),
`/ai/guard` 200 OK. Header real migrado com sucesso inclui `source`:
`...,timeframe,source,zone_id,...` (17.545 linhas).

**Bloqueio novo descoberto (para decisão antes dos runs A/B):**
`GET /ai/guard` → `blocked=True, reasons=["ai_drift"]`,
`hit_rate=0.14`, `floor=0.7363`, `rows=17545`, `eligible=1849`,
`overdue=39`, `resolved=1810`. Isto é pré-existente (não causado por §11):
a taxa online de `correct` nos últimos 100 resolvidos está muito abaixo da
acurácia offline do modelo, então o guard pausa/blocka a IA. Antes de rodar
Run A/B é preciso decidir: (a) aceitar guard bloqueado e testar só o gate
desligado/BOOM; (b) investigar rótulo `correct` vs acurácia offline;
(c) recalibrar `DRIFT_MIN_OUTCOMES`/floor com aprovação. Não mexer no guard
sem análise documentada (§4.1).

## 12. Diagnóstico do `ai_drift` (usuário escolheu "investigar o rótulo")

**Não é drift do modelo — é o guard medindo a grandeza errada.**

`guard_status` (`routes/ai.py`) calcula
`hit_rate = correct dos últimos 100 resolvidos` e compara com
`floor = meta.metrics.accuracy = 0.7363`. Ocorre que:

- `action` é a decisão **pós-gate**: `approve = p_reject >= request.min_score`.
  No Run A (que vamos testar) `min_score=0.0` ⇒ `action="REJECT"` **sempre**.
- Janela de 100 resolvidos (bar_time 16→17/dez, todas `XAUUSDc`,
  `source=""` pré-proveniência): `action` = 100% REJECT, embora
  `p_reject` mediano = 0,363 e **59/100 < 0,5**.
- `correct = (action==REJECT ∧ label==REJECT) ∨ (action==NONE ∧ label≠REJECT)`
  (`resolve_outcomes.py:211`) ⇒ só 14/100 = 0,14.
- Usando a **predição crua do modelo** (`p_reject >= 0,5`, mesma regra de
  `score_one.py:56` e de `sklearn.predict` no treino) ⇒ 71/100 = 0,71,
  perto do floor 0,7363.

**Segundo problema:** 1768/1810 resolvidos são `XAUUSDc` do tester
(lookahead §4), `source=""` porque foram escritos antes da proveniência §11;
apenas 42 são `XAUUSDm` (action/raw = 0,81). O floor 0,7363 vem de
walk-forward em XAUUSDm — comparar XAUUSDc de tester com esse floor é
comparar grandezas diferentes.

**Correção aplicada e verificada (sem mudar floor/threshold):**
- `routes/ai.py`: `MODEL_THRESHOLD = 0.5`; `_model_correct(row)` usa
  `pred_reject >= 0.5` (misma regra de `score_one.py:56`/sklearn).
  `guard_status` filtra `source="tester"` para `eligible`/`resolved`/
  `overdue`/`hit_rate` e expõe `learning_rows`/`tester_rows` no payload.
- `scoreboard.py`: `backfill_source(path, symbol, source)` — idempotente,
  atômica, reutilizável. Aplicada uma vez ao CSV real:
  **1807 linhas** `source="" ∧ XAUUSDc` → `source="tester"`.
- Testes: `test_guard_uses_raw_prediction_not_post_gate_action`,
  `test_guard_excludes_tester_rows`, `test_backfill_source_is_idempotent`;
  testes antigos de drift ajustados para `pred_reject` coerente.
- Suítes: **VisionMap 261 passed**, **PythonAI 203 passed**.
- API reiniciada (PID 15228). `GET /ai/guard`:
  `blocked=False`, `reasons=[]`, `rows=17545`, `learning_rows=15738`,
  `tester_rows=1807`, `resolved=42`, `hit_rate=0.8095 > floor=0.7363`.
- Ambiente: nenhum terminal MT5 aberto. Run A/B livres para a GUI.

**Critério de aceite para a correção (sem mudar threshold/floor):**
1. `guard_status` deve usar `p_reject >= 0,5` para `hit_rate` (predição do
   modelo), não `action` (gate).
2. `guard_status` deve ignorar linhas `source="tester"` no cálculo de drift.
3. Backfill único das linhas legacy `source="" ∧ symbol="XAUUSDc"` para
   `source="tester"` (auditoria preservada, CSV reescrito atomicamente).
4. Testes: positivo (com `min_score=0` e predições fracas o guard NÃO
   bloqueia), negativo (predições realmente erradas com `source="live"`
   continuam bloqueando), exclusão tester, backfill idempotente.
5. Suítes verdes + `/ai/guard` com `blocked=false` antes de rodar A/B.

**Alternativas rejeitadas:** rebaixar floor (mascara o erro de medição);
aceitar guard bloqueado (inviabiliza testar o score gate).

## 13. Sizing/stops em XAUUSDc e toggle VISIONMAP (2026-12-19)

**Runs do usuário (Agent-3000, 2026-12-19):** todos em XAUUSDc,M15,
`InpStrategyMode=7`, `InpAIEnabled=true`, `InpAIScoreMin=0.0` — portanto o
gate de score **não** foi testado (aprovou scores 0,072–0,374).
- 14:28 (01→17/dez): `+7.142.792,99 pips`, lotes até `200.0`, breakers
  diário/semanal/equity dispararam.
- 15:56 (3 repetições, 01→02/dez): `-59.553,12`, stop out em 6% do
  intervalo, lotes `9,68 → 62,2`, DD de 272–786%.
- 15:57→16:00 (02/nov→18/dez): 102.925 ticks, 1.719 barras, 3m44s,
  3 `[AI] APPROVE`, 2 `Invalid stops`, 1 execução de `10,98` lotes,
  stop out em 53%, `-10.741,22`.
- Ponte IA confirmada: `latency_ms=87,684` (era `10.028`) e HTTP 200 com
  decisões por zona e `source` correto.

**Causa raiz:** `RiskEngine` derivava o valor do stop de
`SYMBOL_TRADE_TICK_VALUE / SYMBOL_TRADE_TICK_SIZE`, que em XAUUSDc (conta
cent/Exness) subestima ~100× o valor real por lote. SL/TP também não eram
normalizados para `SYMBOL_TRADE_STOPS_LEVEL`/`FREEZE_LEVEL`.

**Correção aplicada:**
- `MQL5/Engines/RiskEngine.mqh`: `CashRiskForMove()` via `OrderCalcProfit()`
  (volume 1.0 e volume mínimo) — o próprio MT5 calcula o cash na moeda da
  conta; `CalculateLotSize(stopLossDist, otype)` arredonda para baixo no
  lot step (4 casas) e mantém min/max. `Approve()` usa `legRisk` do volume
  mínimo e o mesmo `otype` no `OrderCalcMargin()`.
- `MQL5/Engines/TradeEngine.mqh`: `NormalizeStops()` ajusta SL/TP ao
  stop/freeze level (bid para BUY, ask para SELL, 1 point extra) e é
  reaplicada após o snap do Gann em `ExecuteLeg()`.
- `MQL5/Quan5.mq5`: `NormalizeStops()` chamada antes de `g_risk.Approve()`
  para o risco precificar a distância realmente enviada.
- `Dashboard/src/screens/StrategyScreen.tsx`: o switch **Rodar** do card
  VISIONMAP agora usa `setFlag('runVisionMap')` + **Aplicar**, igual às
  outras estratégias; **Gate IA** virou switch separado (pause/resume-ai).

**Validação:** `build-ea.ps1` → 0 errors/0 warnings (ex5
`3B00470CFD27BA31`, copiado para `Experts\Quan5`); `npm run build` OK;
`npm run lint` sem erros (avisos pre-existentes); suítes **VisionMap 261**
e **PythonAI 203 passed**. Nada commitado.

**Alternativas rejeitadas:** `SYMBOL_TRADE_TICK_VALUE_PROFIT` (pode divergir
por corretora); contract size hardcoded; rebaixar o toggle para `aiPaused`.

**Próximo:** rodar tester com o ex5 novo e conferir lotes coerentes com
1,5% do saldo, DD plausível e zero `Invalid stops`; só então decidir o gate
de score em `DECISIONS.md` (reler o FIM, próximo `D32+`) e seguir com
wiring/sweep `ma_cross ∧ ltf`.
