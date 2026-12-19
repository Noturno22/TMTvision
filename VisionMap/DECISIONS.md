# DECISIONS â€” Log de decisÃµes arquiteturais (VisionMap)

> Toda decisÃ£o tomada com data, racional e alternativas rejeitadas.
> Para revisitar por quÃª fizemos assim â€” nÃ£o reabrir sem novo argumento.

---

## D1 â€” VisÃ£o clÃ¡ssica determinÃ­stica (nÃ£o generativa) para extrair linhas

**Data:** 2026-12-16 Â· **Status:** decidido

**DecisÃ£o:** usar OpenCV **HoughLinesP / LSD** (Line Segment Detector) para detectar
linhas em PNGs. Nunca modelo generativo (LLM/vision-transformer pedindo "onde estÃ£o as linhas").

**Racional:**
- Modelos generativos **alucinam coordenadas** â€” inventam linhas onde nÃ£o hÃ¡ pixels
- Hough/LSD detecta gradientes que **realmente existem** na imagem: ou estÃ¡ nos pixels, ou nÃ£o estÃ¡
- Resultado reproduzÃ­vel e testÃ¡vel (pytest com imagens sintÃ©ticas)

**Alternativas rejeitadas:**
- âŒ LLM/vision (GPT-4V etc.) "aponte as linhas" â†’ alucinaÃ§Ã£o, nÃ£o auditÃ¡vel
- âŒ YOLO treinado em anotaÃ§Ãµes â†’ possÃ­vel, mas exige dataset anotado caro; desnecessÃ¡rio
  para mapas com linhas pretas nÃ­tidas sobre fundo claro (nosso caso)
- ðŸ”„ YOLO fica como *possÃ­vel evoluÃ§Ã£o* se os mapas tiverem estilo heterogÃªneo

**ConsequÃªncia:** `zone_extractor.py` usa cv2 apenas; sem torch/tensorflow.

---

## D2 â€” Gate anti-alucinaÃ§Ã£o com REF_LEVELS

**Data:** 2026-12-16 Â· **Status:** decidido

**DecisÃ£o:** toda linha extraÃ­da precisa passar por validaÃ§Ã£o antes de virar `ZoneMap`:
1. Linha precisa ter â‰¥ N pixels de suporte na imagem
2. Ã‚ngulo consistente (diagonais do fan devem ser razÃµes 4x1/2x1/1x2/1x4 ou prÃ³ximas)
3. Horizontais devem bater com `REF_LEVELS` (26 nÃ­veis transcritos Ã  mÃ£o em
   `PythonAI/tests/test_gann_map.py:13-19`) dentro de meia-step
4. Sem match â†’ linha Ã© **descartada** (melhor perder linha do que inventar zona)

**Racional:** os REF_LEVELS sÃ£o ground truth humano jÃ¡ existente no repo â€”
economiza criaÃ§Ã£o de dataset de anotaÃ§Ã£o.

**Alternativas rejeitadas:**
- âŒ Confiar 100% na saÃ­da do detector â†’ aceita linhas fantasma
- âŒ RevisÃ£o humana linha-a-linha toda vez â†’ nÃ£o escala (a gate automatiza; humana fica sÃ³ na 1Âª ingestÃ£o de mapa novo)

---

## D3 â€” Ver na web / agir no MT5

**Data:** 2026-12-16 Â· **Status:** decidido (user confirmou)

**DecisÃ£o:** o agente pode **ler** grÃ¡ficos de TradingView / Exness web (Playwright screenshot),
mas **ordens sempre saem pelo EA Quan5 no MT5** (`ExecuteLeg`, risk, circuit breakers).

**Racional:**
- ExecuÃ§Ã£o via automaÃ§Ã£o de browser: frÃ¡gil (UI muda), sem gestÃ£o de risco, possÃ­vel violaÃ§Ã£o de ToS
- EA jÃ¡ tem: `risk.Approve`, circuit breakers, lot sizing, trailing, logging, scoreboard
- SeparaÃ§Ã£o limpa: *visÃ£o/alimento* (web) Ã— *execuÃ§Ã£o* (MT5)

**Alternativas rejeitadas:**
- âŒ Ordem via UI do terminal web â†’ frÃ¡gil + sem guards de risco
- âŒ Fechar tudo e operar sÃ³ via web â†’ perde todo o stack de risco existente

**ConsequÃªncia:** Fase 4 Ã© somente *leitura*; nunca `click()` em botÃ£o de ordem.

---

## D4 â€” Walker + features como 1Âº entregÃ¡vel

**Data:** 2026-12-16 Â· **Status:** decidido (user escolheu)

**DecisÃ£o:** ordem = Fase 0 (extrator) â†’ Fase 1 (walker+dataset) â†’ Fase 2 (modelo) â†’ Fase 3 (vivo).

**Racional:**
- Sem dataset validado, nÃ£o hÃ¡ como saber se o modelo aprende (evita "modelo no escuro")
- Walker exercita o contrato no-look-ahead cedo (risco tÃ©cnico maior)
- EntregÃ¡vel tangÃ­vel: relatÃ³rio de backtest comparativo regras-fixas vs features

**Alternativas rejeitadas:**
- âŒ Modelo primeiro â†’ sem dados, sem baseline, sem como validar
- âŒ IntegraÃ§Ã£o vivo primeiro â†’ plugar score sem validaÃ§Ã£o = risco em conta real

---

## D5 â€” Python = fonte de verdade, MQL5 = port (convenÃ§Ã£o do repo)

**Data:** 2026-12-16 Â· **Status:** herdados do projeto (nÃ£o Ã© decisÃ£o nova)

**DecisÃ£o:** todo algoritmo do VisionMap nasce testÃ¡vel em Python
(`VisionMap/python/`), MQL5 sÃ³ recebe contratos prontos (JSON/score).
Segue `MT5_Robot_Architecture.md` e o padrÃ£o boom/gann/aurum jÃ¡ existente.

**ConsequÃªncia:** nada de lÃ³gica de ML em MQL5; EA sÃ³ consome `/ai/score`.

---

## D6 â€” Zonas: ZoneMap extraÃ­do Ã© fonte primÃ¡ria; grid automÃ¡tico Ã© fallback

**Data:** 2026-12-16 Â· **Status:** default (revisar na Fase 1)

**DecisÃ£o:** quando houver ZoneMap (extraÃ­do do mapa humano), ele manda.
Sem ZoneMap, o grid automÃ¡tico do `GannMap.mqh` (25H+10D) continua funcionando
como hoje â€” degradaÃ§Ã£o graciosa, nÃ£o quebra.

**Pergunta aberta (ver `PLAN-MASTER.md`):** na Fase 1, decidir se o walker
treina com ZoneMap, grid automÃ¡tico, ou ambos como features distintas.

**ResoluÃ§Ã£o (2026-12-17):** **ambos entram**, com coluna `source`
(`zonemap`/`grid_auto`) no dataset. Manifest grava `source_counts`
(no perÃ­odo de 12m: grid_auto=7.875, zonemap=507 linhas). A coluna Ã©
feature categÃ³rica para a Fase 2 â€” permite ao modelo aprender se confia
mais em zona extraÃ­da ou grid.

---

## D7 â€” Labels REJECT/BREAK/NONE, horizonte N barras

**Data:** 2026-12-16 Â· **Status:** default N=20 (revisar na Fase 1)

**DecisÃ£o:** classificar desfecho de cada zonaÃ—barra em:
- `REJECT`: preÃ§o tocou a zona e voltou â‰¥ X*ATR na direÃ§Ã£o oposta em â‰¤ N barras
- `BREAK`: preÃ§o atravessou a zona e fechou do outro lado â‰¥ Y*ATR em â‰¤ N barras
- `NONE`: nada disso em N barras

**Default:** N=20 barras M15 (~5h), X=0.5, Y=0.5 (ajustar conforme distribuiÃ§Ã£o de labels â€” critÃ©rio da Fase 1: nenhum label <5% nem >80%).

**ResoluÃ§Ã£o (2026-12-17):** N=20 deu NONE=88,9% (falha do gate). Sondagens
mostraram que a cauda longa (BREAK/REJECT distantes) nÃ£o cabia em 20 barras.
Ajuste: **`N_LABEL_BARS = 40`** (10h) + filtro de acionabilidade
`MAX_DIST_ATR = 6.0` (D14) â†’ **REJECT 36,7% Â· BREAK 16,2% Â· NONE 47,1%**
(tudo entre 5â€“80%, gate passou). Thresholds X=Y=0,5 mantidos.

