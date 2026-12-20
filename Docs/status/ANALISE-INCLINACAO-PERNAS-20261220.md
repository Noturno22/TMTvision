# ANALISE — Inclinação da diagonal, pernas até o TP e reversão vs continuidade — 2026-12-20

> Stream A (CEO). Item 5/6 do `HANDOFF-TESTES-AFINACOES-METRICA-GATE-20261220.md`
> §4 (feedback do usuário 2026-12-20: D9#3 errou a direção; «ele aprendeu?»;
> marcar pernas até o TP; estudar reversão vs continuidade).
> **Só análise (§4.1) — nenhum código de produção alterado.** Scripts em
> `C:\Users\Noturno\AppData\Local\Temp\opencode\estudo56_item5.py` e
> `estudo56_walk96.py` (read-only; promoção a `VisionMap/python/` só se o
> usuário pedir).
>
> **Aviso:** nesta mesma janela a sessão paralela do item 3 gravou D40
> (scale-out) em `DECISIONS.md`/`ANALISE-DIAGONAIS` §7.6 — este doc é
> separado justamente para não colidir; cross-link no §7.6 fica para quando
> os arquivos estiverem livres.

## 0. Dados e método

- **620 episódios** de toque em diagonal (2 fontes): `bigmap` 359 +
  `big_view` 261 — os mesmos CSVs do estudo do D37:
  `VisionMap/output/escala/{bigmap,big_view}/{touch_catalog,diag_leg_study}.csv`
  (horizonte de label 40 barras, sem lookahead: label só p/ catalogação).
- **Inclinação** por episódio = `angle_deg` + `ratio` do objeto diagonal no
  zonemap de origem (`zones/zonemap_{bigmap,big_view}.json`, campo
  `diagonals[].from/to` transformado pelo `price_scale`):
  `angle_deg < 0` ⇔ **preço sobe** (rising), `> 0` ⇔ preço desce (falling).
  Amplitude: 26,6°/45°/63,4° (Gann 0,5/1/2); rising 284 × falling 289.
- **Direção «label»** = a regra atual da R1 (REJECT/BREAK × lado de origem)
  já embutida no catálogo (`direcao`); `ret_atr` = retorno em ATR da âncora
  **na direção do label** (janela 40).
- **Alvo/stop** = `EXIT_TABLE` variante `p50` (default D38) por célula
  (direção × banda de `conf_score`).
- **Perna completa** = caminhada barra a barra da âncora até +96 barras
  (espelho `MAX_HOLD_BARS` do backtest) com preço de entrada = `close` da
  âncora, alvo/stop em `close ± cell*ATR14` — **primeiro toque vence**;
  empate intra-barra = `both_bar` (não ocorreu em nenhum episódio).
  Alinhamento por `timestamp` (os `bar_index` das 2 fontes têm cortes
  diferentes).
- **Ressalvas honestas:** (1) catálogo **não** é o backtest — os 573
  episódios com direção incluem toques que os gates `ma_cross ∧ ltf` nunca
  deixariam entrar; estatística de qualidade de sinal, não de PnL do sistema.
  (2) p50 é mediana **por construção** → ~50% de hit de alvo e stop é
  esperado; o valor está nos cortes (inclinação/diagonal). (3) vários cortes
  testados = viés de múltipla comparação; qualquer gate daqui precisa de
  validação out-of-sample/backtest antes de virar regra (protocolo D24).

## 1. «Ele aprendeu?» — resposta honesta

O modelo v2 aprende **toque/zona → label** (REJECT/BREAK/NONE via
`zone_scores`), **não direção de trade**. Direção hoje vem da lógica do
label (REJECT/BREAK × lado) + gates heurísticos. O erro de direção do D9#3
é exatamente o gap: a inclinação da diagonal é uma pista de direção que o
modelo não usa. Este doc mede **se** (e como) ela serve — ver §2.

## 2. Estudo (a) — direção por inclinação

### 2.1 Regra candidata «along-slope» (opera na direção da inclinação) — REJEITADA

n=573 episódios com direção (label):

| regra | win% | mean ret (ATR) | sum |
|---|---:|---:|---:|
| **label (atual)** | **62,8%** | **+0,973** | **+557,7** |
| along-slope (rising→buy, falling→sell) | 45,9% | −0,438 | −251,2 |
| anti-label | 37,2% | −0,973 | −557,7 |

