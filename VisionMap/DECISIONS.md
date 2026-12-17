# DECISIONS — Log de decisões arquiteturais (VisionMap)

> Toda decisão tomada com data, racional e alternativas rejeitadas.
> Para revisitar por quê fizemos assim — não reabrir sem novo argumento.

---

## D1 — Visão clássica determinística (não generativa) para extrair linhas

**Data:** 2026-12-16 · **Status:** decidido

**Decisão:** usar OpenCV **HoughLinesP / LSD** (Line Segment Detector) para detectar
linhas em PNGs. Nunca modelo generativo (LLM/vision-transformer pedindo "onde estão as linhas").

**Racional:**
- Modelos generativos **alucinam coordenadas** — inventam linhas onde não há pixels
- Hough/LSD detecta gradientes que **realmente existem** na imagem: ou está nos pixels, ou não está
- Resultado reproduzível e testável (pytest com imagens sintéticas)

**Alternativas rejeitadas:**
- ❌ LLM/vision (GPT-4V etc.) "aponte as linhas" → alucinação, não auditável
- ❌ YOLO treinado em anotações → possível, mas exige dataset anotado caro; desnecessário
  para mapas com linhas pretas nítidas sobre fundo claro (nosso caso)
- 🔄 YOLO fica como *possível evolução* se os mapas tiverem estilo heterogêneo

**Consequência:** `zone_extractor.py` usa cv2 apenas; sem torch/tensorflow.

---

## D2 — Gate anti-alucinação com REF_LEVELS

**Data:** 2026-12-16 · **Status:** decidido

**Decisão:** toda linha extraída precisa passar por validação antes de virar `ZoneMap`:
1. Linha precisa ter ≥ N pixels de suporte na imagem
2. Ângulo consistente (diagonais do fan devem ser razões 4x1/2x1/1x2/1x4 ou próximas)
3. Horizontais devem bater com `REF_LEVELS` (26 níveis transcritos à mão em
   `PythonAI/tests/test_gann_map.py:13-19`) dentro de meia-step
4. Sem match → linha é **descartada** (melhor perder linha do que inventar zona)

**Racional:** os REF_LEVELS são ground truth humano já existente no repo —
economiza criação de dataset de anotação.

**Alternativas rejeitadas:**
- ❌ Confiar 100% na saída do detector → aceita linhas fantasma
- ❌ Revisão humana linha-a-linha toda vez → não escala (a gate automatiza; humana fica só na 1ª ingestão de mapa novo)

---

## D3 — Ver na web / agir no MT5

**Data:** 2026-12-16 · **Status:** decidido (user confirmou)

**Decisão:** o agente pode **ler** gráficos de TradingView / Exness web (Playwright screenshot),
mas **ordens sempre saem pelo EA Quan5 no MT5** (`ExecuteLeg`, risk, circuit breakers).

**Racional:**
- Execução via automação de browser: frágil (UI muda), sem gestão de risco, possível violação de ToS
- EA já tem: `risk.Approve`, circuit breakers, lot sizing, trailing, logging, scoreboard
- Separação limpa: *visão/alimento* (web) × *execução* (MT5)

**Alternativas rejeitadas:**
- ❌ Ordem via UI do terminal web → frágil + sem guards de risco
- ❌ Fechar tudo e operar só via web → perde todo o stack de risco existente

**Consequência:** Fase 4 é somente *leitura*; nunca `click()` em botão de ordem.

---

## D4 — Walker + features como 1º entregável

**Data:** 2026-12-16 · **Status:** decidido (user escolheu)

**Decisão:** ordem = Fase 0 (extrator) → Fase 1 (walker+dataset) → Fase 2 (modelo) → Fase 3 (vivo).

**Racional:**
- Sem dataset validado, não há como saber se o modelo aprende (evita "modelo no escuro")
- Walker exercita o contrato no-look-ahead cedo (risco técnico maior)
- Entregável tangível: relatório de backtest comparativo regras-fixas vs features

**Alternativas rejeitadas:**
- ❌ Modelo primeiro → sem dados, sem baseline, sem como validar
- ❌ Integração vivo primeiro → plugar score sem validação = risco em conta real

---

## D5 — Python = fonte de verdade, MQL5 = port (convenção do repo)

