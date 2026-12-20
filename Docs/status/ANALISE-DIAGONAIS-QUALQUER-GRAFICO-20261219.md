# ANALISE — Diagonais em QUALQUER gráfico (visão do usuário) + estado 2026-12-19

> Stream A (CEO/opencode). Criado para **continuar depois** («minha vez»).
> Contexto: overlay x por `bar_index` CONCLUÍDO e **confirmado pelo usuário**
> («png ficou perfeito») — ver `HANDOFF-VISIONMAP-DIAGONAIS-20261219.md` §2.
> Próximo número de decisão em `VisionMap/DECISIONS.md`: **D38+**
> (D35, D36 e D37 já usados — D37 = saída condicionada NÃO promovida, §7.2).

## 1. O que o usuário quer (dito em 2026-12-19)

1. O código tem que **identificar toque em diagonais em qualquer gráfico** —
   MT5, print, **até online no TradingView / terminal web**.
2. **Não** é uma IA presa a uma imagem só: ela precisa **aprender com o
   passado** (o que já aconteceu quando o preço tocou a diagonal) e a partir
   disso **reagir e fazer entradas**.
3. Ela precisa saber **"até onde vai" quando toca na diagonal** — isto é,
   o movimento esperado (alvo/stop/RR) depois do toque.

## 2. Princípio que torna isso universal (desacoplamento pixel × preço)

- **A imagem serve só para CALIBRAR a linha.** Dois pontos de uma diagonal
  em pixels + `price_scale`/`time_scale` viram `price = a·tempo + b`
  (domínio **preço×tempo**).
- Depois disso, toque e reação são puro OHLC — **nenhum pixel entra**:

  ```
  toque = |barra ∩ linha(t)| ≤ 0,25·ATR14      (é exatamente o que touch_audit faz)
  ```

- Portanto o mesmo código roda no M15 do MT5, num CSV exportado do
  TradingView ou num feed online. O fix do overlay (x por `bar_index`) só
  mexia no **desenho**; a detecção sempre foi em preço.
- **Risco conhecido (por imagem nova):** o fit de x precisa de âncoras
  (`TIME_ANCHORS_*` em `ref_levels.py`, dispatch por nome do arquivo).
  - sem âncoras / âncoras fora do M15 → `fit_x_by_bar` devolve `None` →
    **fallback de relógio** (o bug antigo volta, com aviso no stderr);
  - nome fora do `_MAP_DISPATCH` → pior caso: usa as âncoras do mapa
    principal e gera fit **errado sem avisar**.
  - **Gate proposto:** se `max_resid > ~2 px` ou `n_anchors < 4`, não gerar
    o overlay (ou cair no fallback com erro claro) + teste cobrindo isso.
    (Pendente — só fazer se o usuário pedir.)

## 3. O que já existe (base aproveitada — nada disso é specifico de 1 imagem)

| Peça | Arquivo | O que faz hoje |
|---|---|---|
| Catálogo de toques | `VisionMap/python/touch_audit.py` | toque = episódio em diagonal, label REJECT/BREAK/NONE, latência, `reaction_atr`, direção (BUY/SELL), overlay PNG |
| Estudo "até onde vai" | `VisionMap/python/diag_leg_study.py` | MFE/MAE/retorno em ATR nas N barras após a âncora, por `conf_score` e lado |
| Confluência | `VisionMap/python/diag_confluence.py` | RSI14, FVD20, POC 200 barras, sweep fractal 2-2 → `confluence_score` 0..4 |
| Sinal R1 | `VisionMap/python/signal_r1.py` | diagonal entra por proximidade+reação (D33); confluência prioriza, não gateia (D34) |
| Linhas de qualquer print | `VisionMap/python/zone_extractor.py`, `auto_zonemap.py --bg-image` | extrai zonemap (`visionmap.zonemap.v1`) de imagem; `auto_zonemap` gera de extremos (pivots 2-2) |
| Walker/dataset | `VisionMap/python/zone_walker.py` | varre barras × zonas → dataset de treino |

## 4. Lacunas para a IA reagir e entrar (ordem honesta)

1. **Escala de episódios** — o estudo de pernas rodou com **n=38**.
   Precisa de milhares: rodar `touch_audit` + `diag_leg_study` sobre os
   **12 meses de M15** (e mais símbolos/tempos: XAUUSD, EURUSD, M5/M30/H1),
   saindo de "confluência melhora REJECT sell" para **distribuição**
   (p50/p75 do MFE em ATR por lado × confluência × tipo de toque).
   - Pré-requisito do item 2 (sem número grande, decisão de entrada é chute).
