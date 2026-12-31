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

## D24 — Gates de confluência da B-heur (definições + vereditos)

**Data:** 2026-12-18 · **Status:** protocolo implementado; gates 1–2 avaliados

**Decisão:** evoluir a B-heur (`B_heuristica`) adicionando sinais de
confluência como **filtro AND sobre a R1** (baseline intacta; o gate só
restringe — nunca troca de lado), 1 gate por vez, com os 3 mandamentos
do `HANDOFF-HEUR-GATES-2026-12-17.md`: (1) regra causal só com barra
fechada; (2) teste no-look-ahead (spike futuro não muda o passado);
(3) backtest com custos (spread 0.20) antes de manter. KEEP exige
`netR ≥ baseline E PF ≥ baseline`, `n_trades ≥ 50` (senão
**inconclusivo**, não DROP) e `maxDD ≤ 1.2× baseline`, sempre no mesmo
harness (`VisionMap/python/sweep_gates.py`). Tudo vendorado em
`VisionMap/python/heur_gates.py` (D15). Vereditos acumulados em
`Docs/status/HEUR-GATES-20261217.md`.

**Definições congeladas dos gates:**
- **`liq_sweep`** (mestre, §4 do handoff): pivô fractal 2-2 estrito;
  sweep = wick além + fecho de volta (BOS fica de fora); evento nas
  últimas 3 barras M15 (`pos+2 ≤ j ≤ i`); lado a favor (LONG varre LOW,
  SHORT varre HIGH); pivô varrido = mais recente confirmado do lado;
  separação ≥ 0.5·ATR do vizinho confirmado. Parâmetros calibráveis
  (§8): janela 2–6, sep 0.5→0.25·ATR.
- **`sr_strength`**: `touch_count_200 ≥ 3` ∧ `touch_rejected_before ≥ 0.5`
  ∧ `touch_broken_before ≤ 0.25` — "baixo" do handoff congelado aqui como
  ≤ 0.25 dos toques resolvidos (definição mínima; toques retro-causais de
  `feature_builder.touch_stats/touch_fractions`).

**Vereditos (spread 0.20, baseline R1 pura = 169 trades / PF 1.21 /
netR +24.22 / maxDD 21.83):**
- `liq_sweep` → **DROP** (default inconclusivo n=42; grade §8: todas as
  configurações conclusivas com PF 0.58–0.83 e netR negativo)
- `sr_strength` → **DROP** (n=60 ≥ 50, PF 0.70, netR −14.26)

**Alternativas rejeitadas:**
- ❌ gate substituir partes da R1 → violaria subconjunto e a baseline
- ❌ concluir DROP no `liq_sweep` default sem calibrar (n=42 < 50) → §8
  exige calibrar janela/sep antes de concluir

---

## D25 — Gate `ote`: definição mínima da retramação Fibonacci (OTE)

**Data:** 2026-12-18 · **Status:** decidido (definição mínima
congelada ANTES de implementar — §5/§9 do handoff exigem Fib mínimo
registrado aqui antes do código)

**Decisão:** filtro AND sobre a R1 (protocolo D24). A zona da R1 passa
se o **preço da zona** (`level`) estiver na banda OTE da **perna de
swing fractal mais recente confirmada até a barra `i`**, na orientação
do sinal:

- **Pivôs:** fractal 2-2 estrito (`heur_gates.pivots_2_2`, paridade de
  lag-2 com `feature_builder.swing_*`) — **confirmados** com
  `pos + 2 <= i` antes de formar a perna.
- **Perna (leg):** par pivô-baixo→pivô-alto (mais recente) para LONG,
  pivô-alto→pivô-baixo (mais recente) para SHORT; `confirm = pos do
  pivô final + 2` (fica conhecida só quando ambos confirmados).
- **Banda OTE (Fib mínimo congelado):** retramação `r ∈ [0.618, 0.79]`
  da perna:
  - LONG: `r = (swing_high − level) / (swing_high − swing_low)`
  - SHORT: `r = (level − swing_low) / (swing_high − swing_low)`
- **Perna mínima:** `swing_high − swing_low >= 1.0 · ATR[i]` — perna
  minúscula não gana Fib (nível em preço seria ruído).
- **Lado:** só a perna a favor do sinal (LONG usa perna de alta,
  SHORT perna de baixa); sem perna confirmada → gate fechado.

**Racional:** OTE (Optimal Trade Entry) é a zona 61.8–79% da
retramação do último impulso — o padrão clássico de Fibonacci. Definir
a banda e a perna mínima aqui mantém o gate causal (só pivôs já
confirmados em `i`) e testável com dados sintéticos. Sem perna mínima,
swings de 1 tick gerariam bandas triviais (qualquer zona passaria).

**Alternativas rejeitadas:**
- ❌ banda `[0.5, 0.79]` ou `[0.618, 0.886]` → mais larga, dilui a
  seleção do OTE; 0.618–0.79 é o padrão (fibo 61.8–79)
- ❌ usar `swing_high`/`swing_low` ffill direto do `feature_builder`
  sem pareamento → não identifica QUÉ perna (alta/baixa) nem a ordem
  dos dois pivôs; parar os pares é mais explícito e testável
- ❌ perna mínima sem ATR (ex.: 50 ticks fixos) → não se adapta à
  volatilidade do XAUUSD M15
- ❌ checar o preço da barra na banda (não só a zona) → mistura
  gating de zona com timing de entrada; a R1 já tem a confirmação
  `_reaction` — o gate só restringe a ZONA

**Veredito (2026-12-18, spread 0.20, baseline R1 = 169 / PF 1.21 /
netR +24.22):** `ote` → **INCONCLUSIVO** (n=27 < 50; PF 0.59,
netR −8.90). Gargalo: banda OTE — 51 dos 591 sinais R1 passam, viram
27 trades. Decisão do usuário: registrar INCONCLUSIVO e seguir ao
gate 4 sem calibrar (harness só calibra `liq_sweep`; nenhuma faixa
calibrável foi sanada aqui). Se retomar: grade banda × perna mínima
com D25 amendado antes. Evidência: `SWEEP-GATES-ote-20261218.md`.

---

## D26 — Gate `ob_fvg`: definição mínima de OB/FVG

**Data:** 2026-12-18 · **Status:** decidido (definição mínima congelada
ANTES de implementar — mesmo protocolo do D25: §5/§9 do handoff exigem o
port registrado aqui antes do código)

**Decisão:** filtro AND sobre a R1 (protocolo D24). A zona da R1 passa
se existir uma **estrutura de direção a favor** — **OB ou FVG** (OR
entre os dois tipos; `ob_fvg` é a união) — válida na barra `i` fechada e
a distância ≤ `OB_FVG_MAX_DIST_ATR = 0.25 · ATR[i]` do preço da zona
(`level`):

- **FVG** (port de `aurum/structure.py::find_fvgs:97-127`): gap de 3
  barras `k, k+1, k+2` com a **3ª barra ≤ i** (`k+2 ≤ i` — o gap só
  existe quando a 3ª barra fecha):
  - bull: `low[k+2] > high[k]` → zona `[high[k], low[k+2]]`;
  - bear: `high[k+2] < low[k]` → zona `[high[k+2], low[k]]`;
  - idade: `i − (k+2) ≤ FVG_MAX_AGE_BARS = 48` (constante
    `MAX_ZONE_AGE_BARS` de `structure.py:6`, a mesma que `choose_zone`
    aplica — sem ela um gap de meses atrás "conflui" com qualquer
    revisita do preço).
- **OB** (port de `boom/confluence.py::_ob_zone:84-103`): envelope do
  **último pivô 2-2 confirmado** do lado (`pos + 2 ≤ i`):
  - LONG: último pivot low com `close[i] > lvl_low` →
    `[min(low[pos−1..pos+1]), max(high[pos−1..pos+1])]`;
  - SHORT: último pivot high com `close[i] < lvl_high` → envelope idem;
  - "último" = fiel ao `_ob_zone`, que devolve só o pivô mais recente
    (sem janela de idade além da confirmação — o pivô mais recente é
    recente por construção).
- **Distância:** `0` se `level` dentro da zona; senão
  `min(|level − bottom|, |level − top|)` (mesma métrica de
  `choose_zone.dist`).
- **Lado:** só estrutura a favor do sinal (LONG → bull, SHORT → bear);
  sem estrutura válida → gate fechado.

**Racional:** OB (bloco de ordem antes do impulso) e FVG (gap de 3
barras) são os dois sinais de estrutura que o repo já implementa:
`_ob_zone` é gate do BOOM, `find_fvgs` + `choose_zone` são o caminho
clássico do AURUM. A distância 0.25·ATR congelada no handoff §5 mantém
o gate apertado sobre a linha do mapa. Tudo causal: FVG conhecido só na
3ª barra, pivô do OB só quando `pos+2 ≤ i`.

**Alternativas rejeitadas:**
- ❌ OB **e** FVG obrigatórios juntos (AND entre tipos) → o handoff
  escreve "OB/FVG" (união); exigir coincidência dos dois descartaria a
  maioria dos sinais sem base no plano
- ❌ FVG sem janela de idade → gaps antigos confluiriam com revisitas
  de preço; `choose_zone` já filtra 48 barras na origem
- ❌ checar a barra de entrada na banda (não só `level`) → mesmo
  argumento do D25: o gate restringe a ZONA, o timing é da R1
- ❌ envolver qualquer pivô antigo (não o último) → `_ob_zone` devolve
  só o mais recente; "último" está no handoff §5

**Veredito (2026-12-18, spread 0.20, baseline R1 = 169 / PF 1.21 /
netR +24.22):** `ob_fvg` → **DROP** (n=135 ≥ 50 = conclusivo; PF 1.13,
netR +11.94, maxDD 26.93 > 1.2× baseline). Aperta pouco (mantém 80%
dos trades) e os mantidos rendem menos que a média da R1 — OB/FVG a
favor da linha do mapa não separa lucrativos nesta amostra. Sem
calibração sancionada (só `liq_sweep` tem grade §8). Evidência:
`SWEEP-GATES-ob_fvg-20261218.md`.

---

## D27 — Gate `rsi_div`: definição mínima da divergência RSI

**Data:** 2026-12-18 · **Status:** decidido (definição mínima congelada
ANTES de implementar — §5 linha 5 do handoff manda portar o RSI de
`boom/decision.py` e §8 exige definição mínima registrada aqui antes do
código, como D25/D26)

**Decisão:** filtro AND sobre a R1 (protocolo D24). A zona da R1 passa
se houver **divergência RSI a favor do sinal** no **par dos dois pivôs
fractais 2-2 mais recentes do lado**, com ambos confirmados até a barra
`i`:

- **RSI:** Wilder `period=14`, port de `boom/decision.py::rsi:18-41`
  (vendorado como `heur_gates.rsi_series`, pré-computado 1× por run;
  paridade com a origem: `50.0` se `len < period+1`, seed = médias dos
  primeiros `period` deltas, suavização Wilder `(avg·13 + atual)/14`,
  `100.0` se `avg_loss == 0`).
- **Pivôs:** fractal 2-2 estrito (`pivots_2_2`) do lado — LONG usa
  pivot lows, SHORT pivot highs. Par = **dois mais recentes confirmados**
  (`pos + 2 <= i`); sem par → gate fechado. Mesmo precedente do D25/D26:
  estrutura mais recente, sem janela de idade além da confirmação.
- **RSI real:** o pivô anterior do par precisa de `pos >= 14` (antes
  disso a origem devolve o placeholder `50.0` — não comparável).
- **Divergência (estrita):**
  - LONG (+1): `low[p2] < low[p1]` (fundo de preço mais baixo) **∧**
    `rsi[p2] > rsi[p1]` (fundo de RSI mais alto) → divergência de alta;
  - SHORT (-1): `high[p2] > high[p1]` (topo de preço mais alto) **∧**
    `rsi[p2] < rsi[p1]` (topo de RSI mais baixo) → divergência de baixa.
  RSI amostrado nas **barras dos pivôs** (`p1 < p2 <= i-2 <= i` — causal).
- **Lado:** só a divergência a favor do sinal. `zone`/`level` ignorados
  (propriedade de mercado, como `liq_sweep`).

**Racional:** divergência RSI clássica — preço faz extremo novo, o
oscilador não confirma (momento enfraquece). O port só existe do RSI
(`rsi` em `decision.py`); a divergência em si não tem precedente no
repo, por isso a definição mínima vai primeiro (§8). Pivôs lag-2 são os
mesmos do resto dos gates (paridade `feature_builder.swing_*`); par
"dois mais recentes" mantém o gate estado-atual e causal.

**Alternativas rejeitadas:**
- ❌ janela de idade para o par → handoff §5 não pede; precedente
  D25/D26 é só confirmação; se o default sair inconclusivo, anotar
  pendência como ote (sem calibração sancionada p/ este gate)
- ❌ exigir RSI em sobrecompra/sobrevenda no 2º pivô (ex. RSI < 30) →
  não está no §5; adiciona critério extra ao gate
- ❌ qualquer par divergente na história (não os dois mais recentes) →
  o gate ficaria preso numa div antiga; "mais recentes" fecha no
  estado atual da estrutura
- ❌ igualdade nos extremos (`<=`/`>=`) → igualdade não é divergência;
  estrito
- ❌ amostrar RSI na barra de confirmação (`pos+2`) em vez do pivô →
  o ponto canônico da div é o próprio pivô; ambos são ≤ i, mas o pivô
  é o valor clássico

**Veredito (2026-12-18, spread 0.20, baseline R1 = 169 / PF 1.21 /
netR +24.22):** `rsi_div` → **INCONCLUSIVO** (n=42 < 50; PF 1.87,
netR +21.26, maxDD 6.58, WR 42.9%). Gargalo: a div estrita nos dois
pivôs mais recentes mantém só 42 dos 169 trades. Diagnóstico: qualidade
dos mantidos é alta (PF 1.87 vs 1.21, maxDD 6.58 vs 21.83), mas netR
+21.26 < +24.22 — mesmo com n ≥ 50 o KEEP reprovaria no netR. Sem
calibração sancionada (só `liq_sweep` tem grade §8; D27 não congelou
parâmetro calibrável) — mesmo caminho do D25: registrar INCONCLUSIVO
e seguir no ciclo. Se ao fim dos 7 gates o `rsi_div` importar,
retomar com amend em D27 (parâmetro calibrável + grade).
Evidência: `SWEEP-GATES-rsi_div-20261218.md`.