**Data:** 2026-12-16 · **Status:** herdados do projeto (não é decisão nova)

**Decisão:** todo algoritmo do VisionMap nasce testável em Python
(`VisionMap/python/`), MQL5 só recebe contratos prontos (JSON/score).
Segue `MT5_Robot_Architecture.md` e o padrão boom/gann/aurum já existente.

**Consequência:** nada de lógica de ML em MQL5; EA só consome `/ai/score`.

---

## D6 — Zonas: ZoneMap extraído é fonte primária; grid automático é fallback

**Data:** 2026-12-16 · **Status:** default (revisar na Fase 1)

**Decisão:** quando houver ZoneMap (extraído do mapa humano), ele manda.
Sem ZoneMap, o grid automático do `GannMap.mqh` (25H+10D) continua funcionando
como hoje — degradação graciosa, não quebra.

**Pergunta aberta (ver `PLAN-MASTER.md`):** na Fase 1, decidir se o walker
treina com ZoneMap, grid automático, ou ambos como features distintas.

**Resolução (2026-12-17):** **ambos entram**, com coluna `source`
(`zonemap`/`grid_auto`) no dataset. Manifest grava `source_counts`
(no período de 12m: grid_auto=7.875, zonemap=507 linhas). A coluna é
feature categórica para a Fase 2 — permite ao modelo aprender se confia
mais em zona extraída ou grid.

---

## D7 — Labels REJECT/BREAK/NONE, horizonte N barras

**Data:** 2026-12-16 · **Status:** default N=20 (revisar na Fase 1)

**Decisão:** classificar desfecho de cada zona×barra em:
- `REJECT`: preço tocou a zona e voltou ≥ X*ATR na direção oposta em ≤ N barras
- `BREAK`: preço atravessou a zona e fechou do outro lado ≥ Y*ATR em ≤ N barras
- `NONE`: nada disso em N barras

**Default:** N=20 barras M15 (~5h), X=0.5, Y=0.5 (ajustar conforme distribuição de labels — critério da Fase 1: nenhum label <5% nem >80%).

**Resolução (2026-12-17):** N=20 deu NONE=88,9% (falha do gate). Sondagens
mostraram que a cauda longa (BREAK/REJECT distantes) não cabia em 20 barras.
Ajuste: **`N_LABEL_BARS = 40`** (10h) + filtro de acionabilidade
`MAX_DIST_ATR = 6.0` (D14) → **REJECT 36,7% · BREAK 16,2% · NONE 47,1%**
(tudo entre 5–80%, gate passou). Thresholds X=Y=0,5 mantidos.

---

## D8 — Instalações mínimas por fase (nada antes de precisar)

**Data:** 2026-12-16 · **Status:** decidido

**Decisão:**
- Fase 0: `pip install opencv-python` (único)
- Fase 2: `pip install lightgbm`
- Fase 4: `pip install playwright` + `playwright install chromium`
- Tesseract (`winget`): **opcional, adiar** — MT5 dá preço↔pixel; REF_LEVELS já transcritos

**Racional:** venv já tem numpy/pandas/pytest/fastapi — Fase 1 e Fase 3 sem instalar nada.

---

## D9 — Gate de "origem em canto" descartado para diagonais

**Data:** 2026-12-16 · **Status:** decidido

**Decisão:** não exigir que diagonais nasçam de um canto do gráfico. O mapa real
tem **lattice de X** (linhas cruzando o chart inteiro), não só fans saindo de cantos.
Mantêm-se os gates: `support_px ≥ 30%` da diagonal esperada + razão Gann (±20%);
`anchor_point` é gravado no JSON mas **não** descarta linha.

**Racional:** o gate de canto mataria as linhas do lattice — metade do conteúdo
do mapa de referência.

**Alternativas rejeitadas:**
- ❌ Exigir origem em canto (spec original §6) → perde o X lattice
- ❌ Zerar o gate de suporte também → volta a aceitar linhas curtas/ruído

---

## D10 — Gate REF por taxa, não por igualdade das 26

**Data:** 2026-12-16 · **Status:** decidido

**Decisão:** validação usa `match_rate ≥ 0.7` (`ExtractConfig.ref_match_rate`);
na prática o mapa de referência dá **24/26 = 92,3%**.