2. **Transformar distribuição em decisão** — alvo esperado / stop / RR no
   toque da diagonal, entrando como **campo do sinal R1** (hoje a diagonal
   só é confluência — D33). Saída esperada = quantil do MFE condicionado;
   stop = quantil do MAE. Só depois: gate/backtest (`backtest_compare`)
   + decisão em `DECISIONS.md` (**D37 — FEITO, ver §7.2-§7.3**).
3. **TradingView / web online** — não há acesso à plataforma daqui.
   Caminho: **print → `zone_extractor`/`auto_zonemap --bg-image`** (linhas
   em preço×tempo) **+ dados exportados → mesmo código de toque**.
   Tempo real = rodar este mesmo loop sobre o feed (não há integracao
   TradingView hoje; se for desejo, é item novo de produto).

## 5. Próximos passos concretos (retomar daqui)

1. ~~Conferência do PNG pelo usuário~~ **OK — usuário: «png ficou perfeito»**
   (auditoria 4.3 visual; amostra formal ≥20 toques continua valendo se
   quiser registrar em `PLANO-TREINO-DIAGONAIS-AULA.md`).
2. **Item 1 acima (escala de episódios)** — comando de partida:
   ```
   .\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.touch_audit ^
     --zonemap VisionMap/python/zones/zonemap_xuusd_aula.json ^
     --m15 dataset/XAUUSD_M15.csv --since 2026-10-20 --warmup 850 ^
     --out VisionMap/output/aula
   .\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.diag_leg_study ^
     --zonemap VisionMap/python/zones/zonemap_xuusd_aula.json ^
     --m15 dataset/XAUUSD_M15.csv --since 2026-10-20 ^
     --out <csv>
   ```
   Depois: estender para a janela inteira do dataset (12 meses) e, se
   houver zonemaps de outros períodos/símbolos, repetir por fonte.
   Critério de sucesso: **n ≥ ~500 episódios** com MFE/MAE por célula
   (lado × `conf_score`) estável o bastante para virar alvo/stop.
3. Pendências de commit desta linha (só com pedido do usuário):
   - corrigir acentos D33/D34 em `VisionMap/DECISIONS.md`
     (**só Edit/UTF8** — `Set-Content` do PS5.1 já corrompeu o arquivo);
    - promoção D33/D34 para baseline → `DECISIONS.md` **D38+** (reler o FIM);
   - arquivos sujos meus desta linha: `VisionMap/python/touch_audit.py`,
     `VisionMap/python/tests/test_touch_audit.py`,
     `Docs/status/HANDOFF-VISIONMAP-DIAGONAIS-20261219.md`,
     `Colaboradores/CEO/README.md`, `dica.txt`, este arquivo.
4. **Não mexer** no sujo das outras streams (`MQL5/**`, `Dashboard/**`,
   `sweep_gates.py`, `test_heur_gates.py`, `test_ai_route.py`, `magic/**`,
   `VisionMap/mapnew/**`, `_tmp_patch7.py`, `Docs/status/SWEEP-GATES-*`).

## 6. Estado verificado ao salvar (2026-12-19)

- Suíte VisionMap: **276 passed** (`pytest VisionMap/python/tests -q`).
- `test_touch_audit.py`: **13 passed** (6 novos: fit exato, âncora fora do
  índice, x por `bar_index`, ROI, marcador na posição, fit fora não desenha).
- PNG: `VisionMap/output/aula/touch_overlay.png` (1191×576, 38/38 no ROI);
  validação numérica no handoff §2 (âncoras 0,73 px vs 60,8 px; banda
  37/38 vs 20/38; contagens 17/14/7 = 38).
- `sync.ps1` no início: pull OK, push devolveu **HTTP 408** (repetir).
- **Nada commitado** nesta linha; `output/aula/*` é gitignored.

## 7. Escala de episódios EXECUTADA (2026-12-19, sessão «minha vez») — item 1 do §4 concluído

