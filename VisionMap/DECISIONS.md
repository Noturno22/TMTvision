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

---

## D7 — Labels REJECT/BREAK/NONE, horizonte N barras

**Data:** 2026-12-16 · **Status:** default N=20 (revisar na Fase 1)

**Decisão:** classificar desfecho de cada zona×barra em:
- `REJECT`: preço tocou a zona e voltou ≥ X*ATR na direção oposta em ≤ N barras
- `BREAK`: preço atravessou a zona e fechou do outro lado ≥ Y*ATR em ≤ N barras
- `NONE`: nada disso em N barras

**Default:** N=20 barras M15 (~5h), X=0.5, Y=0.5 (ajustar conforme distribuição de labels — critério da Fase 1: nenhum label <5% nem >80%).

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

## Checklist de revisão antes de cada fase

Antes de iniciar a fase N:
- [ ] Critério de "pronto" da fase N-1 cumprido (ver `PLAN-MASTER.md`)
- [ ] Instalações da fase N em `INSTALLS.md` feitas
- [ ] Contratos de `architecture/data-contracts.md` atualizados se mudou schema
- [ ] Decisões novas registradas aqui com data e racional