**Racional:** as 26 caixas do eixo **não** são os 26 `REF_LEVELS` — o mapa desenha
níveis extras (`3835.315, 3694.852, 3569.158`) e omite `3580.000, 3560.000,
3440.000`. Exigir igualdade exiva falharia sempre; taxa com tolerância de meia-step
por nível é a comparação correta.

**Alternativas rejeitadas:**
- ❌ `matched == 26` → impossível por construção (caixas ≠ REF_LEVELS)
- ❌ Sem gate de REF → volta a aceitar qualquer linha (anti-alucinação D2 some)

---

## D11 — Exceção para zona larga (banda que atravessa o chart)

**Data:** 2026-12-16 · **Status:** decidido

**Decisão:** zona é aceita se `largura ≤ 10%` do chart **ou** ( `largura ≤ 20%`
**e** `altura ≥ 80%` ). A banda 1056–1204 tem 148px = **11,9%** de largura e
atravessa o chart inteiro.

**Racional:** sem a exceção, o gate `largura < 10%` rejeita a **zona mais
importante** do mapa de referência (a faixa de acumulação à direita).

**Alternativas rejeitadas:**
- ❌ Aumentar o limite global para 20% → passa a aceitar manchas grandes (ruído)
- ❌ Excluir a exceção e perder a banda → Z5 não entra no ZoneMap

---

## D12 — `line_quality()` como gate de diagonal (fundo aberto × traçado)

**Data:** 2026-12-16 · **Status:** decidido

**Decisão:** diagonal só entra se `drawn_frac ≥ 0.6` **e** `open_frac ≥ 0.3`,
medidos em 60 pontos amostrados ao longo da linha: fundo = vizinhança
perpendicular ±4..±8 com `mean > 170`; traçado = min(linha, ±1px) `< 150`.

**Racional:** substitui o gate de canto (D9) medindo a pergunta certa — *a linha
realmente está desenhada?* — em vez de *de onde ela nasce?*. Detecta linhas
presentes só no Hough (artefato) sem depender da geometria do fan.

**Alternativas rejeitadas:**
- ❌ Só `support_px` → Hough devolve segmentos longos em zonas escuras
- ❌ Gate de canto (D9) → incompatível com o lattice do mapa real

---

## D13 — Convenções de features congeladas na Fase 1

**Data:** 2026-12-17 · **Status:** decidido

**Decisão:** convenções fixas p/ todo o pipeline (walker → dataset → backtest):
- **Signo de `dist_atr`:** `(price − zone) / atr14` → zona **acima** do preço
  ⇒ `dist_atr < 0`. (A spec §9 tem uma linha invertida em relação à fórmula
  §4.1 — implementação segue a §4. `test_features.py` congela o sinal.)
- **`h1_bias`**: `sma21` vs `sma210` no H1, dead-zones idênticas às atuais
  (|d|<0,10·ATR ou |close−sma21|<0,05·ATR ou ATR≤0 → `neutral`).
- **`atr14`**: EWM alpha=1/14, min_periods=14 (mesma de `market_data.atr`).

**Racional:** congelar semântica antes do modelo (Fase 2) para features
não mudarem de sinal entre dataset e produção.

---

## D14 — Filtro de acionabilidade: só zonas ≤ 6·ATR do preço

**Data:** 2026-12-17 · **Status:** decidido

**Decisão:** `zone_walker.MAX_DIST_ATR = 6.0` — zona só vira linha do dataset
se `|price − zone| ≤ 6·ATR14` naquele passo.

**Racional:** o preço nunca alcança zona 20+·ATR em 40 barras; essas linhas
viram `NONE` trivial e inflavam a classe (gate de labels falhava). Filtro é
causal (usa só o estado atual, sem look-ahead).

**Alternativas rejeitadas:**
- ❌ Só aumentar N (labels) → NONE segue dominando, dataset inútil
- ❌ Aumentar tolerância X/Y → muda o significado do label, não ataca a causa

---

## D15 — Autocontenção total do VisionMap (nenhum import de estratégia antiga)