- `sync.ps1`: pull OK / push OK (408 resolvido — Everything up-to-date).
- Rodadas (leves, ~1-3 min; saídas em `VisionMap/output/escala/`, gitignored):
  - `touch_audit` `zonemap_bigmap` × M15 **inteiro** (2025-07-18→2026-12-15,
    warmup 850) → **355 toques / 5 diagonais** (D7=168, D6=133, D3=46,
    D10=7, D11=1); REJECT 57,7% · BREAK 36,3% · NONE 5,9%;
    BUY 48,7% · SELL 45,4%.
  - `touch_audit` `zonemap_big_view` × M15 desde 2026-09-15 → **261 toques /
    11 diagonais**; REJECT 52,9% · BREAK 37,5% · NONE 9,6%.
  - `diag_leg_study` (horizonte 40) correspondente → 359 + 261 = **620 linhas**
    (bigmap: 359 = catálogo 355 + 4 âncoras antes do warmup, o estudo não filtra).
- **BUG CORRIGIDO antes de agregar** (`diag_leg_study.py::_leg_metrics`): os
  extremos ignoravam o lado — sell usava `high` no favorável (subestimava MFE)
  e `low` no adverso (MAE com sinal errado, chegava a negativo). Agora buy =
  fav `high`/adv `low`, sell = fav `low`/adv `high`. Teste novo
  `tests/test_diag_leg_study.py` (3 passed: buy, sell, none). Números antigos
  de sell deste estudo (inclusive o n=38 original) estavam com essa distorção;
  `ret_atr` nunca foi afetado.
- **Suíte VisionMap: 285 passed** (era 276 + 3 testes novos + 6 de outra
  sessão que entraram no meio — tudo verde, sem falha alheia).

### 7.1 Distribuição (n=620, p50/p75 em ATR, horizonte 40 barras)

| Célula (lado × conf) | n | MFE p50 | MFE p75 | MAE p50 | MAE p75 | ret p50 |
|---|---|---|---|---|---|---|
| buy low 0-1 | 261 | 3,21 | 4,92 | 2,20 | 4,38 | **+0,41** |
| buy mid 2 | 42 | 3,03 | 5,98 | 2,20 | 4,60 | +0,31 |
| buy high 3-4 | 4 | — (n insuficiente) | | | | −1,25 |
| sell low 0-1 | 222 | 4,04 | 6,03 | 1,27 | 2,47 | **+1,58** |
| sell mid 2 | 41 | 4,03 | 6,48 | 1,88 | 2,59 | +1,06 |
| sell high 3-4 | 3 | — (n insuficiente) | | | | +2,38 |

- Por label: **BREAK** ret p50 +1,72 (low) / +1,05 (mid) — melhor retorno;
  **REJECT** ret p50 +0,47/+0,73. **buy REJECT ret p50 = −0,02** (n=184) —
  comprar rejeição de diagonal não paga; **sell REJECT +1,27** (n=161).
- `conf_score` fortemente enviesado para 0-1 (520/620); high 3-4 tem n=7 →
  célula high descartável por enquanto; usar banda **low 0-1 vs mid 2**.
- Critério n≥~500: **OK no total (620)** e por célula de decisão
  (lado × banda: 261/222/42/41) — estável para virar alvo/stop nas bandas
  low/mid; alta confiança precisa de mais dados.

### 7.2 Item 2 do §4 — CONCLUÍDO (2026-12-20): distribuição virou decisão (D37)

- **Feito:** `VisionMap/python/diag_exit.py` (tabela (direção × banda de
  `conf_score`), chave **sem `label`** — lookahead; variantes
  `p50`/`tgt75`/`p75`; alta confiança (n=7) fora; `MIN_N=30`;
  `--check` regenera dos CSVs); `backtest_compare --exit {linha,dist}`
  + `--exit-variant` (só R1/`gen_mode_heuristic`, horizontais =
  fallback linha); `signal_r1.heuristic_signal_at(exit_variant=…)` +
  pass-through em `LiveFeatureService.r1_signal` (paridade testada nas
  3 variantes × puro/gated).
- **Veredito: NÃO PROMOVER — saída de linha continua default (D37).**

### 7.3 Backtest A/B das saídas (spread 0,20 · gates D36 · 33.346 barras M15)

| Saída | n | WR | PF | netR | expect | maxDD | hold médio |
|---|---:|---:|---:|---:|---:|---:|---:|
| **linha (baseline)** | **133** | **39,1%** | **1,45** | **+37,29** | **0,28** | 8,95 | 5,8 barras |
| dist p50 | 116 | 39,7% | 1,45 | +32,12 | 0,28 | 8,07 | 7,5 |
| dist tgt75 | 84 | 34,5% | 1,25 | +14,05 | 0,17 | 8,04 | 11,2 |
| dist p75 | 76 | 34,2% | 1,25 | +12,64 | 0,17 | 8,58 | 12,9 |