---

## D28 — Gate `ma_cross`: definição mínima do cruzamento de MAs

**Data:** 2026-12-18 · **Status:** decidido (definição mínima congelada
ANTES de implementar — §5 linha 6 do handoff, mesmo protocolo do
D25–D27; precedência do "ou" confirmada pelo usuário em 2026-12-18)

**Decisão:** filtro AND sobre a R1 (protocolo D24). A zona da R1 passa
se **(A) `ema9_21_state` a favor ∧ cruzamento fresco** OU **(B)
`h1_bias` alinhado**:

- **Ramo A (M15):** `ema9_21_state[i] == direction` — estado já
  computado causalmente em `feature_builder.py` (EMA9 − EMA21 contra a
  dead-zone `0.05·ATR14` → +1/−1/0) — **∧** cruzamento fresco: a
  **última** mudança de estado (`state[j] ≠ state[j−1]`) caiu na
  janela `j ∈ [i−K+1, i]`, com `K = 6` default (§5: "últimos K≤6
  barras"; calibrável 1–6). Como `state[i] == direction`, a última
  troca da janela é necessariamente *para* `direction` (se houvesse
  troca depois dela, `state[i]` seria outro valor).
- **Ramo B (H1):** `h1_bias[i] == direction` — bias SMA `fast=21` /
  `slow=210` de `market_data.bias_direction` mapeado para a M15 pelo
  último H1 **fechado** ≤ fecho da barra i
  (`feature_builder._map_h1_bias`, já causal); `neutral` (0) não passa.
- **Leitura congelada:** `(A ∧ fresco) ∨ B` — o ramo B passa sozinho,
  mesmo com `ema9_21_state` oposto ou em zona morta (a leitura literal
  do "A **E** B **ou** C" do §5; a alternativa `state ∧ (fresco ∨ h1)`
  foi rejeitada — ver abaixo).
- **Sem H1:** `FeatureBuilder` construído sem `h1` zera `h1_bias` → o
  ramo B nunca passa (só o ramo A).
- **Lado:** os dois ramos exigem `direction` (+1 LONG / −1 SHORT);
  `zone`/`level` ignorados (propriedade de mercado, como `liq_sweep`).

**Racional:** o §5 manda cruzamento de MA a favor — `ema9_21_state`
(M15) é o cruzamento rápido e `h1_bias` (SMA21/210 no H1) é o
alinhamento de maior timeframe; ambos já existem, são causais e não
têm port externo (`feature_builder.py:74-80`, `market_data.py`) — a
origem do port citada no §5 é justamente o próprio VisionMap.
"Fresco" evita travar no gate um estado antigo sem momentum novo.

**Alternativas rejeitadas:**
- **leitura `state ∧ (fresco ∨ h1)`** — rejeitada pelo usuário em
  2026-12-18: sem parênteses no §5, o "ou" fica como ramo próprio e o
  `h1_bias` continua funcional mesmo com o EMA9/21 oposto; na outra
  leitura `h1_bias` nunca dispensaria o state M15
- **exigir os dois ramos juntos (A ∧ B)** — mais apertado que o §5,
  que explicita "ou"
- **janela de frescor maior que K=6** — §5 congela "K≤6 barras"; 6 é o
  default mais permissivo dentro do teto
- **fresco = cruzou para o lado OPPOSTO nos últimos K** (sinal de
  reversão) — o §5 acopla "cruzamento fresco" ao ramo "state a favor";
  cruzamento oposto contradiz o enunciado
- **contar `state[0]` como mudança** — `state[0]` é sempre 0 (EMA9 =
  EMA21 na primeira barra); mudança só a partir de `j ≥ 1`
- **zona morta (state=0) como "a favor"** — 0 é dead-zone
  (`EMA_STATE_DEAD_ATR`), não é direção

**Veredito (2026-12-18, spread 0.20, baseline R1 = 169 / PF 1.21 /
netR +24.22):** `ma_cross` → **KEEP** (n=131 ≥ 50 — conclusivo; PF 1.29
≥ 1.21, netR +25.45 ≥ +24.22, maxDD 11.73 ≤ 26.20 = 1.2× baseline,
WR 35.1% vs 33.1%). Primeiro KEEP dos 7 gates: o gate mantém 131/169
trades e melhora **todos** os critérios congelados (netR +1.23R,
PF +0.08, maxDD cortado quase pela metade). Default já é conclusivo —
sem calibração. 10 testes novos (suíte 181 passed) + spike em
`test_no_lookahead.py`. Evidência: `SWEEP-GATES-ma_cross-20261218.md`.

---

## D29 — Gate `ltf`: definição mínima do contexto de timeframe menor (M5)

**Data:** 2026-12-18 · **Status:** decidido (definição mínima congelada
ANTES de implementar — protocolo do D25–D28; §5 linha 7 do handoff manda
a definição mínima aqui antes do código)

**Decisão:** filtro AND sobre a R1 (protocolo D24). A zona da R1 passa
se o **último candle M5 fechado** mapeado para a barra M15 `i` estiver
**a favor do sinal** por **(A) EMA9 M5** OU **(B) barra de reação M5**
(leitura do "EMA9 M5 **ou** barra de reação" do §5 — "ou" como ramo
próprio, mesmo precedente do D28):

- **Mapeamento (só por fechamento):** a barra M15 `i` fecha em
  `m15_close = index[i] + 15min`; o M5 escolhido é o **último** cujo
  fechamento `time + 5min ≤ m15_close` (`searchsorted(...,
  side="right") − 1` — paridade com o mapeamento causal de
  `feature_builder._map_h1_bias`, que usa o último H1 fechado ≤ fecho
  da M15). Sem M5 fechado ≤ `m15_close` (início da amostra) ou sem
  dataset `m5` → **gate fechado** (precedente do ramo "sem H1" do D28).
- **Ramo A — EMA9 M5:** `close_m5[k]` contra a EMA9 das closes M5
  (`market_data.ema` = `ewm(span=9, adjust=False)` — mesma convenção de
  `feature_builder.py:135`), pré-computada 1× por run. LONG exige
  `close > ema9`; SHORT `close < ema9` (estrito; igualdade não passa).
- **Ramo B — barra de reação M5:** espelho do `_reaction`
  (`backtest_compare.py:64-74`) aplicado à vela M5 `(o,h,l,c)` escolhida
  contra `level` (preço da zona da R1) com
  `tol = TOL_ATR_MULT · ATR15[i] = 0.25·ATR[i]` — o ATR da própria barra
  M15 de entrada (a reação é a confirmação da linha na escala em que a
  R1 foi montada): LONG = `low ≤ level + tol ∧ close > level ∧ close ≥
  open`; SHORT espelhado (`high ≥ level − tol ∧ close < level ∧ close ≤
  open`). `level` ausente/não-finito → ramo B fechado (ramo A segue
  sendo avaliado). Função vendorada no `heur_gates` (D15 — não importa
  `backtest_compare`, que já importa os gates: circular).
- **Leitura:** `(A) ∨ (B)` — ramo B passa sozinho, mesmo com a EMA9 M5
  oposta (leitura congelada, como o D28).
- **Lado:** só a favor do sinal (`direction` +1/−1; 0 → fechado).

**Racional:** o §5 pede "último candle M5 **fechado** ≤ fechamento da
M15 i a favor (EMA9 M5 ou barra de reação)" — os dois ramos são
literalmente as duas opções escritas no handoff. O dataset
`dataset/XAUUSD_M5.csv` existe (100001 barras, 2025-07-18 → 2026-12-15,
mesmo período da M15). EMA9 é o cruzamento rápido clássico do M5 e a
reação espelha a própria confirmação da R1 (`_reaction`) uma timeframe
abaixo — nenhuma das duas tem port externo pendente: a reação já é do
VisionMap, a EMA usa a convenção do repo. Tudo causal: o M5 só entra
depois de fechar e o mapeamento nunca olha adiante do fecho da M15 i.

**Alternativas rejeitadas:**
- ❌ mapeamento por índice fixo (barra M15 i → 3i M5) ou por open time
  do M15 → gaps/desalinhamento entre séries; o handoff congela
  "mapeamento só por fechamento (`time+5min ≤ m15_close`)"
- ❌ aceitar o M5 **em formação** (`time ≤ m15_close` sem fechar) →
  lookahead; por isso o critério é `time + 5min ≤ m15_close` e o teste
  dedicado é spike **M5-futuro**
- ❌ "a maioria dos M5 da última M15" ou janela de 3 M5 a favor → o §5
  diz "último candle M5 fechado" — um candle, o mais recente fechado
- ❌ exigir os dois ramos juntos (A ∧ B) → o §5 escreve "ou"; precedente
  do D28 (leitura congelada como ramo próprio)
- ❌ EMA9 sobre typical price, highs ou lows → EMA clássica de closes
  (paridade `market_data.ema` usada em todo o repo)
- ❌ tol da reação = `HEUR_MAX_DIST_ATR` (1.0·ATR) → a confirmação da
  R1 usa `TOL_ATR_MULT` (0.25·ATR, `_reaction`/`gen_mode_heuristic`);
  espelho fiel, não critério novo
- ❌ reação M5 medida com ATR M5 → a reação confirma a linha do mapa na
  barra de entrada; `ATR15[i]` é a escala congelada da R1 (D24–D28)
- ❌ mapear o M5 "mais próximo" do fecho M15 (tolerância de 1 barra) →
  poderia escolher um M5 fechado **depois** do fecho M15 = lookahead

**Veredito (2026-12-18, spread 0.20, baseline do mesmo run = 177 /
PF 1.08 / netR +9.44 / maxDD 21.49 — baseline nova por causa do fix
`dfbde33` em `zone_sources`, que reativou as diagonais do zonemap;
ver nota em `HEUR-GATES` §baseline):** `ltf` → **KEEP** (n=173 ≥ 50 =
conclusivo; PF 1.09 ≥ 1.08, netR +10.46 ≥ +9.44, maxDD 20.47 ≤ 25.79 =
1.2× baseline, WR 32.9% vs 32.8%). Mantém 173/177 trades (97.7%) e os 4
descartados puxavam o resultado para baixo: descartá-los sobe +1.02R e
corta ~1R do maxDD. Port `LtfCtx` + 11 testes novos + spike M5-futuro
dedicado (suíte 214 passed). Evidência:
`SWEEP-GATES-ltf-20261218.md`.

---

## D30 — Multi-zonemap no walker (Fase C parte 1): N mapas na mesma R1

**Data:** 2026-12-18 · **Status:** decidido + implementado (commit
`e9c1b25`, suíte 222 passed; decisão de produto registrada ANTES do
código no bloco de estado do dia)

**Decisão:** o `zone_walker` passa a aceitar **N zonemaps**
(`--zonemap nargs='+'`) costurados por `MultiZoneSource`, mantendo o
contrato de 1 mapa intocado:

- **Ids prefixados por fonte:** `<stem>:<id>` quando há N mapas
  (`Zone.source = stem`); com 1 mapa, id sem prefixo (regressão zero
  para os runs atuais).
- **Zonas só das fontes ativas na janela:** cada mapa entra com o seu
  próprio recorte temporal; `touch_counts_at` une as máscaras com
  `range_lo` **por mapa** (uma diagonal do mapa A não conta toque antes
  da própria janela do mapa A — cobre o caso das diagonais).
- **`Zone.step` por zona:** `dist_step` usa o `step` do mapa dono da
  zona (não o da primeira fonte) — correto no overlap de mapas com
  escalas de tempo diferentes.
- **Nós em união** das fontes; `build_sources` escolhe `ZoneMapSource`
  (1 mapa, sem prefixo) ou `MultiZoneSource` (N, nome = stem);
  `feature_builder._touch_mask` (refator de `_line_touch_count`) com
  `map_context` preferindo `touch_counts_at`.
- **Manifest** do walker lista `zonemaps[]` no modo multi.

**Racional:** a Fase 5 (merge+retrain) estava bloqueada porque o
`zonemap_ref` cobre só 25nov–20dez (2 meses) e o walk-forward congelado
exige >6 (`MIN_TRAIN_MONTHS=6`). Direção do usuário em 2026-12-18: destravar
com **"os dois"** — Fase C (multi-zonemap) + auto-zonemap dos extremos —
e **nada de `grid_auto`**. Multi-zonemap permite somar o mapa da aula
(ao vivo) com mapas gerados para a janela longa sem regenerar nenhum
dos humanos.

**Alternativas rejeitadas:**
- ❌ regenerar o `zonemap_ref` humano para 12 meses → inviável: os
  mapas humanos são imagens com janela fixa; não existe fonte humana
  para meses anteriores
- ❌ retomar `grid_auto` → decisão congelada do usuário revertida
  explicitamente ("nada de grid_auto")
- ❌ relaxar `MIN_TRAIN_MONTHS=6` → gate estatístico congelado; não
  mexer em gate para destravar conveniência
- ❌ merge por concatenação das zonas em um mapa só → perderia
  `range_lo`/`step` por mapa (diagonais contariam toque fora da
  janela; `dist_step` errado no overlap)

---

## D31 — Auto-zonemap por extremos (Fase C parte 2): gerador abre o "só mapa humano"

**Data:** 2026-12-18 · **Status:** decidido + implementado
(`VisionMap/python/auto_zonemap.py`, `test_auto_zonemap.py` 3 testes,
suíte 225 passed)

**Decisão:** fonte de zonemap **pode ser gerada automaticamente** desde
que emita o **mesmo contrato `visionmap.zonemap.v1`** dos mapas humanos
(`zonemap_ref.json` / `zonemap_xuusd_aula.json`) — o walker consome sem
diferença (`ZoneMapSource`). Isto reabre a premissa anterior de "só
mapa humano" como **restrição de origem**; o contrato, não a origem, é
o gate. **Sem `grid_auto`** (mantém a decisão congelada do usuário).

Algoritmo (causal, por janela `start`/`end` — **semântica de janela =
mesma da aula**: só barras `<= end` entram, dado futuro nunca aparece):

- **Pivots fractais 2-2** (`heur_gates.pivots_2_2`) na janela;
- **Horizontais:** clusters de níveis de pivot com ≥ `min_touches`
  toques, preço = mediana do cluster, ordenadas por preço desc;
- **Diagonais:** pares de pivots (mesmo tipo) com separação mínima,
  linha pontuada pela contagem de outros pivots que tocam a reta (tol em
  ATR), top-N por toques;
- **Nós:** interseções analíticas **DxH / DxD / DxV** (só nós
  envolvendo diagonal), mesmo cálculo de `zone_extractor.add_nodes`
  (dedupe 4 px);
- **Escalas sintéticas** `price_scale`/`time_scale` coerentes com o
  range da janela (canvas sintético 1262×696, ROI fixo) para
  `ZoneMapSource` interpolar preço por barra; `validation.passed=true`.

**Racional:** o payoff da Fase 5 exige zonemap para **12 meses** e só
existe mapa humano para a janela da aula; gerar por extremos com o
mesmo contrato permite rodar `zone_walker --zonemap <auto...>` (modo
multi com a aula, D30) sem inventar formato novo. Pivots 2-2 já são a
definição de extremos usada pelos gates (D24–D28), então o gerador
usa a mesma base causal do resto do pipeline.

**Alternativas rejeitadas:**
- ❌ `grid_auto` (grade de níveis) → decisão do usuário: nada de
  grid_auto; gerador tem que sair **igual aos humanos** (extremos)
- ❌ formato novo `auto.v1` / schema separado → exigiria port em
  `ZoneMapSource` e no walker; o contrato v1 já cobre o que o walker
  lê
- ❌ janela rolante sem `end` fixo (dados "até hoje") → lookahead em
  backtest; a semântica congelada é a da aula (causal, `<= end`)
- ❌ toques por proximidade de preço em vez de pivots → pivots 2-2 é a
  definição de extremos já vendorada (`heur_gates`) e testada nos gates
- ❌ extrair extremos das imagens do usuário (`magic/`, `zone_extractor`)
  → fica para depois; imagens novas são stream B, o gerador usa a
  série de candles

---

## Checklist de revisão antes de cada fase

Antes de iniciar a fase N:
- [ ] Critério de "pronto" da fase N-1 cumprido (ver `PLAN-MASTER.md`)
- [ ] Instalações da fase N em `INSTALLS.md` feitas
- [ ] Contratos de `architecture/data-contracts.md` atualizados se mudou schema
- [ ] Decisões novas registradas aqui com data e racional
---

## D32 — Laço de aprendizado: treino = walker; scoreboard = avaliação/drift (Fase C)

**Data:** 2026-12-19  **Status:** decidido

**Decisão:** separar papeis do aprendizado: (1) **treino** do modelo usa o
dataset gerado pelo walker (`zone_dataset_*.csv`); **scoreboard/log** de
decisões (`zone_decisions.csv` + resolver de outcomes) serve para
**avaliação, drift/guard e gatilho**, não vira linha de treino. O guard
em `ai_drift` grava `retrain_request.json` e pausa a IA (`pauseAI`); um
consumidor (`run_weekly_retrain.consume_request`, disparado por CLI
`--consume-request` ou pelo loop da API a cada ~300s) roda o retrain e
**só então** emite `resumeAI` — o EA só destrava com `resumeAI`
explícito. Ack = request apagado após audit gravado; falha
(`SystemExit`/exceção) incrementa `attempts` (máx 3) e re-tenta; ao 3º
erro abandona (apaga) e ainda assim emite `resumeAI` para não travar a
IA. Dataset: preferir o mais recente com schema completo (25 features).
`zone_dataset_20261217.csv` (12m, gate PASS 17/12) não tem as 3 colunas da
Fase 2a (`node_dist_atr/touch_h_200/touch_d_200`); enquanto a Fase D não
destrava refresh por zonemap longo, usar dataset fase5 com schema completo
(ex.: `datasets/fase5/zone_dataset_20261219.csv`). `--refresh-dataset` segue
bloqueado (zonemap_ref ~25 dias < `MIN_TRAIN_MONTHS=6`).

**Racional:**
- walker garante features/labels causais e reprodutíveis (fonte de
  treino auditável); o log de produção tem distribuição/ruído diferentes
  e sem rótulo causal equivalente — misturar vira vazamento/viés
- pause/resume acoplado ao consumo evita IA operando em drift sem
  pedido de retrain pendurado, e evita deadlock (resume mesmo em
  abandono, com audit)
- limite de tentativas evita loop infinito em falha estrutural
  (ex.: dataset curto vs walk-forward)

**Alternativas rejeitadas:**
- ❌ Treinar direto no `zone_decisions.csv` resolvido — rótulo de
  produção não equivale ao label causal do walker; contamina o treino
- ❌ Retomar IA antes do retrain terminar — anula o pause do guard
- ❌ `--refresh-dataset` agora — zonemap_ref curto (25 dias) quebra
  walk-forward; depende da Fase D (bigmap/auto-zonemap)
- ❌ Retry infinito — falha estrutural ficaria presa; abandono +
  `resumeAI` + audit preserva operação e evidencia o erro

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

---

## D36 - Gates padrao da R1: ma_cross E ltf (sweep conjunto KEEP)

**Data:** 2026-12-19  **Status:** decidido

**Decisao:** os dois gates KEEP entram como filtro AND PADRAO da R1,
constante unica `DEFAULT_HEUR_GATES = ("ma_cross", "ltf")` em
`heur_gates.py`, aplicado nos dois lados:
1. **backtest:** `--heur-gate` de `backtest_compare` passa a ter default
   `ma_cross,ltf` (string vazia continua = R1 pura p/ comparar);
2. **vivo:** `signal_r1.heuristic_signal_at` ganha `gates`/`gate_ctxs`
   (mesmo `apply_gates` do backtest, AND, so restringe) e
   `LiveFeatureService.r1_signal` aplica os default com **contextos
   incrementais** — `build_gate_contexts` roda 1x por barra nova
   (cache_key do builder), m5 buscado 1x nessa janela; sem dataset m5 o
   gate fecha (D29, precedente "sem H1" do D28).
**Paridade obrigatoria:** o teste `test_parity_with_backtest` roda os
dois lados com os MESMOS gates/contextos — sem isso o vivo
dessincroniza do backtest.

**Racional:** sweep conjunto `sweep_gates --gate ma_cross,ltf --spread
0.20` (2026-12-19, MESMO harness, baseline R1 pura do mesmo run,
relatorio `Docs/status/SWEEP-GATES-ma_cross_ltf-20261219.md`):
- n=133 >= 50 (conclusivo), PF 1.45 >= 1.17, netR +37.29 >= +19.58,
  maxDD 8.95 <= 1.2x19.51, WR 39.1% vs 34.1% -> **KEEP em todos os
  criterios**.
- Cada isolado ja era KEEP (D28 ma_cross: n=131 PF 1.29 netR +25.45;
  D29 ltf: n=173 PF 1.09 netR +10.46); o AND combinado NAO apertou
  demais (a previsao do HEUR-GATES §proxima acao): corta 40 trades e
  DOBRA o netR, com maxDD cortado pela metade.
- Baseline deste run (173/1.17/+19.58) difere dos sweeps isolados de
  18/12 (177/1.08/+9.44) porque o harness evoluiu desde la (fix
  lookahead opcao B + D33/D34 no signal_r1) — os DOIS lados do
  comparativo sao do mesmo run, entao o veredito e interno ao run.

**Alternativas rejeitadas:**
- manter gates so opt-in (default `--heur-gate ""`): o wiring nunca
  aconteceria e backtest continuaria medindo R1 pura enquanto o
  veredito dos gates e KEEP;
- so backtest default, vivo sem gate: quebra a paridade (teste novo
  falharia) e o EA executaria R1 pura;
- um gate so (ma_cross ou ltf): descarta o AND ja medido como KEEP;
- aplicar gates no `score_rows`/features: gates sao filtro de SINAL,
  nao feature — mudaria o dataset sem necessidade.

**Validacao:** paridade parametrizada (puro + gated) em
`test_signal_r1.py`, teste de bloqueio com ctx stub (positivo/negativo),
ValueError sem ctxs, servico vivo com m5 que passa vs m5 que bloqueia +
cache de ctxs por barra; suíte VisionMap verde antes do commit.

---

## D37 - Saida condicionada da R1 (tabela MFE/MAE): NAO PROMOVIDA

**Data:** 2026-12-20  **Status:** decidido

**Decisao:** a saida de LINHA continua sendo o default da R1 (SL da zona
±0,5*ATR, TP = 1a linha alem de MIN_RR=1,5*risco). A saida condicionada
pela distribuicao (`diag_exit.py`, `backtest_compare --exit dist`,
`signal_r1 exit_variant`) **nao e promovida** — perdeu para a linha em
TODAS as variantes no backtest A/B. O codigo fica mantido como
ferramenta de experimentacao (default `None`/`linha` = comportamento
original; paridade vivo/backtest testada nas 3 variantes).

**Experimento** (spread 0.20, gates D36 `ma_cross,ltf`, 33.346 barras
M15 2025-07-18 -> 2026-12-15, modo B-heuristica, relatorios em
`VisionMap/output/escala/bt_exit_*.md`):

| Saida | n | WR | PF | netR | expect | maxDD |
|---|---:|---:|---:|---:|---:|---:|
| **linha (baseline)** | **133** | **39,1%** | **1,45** | **+37,29** | **0,28** | 8,95 |
| dist p50 | 116 | 39,7% | 1,45 | +32,12 | 0,28 | **8,07** |
| dist tgt75 (alvo p75/stop p50) | 84 | 34,5% | 1,25 | +14,05 | 0,17 | 8,04 |
| dist p75 | 76 | 34,2% | 1,25 | +12,64 | 0,17 | 8,58 |

**Por que a linha vence:**
1. TP estrutural (proxima linha do mapa) se adapta a geometria; alvo
   estatico em ATR (3,0-6,5 ATR) ignora onde a proxima linha realmente
   esta;
2. stop da linha e mais curto (~0,5-1,5 ATR alem da zona) vs stop da
   tabela (1,27 sell / 2,20 buy em ATR) — RR estrutural melhor;
3. alvo mais longo -> posicao aberta mais tempo (hold medio 5,8 ->
   7,5 -> 11,2 -> 12,9 barras) e com `max_open=1` menos entradas cabem
   (133 -> 116 -> 84 -> 76 trades) — o ganho de RR por trade nao paga
   a perda de volume;
4. a populasao do estudo (toques de diagonal, 620 episodios) e
   proxima mas nao identica as entradas da R1 (reacao + gates +
   horizontais fora da tabela).

**Base da tabela:** `diag_exit.py` — 620 episodios (`diag_leg_study`,
horizonte 40 barras) de 2 fontes (bigmap 359 + big_view 261), chave
(direcao x banda de conf_score), **sem label** (REJECT/BREAK so resolve
depois da janela = lookahead); high (conf>=3, n=7) fora da tabela;
horizontais ficam com saida de linha. Ver ANALISE-DIAGONAIS sec7.

**Alternativas rejeitadas:**
- promover p50: qualidade identica (PF/expect) mas -5,17R e -14% dos
  trades — so ganha em maxDD (8,07 vs 8,95);
- tgt75/p75: piores em todos os criterios (WR, PF, netR);
- hibrido (TP = min(linha, dist) ou stop de linha + alvo dist):
  experimento futuro, so com pedido do usuario.

**Validacao:** `test_diag_exit.py` (5: valores, variantes, bandas,
MIN_N), geometria `exit_atr` + regra de linha intacta em
`test_backtest_compare.py` (3), fail-fast de variante desconhecida,
paridade `exit_variant` nas 3 variantes x (puro, gated) em
`test_signal_r1.py`, pass-through `exit_variant` no servico vivo;
suite VisionMap verde.

---

## D38 - Saida hibrida hmin/p50: PROMOVIDA como default da R1

**Data:** 2026-12-20  **Status:** decidido (usuario, na retomada)

**Decisao:** o default de saida da R1 passa a ser o hibrido **hmin/p50**
(SL = da linha, TP = o mais proximo entre a proxima linha e o alvo p50
da tabela, com guarda MIN_RR=1,5). Wiring nos 4 pontos, paridade
mantida: `DEFAULT_EXIT_MODE="hmin"`/`DEFAULT_EXIT_VARIANT="p50"` em
`backtest_compare.py` consumidos por (1) CLI `--exit`/`--exit-variant`
do backtest, (2) `gen_mode_heuristic`, (3)
`signal_r1.heuristic_signal_at`, (4) `LiveFeatureService.r1_signal`.
`--exit linha` continua disponivel (reversao = 1 flag) e a populacao de
entradas NAO muda (o drop e sempre o da regra de linha); horizontais e
zonas sem spec continuam saindo de linha por fallback.

**Experimento** (spread 0,20, gates D36 `ma_cross,ltf`, 33.346 barras
M15 2025-07-18 -> 2026-12-15, modo B-heuristica, criterio D24
pre-registrado: netR > +37,29 · PF >= 1,45 · n >= 120 · maxDD <= 10,7):

| Saida | n | WR | PF | netR | expect | maxDD | hold |
|---|---:|---:|---:|---:|---:|---:|---:|
| linha (baseline) | 133 | 39,1% | 1,45 | +37,29 | 0,28 | 8,95 | 5,8 |
| **hmin p50 (promovido)** | **133** | **39,8%** | **1,51** | **+41,50** | **0,31** | **7,07** | 5,8 |
| hmin p75 | 133 | 39,1% | 1,45 | +37,29 | 0,28 | 8,95 | 5,8 |
| hdist p50 | 119 | 36,1% | 1,53 | +40,95 | 0,34 | 10,69 | 6,9 |
| hdist p75 | 98 | 32,7% | 1,40 | +27,23 | 0,28 | 10,69 | 9,2 |

hmin/p50 passa nos 4 criterios e e **dominante sobre a linha em TODAS
as metricas** com as mesmas entradas e mesmo SL (133 trades identicos,
32 em diagonais = 8 zonas); hmin so encurta TP (nunca alonga), por isso
o hold fica 5,8 e o maxDD cai 8,95 -> 7,07.

**Fragilidade (registrada, decisao consciente):** o ganho inteiro
(+4,21R) vem de **EXATAMENTE 1 trade dos 133** — flip de -1R (atingiria
o SL) para +3,21R (saiu no alvo p50 antes); nos outros 31 trades de
diagonal a proxima linha era mais proxima que o alvo p50 (guarda/min nao
alteram nada). Selecao in-sample de 4 variantes = viés de multipla
comparacao. O criterio pre-registrado passou, mas a evidencia e fina —
monitorar; se o default nao se sustentar em amostra futura, reverter com
`--exit linha`/`exit_mode="linha"`.

**Alternativas rejeitadas:**
- nao promover / INCONC (melhora = 1 trade, frágil, in-sample): perde
  o unico candidato que passou no criterio com dominancia total sem
  trocar entradas/SL — a fragilidade fica documentada + reversivel;
- hdist (SL de linha + TP dist): falha n (119 < 120), maxDD 10,69
  colado no teto e hold 5,8 -> 6,9 (a causa do D37 persiste no TP dist);
- hmin p75: no-op (0 trades com TP diferente — alvo p75 nunca fica mais
  perto que a proxima linha), identico a linha;
- so opt-in no backtest (vivo continua linha): quebra a paridade
  vivo/backtest (teste novo falharia) e o EA executaria outra saida que
  a medida.

**Validacao:** paridade hibrida 2 modos x p50/p75 x puro/gated (8) +
pass-through vivo em `test_signal_r1.py`, geometria/guarda/fallback/
populacao em `test_backtest_compare.py`, baselines de paridade explícitos
com `exit_mode="linha"`; suítes VisionMap + PythonAI verdes antes do
commit. Relatorios: `VisionMap/output/escala/bt_exit_*.md` (gitignored);
detalhe em `Docs/status/HANDOFF-HIBRIDOS-D38-20261220.md`.

---

## D39 - Gate de promocao compara candidato x ativo no MESMO dataset (opcao b)

**Data:** 2026-12-20  **Status:** decidido (usuario, "entao faca") + implementado

**Problema:** `promotion_check` comparava acc bruto do ativo (dataset
antigo, baseline 56,1%) com acc bruto do candidato (dataset novo,
baseline 50,4%) - comparacao **cross-dataset enviesada**; na regressao v3
o candidato melhor (margin sobre baseline 17,57 -> 21,13pp, F1(REJECT)
+3,77pp) foi bloqueado so pela acc bruta
(`Docs/status/ANALISE-REGRESSAO-V3-20261219.md`).

**Decisao (opcao b, usuario 2026-12-20):** reavaliar o ativo v2 no
dataset NOVO e comparar candidato-vs-incumbente nos **mesmos** folds
(apples-to-apples), em vez de trocar a metrica por margin.

**Implementacao:**
- `model.evaluate_booster_on_folds(booster, df, *, min_train_months,
  embargo_bars, feature_columns)` - eval-only: o booster ja treinado e
  aplicado aos MESMOS folds walk-forward do dataset novo (**sem
  retreino**), com as mesmas metricas por fold do candidato (accuracy,
  F1(REJECT), baseline = classe mais frequente do treino do fold);
  `feature_columns` vem do meta do ativo (schema pode evoluir: v2 = 22
  features, dataset fase5 = 25). Gate de treino (feature importance etc.)
  nao e recalculado - pertence ao candidato.
- `retrain.evaluate_active_on_dataset(active, df, ...)` - carrega o
  booster do ativo nos artifacts; qualquer falha (artifacts ausentes,
  schema divergente...) -> None + aviso em stderr.
- `promotion_check(current, candidate, current_new=None)` - usa as
  metricas do ativo **no dataset novo** quando `current_new` existe;
  sem ele mantem o modo antigo (retro-compativel com
  `run_weekly_retrain`). O resultado ganha `comparison: "same_dataset" |
  "legacy"` e o audit record (retrain + weekly) ganha o campo
  `comparison` no nivel de cima.
- Callers: `retrain.main` e `run_weekly_retrain.main` (avaliacao nova
  apos o walkforward do candidato, mesmos `min_train_months`/`embargo`).

**Validacao:** testes novos - positivo (candidato com acc bruto MENOR
que a do ativo legacy promove quando e melhor no mesmo dataset - o caso
exato da regressao v3), negativo (ativo reavaliado melhor bloqueia),
fallback legacy preservado (6 asserts originais intactos),
`evaluate_active_on_dataset` sem artifacts -> None; eval-only em
`test_model.py` (folds identicos aos de `walkforward_splits`, so previu
nos indices de teste, `feature_columns` respeitado, guarda BREAK/colunas
faltantes). Suítes **VisionMap 326 passed + PythonAI 212 passed (1
skipped)**.
---

## D40 - Saida scale-out 50/50: FERRAMENTA (nao default)

**Data:** 2026-12-20  **Status:** decidido (usuario, "scale-out 50/50") + implementado

**Decisao:** o modo `scale` entra como FERRAMENTA de experimentacao em
`backtest_compare` - o default da R1 CONTINUA **hmin/p50 do D38**
(`DEFAULT_EXIT_MODE="hmin"`). O vivo usa so o `tp` (TP1) ate existir
wiring de saida parcial no EA; nao ha mudanca de comportamento no bot.

**O que e:** SL continua o da linha; 50% da posicao fecha no
TP1 = min(linha, dist) (com guarda MIN_RR=1,5); os 50% seguem com o
MESMO SL ate TP2 = a linha. Sem spec, dist >= linha ou guarda falhando
-> tp2=0 = saida unica de linha (populacao = linha por construcao).

**Implementacao (3 arquivos):**
- `backtest_compare.py`: `EXIT_MODES += "scale"`; `Signal.tp2: float
  = 0.0`; `_make_signal` ramo scale (divide so se dist estritamente
  mais perto E passa na guarda; `tp2, tp = tp, tp_near`);
  `simulate` com slots de posicao (sig/entry_bar/frac/legs) e `_close`
  combinando pernas - **UM `Trade` por posicao** (r = media ponderada,
  custo 1x, `reason` `tp+tp`/`tp+sl`/`tp+time`/`tp+eod`, exit medio
  ponderado); posicao ocupa a vaga `max_open` ate a perna final; **SL
  vence empate na mesma barra**; ordem por barra SL -> TP1 -> TP2 ->
  time; `render_report` + CLI `--exit scale` + docstring do
  `gen_mode_heuristic`.
- `signal_r1.py`: so docstring (modos + nota: vivo usa so `tp`=TP1 ate
  o wiring de saida parcial).
- `tests/test_backtest_compare.py`: 7 testes novos (geometria split
  buy+sell, degradacoes dist>=linha/guarda/sem spec/populacao,
  simulate split->TP2, parcial->SL vira vencedor +0,75R, parcial->time,
  mesma barra, SL vence empate).

**Backtests (spread 0,20, gates D36, variante p50):**

| mapa | saida | n | WR | PF | netR | maxDD |
|---|---|---:|---:|---:|---:|---:|
| ref (133) | linha | 133 | 39,1% | 1,45 | +37,29 | 8,95 |
| ref (133) | hmin/p50 (default D38) | 133 | 39,8% | 1,51 | +41,50 | 7,07 |
| ref (133) | **scale** | 133 | **39,9%** | 1,48 | +39,40 | **7,07** |
| bigmap (461) | linha | 461 | 12,8% | 0,94 | -24,21 | 64,76 |
| bigmap (461) | hmin/p50 | 468 | 15,0% | 1,00 | **+0,97** | 63,61 |
| bigmap (461) | **scale** | 461 | **15,2%** | 0,98 | -8,90 | **61,46** |

Trade-off registrado: scale da **mais vencedores e melhor DD** (WR
+0,8pp ref / +2,4pp bigmap) mas netR fica entre linha e hmin nos 2
mapas - hmin segue lider em netR. OOS bigmap (janela 2022-09 -> 2029-04,
independente da selecao de 21 dias do D37/D38): hmin >= linha nos 2
mapas (+0,97 vs -24,21), porem os dois ~ breakeven no bigmap e a
tabela p50 foi calibrada nos episodios do proprio bigmap (meio
in-sample) - ressalva registrada.

**Alternativas rejeitadas:**
- promover scale como default: hmin lider em netR nos 2 mapas e o
  wiring de 2 pernas no vivo exigiria saida parcial no EA (fora de
  escopo ate pedido);
- escala 70/30 ou fracoes variaveis: sem evidencia; 50/50 foi a
  especificacao escolhida pelo usuario;
- posicao/fracao por conf_score: especulativo, sem dados.

**Validacao:** 7 testes novos em `test_backtest_compare.py` + suite
inteira (**333 passed**); relatorios
`VisionMap/output/escala/bt_exit_scale_ref.md` e
`oos_bigmap_scale.md` (gitignored); detalhe em
`Docs/status/HANDOFF-SCALEOUT-D38-20261220.md`.

## D41 - Gate diag_angle (|angle| >= 30 graus): KEEP isolado, NAO entra no default

**Data:** 2026-12-20  **Status:** veredito (criterio D24 congelado + sweeps)

**Decisao:** `diag_angle` = **KEEP** como gate (melhor variante:
`--diag-exclude D2`), mas **NAO entra em `DEFAULT_HEUR_GATES`** - o
default continua `ma_cross,ltf` (D36). Nenhuma mudanca no bot/vivo.

**Criterio (congelado, D24):** netR >= baseline E PF >= baseline,
n >= 50, maxDD <= 1.2x baseline, spread 0.20. Baseline R1 pura unica de
todos os runs: n=174, WR 35,1%, PF 1,24, netR +28,15, maxDD 14,48.

**Sweeps (33.346 barras M15, exit default hmin/p50 do D38):**

| run | n | WR | PF | netR | maxDD | veredito |
|---|---:|---:|---:|---:|---:|---|
| `diag_angle` (min 30) | 166 | 36,1% | 1,28 | +30,62 | 14,02 | KEEP |
| **`diag_angle` + exclude D2** | 162 | 36,4% | 1,31 | **+32,72** | 14,02 | **KEEP (melhor variante)** |
| `ma_cross,ltf` (default atual) | 133 | 39,8% | 1,51 | +41,50 | 7,07 | KEEP |
| `ma_cross,ltf,diag_angle` | 124 | 37,9% | 1,35 | +27,30 | 7,76 | DROP (netR) |

**Leitura honesta (marginal = par vs par):** vs R1 pura o filtro de
angulo melhora tudo (netR +2,47 isolado / **+4,57 com exclude D2**, PF
+0,04/+0,07, DD -0,46) tirando poucos trades - excluir D2 (diagonal de
historico ruim, ANALISE-INCLINACAO 2.3) confirma a intuicao. Mas somado
ao par default o gate **piora tudo** vs `ma_cross,ltf` alone (netR
-14,20; os ~9 trades que ele corta do par eram grandes vencedores) ->
**filtro de angulo conflita com ma_cross AND ltf nesta amostra**.

**Alternativas rejeitadas:**
- colocar `diag_angle` (com ou sem D2) em `DEFAULT_HEUR_GATES`: combo
  DROP no netR (27,30 < 28,15 puro e 41,50 do par);
- wiring so do exclude D2 junto do par: nao testado - sem evidencia de
  que o resultado do isolado se sustenta no combo (o combo ja falhou);
- promover por DD (7,76 do combo): netR e o limitante do criterio.

**Implementacao (sessao de melhorias, nao commitada ate pedido):**
`heur_gates.DiagAngleCtx` (so diagonais com angulo conhecido; horizontais
e angulo desconhecido passam), `ANGLE_MIN_DEG=30.0`, params
`build_gate_contexts(diag_angle_min=, diag_exclude=)`, CLI
`sweep_gates --angle-min/--diag-exclude`; `zone_sources.Zone.angle_deg`
+ colunas `angle_deg/price_rising/ratio` em `touch_audit` e
`diag_leg_study` (+ first-touch `outcome_96`); **testes +10, suite
VisionMap 345 passed**.

**Validacao:** 4 relatorios `Docs/status/SWEEP-GATES-{diag_angle,
diag_angle-excludeD2, ma_cross_ltf_diag_angle, ma_cross_ltf-...hmin}-20261220.md`;
detalhe em `Docs/status/ANALISE-INCLINACAO-PERNAS-20261220.md` §8.

---

## D42 — Gate `diag_reject`: definicao minima do P(REJECT) em diagonais

**Data:** 2026-12-21 · **Status:** decidido (definicao minima congelada
ANTES de implementar — mesmo protocolo do D25/D29: o veredito so entra
depois do sweep; escopo FORA da Fase 2)

**Decisao:** filtro AND sobre a R1 (protocolo D24). A zona da R1 passa se:

- **horizontais PASSAM sempre** (convencao do `diag_angle`/D41: o gate so
  restringe diagonais; gated subconjunto da R1 pura por construcao) —
  decisao do usuario;
- **diagonal** (`zone.kind == "diagonal"`): passa se `P(REJECT) >=
  diag_reject_min` na barra `i` FECHADA;
- **diagonal sem score → bloqueada** (fail-closed; precedente D29 "sem
  dado = gate fechado"); `zone is None` ou nao-diagonal → passa (espelho
  do `DiagAngleCtx`).

**Score (injecao, D15):** mapa `{(i, zone_id): p}` pre-computado FORA de
`heur_gates` pelo modo C (`backtest_compare._model_candidates`, causal —
features <= i, uma unica passada de predict em lote) a partir do modelo
ativo **`zone_model_v2`** (`VisionMap/python/artifacts/latest.json`,
saida `p_reject` calibrada P1.3; classe positiva = REJECT) e **injetado**
via `build_gate_contexts(diag_reject_scores=, diag_reject_min=)`.
`heur_gates` NAO importa `backtest_compare`/modelo (D15 — circular);
`diag_reject` pedido sem scores → `ValueError` (espelho do `ltf`/m5).

**Parametros:** `diag_reject_min` default **0.5** (default do
classificador); grade de sweep **{0.5, 0.65, 0.8}** — 0.80 = limiar
validado OOS no walk-forward (`ANALISE-C-MODELO-20261220`, = `InpAIScoreMin`
em producao), 0.65 = ponto intermediario.

**Sweeps (criterios D24 congelados, spread 0.20):**
- principal: serie **M5** (`dataset/XAUUSD_M5.csv`, ~101k barras) x
  `zonemap_bigmap` (163 nodes, diagonais Gann) — 3 runs da grade;
- comparacao: mesmo gate em **M15** @0.80 (1 run) — isola o shift de
  dominio (modelo treinado em M15; features em M5 = dominio diferente);
- se M5 e M15 discordarem (KEEP de um lado, DROP do outro) → veredito
  INCONC por ambiguidade e o usuario decide (nao promover sozinho).

**Escopo FORA da Fase 2:** wiring em `backtest_compare --heur-gate`,
lado vivo (`signal_r1`/`LiveFeatureService`) e EA so depois de KEEP +
pedido do usuario; `--heur-gate diag_reject` sem scores → `ValueError`
explicito (documentado, nao silencioso).

**Alternativas rejeitadas:**
- aplicar o gate as horizontais tambem: decisao do usuario (convencao
  D41 — o gate e `diag_reject`, escopo diagonal);
- fail-open (diagonal sem score passa): sem score nao ha evidencia do
  modelo; D29 congelou "sem dado = fechado";
- computar os scores dentro de `heur_gates` (importar modelo/backtest):
  circular — D15 exige injecao pelo chamador;
- default 0.80 direto no gate: a grade comeca no default do classificador
  (0.5) e o 0.80 valida como ponto da grade + run de comparacao M15.

---

## D43 — Veredito `diag_reject` (D42): NAO PROMOVER — sem poder de filtragem na grade testada

**Data:** 2026-12-21 · **Status:** veredito (criterio D24 congelado +
4 sweeps + diagnostico fechado)

**Decisao:** `diag_reject` **NAO e promovido**. Na grade testada
{0.5, 0.65, 0.8} o gate **nao bloqueia nenhum trade** — gated ==
baseline identico em todos os 4 runs. O "KEEP" impresso nos 4 relatorios
`SWEEP-GATES-diag_reject_*` e **trivial/falso como evidencia** (o
criterio congelado e de igualdade: netR >= baseline E PF >= baseline —
um gate inerte passa por construcao). Classificacao honesta: **gate sem
poder de filtragem na grade testada** (nao promover; nao e KEEP
utilizavel).

**Evidencia (diagnostico fechado, script temp `_tmp_diag_reject2.py`,
M5 101034 barras):**
- sweeps **usaram `zonemap_bigmap` corretamente** (D42 mandava bigmap);
  baseline M5 reproduzida **exata** (signals 2421, trades 1200, PF 1,04,
  netR +39,01, maxDD 71,75, scores 47388 = relatorios p50/p65/p80
  byte-a-byte); M15 @0.80 idem (660 / 1,12 / +63,97).
- gate **nao e inerte por construcao**: 915/2421 sinais R1 sao DIAGONAIS
  (D3, D6, D7, D10, D11 do bigmap) e a cobertura dos scores nesses 915 e
  **915/915** (100%) — os scores existem onde o gate olha.
- causa real: **P(REJECT) do `zone_model_v2` nesses 915 sinais vai de
  0.824 (min) a 0.964 (max), p50 0.951** — TODOS passam em TODOS os
  limiares {0.5, 0.65, 0.8} => **0 bloqueios**. O modelo sempre da
  >= 0.82 nas diagonais acionaveis da R1 (consistente com a saturacao
  >= 0.90 achada na ANALISE-C-MODELO-20261220).
- controle ref (M5 + zonemap_ref): 469 trades PF 0,99 — nao e o zonemap
  dos sweeps, so confirma que o mapa importa.

**Limiar minimo para filtrar:** > 0.824 (ex.: 0.95 bloquearia ~metade
dos 915; p50 = 0.951). Essa grade **nao foi testada** — promover ou
testar so com sweep novo + pedido do usuario.

**Alternativas (para o usuario, nenhuma adotada):**
- **grade acima de 0.824** (0.90/0.95): unico caminho para o gate virar
  filtro de verdade; exige re-sweep (criterio D24 pre-registrado de novo);
- **DROP por nao-discriminar**: aceitavel se a saturacao do modelo nas
  diagonais for considerada definitiva (o gate nunca vai achar corte bom
  com este modelo);
- manter o codigo (DiagRejectCtx + CLI) como ferramenta: inofensivo,
  fail-closed documentado, so entra em wiring apos KEEP real + pedido.

**Nenhuma mudanca no bot/vivo/default** (escopo FORA da Fase 2 do D42
continua valendo). Relatorios anotados com esta nota; HEUR-GATES gate 8
registrado.

---

## D44 — Veredito `diag_reject` grade ALTA (D43 follow-up): KEEP em 0.90 e 0.95

**Data:** 2026-12-21 · **Status:** veredito (sweep novo pedido pelo usuario
"faça" apos D43 — criterio D24 congelado, MESMO harness/spread 0.20)

**Decisao:** `diag_reject` **PROMOVIDO como candidato a gate** nos limiares
testados acima da saturacao (D43 exigia > 0.824). Grade nova {0.90, 0.95}:

- **M5 x zonemap_bigmap @0.90:** KEEP real — 1200 -> 1157 trades (43
  bloqueados), PF 1.04 -> 1.06, netR +39.01 -> **+62.73**, maxDD 71.75 ->
  72.25 (<= 1.2x). `SWEEP-GATES-diag_reject_p90-20261221.md`
- **M5 x zonemap_bigmap @0.95:** KEEP real — 1200 -> 1040 (160 bloqueados),
  PF 1.04 -> **1.07**, netR +39.01 -> **+60.70**, maxDD 71.75 -> **65.86**
  (CAIU), expectativa 0.033 -> 0.058. `SWEEP-GATES-diag_reject_p95-20261221.md`
- **M15 (dominio do modelo) @0.95:** KEEP — 209 -> 216* trades, PF 1.14 ->
  **1.23**, netR +19.46 -> **+33.76**, maxDD 21.62 -> 16.08.
  `SWEEP-GATES-diag_reject_m15_p95-20261221.md` (*gated pode ter N maior
  que baseline: bloquear um sinal libera slot do max-open e ativa outro —
  subconjunto de SINAIS assegurado pelo assert do harness).

**Sem ambiguidade M5 x M15** (os dois KEEP) — D42 nao dispara INCONC.

**Limiar recomendado: 0.95** — melhor expectativa/maxDD no M5, unico
validado tambem no M15 (dominio do modelo), e alinhado ao p50 0.951 das
diagonais (D43). 0.90 da netR marginalmente maior no M5 (+62.73 vs
+60.70) mas com maxDD pior e sem run M15.

**Escopo:** NADA muda no default/vivo/EA por esta entrada — wiring em
`DEFAULT_HEUR_GATES` / `backtest_compare --heur-gate` / lado so com
KEEP no wiring + pedido do usuario (D42 continua valendo). O gate
passa de "NAO PROMOVER (grade inerte)" (D43) para **candidato KEEP
utilizavel**; D43 segue valido para a grade {0.5,0.65,0.8} testada la.

**Sequencia de evidencia:** D42 (definicao) -> sweeps {0.5,0.65,0.8} ->
D43 (nao promover, grade inerte) -> sweeps {0.90,0.95} pedidos -> D44
(KEEP, grade filtrante).

---

## D45 - Amend D25 (`ote`): grade de calibração banda x perna (pre-registrada ANTES dos runs)

**Data:** 2026-12-21 - **Status:** amend do D25 (protocolo §8 do handoff:
"grade banda × perna mínima com D25 amendado antes"; este amend NÃO
muda a definição mínima do gate, só registra a grade calibrável que o
D25 original deixou em aberto)

**Contexto:** `ote` ficou INCONCLUSIVO em 2026-12-18 (D25: n=27 < 50,
PF 0.59, netR −8.90 vs baseline 169/1.21/+24.22; gargalo = banda: 51 de
591 sinais R1 passam; 36 sinais caem por perna < 1.0×ATR). Decisão do
usuário na época: registrar INCONC e retomar com **grade banda × perna
amendando D25 antes**. O usuário pediu o fechamento (2026-12-21):
"calibração do ote (grade de parâmetros da D25, ~2-3 runs) para fechar
o veredito como DROP ou KEEP de vez".

**Grade pré-registrada (3 runs, ordem conservadora primeiro; harness
D24 congelado: M15 `dataset/XAUUSD_M15.csv`, `zonemap_ref`, spread
0.20, baseline R1 pura do MESMO run):**

| Run | Banda OTE `[min, max]` | Perna mínima | Alívio |
|---|---|---|---|
| G0 (default D25, conhecido) | `[0.618, 0.79]` | 1.0×ATR | nenhum |
| G1 | `[0.50, 0.79]` | 1.0×ATR | só banda (HEUR-GATES §3 estima ~95 sinais) |
| G2 | `[0.50, 0.886]` | 1.0×ATR | banda bem mais larga (~108 sinais) |
| G3 | `[0.50, 0.79]` | 0.75×ATR | banda do G1 + perna mais curta (corta os 36 sinais de perna < 1 ATR) |

**Regra de decisão (espelho do §8 `liq_sweep`, anti-cherry-picking):**
rodar G1; se `n_trades >= 50` (conclusivo) → veredito = o critério D24
desse run e **PARA** (G1 = alívio mais conservador). Se não, rodar G2;
idem. Se não, rodar G3. Se nenhum dos 3 atingir n ≥ 50 → segue
**INCONCLUSIVO** (não fecha como DROP/KEEP — honestidade §2). Config
conclusiva que falhar qualquer critério KEEP (netR/PF ≥ baseline,
maxDD ≤ 1.2×) → **DROP**.

**Escopo do código (ferramenta, minha stream):** expor
`min_retr`/`max_retr`/`min_leg_atr` do `OteCtx` (já existentes) em
`build_gate_contexts` + CLI `--ote-band/--ote-leg` no `sweep_gates`
(1 linha de wiring, mesmo precedente do `--diag-reject-min`); nada de
default/vivo/EA muda com este amend.

**Fora deste amend:** veredito do `ote` só depois dos runs (entrada
próxima, D46+); combo `ma_cross,ltf,diag_reject@0.95` sweepado no mesmo
dia = DROP (relatório `SWEEP-GATES-ma_cross_ltf_diag_reject_p95-20261221.md`,
wiring não feito — entrada própria depois do sweep).

---

## D46 - Veredito `ote` (D25 + grade D45): DROP - fecha INCONC de 2026-12-18

**Data:** 2026-12-21 - **Status:** veredito (grade D45 pre-registrada +
1 run conclusivo; criterio D24 congelado, MESMO harness: M15
`dataset/XAUUSD_M15.csv`, `zonemap_ref`, spread 0.20, 33.691 barras,
baseline R1 pura 209 / PF 1.14 / netR +19.46 / maxDD 21.62)

**Decisao:** `ote` = **DROP**. Fim do ciclo do gate 3: INCONCLUSIVO
(D25, 2026-12-18) -> grade banda x perna pre-registrada (D45) ->
**DROP** (este).

**Run G1 (a config mais conservadora da grade D45: banda [0.50, 0.79],
perna 1.0xATR): CONCLUSIVO n = 59 >= 50** -> a regra D45 para aqui
(G2 `[0.50,0.886]` e G3 `leg 0.75` NAO rodados - anti-cherry-picking).

| Metrica | R1 pura | R1+`ote` G1 |
|---|---|---|
| N trades | 209 | **59** |
| PF | 1.14 | **0.98** |
| netR | +19.46 | **-0.71** |
| maxDD | 21.62 | 18.62 (passa) |
| WR | 33.0% | 30.5% |

DROP em 2 de 4 criterios (netR e PF); maxDD ate melhorou. Diagnostico:
alargar a banda de 0.618 para 0.50 quase nao muda o filtro (27 -> 59
trades; estimativa ~95 sinais do HEUR-GATES nao se concretizou em
trades) e os trades adicionais sao de qualidade abaixo da baseline
(expect -0.012 R/trade) - a zona OTE classica 61.8-79% nao separa
lucrativos nesta R1/zonemap.

**Evidencia:** `Docs/status/SWEEP-GATES-ote_g1_band050-20261221.md`.
**Escopo:** gate sai da lista de pendencias (HEUR-GATES §3 atualizado
p/ DROP); `OteCtx`/parametros ficam como ferramenta (default D25
inalterado); nada muda no default/vivo/EA (o `ote` nunca esteve no
`DEFAULT_HEUR_GATES`).

---

## D47 - Combo `ma_cross,ltf,diag_reject@0.95`: DROP - wiring do `diag_reject` NAO faz

**Data:** 2026-12-21 - **Status:** veredito de wiring (pedido do usuario
"combo sweep -> wiring"; criterio D24 congelado, MESMO harness: M15
`dataset/XAUUSD_M15.csv`, `zonemap_ref`, spread 0.20, 33.691 barras)

**Decisao:** NAO wirear `diag_reject` no `DEFAULT_HEUR_GATES`. O sweep
do combo 3 gates falha o criterio; o default segue **`("ma_cross",
"ltf")`** (D36).

**Runs (sequenciais, mesma baseline R1 pura 209 / PF 1.14 / netR
+19.46 / maxDD 21.62):**

| Gates | N | PF | netR | maxDD | Veredito |
|---|---|---|---|---|---|
| `ma_cross,ltf` (referencia, D36) | 168 | 1.24 | +26.47 | 24.05 | KEEP |
| `ma_cross,ltf,diag_reject@0.95` | 162 | 1.17 | **+18.34** | 21.21 | **DROP** (netR < baseline) |

O combo AND piora TUDO vs o par sozinho (netR 26.47 -> 18.34; PF 1.24
-> 1.17) e cai abaixo da baseline no netR. `diag_reject@0.95` sozinho
segue KEEP no M15 (D44, +33.76) - o gate tem valor isolado, mas nao
acrescenta ao par default (os trades que ele bloqueia dentro de
`ma_cross,ltf` eram lucrativos em contexto).

**Evidencia:** `Docs/status/SWEEP-GATES-ma_cross_ltf-20261221-combo.md`
+ `SWEEP-GATES-ma_cross_ltf_diag_reject_p95-20261221.md`.

**Escopo:** NADA muda no default/vivo/EA. D44 permanece: `diag_reject`
= candidato KEEP utilizavel ISOLADO (`--heur-gate diag_reject` sob
pedido), fora do default; wiring no combo testado e rejeitado aqui.

---

## D48 - Amend D27 (`rsi_div`): grade de calibracao janela de idade do par (pre-registrada ANTES dos runs)

**Data:** 2026-12-21 - **Status:** amend do D27 (gatilho do proprio D27:
"se ao fim dos 7 gates o `rsi_div` importar, retomar com amend em D27
(parametro calibravel + grade)" - os 7 gates terminaram, `ote` fechado em
D46, e o usuario pediu o fechamento: "rsi_div aguardando sua decisao".
Este amend NAO muda a definicao minima no default (age_bars ausente =
comportamento D27 identico), so registra a grade calibravel que o D27
deixou em aberto - espelho exato do D45 p/ `ote`)

**Contexto:** `rsi_div` ficou INCONCLUSIVO em 2026-12-18 (D27: n=42 <
50, PF 1.87, netR +21.26 vs baseline 169/1.21/+24.22, maxDD 6.58, WR
42.9%; gargalo = exigir divergencia no par MAIS RECENTE - um par
divergente pouco mais antigo nao vale; qualidade dos mantidos alta, porem
netR 2.96R abaixo da baseline e o proprio D27 anotou "mesmo com n >= 50 o
KEEP reprovaria no netR"). Relaxar a recencia e o unico eixo que aumenta
n E puxa o netR de volta para cima: no limite (janela infinita) o gated
converge para a baseline (n=169/PF 1.21/netR +24.22), entao entre o
default e o limite pode existir config que passe os 4 criterios D24 - ou
uma conclusiva que reprova = DROP honesto.

**Parametro calibravel:** `age_bars` = janela de idade do par de pivos:
o gate procura o par mais recente CONFIRMADO (`pos+2 <= i`) cujo piv novo
`p2` esteja a <= `age_bars` barras de `i` e DIVERGIR a favor; sem janela
(default) = so o par mais recente (D27, inalterado byte-a-byte). Pares
nao divergentes sao pulados (dentro da janela); `p1 < 14` encerra a
busca (pares mais antigos tem p1 ainda menor). Monotonico: janelas
maiores contem as menores (n nunca cai). Causal: todo p2 <= i-2.
Idade medida de `p2` (a propria div) ate `i`.

**Grade pre-registrada (3 runs, alivio crescente; harness D24 congelado:
M15 `dataset/XAUUSD_M15.csv`, `zonemap_ref` (default), spread 0.20,
fonte all, baseline R1 pura do MESMO run):**

| Run | `age_bars` | Alivio |
|---|---|---|
| G0 (default D27, conhecido) | nenhum (só par mais recente) | nenhum - INCONC n=42 (2026-12-18) |
| G1 | 48 barras (12h) | pequeno - ~2-4 pares M15 na janela |
| G2 | 96 barras (24h) | medio |
| G3 | 192 barras (48h) | grande |

**Regra de decisao (espelho D45/§8, anti-cherry-picking):** rodar G1; se
`n_trades >= 50` (conclusivo) -> veredito = criterio D24 desse run e
**PARA** (G1 = alivio mais conservador). Senao rodar G2; idem. Senao G3.
Se nenhum dos 3 atingir n >= 50 -> segue **INCONCLUSIVO** (nao fecha como
DROP/KEEP - honestidade §2). Config conclusiva que falhar qualquer
criterio KEEP (netR >= baseline, PF >= baseline, n >= 50, maxDD <= 1.2x
baseline) -> **DROP**.

**Escopo do codigo (ferramenta, minha stream):** `RsiDivCtx(age_bars=)`
+ `build_gate_contexts(rsi_age_bars=)` + CLI `--rsi-age` no
`sweep_gates` (mesmo precedente do `--ote-band/--ote-leg` do D45 e do
`--diag-reject-min` do D42); nada de default/vivo/EA muda com este amend.

**Alternativas rejeitadas (para a grade):**
- X contagem de pares `k` (ultimos k pares): sem bound de idade - o
  k-esimo par pode ser arbitrariamente antigo (mesmo defeito "preso numa
  div antiga" rejeitado no D27);
- X qualquer par divergente da historia: rejeitado no D27;
- X nao-estrito (`<=`/`>=`): igualdade de extremos e rara -> alivio ~0,
  nao tira n de 42;
- X RSI period {9, 21}: nao direcional em n e mexe no port Wilder-14
  congelado no D27;
- X exigir sobrecompra/sobrevenda no 2o piv: criterio extra nao pedido
  no §5 (rejeitado no D27).

**Fora deste amend:** veredito do `rsi_div` so depois dos runs (entrada
proxima, D49+).

---

## D49 - Veredito `rsi_div` (D27 + grade D48): KEEP - fecha INCONC de 2026-12-18

**Data:** 2026-12-21 - **Status:** veredito (grade D48 pre-registrada +
1 run conclusivo; criterio D24 congelado, MESMO harness: M15
`dataset/XAUUSD_M15.csv`, zonemap_ref, spread 0.20, fonte all, 33.691
barras, baseline R1 pura 209 / PF 1.14 / netR +19.46 / maxDD 21.62)

**Decisao:** `rsi_div` = **KEEP** com a janela de idade `age_bars=48`
(12h). Fim do ciclo do gate 5: INCONCLUSIVO (D27, 2026-12-18, n=42) ->
grade de idade pre-registrada (D48) -> **KEEP** (este).

**Run G1 (alivio mais conservador da grade D48: age_bars=48): CONCLUSIVO
n = 142 >= 50** -> regra D48 para aqui (G2=96 e G3=192 NAO rodados -
anti-cherry-picking).

| Metrica | R1 pura (baseline) | R1+rsi_div age=48 |
|---|---|---|
| N trades | 209 | 142 |
| Win rate | 33.0% | 35.2% |
| PF (R) | 1.14 | 1.29 |
| netR (liquido) | +19.46 | **+27.47** |
| Max drawdown (R) | 21.62 | 12.53 |
| Expectativa (R/trade) | 0.093 | 0.193 |

Todos os 4 criterios D24 passam: n 142 >= 50; PF 1.29 >= 1.14; netR
+27.47 >= +19.46; maxDD 12.53 <= 25.94 (1.2x). O default D27 (so o par
mais recente) continua registrado como INCONC no relatorio de 2026-12-18
(n=42) - o KEEP e da CONFIG CALIBRADA age=48. Custo: o gated abre 67
trades a menos que a baseline e ainda assim entrega +8R a mais (WR e
expectativa sobem; maxDD cai 42%).

**Escopo:** ferramenta, minha stream - `RsiDivCtx(age_bars)` +
`build_gate_contexts(rsi_age_bars)` + CLI `--rsi-age` (D48). NADA de
default/vivo/EA muda: `DEFAULT_HEUR_GATES` segue `("ma_cross","ltf")`
(D36). `rsi_div` entra como gate utilizavel SOB PEDIDO
(`--gate rsi_div --rsi-age 48`), mesmo precedente do `diag_reject@0.95`
isolado do D44. Combo `ma_cross,ltf,rsi_div` NAO foi sweepado (só com
pedido - mesmo caminho do D47).

**Evidencia:** `Docs/status/SWEEP-GATES-rsi_div_g1_age48-20261221.md`
+ nota no relatorio antigo `SWEEP-GATES-rsi_div-20261218.md`.

## D50 - Piso causal de risco `|entry-sl|`: FERRAMENTA `--min-risk-usd` (default off) + PEDIDO ao EA

**Data:** 2026-12-22 - **Status:** decisao de produto (CEO / stream A;
analise antes do codigo, `PLANO-EXUGAR-LOSSES-MAPA21DEZ-20261222.md` §9 +
`ANALISE-EXUGAR-LOSSES-20261222.md`).

**Problema:** SL colado na entrada = 61-64% de todos os SLs em `<=2 barras`
nos overlays do `mapa ate 21 dez` (B_heur 51/80 = -52,5R; C_modelo 101/166
= -103,9R), mesma origem dos 71 `[Invalid stops]` do Run A (GUI). Risco
`|entry-sl| < 6 USD` tem WR 18% / PF 0,62 no C_modelo.

**Decisao:** (1) adicionar piso causal CONFIGURAVEL `--min-risk-usd`
(default 0 = off) no harness VisionMap + parametro equivalente (default 0) em
`signal_r1.heuristic_signal_at` / `live_features.r1_signal` (paridade
preservada); (2) abrir/reforcar `PEDIDO:` a stream B/MQL5 para piso minimo de
risco em `NormalizeStops` + rejeicao explicita de sinal + log detalhado dos
`[Invalid stops]`. **NADA de default/vivo/EA alterado**: sem prova
out-of-sample (§8 do plano), a promocao a default depende de validacao em
outra janela/simbolo e de `invalid_stops == 0` no tester.

**Referencia:** XAUUSDc cent 1:1000 (Run A GUI, dep 1000); valor inicial
proposto 7 USD de preco XAUUSD, confirmar unidade/points no broker e escala
propria por simbolo (EURUSD).

**Evidencia (reproducao real, `m15_cut.csv`, spread 0,2, hmin/p50,
`ma_cross,ltf`):** default 0 = baseline exato; `--min-risk-usd 7` →
B_heur 133→100, WR 45,0%, PF 1,51→1,76, +41,50→+42,85R;
C_modelo(0,5) 250→193, PF 1,22→1,45, +38,12→+53,66R;
B_teto(oracle) 108→97, PF 1,56→1,42, +36,64→+24,87R (oracle piora, esperado;
filtro e para modos causais). 2 testes novos (filter_min_risk + paridade
vivo/backtest); suite VisionMap 370 passed.

**Escopo:** ferramenta, minha stream (`backtest_compare.py`, `signal_r1.py`,
`live_features.py`, 2 testes) + `Docs/status/PLANO-EXUGAR-LOSSES-MAPA21DEZ-20261222.md`
§9 + `dica.txt`. `MQL5/**` intocado (stream B, via PEDIDO). Nada commitado.


## D51 - Piso causal `min_risk` OOS: promocao a DEFAULT do harness/sinal vivo para XAUUSD (6 USD), EA segue congelado

**Data:** 2026-12-24 - **Status:** decisao de produto (CEO / stream A; analise antes do codigo,
`Docs/status/ANALISE-MELHOR-ESTRATEGIA-MINRISK6-20261224.md`, fechando o gate OOS do D50).

**Problema:** D50 deixou `--min-risk-usd` default off sem prova out-of-sample;
SL colado na entrada (`SL<=2 barras` = 61-64% dos SLs; `|entry-sl|<6 USD` WR 18% /
PF 0,62) segue sendo a maior fonte de loss. Faltava validar o piso em
outra janela/zonemap antes de promover.

**Estudo OOS (harness `backtest_compare`, `ma_cross,ltf`, spread 0,2, `hmin/p50`,
so filtro causal `|entry-sl| >= floor`; 4 janelas / 3 zonemaps, 2 disjoint de
`zonemap_ref`):** `floor=6` melhora WR, PF, netR, maxDD e corta `SL<=2b` em
TODAS as 4 janelas no modo B_heur (R1):
- `ref_is` (m15_cut 15/12->15/12 04:45): 133->113 trades, WR 39,8->44,2%,
  PF 1,51->1,73, +41,50->+47,16R, DD 7,07->6,28, SL<=2b 51->34 (-33%).
- `ref_full` (15/12->20/12): 168->137, WR 35,1->40,9%, PF 1,24->1,50,
  +26,47->+41,06R, DD 24,05->13,04, SL<=2b 67->42 (-37%).
- `new_estudo_oos` (zonemap_new_estudo, 02/10->14/11, DISJOINT): 98->67,
  WR 23,5->28,4%, PF 1,02->1,17, +1,30->+8,20R, DD 27,53->16,62,
  SL<=2b 26->11 (-58%).
- `bigmap_oos` (zonemap_bigmap, 18/07/25->20/12/26, DISJOINT): 468->377,
  WR 15,0->15,9%, PF 1,00->1,06, +1,91->+20,50R, DD 63,73->42,98,
  SL<=2b 165->123 (-25%).

**Grade fina:** `floor=6` e o sweet spot; `floor=1..3` nao filtra ruido;
`floor=7` e pior em `ref_is` (+42,85 vs +47,16R) e `bigmap_oos` (-1,09R vs
+20,50R). Piso proporcional a ATR (`0,55..0,9*ATR`) FALHA no OOS
`new_estudo` (netR negativo em todo k) -> rejeitado: piso em USD de preco
e causal e mais robusto. Gates `rsi_div@48` empilhados com `ma_cross,ltf`
derrubam netR nas 4 janelas (cortam volume demais) -> NAO wirar. Stop-day
(`daily_loss_limit_r`/`max_consec_losses`) ajuda `bigmap` mas piora
`ref_is/ref_full` -> sobreajuste, rejeitado.

**Decisao:** (1) promover `MIN_RISK_USD_BY_SYMBOL = {"XAUUSD":6.0,
"XAUUSDM":6.0,"XAUUSDC":6.0}` + `min_risk_usd_for_symbol()` em
`backtest_compare.py`: CLI `--min-risk-usd` default = 6 no XAUUSD / off nos
demais (`--min-risk-usd 0` reproduz baseline), e `ai.py::_live_signal` passa
o piso do simbolo ao `r1_signal` (paridade vivo/backtest preservada; escala
propria por simbolo, EURUSD off). (2) `DEFAULT_MIN_RISK_USD = 0.0` e
`InpMinRiskPriceFloor = 0.0` NO EA (marco ouro congelado +156,53, 0 invalid
stops) NAO mudam: promocao do piso no EA depende de tester com piso 6
(grade 1..6 do PEDIDO a stream B) + `invalid_stops==0` e netR >= baseline.

**Evidencia:** `Docs/status/ANALISE-MELHOR-ESTRATEGIA-MINRISK6-20261224.md`
(tabelas completas das 4 janelas x 8 pisos x gates x stop-day x ATR);
2 testes novos (`min_risk_usd_for_symbol` + `_live_signal` XAUUSD/EURUSD);
suite VisionMap 372 passed (PythonAI: 2 falhas pre-existentes de
`test_gann_map.py` por dataset ampliado, sem relacao).

**Escopo:** minha stream (`backtest_compare.py`, `ai.py`, 2 testes) + status +
`dica.txt`. `MQL5/**` intocado (stream B / PEDIDO). Nada commitado.
---

## D52 - Veredito `wyckoff_accum` (diagnostico + grade pre-registrada G1-G4): KEEP - gate utilizavel sob pedido, default NAO muda

**Data:** 2026-12-23 - **Status:** veredito (grade pre-registrada no
`dica.txt` ANTES dos runs, criterio D24 congelado, MESMO harness: M15
`dataset/XAUUSD_M15.csv`, spread 0.20, fonte all, janela completa
2025-07-18 -> 2026-12-20 = 33.691 barras, baseline R1 pura 209 / PF 1.14
/ netR +19.46 / maxDD 21.62)

**Nota (2026-12-24, resolucao do merge):** renumerado de D51 para D52 - o
numero D51 ja estava ocupado no remoto pelo piso causal `min_risk` (2026-12-24).

**Contexto:** o detector Wyckoff estrito do VisionMap (`wyckoff.py`,
portado do StructureContext) **nunca acusou** no dado real
(`PHASE_COUNTS={UNKNOWN: 22909}`, gated == baseline) - gate fail-open.
Diagnostico §2.1 do handoff `HANDOFF-WYCKOFF-VISIONMAP-20261223.md`:
gargalo = `flat 0.02xATR` (p50 real |slope|/ATR = 0,109 = 5x o limiar) +
toques `tol 0.25/minT 2` (1,9% passam); largura e eventos SC/SOS NAO sao
gargalo. Fix 1b: thresholds expostos via CLI `--wyckoff-*` (precedente
D45, defaults = constantes, suíte 374 passed).

**Grade pre-registrada (anti-cherry-picking D45) - todos os 4 runs
CONCLUSIVOS e KEEP vs baseline pura (critério congelado):**

| Run | Config | N | WR | PF | netR | maxDD | Bloq vs C0 |
|---|---|---|---|---|---|---|---|
| C0 (controle) | `ma_cross,ltf` | 168 | 35.1% | 1.24 | +26.47 | 24.05 | - (réplica exata do D36) |
| G1 | `wyckoff_accum` flat 0.10 tol 0.50 minT 1 | 166 | 35.5% | 1.26 | +28.55 | 21.97 | 2 (~-2R) |
| G2 | `wyckoff_accum` flat 0.10 tol 1.00 minT 1 | 166 | 35.5% | 1.26 | +28.55 | 21.97 | 2 (identico ao G1) |
| **G3** | `wyckoff_accum` flat 0.20 tol 1.00 minT 1 | **162** | **35.8%** | **1.27** | **+29.27** | **19.90** | 6 (~-2.8R) |
| G4 (contingencia) | `wyckoff_range` flat 0.20 tol 1.00 minT 1 | 159 | 35.8% | 1.27 | +28.49 | 19.90 | 9 |

Contingencia pre-registrada disporou: todos os bloqueios < 10 vs C0 ->
G4 `wyckoff_range` rodado (tambem KEEP, porem netR +28.49 < G3 +29.27
com mesmo DD - range bloqueia ACC+DIST, menos interpretavel).

**Decisao:** `wyckoff_accum` = **KEEP**, variante vencedora **G3
(flat 0.20 · tol 1.00 · minT 1 · range 1.5)**: vs controle C0 entrega
+2.80 netR e -4.15 maxDD cortando so 6 de 168 trades (os bloqueados
somavam ~-2.8R); vs baseline pura passa os 4 criterios D24 com folga
(PF 1.27 >= 1.14, netR +29.27 >= +19.46, n 162 >= 50, DD 19.90 <= 25.94).
Mecanismo coerente: remove trades tomados em zona de acumulacao (chop).

**Escopo:** NADA de default/vivo/EA muda: `DEFAULT_HEUR_GATES` segue
`("ma_cross","ltf")` (D36). O gate vira **utilizavel SOB PEDIDO** (mesmo
precedente do `rsi_div@48` D49 e do `diag_reject@0.95` D44):

```
python -m VisionMap.python.sweep_gates --gate ma_cross,ltf,wyckoff_accum --spread 0.20 \
  --wyckoff-flat 0.20 --wyckoff-tol 1.00 --wyckoff-min-touches 1
```

**Promocao a `DEFAULT_HEUR_GATES` so depois de:** (a) cache/incremental
do `WyckoffCtx` (§5.2 do handoff - hoje ~110s/run, ~5,5 min na janela
completa com window=400); (b) validacao OOS (outra janela/simbolo);
(c) pedido do usuario.

**Fragilidades registradas (honestidade §2):** efeito pequeno (2-6
trades de 168); in-sample unica janela (2025-07 -> 2026-12); G1 == G2
byte-a-byte (tol 0.50 -> 1.00 sem efeito nesses limiares); classificacao
depende de thresholds calibrados no proprio dado (diagnostico + grade no
mesmo periodo) - OOS obrigatorio antes de qualquer promocao.

**Evidencia:** `Docs/status/SWEEP-GATES-ma_cross_ltf_ctrl-20261223.md`
+ `SWEEP-GATES-ma_cross_ltf_wyckoff_accum_g1-20261223.md` +
`..._g2-20261223.md` + `..._g3-20261223.md` +
`SWEEP-GATES-ma_cross_ltf_wyckoff_range_g4-20261223.md` +
handoff `HANDOFF-WYCKOFF-VISIONMAP-20261223.md` §2.1/§5/§6 +
HEUR-GATES §9. Nada commitado (commit so com pedido).


## D53 - Canonicalizacao de simbolo XAUUSDc -> XAUUSDm (fix sem_atr): ADOTADO

**Data:** 2026-12-27. **Decisao do usuario:** opcao 1 da question
("XAUUSDm, XAUUSDc nunca mais deve existir").

**Problema:** overdue=39 no guard ai_drift era 39 posicoes com symbol
`XAUUSDc` (bar_time 07/12 01:30-02:00): o provider M15 de XAUUSDc comeca
06/12 23:00 -> i=9 -> ATR(14)=NaN -> resolve travado em `sem_atr` pra
sempre (nao `sem_historico`). Dry-run pre-fix confirmou: sem_atr=39.

**Correcao (3 pontos, choke point unico):**
1. `scoreboard.py`: `CANONICAL_SYMBOLS {XAUUSDC: XAUUSDm}` +
   `canonical_symbol()`; `append_decisions` normaliza o symbol de cada
   linha (todo write passa por la) + `canonicalize_symbols(path)`
   one-shot idempotente atomico (`replace_with_retry`).
2. `resolve_outcomes.py`: `default_fetch` usa `canonical_symbol` +
   warmup ATR row-based (`ATR_WARMUP_BARS=14`, `CUT_MARGIN_DAYS=2`,
   corte recua 3 dias ate >=14 linhas antes de `since` - bug achado no
   teste: corte tempo pedia sabado e o frame terminava na sexta);
   `resolve_file` normaliza nos 2 pontos (min_bt e loop).
3. `PythonAI/api/routes/ai.py`: `score()` normaliza `request.symbol`
   via `model_copy` na entrada (fetch/features/log/response).

**Migracao atomica:** `zone_decisions.csv` 1807 + `zone_decisions_tester.csv`
1508 linhas XAUUSDc -> XAUUSDm; verificacao 0 restante
(main: 17465 XAUUSDm + 121 XAUUSD).

**Resultados:** resolve real `resolvidas=39, sem_atr=0` (dry-run pre-fix
39); probe /ai/guard pos-fix: overdue 39->0, resolved 1851->1890,
**hit_rate 0.59 INALTERADO** (confirmou que as 39 estavam FORA da janela
`resolved[-100:]` do drift - o fix destrava o resolve, nao muda o
veredito do guard). Suites: VisionMap 401 passed, PythonAI 370+2 passed.

**Escopo:** o guard `ai_drift` (blocked=true, hit_rate 0.59 < floor
0.7363) SEGUE pendente - disposition (aceitar drift vs retrain) vira
entrada propria (D54) depois do experimento de retrain com dataset
atualizado.

**Evidencia:** commit `61afaff` (pushado); teste
`test_score_normalizes_xauusdc_before_fetch_and_log` + 3 scoreboard +
3 resolve; handoff `HANDOFF-TOUCH-AUDIT-GRANDE-M15-20261225.md` 8.14.


## D54 - Veredito guard `ai_drift` (pendencia da D53): ACEITAR drift
provisoriamente - retrain (opcao b) ESGOTADO no dado fresco

**Data:** 2026-12-27. **Autorizacao:** usuario ("sim, faça tudo") para
fechar as pendencias D53 (guard + frescor do dataset).

### Experimento (b) - retrain com dataset atualizado (executado)

Pipeline (todos os passos novos, receita identica a do fase5 20261219):
1. Fetch MT5 (XAUUSDm M15 30k / H1 8k) merge com os CSVs canonicos ->
   `%TEMP%\opencode\XAUUSD_*_merged.csv` (canonicos INTACTOS; dados ate
   24/12 19:30 = fechamento de sexta).
2. `auto_zonemap --start 2026-12-15 --end 2027-01-15` ->
   `zones/auto/zonemap_auto_20261215.json` (H=39 D=12 N=250, janela
   15/12->24/12) - faltava o mapa auto de dezembro (o anterior encerrava
   15/12 04:45, por isso o dataset antigo terminava em 14/12).
3. `zone_walker` 17 fontes (12 auto + ref + aula + big_view + bigmap) ->
   `datasets/fase5/zone_dataset_20261227.csv`: **415.931 linhas,
   17 fontes, 31/07/2025 -> 24/12/2026**, labels REJECT 33.3% / BREAK
   20.7% / NONE 46.0%. Periodo de inicio mais longo que o antigo
   (29/12/2025): o CSV canonico ganhou historico desde 07/2025 - dado
   extra de ~5 meses no treino.
4. `run_weekly_retrain --dataset <novo> --no-perm` (audit:
   `weekly_retrain_audit.jsonl`, registro 2026-12-27T12:53).

**Resultado: `promoted: False reason=gate_failed` - e PIOR que no dado
antigo** (mesma comparacao `same_dataset`, ativo reavaliado nos mesmos
folds do dataset novo):

| metrica | dataset 20261219 (19/12) | dataset 20261227 (fresco) |
|---|---|---|
| acc ativo -> candidato | 0.7305 -> 0.7149 (**-1.55pp**) | 0.7205 -> 0.7082 (**-1.23pp**) |
| F1_REJECT ativo -> candidato | 0.6807 -> 0.6782 (-0.06pp OK) | 0.6789 -> 0.6517 (**-2.72pp FAIL**) |
| gate interno (margem >=10pp todo fold) | PASS | **FAIL** (fold 2026-05 +8.9pp, 2026-12 +7.8pp) |
| accuracy_ok / f1_ok / promote | False / True / False | **False / False / False** |

12 folds (2026-01..2026-12, historico estendido): acc do candidato
0.648..0.737. Conclusao: **o candidato v3 e genuinamente pior que o v2
no dado fresco em AMBAS as metricas** - a hipotese da
`ANALISE-REGRESSAO-V3-20261219` ("nao e regressao, e viés cross-dataset")
NAO se sustenta mais quando ambos sao reavaliados no mesmo dataset novo.
Re-rodar a mesma receita nao resolve: v3+ exige receita genuinamente
melhor (trabalho futuro, fora do escopo desta entrada).

### Diagnostico do hit_rate (janela `resolved[-100:]`)

59/100 = 0.59, concentrado: **09/12 = 4/18 (22%)** e 17/12 = 49/73
(67%); 15/12 = 6/8, 01/12 = 0/1. Tendencia das janelas de 100:
72 -> 67 -> 59. O v2 segue bem no CV do dataset novo (folds
0.648..0.737, margem +7.8..+18.2pp sobre baseline) - o drift e da
JANELA RECENTE (100 resolucoes, ~2 semanas), nao do modelo inteiro.
Alem disso a janela esta CONGELADA: max bar_time das decisoes = 17/12
(sem EA vivo gerando decisoes novas) - hit_rate nao muda ate voltar a
resolver linhas novas.

### Impacto real do `blocked=true` (auditoria de consumidores)

- `GET /ai/guard` = somente leitura (telemetria); Dashboard nao o
  exibe; painel "risk guard" do EA e o RiskEngine (outro guard).
- `/score` NUNCA emite `detail=ai_drift` (so 503 model_not_loaded /
  422 zones) -> `PythonBridgeAI.IsGuardDetail` NUNCA dispara por drift
  = **EA nao bloqueia trading por causa do ai_drift**.
- Efeitos reais do ciclo: `pauseAI` + `retrain_request.json` uma vez
  por episodio (ja consumido; `resumeAI` enviado; IA RETOMADA) + o
  proprio retrain autonomo (rodou 10:06 e 12:53 hoje, gate_failed).

### Decisao

**ACEITAR o drift provisoriamente (opcao a), sem mudanca de codigo e
sem mudar o piso.** O guard segue `blocked=true` como sinal honesto de
que a janela recente esta abaixo do floor do modelo; nenhuma via de
promocao existe hoje (v3 falhou no dado antigo E no fresco). Nao mexer
em `ACC_TOLERANCE_PP`, `DRIFT_WINDOW` ou no floor: sao decisoes de
produto com teste proprio, e o dado de hoje nao justifica afrouxar.

**Criterios de reabertura (qualquer um):**
1. receita nova de candidato (v3+) que passe `promotion_check`
   `same_dataset` no dado fresco (gate interno + acc + F1);
2. `hit_rate >= floor` na janela rolante quando decisoes novas
   voltarem a resolver (depende de EA vivo - sem EA, janela congelada);
3. `age_days > 14` -> `model_stale` soma-se ao motivo (hoje 9.9d;
   em ~4 dias vira duplo motivo - esperado, nao e regressao).

**Follow-up tecnico registrado (nao e bloqueio):** constante
`RETRAIN_DATASET` de `run_weekly_retrain.py` atualizada para o dataset
fresco 20261227, para o retrain autonomo nao rodar mais no dataset de
19/12.

**Evidencia:** `weekly_retrain_audit.jsonl` (registro 27/12 12:53,
comparison=same_dataset); `zones/auto/zonemap_auto_20261215.json`;
manifest `datasets/fase5/dataset_manifest.json` (415.931 rows, 17
fontes); logs `%TEMP%\opencode\{walker_bg,retrain_20261227}.*`;
`merge_mt5.py` (merge read-only). Nada de MQL5/Config/Dashboard/magic
tocado; sujo alheio intacto.

## D55 - Padrao visual de PNG de teste (com tracado ate a saida) + direcao LTA/LTB e filtro RSI/POC (2026-12-28)

Decisoes do usuario (28/12), a partir do estudo reacao 23-24/12:

1. **Padrao dos PNGs de teste: sempre com tracado da trade** — formato de
   `trade_overlay.write_trades_overlay`: marcador na entrada + **linha fina
   ate a saida** (alvo/stop ou fim do horizonte), cor = resultado (verde win,
   vermelho loss), legenda com n/win/loss/netR. Nao entregar mais overlay
   de teste so com pontos de toque.
2. **Diagonais nao sao simetricas (direcao)** — a `direcao` mecanica de
   `touch_audit` (REJECT/BREAK x `lado`) depende de `label` (lookahead: so
   existe apos a janela) e ignora inclinacao. Regra do usuario:
   - **BUY**: LTA (`price_rising=True`) + mercado vindo de cima (`lado=acima`).
   - **SELL**: LTB (`price_rising=False`) + mercado vindo de baixo
     (`lado=abaixo`).
   - **Rompimento**: so a favor de **RSI e POC** — operacionalizado no teste
     como RSI momentum a favor (`rsi14>=50` buy / `<=50` sell) e POC atras do
     preco (POC abaixo p/ buy = suporte; POC acima p/ sell = resistencia).
3. **Validacao inicial (simetrica alvo=stop, sem `label`, 169 toques de 2
   mapas M15 — `estudo_reacao` n=26 e `minmap_m15big` n=143; janela curta,
   nao substitui retreino/gates formais)**:
   - Quadrante preferencial LTA/LTB (entrada direta, fora = skip): acerto
     direcional **65.7% (65/99)** vs **56.2%** da aproximacao pura (buy se
     `acima`, sell se `abaixo`); no `minmap` sozinho **63.5% vs 51.7%**.
   - Rompimento (close alem da linha) com **RSI a favor + POC atras** vs sem
     filtro: combinado **71.6% (n=74) vs 56.2% (n=169)** a 2 ATR e **77.0%
     vs 58.9%** a 3 ATR; no `minmap` sozinho **69.2% vs 51.7%** (2 ATR).
   - Regra causal combinada (quadrante preferencial + rompimento filtrado):
     direcao **78.9%** (19 entradas) no `estudo` e **62.6%** (99 entradas)
     no `minmap`; saida D37 p50 **+77.69R** com 99 trades vs **+65.88R** com
     141 da aproximacao pura (mean +0.80R vs +0.47R por trade).
   - Cautela: `minmap` foi janela de queda forte (SELL geral 74.1% a 2 ATR),
     por isso aproximacao pura de BUY sofreu; confirmar em amostra maior
     (walk-forward multi-mes) antes de virar feature/gate no walker.

## D56 - Veredito D24 do teste D55 causal como gate AND sobre a R1: DROP (2026-12-29)

Pergunta: a regra D55 (quadrante LTA/LTB + filtro de rompimento RSI/POC),
convertida em **gate AND sobre os sinais da R1 ativa** (nunca troca lado),
melhora o bot sob o protocolo D24?

**Metodo (congelado ANTES do run em
`Docs/status/ANALISE-D55-CAUSAL-D24-20261229.md` §2/§3/§6):** M15 canonico
`dataset/XAUUSD_M15.csv` (33.691 barras), M5/H1 canonicos, receita ativa
`gen_mode_heuristic` + `filter_min_risk(6.0)` + `ma_cross,ltf` +
`hmin/p50` + `simulate(max_open=1, spread=0.20)`; `FeatureBuilder(m15, h1)`
identico a `backtest_compare.main` (paridade exata: `ref` B0 = 137 trades,
+41,06R, PF 1,50, DD 13,04R = Fase 5). Painel 5 mapas simulados
separadamente (`ref`, `bigmap`, `big_view`, `minmap_m15big`,
`auto_20260515`) + pooled com dedup por `(entry_bar, direction)`; splits
cronologicos H1=2025-09..2026-04 e H2=2026-05..2026-12. Causalidade: so
barras `<= i`, `angle_deg < 0` (fallback `price_at(i) > price_at(i-1)`),
`rsi14` Wilder e POC 200 barras `<= i`; sem `label`/MFE/MAE futuro.
Teste automatico de no-lookahead (perturbacao de barras `> i`) nos testes.

**Veredito: DROP (conclusivo, `n >= 50` em todas as metades).**
`combined` (D55): pooled_full n=631 / +48,56R / PF 1,10 / DD 49,24 vs B0
n=734 / +52,93R / PF 1,09 / DD 45,34; pooled_H1 n=165 / -28,65R / PF 0,80
vs B0 n=207 / -13,90R / PF 0,92 (netR e PF pioram); pooled_H2 n=466 /
+77,21R / PF 1,23 vs B0 n=527 / +66,83R / PF 1,17 (melhora absoluta mas
**perde 61 trades** — viola clausula "sem degradacao de n" do KEEP D24).
`breakout_filtered` isolado: DROP em ambas as metades (pooled_H1
-13,81R/PF 0,77 n=67; pooled_H2 -0,26R/PF 1,00 n=141). `quadrant` isolado
nao promove: pooled_full +54,40R/PF 1,15 com queda de 235 trades e H1
-27,43R/PF 0,73 vs B0 -13,90R/0,92.

**Cobertura:** `minmap_m15big` gerou 0 sinais R1 elegíveis no M15 canonico
(0 contribuicao ao pooled; registrado no relatorio).

**Consequencia:** nenhum gate novo, `DEFAULT_HEUR_GATES` = `ma_cross,ltf`
intacto, `DEFAULT_EXIT_*` intacto, `/score` e EA inalterados. D55 permanece
apenas como regra visual/estudo documentado em D55 (sem wiring). Evidencia:
`Docs/status/RELATORIO-D55-CAUSAL-D24-20261229.md`,
`VisionMap/output/d55_causal_d24_{trades.csv,summary.json}`,
`VisionMap/python/d55_causal_gate.py`,
`VisionMap/python/tests/test_d55_causal_gate.py` (suíte VisionMap
**497 passed**). Nada commitado (só com PEDIDO).

## D58 - Gate `top_down`: definicao minima do viés diario D1 top-down (2026-12-31)

Pergunta: filtrar os sinais da R1 contra a direcao do mercado (top-down:
D1 -> H1 -> M15) melhora o bot sob o protocolo D24? Contexto: feedback
Cort 1 — 10/11 trades CONTRA o bias diario do D50 eram SELL contra alta
(sonda read-only: alinhadas 67t +7,79R vs contra 11t -7,76R); caveat:
D51 teve 3 alinhadas que perderam — alinhamento e necessario, nao
suficiente (gate filtra contra-tendencia, nao garante win).

**Definicao minima (pre-registrada ANTES do sweep; veredito em D59):**

- `TopDownCtx` (`heur_gates.py`): viés D1 = `market_data.bias_direction`
  (SMA fast/slow + dead-zones do repo) sobre o D1 resample do **proprio
  M15** (open first / high max / low min / close last; dias vazios
  dropados). Defaults `TOP_DOWN_FAST=10` / `TOP_DOWN_SLOW=30` dias
  (calibraveis via `--top-down-fast/--top-down-slow` no sweep).
- **Mapeamento causal por fecho diario** (espelho de
  `feature_builder._map_h1_bias`, paridade D29): o dia D so entra a
  partir do fecho da 1a M15 de D+1 (D+1 00:00); a barra M15 i usa o
  ultimo dia FECHADO <= fecho de i (a M15 que fecha exatamente na
  virada ve o proprio dia fechado — causal, mesma paridade do H1).
- **Neutro/sem dado = fechado nos DOIS lados**: dead-zones do
  `bias_direction`, ATR D1 <= 0, ou historia < slow barras D1 → bias 0
  → gate fechado (precedente D28 "neutro nao passa" / D29 "sem dado =
  fechado"). `zone`/`level` ignorados (propriedade de mercado, como
  `liq_sweep`/`ma_cross`).
- AND sobre a R1 (só restringe, nunca troca lado); NAO entra em
  `DEFAULT_HEUR_GATES` sem KEEP do sweep (D36 intacto).

**Metodo do sweep (congelado, `sweep_gates.py`):** M15 canonico
`dataset/XAUUSD_M15.csv`, zonemap_ref, spread 0.20, baseline R1 pura
unica; veredito individual `--gate top_down` e depois fase 2
`--gate ma_cross,ltf,top_down`; criterios KEEP D24 (netR >= baseline
E PF >= baseline, n >= 50, maxDD <= 1.2x baseline); n < 50 =
INCONCLUSIVO (calibrar grade fast/slow antes de DROP).

**Riscos registrados:** (1) n_trades pode cair < 50; (2) neutros e
feriados fecham dias inteiros; (3) warmup de slow=30 dias bloqueia o
inicio da amostra (comportamento esperado).

**Cobertura:** 10 testes novos (unit bull/bear/neutro/historia curta,
invariante de truncamento, dia crashado so apos o fecho, factory/
registry, subset de integracao, no-lookahead com spike futuro que
propaga so no FUTURO); suite VisionMap **518 passed** (arquivo
`test_tv_drawings_to_zonemap.py` excluido — WIP da sessao TV MAPAS,
sujo alheio intocado). Nada commitado (so com PEDIDO).

## D59 - Veredito D58 do gate `top_down` (isolado + combo): DROP (2026-12-31)

Pergunta D58: o gate AND `top_down` (viés D1 causal, fast=10/slow=30
dias) filtra os trades contra a tendencia do dia e melhora o bot?

**Metodo (o congelado em D58):** M15 canonico `dataset/XAUUSD_M15.csv`
(33.691 barras, 2025-07-18 -> 2026-12-20), zonemap_ref, spread 0.20,
baseline R1 pura unica, criterios KEEP D24.

**Resultado (sweep_gates.py):**

| Run | n | PF | netR | maxDD | Veredito |
|---|---|---|---|---|---|
| baseline R1 pura | 209 | 1.14 | +19.46 | 21.62 | — |
| `--gate top_down` | 137 | 1.03 | +2.72 | 13.89 | **DROP** |
| `--gate ma_cross,ltf,top_down` | 53 | 0.84 | -6.68 | 16.78 | **DROP** |

- Isolado: n=137 >= 50 (CONCLUSIVO) mas netR 2.72 < 19.46 e PF
  1.03 < 1.14 — o gate corta 72 trades e **86% do lucro** da baseline;
  win rate cai 33.0% -> 28.5%.
- Combo fase 2: n=53 >= 50 (CONCLUSIVO) mas netR -6.68 (negativo) e PF
  0.84 — pior que `ma_cross,ltf` sozinho (D36 KEEP) em TODAS as
  metricas; o viés D1 alinhado NAO e confluencia (D51 ja alertou: as 3
  alinhadas do D51 perderam).
- Sem grade: n >= 50 em ambos -> nao ha INCONCLUSIVO que justifique
  calibrar fast/slow (regra D48/D45 so entra em INCONCLUSIVO).

**Por que a sonda do dia anterior (Cort 1) nao se confirmou:** a sonda
usava bias do MESMO dia (leak intradiario) numa janela de 2 dias (D50/
D51); o gate causal usa o dia FECHADO anterior em 17 meses de dado — a
alinhacao diaria filtra tanto vencedor quanto perdedor na R1, sem poder
discriminativo.

**Consequencia:** `DEFAULT_HEUR_GATES` = `("ma_cross", "ltf")` intacto
(D36), `/score` e EA inalterados; `top_down` fica registrado como gate
utilizavel sob pedido (como D41/D44), mas NAO promovido. Evidencia:
`Docs/status/SWEEP-GATES-top_down-20261231.md`,
`Docs/status/SWEEP-GATES-ma_cross_ltf_top_down-20261231.md`, 10 testes
novos em `test_heur_gates.py`/`test_no_lookahead.py` (suíte VisionMap
**518 passed**). Nada commitado (so com PEDIDO).


## D57 - Render por zona no conversor TV mapas (2026-12-31; decisoes do usuario na janela STOP)

Pergunta: como deve ser a saida de imagem do `tv_drawings_to_zonemap.py`
(capturas `magic/tv_mapas/`) apos a decisao de matar `pages/`?

**Decisoes (question tool, 4 da sec 15.1 do handoff TV MAPAS):**

1. **1 PNG por zona** = TODOS os `rect`/Z da janela (nao so 1), em `zones/zone_<id>.png`.
2. **Canvas 1366x641** por zona = tela cheia real do Exness (prova:
   `magic/tv_mapas/ideia/ideia.png` e `ideia2.png`).
3. **`overview.png` REMOVIDO** (supera a decisao 2a da sec 12.1: sem recorte
   ao viewport — o render por zona ja e a tela); `pages/` continua removida.
4. `zonemap.json` / `touch_catalog.csv` / `meta.window` continuam com a
   **janela inteira** — so a saida de imagem muda.

**Implementacao:** `_render_zones()` (x_map pela caixa tempo da zona, escala
de preco full-bleed `y0=_HEADER_H..ZONE_H-1`, `in_viewport` vs
`vp_b0/vp_b1`, zonas futuras sem velas + aviso); `_zm_for_height(y0=,y1=)`;
`convert_capture` sem `overview_height`, limpa `pages/`+`overview.png`,
`meta["zones_png"]` + `meta["viewport"]`; CLI sem `--overview-height`.
Label cosmético `...T03:59:59.999999Z` (float ns do `_pos_to_iso`)
arredondado ao segundo **so no render** via `_iso_round_second` (o
`_pos_to_iso` que alimenta `verticals` fica intacto).

**Prova:** suíte VisionMap **529 passed / 0 failed** (11 no arquivo do
conversor, incluso `test_iso_round_second_cosmetic_label`); lote
regenerado 3x com `--all` — 3 capturas, **17/17 PNGs** (641,1366,3),
0 labels com fracao de segundo, nenhuma com `overview.png`/`pages/`.
Evidencia: `Docs/status/HANDOFF-TV-MAPAS-20261229.md` sec 16.
Nada commitado (so com PEDIDO).