---

## D8 â€” InstalaÃ§Ãµes mÃ­nimas por fase (nada antes de precisar)

**Data:** 2026-12-16 Â· **Status:** decidido

**DecisÃ£o:**
- Fase 0: `pip install opencv-python` (Ãºnico)
- Fase 2: `pip install lightgbm`
- Fase 4: `pip install playwright` + `playwright install chromium`
- Tesseract (`winget`): **opcional, adiar** â€” MT5 dÃ¡ preÃ§oâ†”pixel; REF_LEVELS jÃ¡ transcritos

**Racional:** venv jÃ¡ tem numpy/pandas/pytest/fastapi â€” Fase 1 e Fase 3 sem instalar nada.

---

## D9 â€” Gate de "origem em canto" descartado para diagonais

**Data:** 2026-12-16 Â· **Status:** decidido

**DecisÃ£o:** nÃ£o exigir que diagonais nasÃ§am de um canto do grÃ¡fico. O mapa real
tem **lattice de X** (linhas cruzando o chart inteiro), nÃ£o sÃ³ fans saindo de cantos.
MantÃªm-se os gates: `support_px â‰¥ 30%` da diagonal esperada + razÃ£o Gann (Â±20%);
`anchor_point` Ã© gravado no JSON mas **nÃ£o** descarta linha.

**Racional:** o gate de canto mataria as linhas do lattice â€” metade do conteÃºdo
do mapa de referÃªncia.

**Alternativas rejeitadas:**
- âŒ Exigir origem em canto (spec original Â§6) â†’ perde o X lattice
- âŒ Zerar o gate de suporte tambÃ©m â†’ volta a aceitar linhas curtas/ruÃ­do

---

## D10 â€” Gate REF por taxa, nÃ£o por igualdade das 26

**Data:** 2026-12-16 Â· **Status:** decidido

**DecisÃ£o:** validaÃ§Ã£o usa `match_rate â‰¥ 0.7` (`ExtractConfig.ref_match_rate`);
na prÃ¡tica o mapa de referÃªncia dÃ¡ **24/26 = 92,3%**.

**Racional:** as 26 caixas do eixo **nÃ£o** sÃ£o os 26 `REF_LEVELS` â€” o mapa desenha
nÃ­veis extras (`3835.315, 3694.852, 3569.158`) e omite `3580.000, 3560.000,
3440.000`. Exigir igualdade exiva falharia sempre; taxa com tolerÃ¢ncia de meia-step
por nÃ­vel Ã© a comparaÃ§Ã£o correta.

**Alternativas rejeitadas:**
- âŒ `matched == 26` â†’ impossÃ­vel por construÃ§Ã£o (caixas â‰  REF_LEVELS)
- âŒ Sem gate de REF â†’ volta a aceitar qualquer linha (anti-alucinaÃ§Ã£o D2 some)

---

## D11 â€” ExceÃ§Ã£o para zona larga (banda que atravessa o chart)

**Data:** 2026-12-16 Â· **Status:** decidido

**DecisÃ£o:** zona Ã© aceita se `largura â‰¤ 10%` do chart **ou** ( `largura â‰¤ 20%`
**e** `altura â‰¥ 80%` ). A banda 1056â€“1204 tem 148px = **11,9%** de largura e
atravessa o chart inteiro.

**Racional:** sem a exceÃ§Ã£o, o gate `largura < 10%` rejeita a **zona mais
importante** do mapa de referÃªncia (a faixa de acumulaÃ§Ã£o Ã  direita).

**Alternativas rejeitadas:**
- âŒ Aumentar o limite global para 20% â†’ passa a aceitar manchas grandes (ruÃ­do)
- âŒ Excluir a exceÃ§Ã£o e perder a banda â†’ Z5 nÃ£o entra no ZoneMap

---

## D12 â€” `line_quality()` como gate de diagonal (fundo aberto Ã— traÃ§ado)

**Data:** 2026-12-16 Â· **Status:** decidido

**DecisÃ£o:** diagonal sÃ³ entra se `drawn_frac â‰¥ 0.6` **e** `open_frac â‰¥ 0.3`,
medidos em 60 pontos amostrados ao longo da linha: fundo = vizinhanÃ§a
perpendicular Â±4..Â±8 com `mean > 170`; traÃ§ado = min(linha, Â±1px) `< 150`.

**Racional:** substitui o gate de canto (D9) medindo a pergunta certa â€” *a linha
realmente estÃ¡ desenhada?* â€” em vez de *de onde ela nasce?*. Detecta linhas
presentes sÃ³ no Hough (artefato) sem depender da geometria do fan.

**Alternativas rejeitadas:**
- âŒ SÃ³ `support_px` â†’ Hough devolve segmentos longos em zonas escuras
- âŒ Gate de canto (D9) â†’ incompatÃ­vel com o lattice do mapa real

---

## D13 â€” ConvenÃ§Ãµes de features congeladas na Fase 1

**Data:** 2026-12-17 Â· **Status:** decidido

**DecisÃ£o:** convenÃ§Ãµes fixas p/ todo o pipeline (walker â†’ dataset â†’ backtest):
- **Signo de `dist_atr`:** `(price âˆ’ zone) / atr14` â†’ zona **acima** do preÃ§o
  â‡’ `dist_atr < 0`. (A spec Â§9 tem uma linha invertida em relaÃ§Ã£o Ã  fÃ³rmula
  Â§4.1 â€” implementaÃ§Ã£o segue a Â§4. `test_features.py` congela o sinal.)
- **`h1_bias`**: `sma21` vs `sma210` no H1, dead-zones idÃªnticas Ã s atuais
  (|d|<0,10Â·ATR ou |closeâˆ’sma21|<0,05Â·ATR ou ATRâ‰¤0 â†’ `neutral`).
- **`atr14`**: EWM alpha=1/14, min_periods=14 (mesma de `market_data.atr`).

**Racional:** congelar semÃ¢ntica antes do modelo (Fase 2) para features
nÃ£o mudarem de sinal entre dataset e produÃ§Ã£o.

---

## D14 â€” Filtro de acionabilidade: sÃ³ zonas â‰¤ 6Â·ATR do preÃ§o

**Data:** 2026-12-17 Â· **Status:** decidido

**DecisÃ£o:** `zone_walker.MAX_DIST_ATR = 6.0` â€” zona sÃ³ vira linha do dataset
se `|price âˆ’ zone| â‰¤ 6Â·ATR14` naquele passo.

**Racional:** o preÃ§o nunca alcanÃ§a zona 20+Â·ATR em 40 barras; essas linhas
viram `NONE` trivial e inflavam a classe (gate de labels falhava). Filtro Ã©
causal (usa sÃ³ o estado atual, sem look-ahead).

**Alternativas rejeitadas:**
- âŒ SÃ³ aumentar N (labels) â†’ NONE segue dominando, dataset inÃºtil
- âŒ Aumentar tolerÃ¢ncia X/Y â†’ muda o significado do label, nÃ£o ataca a causa

---

## D15 â€” AutocontenÃ§Ã£o total do VisionMap (nenhum import de estratÃ©gia antiga)