- **Diagnóstico (JSONs):** alvo dist mais longo → posição aberta mais
  tempo → com `max_open=1` menos entradas cabem (133→76); TP estático
  em ATR ignora a próxima linha do mapa; stop da linha (~0,5–1,5 ATR
  além da zona) é mais curto que o da tabela (1,27/2,20 ATR).
- **Por que a distribuição não venceu:** MFE/MAE do estudo é excursão
  máxima em 40 barras (não preço de fechamento atingível antes do
  stop), e a população (toques de diagonal) ≈ mas ≠ entradas da R1
  (reação + gates + horizontais).
- Relatórios: `VisionMap/output/escala/bt_exit_{linha,dist_p50,
  dist_tgt75,dist_p75}.md` (gitignored).

### 7.4 Escala extra (se precisar de células maiores)

- Calibrar as 3 imagens de `magic/diagonais` (m5/m15/m30 →
  `zone_extractor` + `TIME_ANCHORS_*`) para destravar M5/H1; não há
  dataset EURUSD/M30 hoje.
- Experimentos futuros só com pedido: híbrido (TP = min(linha, dist)),
  stop de linha + alvo dist, ou alvo como fração da próxima linha.

### 7.5 Híbridos hmin/hdist (D38) — PROMOVIDO hmin/p50 (2026-12-20)

- **Feito (Fase 1):** `EXIT_MODES` + `exit_mode` `{linha,dist,hmin,hdist}`
  em `backtest_compare._make_signal`/`gen_mode_heuristic` (hmin = SL de
  linha + TP = o mais próximo entre linha e dist; hdist = SL de linha +
  TP de dist; guarda MIN_RR; população = linha por construção; sem spec =
  fallback linha) + `signal_r1`/`live_features` pass-through; CLI `--exit`
  4 escolhas. Testes: geometria/guarda/fallback/população + paridade
  híbrida 2 modos × p50/p75 × puro/gated (8) + pass-through vivo.
- **Backtest A/B (harness do D37: spread 0,20 · gates D36 · 33.346 barras
  M15 2025-07-18 → 2026-12-15; critério D24 pré-registrado: netR > +37,29 ·
  PF ≥ 1,45 · n ≥ 120 · maxDD ≤ 10,7):**

| Saída | n | WR | PF | netR | expect | maxDD | hold |
|---|---:|---:|---:|---:|---:|---:|---:|
| linha (baseline) | 133 | 39,1% | 1,45 | +37,29 | 0,28 | 8,95 | 5,8 |
| **hmin p50** | **133** | **39,8%** | **1,51** | **+41,50** | **0,31** | **7,07** | 5,8 |
| hmin p75 | 133 | 39,1% | 1,45 | +37,29 | 0,28 | 8,95 | 5,8 |
| hdist p50 | 119 | 36,1% | 1,53 | +40,95 | 0,34 | 10,69 | 6,9 |
| hdist p75 | 98 | 32,7% | 1,40 | +27,23 | 0,28 | 10,69 | 9,2 |

- **Veredito: PROMOVER hmin/p50 como default da R1 (D38, decisão do
  usuário na retomada).** Passa nos 4 critérios e é dominante sobre a
  linha em todas as métricas com **as mesmas entradas e mesmo SL**
  (133 trades idênticos; 32 em diagonais = 8 zonas). hmin/p75 = no-op
  (0 TP diferentes); hdist p50 falha n (119 < 120) e hdist p75 falha
  PF/netR/n.
- **⚠ Fragilidade registrada:** o ganho inteiro (+4,21R) vem de
  **exatamente 1 trade dos 133** — flip de −1R (atingiria o SL) para
  +3,21R (saiu no alvo p50 antes); nos outros 31 de diagonal a próxima
  linha era mais próxima. Seleção in-sample de 4 variantes = viés de
  múltipla comparação. Monitorar; reversão = `--exit linha` /
  `exit_mode="linha"`.