**Data:** 2026-12-17 · **Status:** decidido (user: "não quero nenhum
envolvimento com estratégia antiga")

**Decisão:** `VisionMap/python/` não importa `strategies.*`, `backtesting.*`
nem `tests.test_gann_map`. Tudo vendiado:
- `market_data.py`: `atr`, `ema`, `bias_direction` (réplica SMA21/210),
  `load_mt5_csv`
- `ref_levels.py`: os 26 REF_LEVELS (cópia do ground truth da Fase 0)
- `backtest_compare._reaction()`: regra `reaction()` embutida (8 linhas)
- `GannStrategyEngine` **não filtra por confluência** (só soma
  `3 + min(2, Confluence)` na confiança) — o gate ≥2 é do BOOM
  (`InpBoomMinConfluence`). Modo A fiel = toque + reaction, **sem gate**
  (`--min-confluence` default 0).

**Racional:** o VisionMap é um subsystema fechado; pode evoluir (modelo,
features) sem arrastar código legado nem mudar de comportamento quando a
estratégia antiga mudar.

---

## D16 — REF set por mapa: os rótulos do próprio mapa são o ground truth

**Data:** 2026-12-17 · **Status:** decidido (user: escolha entre 3 opções —
transcrição por mapa, gate por precisão, aceitar passed=False)

**Decisão:** `ref_levels.py` passa a expor `map_calibration(path)` →
`(ref_levels, time_anchors)` por mapa (dispatch por substring do stem):
- principal: `REF_LEVELS` (26) + `TIME_ANCHORS` — inalterado;
- `mapa big view`: `REF_LEVELS_BIG_VIEW` (19 rótulos transcritos do próprio
  mapa) + `TIME_ANCHORS_BIG_VIEW` (3 caixas do eixo de datas, ano '26).

**Racional:** o fit ref-driven (`fit_price_scale` maximiza matches de refs) só
é verdadeiro quando os refs SÃO os rótulos do mapa. Com refs esparsos (big
view desenha 10 dos 26 níveis do principal) o fit vira "guloso": o atual dava
b=4401.8 vs real b≈4306.5 (**erro +113** no JSON de preço). Existem fits com
score 19 que contradizem os rótulos do MT5 (em y=85 dariam valor não-múltiplo
de 25, impossível na escala) — **nunca usá-los**: passariam o gate com preços
falsos. Com eixo honesto o big view no máximo dava 16/26 = 0.615 < 0.7 com o
ref set antigo (não era bug de fit: o mapa não desenha aqueles 10 níveis).

**O que NÃO muda:** o gate D2/D10 continua `match_rate ≥ 0.7` com meia-step;
o que muda é o ref set por mapa, não o limiar. Detalhes e medições em
`HANDOFF-REF-BIGVIEW.md`.

---

## D23 — Gate AI em todos os engines e fail-mode configurável

**Data:** 2026-12-17 · **Status:** decidido e implementado

**Decisão:** o score da IA é consultado no loop de candidatos
(`Quan5.mq5:1225-1240`, idem Quan6) imediatamente antes de `risk.Approve`,
para **todos** os 7 engines — não só `EntryStrategyEngine`. Rejeição grava
`EVENT_AI_GATE`; score e `latency_ms` vão para o scoreboard. Falha de
API/modelo é configurável por `InpAIFailMode`: `STUB` (default, comportamento
anterior) ou `BLOCK` (bloqueia entradas; usar em live). `InpAIEnabled=false`
continua sendo o rollback.

**Racional:** um gate que cobre só um engine deixa os outros 6 operando sem
IA; e fallback fixo `approve=true` em live opera às cegas quando a API cai.
Corresponde às decisões D18/D20 do `PLAN-EVOLUCAO.md`.

**Alternativas rejeitadas:**
- ❌ fallback `approve=true` fixo em live → risco sem aviso
- ❌ portar features para MQL5 → divergência de cálculo (D5)

---

## Checklist de revisão antes de cada fase

Antes de iniciar a fase N:
- [ ] Critério de "pronto" da fase N-1 cumprido (ver `PLAN-MASTER.md`)
- [ ] Instalações da fase N em `INSTALLS.md` feitas
- [ ] Contratos de `architecture/data-contracts.md` atualizados se mudou schema
- [ ] Decisões novas registradas aqui com data e racional