**Data:** 2026-12-17 Â· **Status:** decidido (user: "nÃ£o quero nenhum
envolvimento com estratÃ©gia antiga")

**DecisÃ£o:** `VisionMap/python/` nÃ£o importa `strategies.*`, `backtesting.*`
nem `tests.test_gann_map`. Tudo vendiado:
- `market_data.py`: `atr`, `ema`, `bias_direction` (rÃ©plica SMA21/210),
  `load_mt5_csv`
- `ref_levels.py`: os 26 REF_LEVELS (cÃ³pia do ground truth da Fase 0)
- `backtest_compare._reaction()`: regra `reaction()` embutida (8 linhas)
- `GannStrategyEngine` **nÃ£o filtra por confluÃªncia** (sÃ³ soma
  `3 + min(2, Confluence)` na confianÃ§a) â€” o gate â‰¥2 Ã© do BOOM
  (`InpBoomMinConfluence`). Modo A fiel = toque + reaction, **sem gate**
  (`--min-confluence` default 0).

**Racional:** o VisionMap Ã© um subsystema fechado; pode evoluir (modelo,
features) sem arrastar cÃ³digo legado nem mudar de comportamento quando a
estratÃ©gia antiga mudar.

---

## D16 â€” REF set por mapa: os rÃ³tulos do prÃ³prio mapa sÃ£o o ground truth

**Data:** 2026-12-17 Â· **Status:** decidido (user: escolha entre 3 opÃ§Ãµes â€”
transcriÃ§Ã£o por mapa, gate por precisÃ£o, aceitar passed=False)

**DecisÃ£o:** `ref_levels.py` passa a expor `map_calibration(path)` â†’
`(ref_levels, time_anchors)` por mapa (dispatch por substring do stem):
- principal: `REF_LEVELS` (26) + `TIME_ANCHORS` â€” inalterado;
- `mapa big view`: `REF_LEVELS_BIG_VIEW` (19 rÃ³tulos transcritos do prÃ³prio
  mapa) + `TIME_ANCHORS_BIG_VIEW` (3 caixas do eixo de datas, ano '26).

**Racional:** o fit ref-driven (`fit_price_scale` maximiza matches de refs) sÃ³
Ã© verdadeiro quando os refs SÃƒO os rÃ³tulos do mapa. Com refs esparsos (big
view desenha 10 dos 26 nÃ­veis do principal) o fit vira "guloso": o atual dava
b=4401.8 vs real bâ‰ˆ4306.5 (**erro +113** no JSON de preÃ§o). Existem fits com
score 19 que contradizem os rÃ³tulos do MT5 (em y=85 dariam valor nÃ£o-mÃºltiplo
de 25, impossÃ­vel na escala) â€” **nunca usÃ¡-los**: passariam o gate com preÃ§os
falsos. Com eixo honesto o big view no mÃ¡ximo dava 16/26 = 0.615 < 0.7 com o
ref set antigo (nÃ£o era bug de fit: o mapa nÃ£o desenha aqueles 10 nÃ­veis).

**O que NÃƒO muda:** o gate D2/D10 continua `match_rate â‰¥ 0.7` com meia-step;
o que muda Ã© o ref set por mapa, nÃ£o o limiar. Detalhes e mediÃ§Ãµes em
`HANDOFF-REF-BIGVIEW.md`.

---

## D23 â€” Gate AI em todos os engines e fail-mode configurÃ¡vel

**Data:** 2026-12-17 Â· **Status:** decidido e implementado

**DecisÃ£o:** o score da IA Ã© consultado no loop de candidatos
(`Quan5.mq5:1225-1240`, idem Quan6) imediatamente antes de `risk.Approve`,
para **todos** os 7 engines â€” nÃ£o sÃ³ `EntryStrategyEngine`. RejeiÃ§Ã£o grava
`EVENT_AI_GATE`; score e `latency_ms` vÃ£o para o scoreboard. Falha de
API/modelo Ã© configurÃ¡vel por `InpAIFailMode`: `STUB` (default, comportamento
anterior) ou `BLOCK` (bloqueia entradas; usar em live). `InpAIEnabled=false`
continua sendo o rollback.

**Racional:** um gate que cobre sÃ³ um engine deixa os outros 6 operando sem
IA; e fallback fixo `approve=true` em live opera Ã s cegas quando a API cai.
Corresponde Ã s decisÃµes D18/D20 do `PLAN-EVOLUCAO.md`.

**Alternativas rejeitadas:**
- âŒ fallback `approve=true` fixo em live â†’ risco sem aviso
- âŒ portar features para MQL5 â†’ divergÃªncia de cÃ¡lculo (D5)

---

## D24 â€” Gates de confluÃªncia da B-heur (definiÃ§Ãµes + vereditos)

**Data:** 2026-12-18 Â· **Status:** protocolo implementado; gates 1â€“2 avaliados

**DecisÃ£o:** evoluir a B-heur (`B_heuristica`) adicionando sinais de
confluÃªncia como **filtro AND sobre a R1** (baseline intacta; o gate sÃ³
restringe â€” nunca troca de lado), 1 gate por vez, com os 3 mandamentos
do `HANDOFF-HEUR-GATES-2026-12-17.md`: (1) regra causal sÃ³ com barra
fechada; (2) teste no-look-ahead (spike futuro nÃ£o muda o passado);
(3) backtest com custos (spread 0.20) antes de manter. KEEP exige
`netR â‰¥ baseline E PF â‰¥ baseline`, `n_trades â‰¥ 50` (senÃ£o
**inconclusivo**, nÃ£o DROP) e `maxDD â‰¤ 1.2Ã— baseline`, sempre no mesmo
harness (`VisionMap/python/sweep_gates.py`). Tudo vendorado em
`VisionMap/python/heur_gates.py` (D15). Vereditos acumulados em
`Docs/status/HEUR-GATES-20261217.md`.

**DefiniÃ§Ãµes congeladas dos gates:**
- **`liq_sweep`** (mestre, Â§4 do handoff): pivÃ´ fractal 2-2 estrito;
  sweep = wick alÃ©m + fecho de volta (BOS fica de fora); evento nas
  Ãºltimas 3 barras M15 (`pos+2 â‰¤ j â‰¤ i`); lado a favor (LONG varre LOW,
  SHORT varre HIGH); pivÃ´ varrido = mais recente confirmado do lado;
  separaÃ§Ã£o â‰¥ 0.5Â·ATR do vizinho confirmado. ParÃ¢metros calibrÃ¡veis
  (Â§8): janela 2â€“6, sep 0.5â†’0.25Â·ATR.
- **`sr_strength`**: `touch_count_200 â‰¥ 3` âˆ§ `touch_rejected_before â‰¥ 0.5`
  âˆ§ `touch_broken_before â‰¤ 0.25` â€” "baixo" do handoff congelado aqui como
  â‰¤ 0.25 dos toques resolvidos (definiÃ§Ã£o mÃ­nima; toques retro-causais de
  `feature_builder.touch_stats/touch_fractions`).

**Vereditos (spread 0.20, baseline R1 pura = 169 trades / PF 1.21 /
netR +24.22 / maxDD 21.83):**
- `liq_sweep` â†’ **DROP** (default inconclusivo n=42; grade Â§8: todas as
  configuraÃ§Ãµes conclusivas com PF 0.58â€“0.83 e netR negativo)
- `sr_strength` â†’ **DROP** (n=60 â‰¥ 50, PF 0.70, netR âˆ’14.26)

**Alternativas rejeitadas:**
- âŒ gate substituir partes da R1 â†’ violaria subconjunto e a baseline
- âŒ concluir DROP no `liq_sweep` default sem calibrar (n=42 < 50) â†’ Â§8
  exige calibrar janela/sep antes de concluir

---

## D25 â€” Gate `ote`: definiÃ§Ã£o mÃ­nima da retramaÃ§Ã£o Fibonacci (OTE)

**Data:** 2026-12-18 Â· **Status:** decidido (definiÃ§Ã£o mÃ­nima
congelada ANTES de implementar â€” Â§5/Â§9 do handoff exigem Fib mÃ­nimo
registrado aqui antes do cÃ³digo)

**DecisÃ£o:** filtro AND sobre a R1 (protocolo D24). A zona da R1 passa
se o **preÃ§o da zona** (`level`) estiver na banda OTE da **perna de
swing fractal mais recente confirmada atÃ© a barra `i`**, na orientaÃ§Ã£o
do sinal:

- **PivÃ´s:** fractal 2-2 estrito (`heur_gates.pivots_2_2`, paridade de
  lag-2 com `feature_builder.swing_*`) â€” **confirmados** com
  `pos + 2 <= i` antes de formar a perna.
- **Perna (leg):** par pivÃ´-baixoâ†’pivÃ´-alto (mais recente) para LONG,
  pivÃ´-altoâ†’pivÃ´-baixo (mais recente) para SHORT; `confirm = pos do
  pivÃ´ final + 2` (fica conhecida sÃ³ quando ambos confirmados).
- **Banda OTE (Fib mÃ­nimo congelado):** retramaÃ§Ã£o `r âˆˆ [0.618, 0.79]`
  da perna:
  - LONG: `r = (swing_high âˆ’ level) / (swing_high âˆ’ swing_low)`
  - SHORT: `r = (level âˆ’ swing_low) / (swing_high âˆ’ swing_low)`
- **Perna mÃ­nima:** `swing_high âˆ’ swing_low >= 1.0 Â· ATR[i]` â€” perna
  minÃºscula nÃ£o gana Fib (nÃ­vel em preÃ§o seria ruÃ­do).
- **Lado:** sÃ³ a perna a favor do sinal (LONG usa perna de alta,
  SHORT perna de baixa); sem perna confirmada â†’ gate fechado.

**Racional:** OTE (Optimal Trade Entry) Ã© a zona 61.8â€“79% da
retramaÃ§Ã£o do Ãºltimo impulso â€” o padrÃ£o clÃ¡ssico de Fibonacci. Definir
a banda e a perna mÃ­nima aqui mantÃ©m o gate causal (sÃ³ pivÃ´s jÃ¡
confirmados em `i`) e testÃ¡vel com dados sintÃ©ticos. Sem perna mÃ­nima,
swings de 1 tick gerariam bandas triviais (qualquer zona passaria).

**Alternativas rejeitadas:**
- âŒ banda `[0.5, 0.79]` ou `[0.618, 0.886]` â†’ mais larga, dilui a
  seleÃ§Ã£o do OTE; 0.618â€“0.79 Ã© o padrÃ£o (fibo 61.8â€“79)
- âŒ usar `swing_high`/`swing_low` ffill direto do `feature_builder`
  sem pareamento â†’ nÃ£o identifica QUÃ‰ perna (alta/baixa) nem a ordem
  dos dois pivÃ´s; parar os pares Ã© mais explÃ­cito e testÃ¡vel
- âŒ perna mÃ­nima sem ATR (ex.: 50 ticks fixos) â†’ nÃ£o se adapta Ã 
  volatilidade do XAUUSD M15
- âŒ checar o preÃ§o da barra na banda (nÃ£o sÃ³ a zona) â†’ mistura
  gating de zona com timing de entrada; a R1 jÃ¡ tem a confirmaÃ§Ã£o
  `_reaction` â€” o gate sÃ³ restringe a ZONA

**Veredito (2026-12-18, spread 0.20, baseline R1 = 169 / PF 1.21 /
netR +24.22):** `ote` â†’ **INCONCLUSIVO** (n=27 < 50; PF 0.59,
netR âˆ’8.90). Gargalo: banda OTE â€” 51 dos 591 sinais R1 passam, viram
27 trades. DecisÃ£o do usuÃ¡rio: registrar INCONCLUSIVO e seguir ao
gate 4 sem calibrar (harness sÃ³ calibra `liq_sweep`; nenhuma faixa
calibrÃ¡vel foi sanada aqui). Se retomar: grade banda Ã— perna mÃ­nima
com D25 amendado antes. EvidÃªncia: `SWEEP-GATES-ote-20261218.md`.

---

## D26 â€” Gate `ob_fvg`: definiÃ§Ã£o mÃ­nima de OB/FVG

**Data:** 2026-12-18 Â· **Status:** decidido (definiÃ§Ã£o mÃ­nima congelada
ANTES de implementar â€” mesmo protocolo do D25: Â§5/Â§9 do handoff exigem o
port registrado aqui antes do cÃ³digo)

**DecisÃ£o:** filtro AND sobre a R1 (protocolo D24). A zona da R1 passa
se existir uma **estrutura de direÃ§Ã£o a favor** â€” **OB ou FVG** (OR
entre os dois tipos; `ob_fvg` Ã© a uniÃ£o) â€” vÃ¡lida na barra `i` fechada e
a distÃ¢ncia â‰¤ `OB_FVG_MAX_DIST_ATR = 0.25 Â· ATR[i]` do preÃ§o da zona
(`level`):

- **FVG** (port de `aurum/structure.py::find_fvgs:97-127`): gap de 3
  barras `k, k+1, k+2` com a **3Âª barra â‰¤ i** (`k+2 â‰¤ i` â€” o gap sÃ³
  existe quando a 3Âª barra fecha):
  - bull: `low[k+2] > high[k]` â†’ zona `[high[k], low[k+2]]`;
  - bear: `high[k+2] < low[k]` â†’ zona `[high[k+2], low[k]]`;
  - idade: `i âˆ’ (k+2) â‰¤ FVG_MAX_AGE_BARS = 48` (constante
    `MAX_ZONE_AGE_BARS` de `structure.py:6`, a mesma que `choose_zone`
    aplica â€” sem ela um gap de meses atrÃ¡s "conflui" com qualquer
    revisita do preÃ§o).
- **OB** (port de `boom/confluence.py::_ob_zone:84-103`): envelope do
  **Ãºltimo pivÃ´ 2-2 confirmado** do lado (`pos + 2 â‰¤ i`):
  - LONG: Ãºltimo pivot low com `close[i] > lvl_low` â†’
    `[min(low[posâˆ’1..pos+1]), max(high[posâˆ’1..pos+1])]`;
  - SHORT: Ãºltimo pivot high com `close[i] < lvl_high` â†’ envelope idem;
  - "Ãºltimo" = fiel ao `_ob_zone`, que devolve sÃ³ o pivÃ´ mais recente
    (sem janela de idade alÃ©m da confirmaÃ§Ã£o â€” o pivÃ´ mais recente Ã©
    recente por construÃ§Ã£o).
- **DistÃ¢ncia:** `0` se `level` dentro da zona; senÃ£o
  `min(|level âˆ’ bottom|, |level âˆ’ top|)` (mesma mÃ©trica de
  `choose_zone.dist`).
- **Lado:** sÃ³ estrutura a favor do sinal (LONG â†’ bull, SHORT â†’ bear);
  sem estrutura vÃ¡lida â†’ gate fechado.

**Racional:** OB (bloco de ordem antes do impulso) e FVG (gap de 3
barras) sÃ£o os dois sinais de estrutura que o repo jÃ¡ implementa:
`_ob_zone` Ã© gate do BOOM, `find_fvgs` + `choose_zone` sÃ£o o caminho
clÃ¡ssico do AURUM. A distÃ¢ncia 0.25Â·ATR congelada no handoff Â§5 mantÃ©m
o gate apertado sobre a linha do mapa. Tudo causal: FVG conhecido sÃ³ na
3Âª barra, pivÃ´ do OB sÃ³ quando `pos+2 â‰¤ i`.

**Alternativas rejeitadas:**
- âŒ OB **e** FVG obrigatÃ³rios juntos (AND entre tipos) â†’ o handoff
  escreve "OB/FVG" (uniÃ£o); exigir coincidÃªncia dos dois descartaria a
  maioria dos sinais sem base no plano
- âŒ FVG sem janela de idade â†’ gaps antigos confluiriam com revisitas
  de preÃ§o; `choose_zone` jÃ¡ filtra 48 barras na origem
- âŒ checar a barra de entrada na banda (nÃ£o sÃ³ `level`) â†’ mesmo
  argumento do D25: o gate restringe a ZONA, o timing Ã© da R1
- âŒ envolver qualquer pivÃ´ antigo (nÃ£o o Ãºltimo) â†’ `_ob_zone` devolve
  sÃ³ o mais recente; "Ãºltimo" estÃ¡ no handoff Â§5

**Veredito (2026-12-18, spread 0.20, baseline R1 = 169 / PF 1.21 /
netR +24.22):** `ob_fvg` â†’ **DROP** (n=135 â‰¥ 50 = conclusivo; PF 1.13,
netR +11.94, maxDD 26.93 > 1.2Ã— baseline). Aperta pouco (mantÃ©m 80%
dos trades) e os mantidos rendem menos que a mÃ©dia da R1 â€” OB/FVG a
favor da linha do mapa nÃ£o separa lucrativos nesta amostra. Sem
calibraÃ§Ã£o sancionada (sÃ³ `liq_sweep` tem grade Â§8). EvidÃªncia:
`SWEEP-GATES-ob_fvg-20261218.md`.

---

## D27 â€” Gate `rsi_div`: definiÃ§Ã£o mÃ­nima da divergÃªncia RSI

**Data:** 2026-12-18 Â· **Status:** decidido (definiÃ§Ã£o mÃ­nima congelada
ANTES de implementar â€” Â§5 linha 5 do handoff manda portar o RSI de
`boom/decision.py` e Â§8 exige definiÃ§Ã£o mÃ­nima registrada aqui antes do
cÃ³digo, como D25/D26)

**DecisÃ£o:** filtro AND sobre a R1 (protocolo D24). A zona da R1 passa
se houver **divergÃªncia RSI a favor do sinal** no **par dos dois pivÃ´s
fractais 2-2 mais recentes do lado**, com ambos confirmados atÃ© a barra
`i`:

- **RSI:** Wilder `period=14`, port de `boom/decision.py::rsi:18-41`
  (vendorado como `heur_gates.rsi_series`, prÃ©-computado 1Ã— por run;
  paridade com a origem: `50.0` se `len < period+1`, seed = mÃ©dias dos
  primeiros `period` deltas, suavizaÃ§Ã£o Wilder `(avgÂ·13 + atual)/14`,
  `100.0` se `avg_loss == 0`).
- **PivÃ´s:** fractal 2-2 estrito (`pivots_2_2`) do lado â€” LONG usa
  pivot lows, SHORT pivot highs. Par = **dois mais recentes confirmados**
  (`pos + 2 <= i`); sem par â†’ gate fechado. Mesmo precedente do D25/D26:
  estrutura mais recente, sem janela de idade alÃ©m da confirmaÃ§Ã£o.
- **RSI real:** o pivÃ´ anterior do par precisa de `pos >= 14` (antes
  disso a origem devolve o placeholder `50.0` â€” nÃ£o comparÃ¡vel).
- **DivergÃªncia (estrita):**
  - LONG (+1): `low[p2] < low[p1]` (fundo de preÃ§o mais baixo) **âˆ§**
    `rsi[p2] > rsi[p1]` (fundo de RSI mais alto) â†’ divergÃªncia de alta;
  - SHORT (-1): `high[p2] > high[p1]` (topo de preÃ§o mais alto) **âˆ§**
    `rsi[p2] < rsi[p1]` (topo de RSI mais baixo) â†’ divergÃªncia de baixa.
  RSI amostrado nas **barras dos pivÃ´s** (`p1 < p2 <= i-2 <= i` â€” causal).
- **Lado:** sÃ³ a divergÃªncia a favor do sinal. `zone`/`level` ignorados
  (propriedade de mercado, como `liq_sweep`).

**Racional:** divergÃªncia RSI clÃ¡ssica â€” preÃ§o faz extremo novo, o
oscilador nÃ£o confirma (momento enfraquece). O port sÃ³ existe do RSI
(`rsi` em `decision.py`); a divergÃªncia em si nÃ£o tem precedente no
repo, por isso a definiÃ§Ã£o mÃ­nima vai primeiro (Â§8). PivÃ´s lag-2 sÃ£o os
mesmos do resto dos gates (paridade `feature_builder.swing_*`); par
"dois mais recentes" mantÃ©m o gate estado-atual e causal.

**Alternativas rejeitadas:**
- âŒ janela de idade para o par â†’ handoff Â§5 nÃ£o pede; precedente
  D25/D26 Ã© sÃ³ confirmaÃ§Ã£o; se o default sair inconclusivo, anotar
  pendÃªncia como ote (sem calibraÃ§Ã£o sancionada p/ este gate)
- âŒ exigir RSI em sobrecompra/sobrevenda no 2Âº pivÃ´ (ex. RSI < 30) â†’
  nÃ£o estÃ¡ no Â§5; adiciona critÃ©rio extra ao gate
- âŒ qualquer par divergente na histÃ³ria (nÃ£o os dois mais recentes) â†’
  o gate ficaria preso numa div antiga; "mais recentes" fecha no
  estado atual da estrutura
- âŒ igualdade nos extremos (`<=`/`>=`) â†’ igualdade nÃ£o Ã© divergÃªncia;
  estrito
- âŒ amostrar RSI na barra de confirmaÃ§Ã£o (`pos+2`) em vez do pivÃ´ â†’
  o ponto canÃ´nico da div Ã© o prÃ³prio pivÃ´; ambos sÃ£o â‰¤ i, mas o pivÃ´
  Ã© o valor clÃ¡ssico

**Veredito (2026-12-18, spread 0.20, baseline R1 = 169 / PF 1.21 /
netR +24.22):** `rsi_div` â†’ **INCONCLUSIVO** (n=42 < 50; PF 1.87,
netR +21.26, maxDD 6.58, WR 42.9%). Gargalo: a div estrita nos dois
pivÃ´s mais recentes mantÃ©m sÃ³ 42 dos 169 trades. DiagnÃ³stico: qualidade
dos mantidos Ã© alta (PF 1.87 vs 1.21, maxDD 6.58 vs 21.83), mas netR
+21.26 < +24.22 â€” mesmo com n â‰¥ 50 o KEEP reprovaria no netR. Sem
calibraÃ§Ã£o sancionada (sÃ³ `liq_sweep` tem grade Â§8; D27 nÃ£o congelou
parÃ¢metro calibrÃ¡vel) â€” mesmo caminho do D25: registrar INCONCLUSIVO
e seguir no ciclo. Se ao fim dos 7 gates o `rsi_div` importar,
retomar com amend em D27 (parÃ¢metro calibrÃ¡vel + grade).
EvidÃªncia: `SWEEP-GATES-rsi_div-20261218.md`.

---

## D28 â€” Gate `ma_cross`: definiÃ§Ã£o mÃ­nima do cruzamento de MAs

**Data:** 2026-12-18 Â· **Status:** decidido (definiÃ§Ã£o mÃ­nima congelada
ANTES de implementar â€” Â§5 linha 6 do handoff, mesmo protocolo do
D25â€“D27; precedÃªncia do "ou" confirmada pelo usuÃ¡rio em 2026-12-18)

**DecisÃ£o:** filtro AND sobre a R1 (protocolo D24). A zona da R1 passa
se **(A) `ema9_21_state` a favor âˆ§ cruzamento fresco** OU **(B)
`h1_bias` alinhado**:

- **Ramo A (M15):** `ema9_21_state[i] == direction` â€” estado jÃ¡
  computado causalmente em `feature_builder.py` (EMA9 âˆ’ EMA21 contra a
  dead-zone `0.05Â·ATR14` â†’ +1/âˆ’1/0) â€” **âˆ§** cruzamento fresco: a
  **Ãºltima** mudanÃ§a de estado (`state[j] â‰  state[jâˆ’1]`) caiu na
  janela `j âˆˆ [iâˆ’K+1, i]`, com `K = 6` default (Â§5: "Ãºltimos Kâ‰¤6
  barras"; calibrÃ¡vel 1â€“6). Como `state[i] == direction`, a Ãºltima
  troca da janela Ã© necessariamente *para* `direction` (se houvesse
  troca depois dela, `state[i]` seria outro valor).
- **Ramo B (H1):** `h1_bias[i] == direction` â€” bias SMA `fast=21` /
  `slow=210` de `market_data.bias_direction` mapeado para a M15 pelo
  Ãºltimo H1 **fechado** â‰¤ fecho da barra i
  (`feature_builder._map_h1_bias`, jÃ¡ causal); `neutral` (0) nÃ£o passa.
- **Leitura congelada:** `(A âˆ§ fresco) âˆ¨ B` â€” o ramo B passa sozinho,
  mesmo com `ema9_21_state` oposto ou em zona morta (a leitura literal
  do "A **E** B **ou** C" do Â§5; a alternativa `state âˆ§ (fresco âˆ¨ h1)`
  foi rejeitada â€” ver abaixo).
- **Sem H1:** `FeatureBuilder` construÃ­do sem `h1` zera `h1_bias` â†’ o
  ramo B nunca passa (sÃ³ o ramo A).
- **Lado:** os dois ramos exigem `direction` (+1 LONG / âˆ’1 SHORT);
  `zone`/`level` ignorados (propriedade de mercado, como `liq_sweep`).

**Racional:** o Â§5 manda cruzamento de MA a favor â€” `ema9_21_state`
(M15) Ã© o cruzamento rÃ¡pido e `h1_bias` (SMA21/210 no H1) Ã© o
alinhamento de maior timeframe; ambos jÃ¡ existem, sÃ£o causais e nÃ£o
tÃªm port externo (`feature_builder.py:74-80`, `market_data.py`) â€” a
origem do port citada no Â§5 Ã© justamente o prÃ³prio VisionMap.
"Fresco" evita travar no gate um estado antigo sem momentum novo.

**Alternativas rejeitadas:**
- **leitura `state âˆ§ (fresco âˆ¨ h1)`** â€” rejeitada pelo usuÃ¡rio em
  2026-12-18: sem parÃªnteses no Â§5, o "ou" fica como ramo prÃ³prio e o
  `h1_bias` continua funcional mesmo com o EMA9/21 oposto; na outra
  leitura `h1_bias` nunca dispensaria o state M15
- **exigir os dois ramos juntos (A âˆ§ B)** â€” mais apertado que o Â§5,
  que explicita "ou"
- **janela de frescor maior que K=6** â€” Â§5 congela "Kâ‰¤6 barras"; 6 Ã© o
  default mais permissivo dentro do teto
- **fresco = cruzou para o lado OPPOSTO nos Ãºltimos K** (sinal de
  reversÃ£o) â€” o Â§5 acopla "cruzamento fresco" ao ramo "state a favor";
  cruzamento oposto contradiz o enunciado
- **contar `state[0]` como mudanÃ§a** â€” `state[0]` Ã© sempre 0 (EMA9 =
  EMA21 na primeira barra); mudanÃ§a sÃ³ a partir de `j â‰¥ 1`
- **zona morta (state=0) como "a favor"** â€” 0 Ã© dead-zone
  (`EMA_STATE_DEAD_ATR`), nÃ£o Ã© direÃ§Ã£o

**Veredito (2026-12-18, spread 0.20, baseline R1 = 169 / PF 1.21 /
netR +24.22):** `ma_cross` â†’ **KEEP** (n=131 â‰¥ 50 â€” conclusivo; PF 1.29
â‰¥ 1.21, netR +25.45 â‰¥ +24.22, maxDD 11.73 â‰¤ 26.20 = 1.2Ã— baseline,
WR 35.1% vs 33.1%). Primeiro KEEP dos 7 gates: o gate mantÃ©m 131/169
trades e melhora **todos** os critÃ©rios congelados (netR +1.23R,
PF +0.08, maxDD cortado quase pela metade). Default jÃ¡ Ã© conclusivo â€”
sem calibraÃ§Ã£o. 10 testes novos (suÃ­te 181 passed) + spike em
`test_no_lookahead.py`. EvidÃªncia: `SWEEP-GATES-ma_cross-20261218.md`.

---

## D29 â€” Gate `ltf`: definiÃ§Ã£o mÃ­nima do contexto de timeframe menor (M5)

**Data:** 2026-12-18 Â· **Status:** decidido (definiÃ§Ã£o mÃ­nima congelada
ANTES de implementar â€” protocolo do D25â€“D28; Â§5 linha 7 do handoff manda
a definiÃ§Ã£o mÃ­nima aqui antes do cÃ³digo)

**DecisÃ£o:** filtro AND sobre a R1 (protocolo D24). A zona da R1 passa
se o **Ãºltimo candle M5 fechado** mapeado para a barra M15 `i` estiver
**a favor do sinal** por **(A) EMA9 M5** OU **(B) barra de reaÃ§Ã£o M5**
(leitura do "EMA9 M5 **ou** barra de reaÃ§Ã£o" do Â§5 â€” "ou" como ramo
prÃ³prio, mesmo precedente do D28):

- **Mapeamento (sÃ³ por fechamento):** a barra M15 `i` fecha em
  `m15_close = index[i] + 15min`; o M5 escolhido Ã© o **Ãºltimo** cujo
  fechamento `time + 5min â‰¤ m15_close` (`searchsorted(...,
  side="right") âˆ’ 1` â€” paridade com o mapeamento causal de
  `feature_builder._map_h1_bias`, que usa o Ãºltimo H1 fechado â‰¤ fecho
  da M15). Sem M5 fechado â‰¤ `m15_close` (inÃ­cio da amostra) ou sem
  dataset `m5` â†’ **gate fechado** (precedente do ramo "sem H1" do D28).
- **Ramo A â€” EMA9 M5:** `close_m5[k]` contra a EMA9 das closes M5
  (`market_data.ema` = `ewm(span=9, adjust=False)` â€” mesma convenÃ§Ã£o de
  `feature_builder.py:135`), prÃ©-computada 1Ã— por run. LONG exige
  `close > ema9`; SHORT `close < ema9` (estrito; igualdade nÃ£o passa).
- **Ramo B â€” barra de reaÃ§Ã£o M5:** espelho do `_reaction`
  (`backtest_compare.py:64-74`) aplicado Ã  vela M5 `(o,h,l,c)` escolhida
  contra `level` (preÃ§o da zona da R1) com
  `tol = TOL_ATR_MULT Â· ATR15[i] = 0.25Â·ATR[i]` â€” o ATR da prÃ³pria barra
  M15 de entrada (a reaÃ§Ã£o Ã© a confirmaÃ§Ã£o da linha na escala em que a
  R1 foi montada): LONG = `low â‰¤ level + tol âˆ§ close > level âˆ§ close â‰¥
  open`; SHORT espelhado (`high â‰¥ level âˆ’ tol âˆ§ close < level âˆ§ close â‰¤
  open`). `level` ausente/nÃ£o-finito â†’ ramo B fechado (ramo A segue
  sendo avaliado). FunÃ§Ã£o vendorada no `heur_gates` (D15 â€” nÃ£o importa
  `backtest_compare`, que jÃ¡ importa os gates: circular).
- **Leitura:** `(A) âˆ¨ (B)` â€” ramo B passa sozinho, mesmo com a EMA9 M5
  oposta (leitura congelada, como o D28).
- **Lado:** sÃ³ a favor do sinal (`direction` +1/âˆ’1; 0 â†’ fechado).

**Racional:** o Â§5 pede "Ãºltimo candle M5 **fechado** â‰¤ fechamento da
M15 i a favor (EMA9 M5 ou barra de reaÃ§Ã£o)" â€” os dois ramos sÃ£o
literalmente as duas opÃ§Ãµes escritas no handoff. O dataset
`dataset/XAUUSD_M5.csv` existe (100001 barras, 2025-07-18 â†’ 2026-12-15,
mesmo perÃ­odo da M15). EMA9 Ã© o cruzamento rÃ¡pido clÃ¡ssico do M5 e a
reaÃ§Ã£o espelha a prÃ³pria confirmaÃ§Ã£o da R1 (`_reaction`) uma timeframe
abaixo â€” nenhuma das duas tem port externo pendente: a reaÃ§Ã£o jÃ¡ Ã© do
VisionMap, a EMA usa a convenÃ§Ã£o do repo. Tudo causal: o M5 sÃ³ entra
depois de fechar e o mapeamento nunca olha adiante do fecho da M15 i.

**Alternativas rejeitadas:**
- âŒ mapeamento por Ã­ndice fixo (barra M15 i â†’ 3i M5) ou por open time
  do M15 â†’ gaps/desalinhamento entre sÃ©ries; o handoff congela
  "mapeamento sÃ³ por fechamento (`time+5min â‰¤ m15_close`)"
- âŒ aceitar o M5 **em formaÃ§Ã£o** (`time â‰¤ m15_close` sem fechar) â†’
  lookahead; por isso o critÃ©rio Ã© `time + 5min â‰¤ m15_close` e o teste
  dedicado Ã© spike **M5-futuro**
- âŒ "a maioria dos M5 da Ãºltima M15" ou janela de 3 M5 a favor â†’ o Â§5
  diz "Ãºltimo candle M5 fechado" â€” um candle, o mais recente fechado
- âŒ exigir os dois ramos juntos (A âˆ§ B) â†’ o Â§5 escreve "ou"; precedente
  do D28 (leitura congelada como ramo prÃ³prio)
- âŒ EMA9 sobre typical price, highs ou lows â†’ EMA clÃ¡ssica de closes
  (paridade `market_data.ema` usada em todo o repo)
- âŒ tol da reaÃ§Ã£o = `HEUR_MAX_DIST_ATR` (1.0Â·ATR) â†’ a confirmaÃ§Ã£o da
  R1 usa `TOL_ATR_MULT` (0.25Â·ATR, `_reaction`/`gen_mode_heuristic`);
  espelho fiel, nÃ£o critÃ©rio novo
- âŒ reaÃ§Ã£o M5 medida com ATR M5 â†’ a reaÃ§Ã£o confirma a linha do mapa na
  barra de entrada; `ATR15[i]` Ã© a escala congelada da R1 (D24â€“D28)
- âŒ mapear o M5 "mais prÃ³ximo" do fecho M15 (tolerÃ¢ncia de 1 barra) â†’
  poderia escolher um M5 fechado **depois** do fecho M15 = lookahead

**Veredito (2026-12-18, spread 0.20, baseline do mesmo run = 177 /
PF 1.08 / netR +9.44 / maxDD 21.49 â€” baseline nova por causa do fix
`dfbde33` em `zone_sources`, que reativou as diagonais do zonemap;
ver nota em `HEUR-GATES` Â§baseline):** `ltf` â†’ **KEEP** (n=173 â‰¥ 50 =
conclusivo; PF 1.09 â‰¥ 1.08, netR +10.46 â‰¥ +9.44, maxDD 20.47 â‰¤ 25.79 =
1.2Ã— baseline, WR 32.9% vs 32.8%). MantÃ©m 173/177 trades (97.7%) e os 4
descartados puxavam o resultado para baixo: descartÃ¡-los sobe +1.02R e
corta ~1R do maxDD. Port `LtfCtx` + 11 testes novos + spike M5-futuro
dedicado (suÃ­te 214 passed). EvidÃªncia:
`SWEEP-GATES-ltf-20261218.md`.

---

## D30 â€” Multi-zonemap no walker (Fase C parte 1): N mapas na mesma R1

**Data:** 2026-12-18 Â· **Status:** decidido + implementado (commit
`e9c1b25`, suÃ­te 222 passed; decisÃ£o de produto registrada ANTES do
cÃ³digo no bloco de estado do dia)

**DecisÃ£o:** o `zone_walker` passa a aceitar **N zonemaps**
(`--zonemap nargs='+'`) costurados por `MultiZoneSource`, mantendo o
contrato de 1 mapa intocado:

- **Ids prefixados por fonte:** `<stem>:<id>` quando hÃ¡ N mapas
  (`Zone.source = stem`); com 1 mapa, id sem prefixo (regressÃ£o zero
  para os runs atuais).
- **Zonas sÃ³ das fontes ativas na janela:** cada mapa entra com o seu
  prÃ³prio recorte temporal; `touch_counts_at` une as mÃ¡scaras com
  `range_lo` **por mapa** (uma diagonal do mapa A nÃ£o conta toque antes
  da prÃ³pria janela do mapa A â€” cobre o caso das diagonais).
- **`Zone.step` por zona:** `dist_step` usa o `step` do mapa dono da
  zona (nÃ£o o da primeira fonte) â€” correto no overlap de mapas com
  escalas de tempo diferentes.
- **NÃ³s em uniÃ£o** das fontes; `build_sources` escolhe `ZoneMapSource`
  (1 mapa, sem prefixo) ou `MultiZoneSource` (N, nome = stem);
  `feature_builder._touch_mask` (refator de `_line_touch_count`) com
  `map_context` preferindo `touch_counts_at`.
- **Manifest** do walker lista `zonemaps[]` no modo multi.

**Racional:** a Fase 5 (merge+retrain) estava bloqueada porque o
`zonemap_ref` cobre sÃ³ 25novâ€“20dez (2 meses) e o walk-forward congelado
exige >6 (`MIN_TRAIN_MONTHS=6`). DireÃ§Ã£o do usuÃ¡rio em 2026-12-18: destravar
com **"os dois"** â€” Fase C (multi-zonemap) + auto-zonemap dos extremos â€”
e **nada de `grid_auto`**. Multi-zonemap permite somar o mapa da aula
(ao vivo) com mapas gerados para a janela longa sem regenerar nenhum
dos humanos.

**Alternativas rejeitadas:**
- âŒ regenerar o `zonemap_ref` humano para 12 meses â†’ inviÃ¡vel: os
  mapas humanos sÃ£o imagens com janela fixa; nÃ£o existe fonte humana
  para meses anteriores
- âŒ retomar `grid_auto` â†’ decisÃ£o congelada do usuÃ¡rio revertida
  explicitamente ("nada de grid_auto")
- âŒ relaxar `MIN_TRAIN_MONTHS=6` â†’ gate estatÃ­stico congelado; nÃ£o
  mexer em gate para destravar conveniÃªncia
- âŒ merge por concatenaÃ§Ã£o das zonas em um mapa sÃ³ â†’ perderia
  `range_lo`/`step` por mapa (diagonais contariam toque fora da
  janela; `dist_step` errado no overlap)

---

## D31 â€” Auto-zonemap por extremos (Fase C parte 2): gerador abre o "sÃ³ mapa humano"

**Data:** 2026-12-18 Â· **Status:** decidido + implementado
(`VisionMap/python/auto_zonemap.py`, `test_auto_zonemap.py` 3 testes,
suÃ­te 225 passed)

**DecisÃ£o:** fonte de zonemap **pode ser gerada automaticamente** desde
que emita o **mesmo contrato `visionmap.zonemap.v1`** dos mapas humanos
(`zonemap_ref.json` / `zonemap_xuusd_aula.json`) â€” o walker consome sem
diferenÃ§a (`ZoneMapSource`). Isto reabre a premissa anterior de "sÃ³
mapa humano" como **restriÃ§Ã£o de origem**; o contrato, nÃ£o a origem, Ã©
o gate. **Sem `grid_auto`** (mantÃ©m a decisÃ£o congelada do usuÃ¡rio).

Algoritmo (causal, por janela `start`/`end` â€” **semÃ¢ntica de janela =
mesma da aula**: sÃ³ barras `<= end` entram, dado futuro nunca aparece):

- **Pivots fractais 2-2** (`heur_gates.pivots_2_2`) na janela;
- **Horizontais:** clusters de nÃ­veis de pivot com â‰¥ `min_touches`
  toques, preÃ§o = mediana do cluster, ordenadas por preÃ§o desc;
- **Diagonais:** pares de pivots (mesmo tipo) com separaÃ§Ã£o mÃ­nima,
  linha pontuada pela contagem de outros pivots que tocam a reta (tol em
  ATR), top-N por toques;
- **NÃ³s:** interseÃ§Ãµes analÃ­ticas **DxH / DxD / DxV** (sÃ³ nÃ³s
  envolvendo diagonal), mesmo cÃ¡lculo de `zone_extractor.add_nodes`
  (dedupe 4 px);
- **Escalas sintÃ©ticas** `price_scale`/`time_scale` coerentes com o
  range da janela (canvas sintÃ©tico 1262Ã—696, ROI fixo) para
  `ZoneMapSource` interpolar preÃ§o por barra; `validation.passed=true`.

**Racional:** o payoff da Fase 5 exige zonemap para **12 meses** e sÃ³
existe mapa humano para a janela da aula; gerar por extremos com o
mesmo contrato permite rodar `zone_walker --zonemap <auto...>` (modo
multi com a aula, D30) sem inventar formato novo. Pivots 2-2 jÃ¡ sÃ£o a
definiÃ§Ã£o de extremos usada pelos gates (D24â€“D28), entÃ£o o gerador
usa a mesma base causal do resto do pipeline.

**Alternativas rejeitadas:**
- âŒ `grid_auto` (grade de nÃ­veis) â†’ decisÃ£o do usuÃ¡rio: nada de
  grid_auto; gerador tem que sair **igual aos humanos** (extremos)
- âŒ formato novo `auto.v1` / schema separado â†’ exigiria port em
  `ZoneMapSource` e no walker; o contrato v1 jÃ¡ cobre o que o walker
  lÃª
- âŒ janela rolante sem `end` fixo (dados "atÃ© hoje") â†’ lookahead em
  backtest; a semÃ¢ntica congelada Ã© a da aula (causal, `<= end`)
- âŒ toques por proximidade de preÃ§o em vez de pivots â†’ pivots 2-2 Ã© a
  definiÃ§Ã£o de extremos jÃ¡ vendorada (`heur_gates`) e testada nos gates
- âŒ extrair extremos das imagens do usuÃ¡rio (`magic/`, `zone_extractor`)
  â†’ fica para depois; imagens novas sÃ£o stream B, o gerador usa a
  sÃ©rie de candles

---

## Checklist de revisÃ£o antes de cada fase

Antes de iniciar a fase N:
- [ ] CritÃ©rio de "pronto" da fase N-1 cumprido (ver `PLAN-MASTER.md`)
- [ ] InstalaÃ§Ãµes da fase N em `INSTALLS.md` feitas
- [ ] Contratos de `architecture/data-contracts.md` atualizados se mudou schema
- [ ] DecisÃµes novas registradas aqui com data e racional
---

## D32 â€” LaÃ§o de aprendizado: treino = walker; scoreboard = avaliaÃ§Ã£o/drift (Fase C)

**Data:** 2026-12-19  **Status:** decidido

**DecisÃ£o:** separar papeis do aprendizado: (1) **treino** do modelo usa o
dataset gerado pelo walker (`zone_dataset_*.csv`); **scoreboard/log** de
decisÃµes (`zone_decisions.csv` + resolver de outcomes) serve para
**avaliaÃ§Ã£o, drift/guard e gatilho**, nÃ£o vira linha de treino. O guard
em `ai_drift` grava `retrain_request.json` e pausa a IA (`pauseAI`); um
consumidor (`run_weekly_retrain.consume_request`, disparado por CLI
`--consume-request` ou pelo loop da API a cada ~300s) roda o retrain e
**sÃ³ entÃ£o** emite `resumeAI` â€” o EA sÃ³ destrava com `resumeAI`
explÃ­cito. Ack = request apagado apÃ³s audit gravado; falha
(`SystemExit`/exceÃ§Ã£o) incrementa `attempts` (mÃ¡x 3) e re-tenta; ao 3Âº
erro abandona (apaga) e ainda assim emite `resumeAI` para nÃ£o travar a
IA. Dataset: preferir o mais recente com schema completo (25 features).
`zone_dataset_20261217.csv` (12m, gate PASS 17/12) nÃ£o tem as 3 colunas da
Fase 2a (`node_dist_atr/touch_h_200/touch_d_200`); enquanto a Fase D nÃ£o
destrava refresh por zonemap longo, usar dataset fase5 com schema completo
(ex.: `datasets/fase5/zone_dataset_20261219.csv`). `--refresh-dataset` segue
bloqueado (zonemap_ref ~25 dias < `MIN_TRAIN_MONTHS=6`).

**Racional:**
- walker garante features/labels causais e reprodutÃ­veis (fonte de
  treino auditÃ¡vel); o log de produÃ§Ã£o tem distribuiÃ§Ã£o/ruÃ­do diferentes
  e sem rÃ³tulo causal equivalente â€” misturar vira vazamento/viÃ©s
- pause/resume acoplado ao consumo evita IA operando em drift sem
  pedido de retrain pendurado, e evita deadlock (resume mesmo em
  abandono, com audit)
- limite de tentativas evita loop infinito em falha estrutural
  (ex.: dataset curto vs walk-forward)

**Alternativas rejeitadas:**
- âŒ Treinar direto no `zone_decisions.csv` resolvido â€” rÃ³tulo de
  produÃ§Ã£o nÃ£o equivale ao label causal do walker; contamina o treino
- âŒ Retomar IA antes do retrain terminar â€” anula o pause do guard
- âŒ `--refresh-dataset` agora â€” zonemap_ref curto (25 dias) quebra
  walk-forward; depende da Fase D (bigmap/auto-zonemap)
- âŒ Retry infinito â€” falha estrutural ficaria presa; abandono +
  `resumeAI` + audit preserva operaÃ§Ã£o e evidencia o erro

---

## D33 ? R1: diagonal como confluencia ativavel (nao descartar por falta de toque)

**Data:** 2026-12-19  **Status:** decidido (codigo aplicado)

**Contexto:** R1 (`signal_r1.py`/`backtest_compare.gen_mode_heuristic`) filtrava
H e D igual: exigia toque recente (`touch_count_50>=1` e `bars_since_touch<=12`)
+ `abs(dist)<=1*ATR` + reacao. Diagonal sem toque recente era descartada, mesmo
com boa geometria/confluencia ? IA nao estudava diagonais.

**Decisao:** tratar **diagonal** de forma especial (H mantem regra original):
- **Horizontal:** inalterada (toque recente obrigatorio + reacao).
- **Diagonal:** NAO descarta por falta de toque recente. Candidata por
  proximidade (`abs(d)<=HEUR_MAX_DIST_ATR`) + reacao (`_reaction`). 1 toque
  recente basta; **mais confluencia = melhor** (desempate/prioridade por
  `touch_count_200` + bonus de toque recente). Assim a diagonal entra como
  confluencia ativavel do R1, nao como filtro de descarte.
- Paridade mantida: mesma logica em `signal_r1.py` e `backtest_compare.py`
  (`test_signal_r1.py::test_parity_with_backtest` verde).

**Confluencias extras implementadas (D34):** `diag_confluence.py` calcula
RSI14 ( oversold/overbought ), FVD20 (fluxo de volume proxy via `sign(close-open)*volume`
normalizado), POC (histograma preco x tick-volume em 200 barras, distancia em ATR)
e sweep de liquidez (varreu swing fractal 2-2 e fechou de volta). `confluence_score`
soma 0..4 e entra no ranking da diagonal (`20*score` + conf de toque). Volume =
tick volume do MT5 (proxy de delta/POC; sem tick real disponivel).

**Racional:** diagonal carrega informacao geometrica/confluencia independente
de toque recente; descartar por toque apagava setups validos. Priorizar por
confluencia preserva seletividade sem cegar a diagonal.

**Alternativas rejeitadas:**
- manter descarte por toque na diagonal ? rejeita o objetivo (estudar/usar diagonais)
- remover toque tambem da horizontal ? muda baseline validado sem evidencia


---

## D34 ? Estudo das pernas ap?s rea??o na diagonal (causal)

**Data:** 2026-12-19  **Status:** decidido

**Decis?o:** registrar/estudar as pernas ap?s a rea??o na diagonal em
`VisionMap/python/diag_leg_study.py`: para cada epis?dio de toque em diagonal
(`touch_audit.iter_touches`), medir em janela de `N` barras (default 40):
- `mfe_atr`/`mae_atr`: m?xima excurs?o favor?vel/adversa em ATR, no lado da
  rea??o (REJECT = segura a linha; BREAK = rompe);
- `ret_atr`: retorno do fecho na ?ltima barra da janela;
- `mfe_bar`/`mae_bar`: lat?ncia at? o extremo;
- `label` e `conf_score`: segmentar por tipo de rea??o e pelas conflu?ncias
  (RSI/FVD/POC/sweep) implementadas em `diag_confluence.py`.

**Resultado (XAUUSD M15, `zonemap_xuusd_aula`, 38 epis?dios, janela 40):**
- REJECT sell com conf>=1: 7 epis?dios, MFE 5.16 ATR, MAE -0.19, ret +3.39
  (melhor que conf=0: MFE 1.05, ret +0.86). REJECT buy conf=2: MFE 3.54,
  MAE 1.80, ret +0.99 (conf=0: ret -8.85).
- BREAK sell conf=1: MFE 9.30, MAE ~0, ret +8.69; BREAK buy conf=0 teve
  ret +2.89 mas conf=1 virou -0.82 (amostra pequena).
- Conclus?o: conflu?ncia melhora as pernas sobretudo em REJECT sell/BREAK sell;
  manter score como prioridade (n?o gate duro) at? amostra maior.

**Racional:** a mudan?a D33/D34 s? ? promovida se o estudo mostrar que as
diagonais com conflu?ncia t?m pernas com MFE/MAE e retorno melhores que o
baseline; o estudo ? causal (usa s? barras ap?s a ?ncora) e separa REJECT de
BREAK para n?o misturar continu??o/revers?o.

---

## D35 - Gate de score da R1: zona do sinal, nao a 1a do mapa

**Data:** 2026-12-19  **Status:** decidido

**Decisao:** o `approve` do `/ai/score` (o que o EA le em
`PythonBridgeAI.mqh`) passa a ser decidido pela **zona do sinal R1**:
o servidor resolve `r1_signal` (ja existia em `_live_signal`) e
`_resolve_gate` escolhe a decisao cujo `zone_id` bate com o sinal.
Sem sinal (ou zona ausente das decisoes) o fallback e `global_approve`
(qualquer zona passa o limiar) - nunca mais `decisions[0]` arbitrario.
Os `decisions` continuam completos (todas as zonas acionaveis da barra)
para o log/scoreboard/auditoria; `pred`/`p_reject` do payload passam a
refletir a zona do gate. Limiar continua `InpAIScoreMin` do EA (0.80 no
worktree de RobotConfig.mqh - commit MQL5 a parte).

**Racional:** analise de paridade (HANDOFF-PARIDADE-R1-20261219.md sec3):
o EA manda `zones:[]` e lia `decisions[0]` = primeira zona na ordem do
mapa. Pass@0.5 em 654 sinais: `decisions[0]` = **8/654 = 1,2%** (igual
aos 5/510 do live) vs **zona do sinal = 654/654 = 100%** (mediana 0,93).
Ou seja: os 99% de REJECT eram ruido de zona errada - com a zona certa
o gate sobre a R1 era no-op. Numeros do gate errado: score paridade
num exata (live 0,648 = offline 0,6479517), logo a causa era so a
selecao da zona.

**Alternativas rejeitadas:**
- manter `decisions[0]` so com threshold 0.80: continua medindo uma
  zona arbitria do mapa (1,2% de pass) - threshold nao conserta a zona;
- `global_approve` sempre: perde a seletividade por zona do setup;
- gate vira so confidence bonus (`Quan5.mq5:1325`): adia a decisao de
  produto para o retrain sem usar a evidencia ja medida;
- EA mandar a zona no request: o `signal` vem DA MESMA resposta
  (`PythonBridgeAI.mqh:369`) - circular; servidor resolve sozinho.

**Validacao:** 4 testes novos em `test_ai_route.py` (positivo: sinal na
2a zona decide o approve; negativo: sinal reprovado zera approve mesmo
com outra zona aprovada; fallback sem sinal; fallback zona ausente).
Suites: VisionMap 269 + PythonAI 203 = 472 passed.