- **Wiring:** `DEFAULT_EXIT_MODE="hmin"`/`DEFAULT_EXIT_VARIANT="p50"`
  consumidos por CLI `--exit`, `gen_mode_heuristic`,
  `heuristic_signal_at` e `r1_signal` (paridade mantida; baselines de
  teste explícitos com `exit_mode="linha"`); 2 testes novos (default
  promovido nos 2 lados + assinatura do serviço vivo).
- **Suítes:** VisionMap **319 passed** + PythonAI **212 passed + 1
  skipped**. Relatórios: `VisionMap/output/escala/bt_exit_*.md`
  (gitignored); detalhe: `Docs/status/HANDOFF-HIBRIDOS-D38-20261220.md`.

### 7.6 Scale-out 50/50 (D40) — FERRAMENTA, default segue hmin/p50 (2026-12-20)

- **Diagnostico do gap (passo 1):** nos 31 trades com spec da janela de
  referencia, o alvo dist fica **p50 = +1,69 ATR** mais longe que a
  proxima linha (razao dist/linha p50 = 1,91x); so 1/31 fica mais perto.
  Guarda MIN_RR passa 31/31 (nao e o limitante — e a distancia). A
  troca efetiva do hmin naquele mapa = **1 trade** (bar 32758, flip
  sl->tp, +4,21R). Os 133 trades estao todos em 2026-11-25 -> 2026-12-15
  = janela do zonemap_ref; a selecao das 4 variantes do D37/D38 foi em
  **21 dias**.
- **OOS bigmap (passo 2, `--zonemap zonemap_bigmap.json`, janela
  2022-09 -> 2029-04, independente da selecao):**

| saida | n | WR | PF | netR | maxDD |
|---|---:|---:|---:|---:|---:|
| linha | 461 | 12,8% | 0,94 | -24,21 | 64,76 |
| hmin/p50 | 468 | 15,0% | 1,00 | **+0,97** | 63,61 |
| scale | 461 | 15,2% | 0,98 | -8,90 | **61,46** |

  Flips linha->hmin (459 comuns): 129 com TP diferente (vs 1/131 no ref)
  — 13 `sl->tp` (+~60R) vs 9 capados `time->tp` (-~33R), liquido +25R.
  **hmin >= linha nos 2 mapas**, mas no bigmap os dois ~ breakeven e a
  tabela p50 foi calibrada nos episodios do proprio bigmap (meio
  in-sample) — ressalva.
- **Scale-out 50/50 (passo 3, D40):** SL de linha; 50% fecha no
  TP1 = min(linha, dist) com guarda MIN_RR; 50% segue com o MESMO SL ate
  TP2 = linha; sem spec/dist>=linha/guarda falha -> saida unica de linha.
  Um `Trade` por posicao (media ponderada, custo 1x, `reason` `tp+tp`/
  `tp+sl`/...); posicao ocupa `max_open` ate a perna final; SL vence
  empate na mesma barra.

| mapa | n | WR | PF | netR | maxDD |
|---|---:|---:|---:|---:|---:|
| ref (133) scale | 133 | **39,9%** | 1,48 | +39,40 | 7,07 |
| bigmap (461) scale | 461 | **15,2%** | 0,98 | -8,90 | **61,46** |

  Sintese: scale = **mais vencedores** (WR +0,8pp ref / +2,4pp bigmap) e
  melhor DD; netR fica entre linha e hmin nos 2 mapas (**hmin segue
  lider em netR**). Por isso D40 = ferramenta, nao default.
- **Code:** `EXIT_MODES += "scale"`, `Signal.tp2`, ramo `_make_signal`,
  `simulate` com slots/legs, CLI `--exit scale`; `signal_r1` so
  docstring (vivo usa so `tp`=TP1 ate wiring de saida parcial); 7
  testes novos, **suite VisionMap 333 passed**. Relatorios
  `VisionMap/output/escala/bt_exit_scale_ref.md` e
  `oos_bigmap_scale.md` (gitignored); detalhe:
  `Docs/status/HANDOFF-SCALEOUT-D38-20261220.md`.

### 7.7 Fase 2 — estudos M5/H1 + calibração new estudo (2026-12-20)

Itens 1–3 do escopo Fase 2 (detalhe: `HANDOFF-FASE2-CALIBRACAO-M5H1-
20261220.md`). Nada commitado ainda.

**Item 1 — touch_audit + diag_leg_study (M5/H1):**