- Concordância along × label = 49,2% (291 discordam).
- **Nos discordantes, o label vence 66,7% × 33,3%.**
- Caso-tipo D9#3 («label erra & along acerta»): **n=97 (16,9%)** — mas
  «label acerta & along erra» (slope quebraria): **n=194 (33,9%)**.
  A inclinação sozinha **quebra 2× mais do que salva** → não usar como
  override de direção.

### 2.2 O que a inclinação SIM quebra bem: qualidade/confiança (corte monotônico)

| \|angle\| | n | label win% | label mean | alvo-primeiro (h40) | alvo-primeiro (h96) |
|---|---:|---:|---:|---:|---:|
| <30° | 419/413 | 59,7% | +0,804 | 38,5% | 44,8% |
| 30–45° | 139/135 | 69,8% | +1,167 | 47,1% | 54,1% |
| 45°+ | 15/15 | **86,7%** | **+3,907** | 60,0% | **80,0%** |

- **Steepness é monotônica em WIN do label, em mean ret e em continuidade
  (alvo-primeiro)** nos dois horizontes. Diagonais rasas (<30°) = 73% da
  amostra e pior qualidade.
- Cruzamento inclinação × lado de origem (label): melhor célula
  **rising/abaixo = 73,1% win (n=145)**; rising/acima 58,3%;
  falling/* ~59–60%.

### 2.3 Por diagonal — heterogeneidade forte (filtro candidato)

| diag | n | angle | label mean | alvo-primeiro h96 | stop-primeiro h96 |
|---|---:|---:|---:|---:|---:|
| D10 | 57 | +45° | +1,385 | **66,7%** | 31,6% |
| D3 | 48 | −45° | +1,974 | 53,3% | 44,4% |
| D5 | 16 | −26,6° | +1,532 | 50,0% | 50,0% |
| D7 | 187 | +26,6° | +0,909 | 48,1% | 49,7% |
| D6 | 181 | −26,6° | +0,759 | 41,8% | 57,1% |
| D8 | 35 | +26,6° | +0,141 | 40,0% | 60,0% |
| **D2** | 34 | −45° | **−0,338** | **33,3%** | **66,7%** |

- **D2 = diagonal ruim** (label com mean negativo, 2/3 de stop-primeiro);
  D8/D6 = piores restantes. D10/D3 = fortes.
- Nota: D2 é justamente uma diagonal de 45° — **ângulo sozinho não basta**
  (identidade/histórico da diagonal importa); steepness é qualidade média,
  não garantia.

### 2.4 Veredito do estudo (a)

1. **Não** promover inclinação como regra de direção (§2.1 — rejeitado).
2. Promover como **feature de confiança/filtro de entrada**:
   candidatos = `|angle| ≥ 30°` (corte monotônico, §2.2) e/ou exclusão/
   downweight de diagonais com histórico negativo (D2; §2.3) — como
   **gate de CONFLUÊNCIA** junto dos KEEP `ma_cross ∧ ltf`, nunca
   substituindo a direção do label.
3. Validação obrigatória antes de wiring: sweep/backtest (D24) —
   `backtest_compare` está com a sessão do D40; registrar `TREINO:`
   para quando liberar.

## 3. Estudo (b) — perna completa até o alvo TP

- **Primeiro toque do alvo (walk 96 barras), pooled: mediana 12–16 barras**
  por célula (buy/low 12, buy/mid 13, sell/low 16, sell/mid 12).
- O horizonte de 40 do `diag_leg_study` **escondia 89 episódios** sem hit
  em 40: em 96 barras → 40 alcançam alvo, 41 tocam stop, 8 timeout.
  (O `mfe_bar` do CSV é a barra do **extremo**, não do primeiro toque —
  por isso as medianas 27–32 do §7.1 não são «barras até o TP».)
- Hit de alvo em 96 por célula: buy/low 50,8% · buy/mid 47,6% ·
  sell/low 44,3% · sell/mid 50,0% (timeout ≤ 10%).
- **Implicação:** a perna até o TP existe e é curta (≤ ~16 barras na
  mediana); ligação com `diag_exit` (p50/tgt75/p75) continua válida, mas a
  métrica de «barras até o alvo» deve ser **first-touch**, não `mfe_bar`.

## 4. Estudo (c) — reversão vs continuidade

Pooled (p50 thresholds, walk 96): **alvo-primeiro 270 × stop-primeiro 285
= odd 0,95x** — nos mediões é moeda de cara (esperado; §0 ressalva 2).
O que separa:

| corte | alvo-primeiro | stop-primeiro | leitura |
|---|---:|---:|---|
| \|angle\| <30° (n=413) | 44,8% | 53,8% | reversão leve |
| \|angle\| 30–45° (n=135) | 54,1% | 44,4% | continuidade leve |
| \|angle\| 45°+ (n=15) | **80,0%** | 20,0% | continuidade forte |
| D10 (n=57) | 66,7% | 31,6% | diagonal de continuidade |
| D2 (n=33) | 33,3% | 66,7% | diagonal de reversão |
| D6 (n=177) / D8 (n=35) | 41,8% / 40,0% | 57,1% / 60,0% | reversão |

- **A resposta «reversão vs continuidade» é POR DIAGONAL e POR
  INCLINAÇÃO** — não existe taxa única (o 0,95x pooled esconde cortes de
  80/20 a 33/67).
- Base para RR/«até onde vai»: células steep/fortes → esperar continuação
  (alvo p75 mais justo, stop p50); células rasas/D2/D8 → reversão
  predominante (cuidado com alvo longo — ecoa o achado do D37: alvo longo
  trava a posição).

## 5. Próximos passos propostos (análise feita; código só com pedido)

1. **`touch_audit`/`diag_leg_study`:** colunas novas `angle_deg` +
   `price_rising` (e `ratio`) por episódio + colunas de first-touch
   (`tt_target_bars`, `tt_stop_bars`, `outcome_96`) — pequenas, com testes
   (positivo/negativo), suíte verde. — **FEITO 2026-12-20** (§8).
2. **Gate de confiança (§2.4):** candidato `|angle| ≥ 30°` e/ou filtro
   D2 — **`TREINO:` + sweep D24** quando `backtest_compare` liberar
   (sessão D40); nada de wiring antes do sweep. — **FEITO 2026-12-20**
   (§8): gate `diag_angle` + 3 sweeps; veredito parcial em §8.
3. **`diag_exit`:** considerar first-touch (§3) na derivação de barras/
   hit-rate; tabela de quantis continua como está. — **FEITO 2026-12-20**
   (§9): CSVs do estudo regenerados com first-touch (620 linhas),
   `--check` do `diag_exit` verde, derivação proposta/documentada em §9 +
   docstring do `diag_exit`.
4. Cross-link deste doc no `ANALISE-DIAGONAIS` §7.6/§8 quando o arquivo
   estiver livre (sessão paralela editando às 12:10). — **FEITO
   2026-12-20** (§8/§9 da ANALISE-DIAGONAIS — cross-link gravado, ver
   §9.4).

## 6. Estado git

- **Nada commitado** (salvar/parar pedido pelo usuário 2026-12-20);
  stage exato se pedir commit: ver §8.3.
- Código desta etapa (§8) sujo e não commitado: `zone_sources.py`,
  `touch_audit.py`, `diag_leg_study.py`, `heur_gates.py`, `sweep_gates.py`
  + `tests/{test_touch_audit,test_diag_leg_study,test_heur_gates}.py`
  + 3 relatórios `SWEEP-GATES-*` novos.
- Sujo alheio intacto: `DECISIONS.md`/`ANALISE-DIAGONAIS`
  (`backtest_compare`/`signal_r1`/`test_backtest_compare` — sessão D40 /
  Fase 2 com `ref_levels`/`test_zone_extractor`/`trade_overlay` em voo),
  MQL5/**, Dashboard/**, magic/**, `mapnew/`, `_tmp_patch7.py`.

## 8. Implementação + sweeps D24 (2026-12-20, mesma sessão)

> Pedido do usuário: «continuar e seguir com melhorias» → itens 1 e 2 do
> §5. `backtest_compare` liberado (D40 commitado `817b52e`).

### 8.1 Código (§5.1 + §5.2)

- **`zone_sources.Zone.angle_deg`** (novo campo, default None) —
  propagado do JSON (`diagonals[].angle_deg`) em
  `ZoneMapSource._build_diagonals`/`_diagonal_zone`; `MultiZoneSource`
  herda via `replace`. Sem o campo (mapa antigo) = None → nada restringe.
- **`touch_audit`:** colunas `angle_deg`, `price_rising` (ângulo < 0 =
  preço sobe, y da imagem p/ baixo), `ratio` em toda linha do catálogo.
- **`diag_leg_study`:** mesmas 3 colunas (copiadas do toque) +
  first-touch **`_first_touch`** (walk `WALK_BARS=96` = MAX_HOLD_BARS,
  alvo/stop da célula **p50** via `diag_exit.exit_for`, entrada
  `close[i]`, primeiro toque vence, empate intra-barra = `both_bar`) →
  `tt_target_bars`, `tt_stop_bars`, `outcome_96`
  (`target|stop|both_bar|timeout|""`). `mfe_bar` continua = barra do
  extremo (métrica antiga, não é first-touch).
- **Gate `diag_angle` (`heur_gates`):** `DiagAngleCtx`,
  `ANGLE_MIN_DEG=30.0` (§2.2); só restringe **diagonais** com ângulo
  conhecido (`|angle| < 30` → fechado); **horizontais/ângulo
  desconhecido PASSAM** (estudo só mediu diagonais); `exclude` p/ ids
  com histórico negativo (D2, §2.3). Parâmetros novos em
  `build_gate_contexts(diag_angle_min=, diag_exclude=)`.
- **`sweep_gates`:** CLI `--angle-min` (default 30) e `--diag-exclude`
  (lista com vírgula; erro se usado sem `--gate diag_angle`); parâmetros
  no cabeçalho do relatório.
- **Testes +10** (touch_audit +2 colunas pos/neg; diag_leg_study +4
  first-touch target/stop/both+timeout/sem-spec; heur_gates +4
  steep×rasa, exclude+min, factory/registry, integração subset).
  **Suíte VisionMap: 345 passed** (era 333).

### 8.2 Sweeps D24 (spread 0.20, 33.346 barras, exit default hmin/p50 D38)

Baseline R1 pura única de todos os runs: **n=174 · WR 35,1% · PF 1,24 ·
netR +28,15 · maxDD 14,48**.

| run | n | WR | PF | netR | maxDD | veredito vs pure |
|---|---:|---:|---:|---:|---:|---|
| `diag_angle` (min 30°) | 166 | 36,1% | 1,28 | **+30,62** | 14,02 | **KEEP** |
| `diag_angle` + **exclude D2** | 162 | 36,4% | 1,31 | **+32,72** | 14,02 | **KEEP (melhor variante)** |
| `ma_cross,ltf` (default atual) | 133 | 39,8% | **1,51** | **+41,50** | **7,07** | KEEP |
| `ma_cross,ltf,diag_angle` | 124 | 37,9% | 1,35 | +27,30 | 7,76 | DROP (netR) |

- Relatórios: `SWEEP-GATES-diag_angle-20261220.md`,
  `SWEEP-GATES-diag_angle-excludeD2-20261220.md`,
  `SWEEP-GATES-ma_cross_ltf_diag_angle-20261220.md`,
  `SWEEP-GATES-ma_cross_ltf-20261220-hmin.md` (repetição do par no
  harness atual — replica o KEEP do D36 com hmin/p50).
- **Leitura honesta (comparação marginal = par vs par):** `diag_angle`
  isolado **melhora** a R1 pura (netR +2,47, PF +0,04, DD −0,46, só 8
  trades removidos) → **KEEP isolado**; **exclude D2 melhora ainda mais**
  (netR +4,57, PF +0,07 — confirma §2.3, D2 é diagonal ruim). Mas
  somado ao par default ele **piora tudo** vs `ma_cross,ltf` alone: netR
  **−14,20** (41,50→27,30), PF −0,16, DD +0,69, n −9 — os 9 trades que
  ele corta do par eram grandes vencedores. → **NÃO promover `diag_angle`
  para `DEFAULT_HEUR_GATES`**; o filtro de ângulo conflita com os KEEP
  `ma_cross ∧ ltf` nesta amostra.
- **Veredito gravado: `DECISIONS.md` D41** (2026-12-20). Run pendente
  `--diag-exclude D2` **rodado e concluído** (relatório
  `SWEEP-GATES-diag_angle-excludeD2-20261220.md`).

### 8.3 Stage exato se o usuário pedir commit

`VisionMap/python/{zone_sources,touch_audit,diag_leg_study,heur_gates,
sweep_gates}.py`,
`VisionMap/python/tests/{test_touch_audit,test_diag_leg_study,
test_heur_gates}.py`,
`Docs/status/{ANALISE-INCLINACAO-PERNAS-20261220.md,
HANDOFF-TESTES-AFINACOES-METRICA-GATE-20261220.md,
SWEEP-GATES-diag_angle-20261220.md,
SWEEP-GATES-diag_angle-excludeD2-20261220.md,
SWEEP-GATES-ma_cross_ltf_diag_angle-20261220.md,
SWEEP-GATES-ma_cross_ltf-20261220-hmin.md}`,
`VisionMap/DECISIONS.md` (só o D41 — diff confirmado: +49 linhas
append), `dica.txt`, `Colaboradores/CEO/README.md`.
**NÃO incluir:** `ANALISE-DIAGONAIS`, `backtest_compare`,
`ref_levels`, `signal_r1`, `test_zone_extractor`, `trade_overlay`,
`zonemap_new_estudo.json`, MQL5/**, Dashboard/**, magic/**, `mapnew/`,
`_tmp_patch7.py` (alheios). Suíte verde antes: VisionMap 345 passed.

## 9. `diag_exit` first-touch — derivação de barras/hit-rate (2026-12-20, sessão «minha vez»)

> Pendência (c) do item 5/6 (`HANDOFF-TESTES-AFINACOES` §10): regenerar os
> CSVs do estudo com as colunas first-touch + propor a mudança na derivação
> de barras/hit-rate. Tabela de quantis (`EXIT_TABLE`) **não muda**.

### 9.1 CSVs regenerados (colunas first-touch presentes)

- `VisionMap/output/escala/{bigmap,big_view}/diag_leg_study.csv`
  re-rodados com o `diag_leg_study` atual (ângulo + first-touch):
  **359 + 261 = 620 linhas** (mesma população do D37).
- `python -m VisionMap.python.diag_exit --check <2 CSVs>` →
  **OK: 4 células batem** — quantis `mfe/mae` idênticos aos embutidos
  (a derivação antiga não era afetada por first-touch; só as métricas de
  BARRAS é que estavam erradas, ver §3).

### 9.2 First-touch vs `mfe_bar` (n=566 com direção+banda; 8 timeouts)

| célula | n | outcome target/stop | hit 96%* | tt_target p50/p75 | mfe_bar p50/p75 (extremo) | tt_stop p50 |
|---|---:|---|---:|---|---|---:|
| buy/low | 261 | 133 / 124 | 51,8% | **13 / 27** | 18 / 32 | 17 |
| buy/mid | 42 | 20 / 22 | 47,6% | **13 / 17,5** | 20 / 29 | 17,5 |
| sell/low | 222 | 99 / 123 | 44,6% | **16 / 31,5** | 25 / 36 | 12 |
| sell/mid | 41 | 20 / 17 | 54,1% | **12,5 / 25,2** | 22 / 34 | 10 |

\* hit 96 = `target / (target+stop)` (decididos; `both_bar` = 0 em toda a
amostra; timeout 8/566 = 1,4%).

- **`mfe_bar` superestima a «barra até o TP» em ~1,5×** (p50 18–25 vs
  12,5–16 first-touch) porque creditava a barra do EXTREMO, não do
  primeiro toque — confirmou o §3 (medianas 12–16; as 27–32 antigas do
  §7.1 da ANALISE-DIAGONAIS eram `mfe_bar`).
- Stop costuma tocar antes do alvo em sell/low (tt_stop 12 vs tt_target
  16) — coerente com hit <50% nessa célula; buy/mid é a única com stop
  p50 mais longo que o alvo não atingido… (alvo 13 vs stop 17,5 mas hit
  47,6%: a cauda importa mais que a mediana).

### 9.3 Mudança na derivação (adotada)

1. **Regra:** barras/hit-rate do estudo = colunas first-touch
   (`tt_target_bars`/`tt_stop_bars`/`outcome_96`), nunca `mfe_bar`.
   `mfe_bar`/`mae_bar` ficam documentados como «latência até o extremo»
   (métrica legada D34).
2. **`EXIT_TABLE` intocada** (quantis de MFE/MAE em ATR não dependem de
   first-touch; `--check` provou paridade).
3. **Onde a regra foi gravada:** docstring do
   `VisionMap/python/diag_exit.py` (bloco «Barras/hit-rate») + §3 deste
   doc. Nenhum código de produção alterado além do docstring.

### 9.4 Cross-link (item 4 do §5)

- `ANALISE-DIAGONAIS-QUALQUER-GRAFICO-20261219.md` **§8** novo (cross-
  links) aponta para este doc (inclinação/pernas/first-touch + D41);
  nota em §7.1: «barras até o TP» = first-touch (§9 daqui), não
  `mfe_bar`.
- Recíproco: este §5 item 4 marcado FEITO.