| run | zonemap | toques/diag | leg linhas | válidas | buy low0-1 | sell low0-1 |
|---|---|---|---|---|---|---|
| `fase2_m5` | diagonais_m5 | 22 / 13 | 22 | 20 | **−1,88** | **+2,69** |
| `fase2_h1` | xuusd_aula | 21 / 8 | 21 | 17 | **−3,41** | **+6,77** |
| `fase2_m5_bigmap` | bigmap | 583 / 5 | 593 | 544 | +0,97 (n249) | +1,44 (n203) |
| `fase2_h1_bigmap` | bigmap | 177 / 5 | 180 | 170 | +0,08 | +0,11 |

**Item 2 — backtest R1 por TF (`--no-model --spread 0,20`, gates
`ma_cross,ltf`, exit hmin/p50):**

| run | barras | B-heur n | WR | PF | Total R | maxDD |
|---|---|---:|---:|---:|---:|---:|
| M5 | 100.001 | **206** | 34,0% | **1,43** | **+60,52** | 15,80R |
| H1 | 8.343 | 32 | 37,5% | 1,13 | +2,65 | 4,03R |
| baseline M15 | 33.346 | 133 | 39,8% | 1,51 | +41,50 | 7,07R |

  Ressalvas: ltf degenerado no M5 (m5 == main); n_label/time-stop/warmup
  em barras mudam de escala por TF; H1 n=32 não conclusivo.

**Item 3 — calibração `magic/diagonais/new estudo.png` (4h, 1285×543):**

- `ref_levels.py`: `REF_LEVELS_NEW_ESTUDO` (5 refs: 4228,589 / 4167,409 /
  3962,441 / 3909,175 / 3827,640 — 4228 confirmado, não 4278),
  `TIME_ANCHORS_NEW_ESTUDO` (8 âncoras x↔índice H1: 146,5→2026-10-07
  21:00 … 1173,5→2026-11-13 22:00; as 3 caixas ilegíveis resolvidas por
  fit: b6=10 Nov 18h, b7=12 Nov 18h, b8=13 Nov 22h), ROI
  `(0,46,1171,518)` e dispatch — needle único, sem colisão.
- Fit tempo: **1,65298 px/barras H1**, resid máx **1,353 px** (rms 0,662);
  preço: `fit_price_scale` 5/5, price_err máx 0,67 $.
- `zone_extractor` → **rate 1,0 passed** (H=5 V=8 D=11 Z=0) →
  `zones/zonemap_new_estudo.json`; testes novos: suite
  `test_zone_extractor` **32 passed**.
- `touch_audit` H1 (`--since 2026-10-01 --warmup 213`): **74 toques / 8
  diagonais**, 74/74 no ROI; REJECT 50,0% / BREAK 40,5% / NONE 9,5%;
  SELL 48,6% / BUY 41,9%; latência média 5,5 barras (mediana 4).
- `diag_leg_study` → 88 linhas (sem warmup), **80 válidas** — período em
  queda: sell REJECT **+2,91** (n20) e sell BREAK **+1,85** (n21) vs buy
  REJECT **−0,63** (n24) e buy BREAK **+0,27** (n15); outcome_96: stop 42
  / target 38. Relatórios em `VisionMap/output/fase2_h1_newestudo/`
  (gitignored).

## 8. Cross-links (2026-12-20, sessão «minha vez»)

- **`Docs/status/ANALISE-INCLINACAO-PERNAS-20261220.md`** — estudos de
  inclinação/pernas/reversão sobre os MESMOS 620 episódios do §7.1;
  colunas novas `angle_deg`/`price_rising`/`ratio` + first-touch
  (`tt_target_bars`/`tt_stop_bars`/`outcome_96`) no `touch_audit`/
  `diag_leg_study`; gate `diag_angle` (sweep D24) → **D41** (KEEP
  isolado, fora do `DEFAULT_HEUR_GATES`); **§9 = derivação first-touch de
  barras/hit-rate do `diag_exit`** (CSVs regenerados, `--check` verde,
  tabela de quantis intocada).
- **Nota §7.1:** as «barras até o TP» são **first-touch** (mediana
  12–16, ANALISE-INCLINACAO §3/§9.2) — as medianas de `mfe_bar` (barra
  do extremo, 18–25) **não** servem como tempo de alvo.
- Pendência antiga (cross-link §7.6) resolvida aqui: §7.6 é do D40
  (scale-out, sessão paralela); este §8 cumpre o cross-link.
