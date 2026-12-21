# ANALISE — C-modelo: por que perde, threshold OOS, features e gates

> Data: 2026-12-20 | Stream A (CEO) | Pedido: ai.txt ("analisar por que o C
> perde antes de mexer em código, com validação fora da amostra").
> **Status: ANÁLISE — nenhum código alterado, nada commitado.** Decisões de
> produto ficam para o usuário (entrada nova em `DECISIONS.md` quando ele
> decidir).

## 0. Contexto e limitação central de amostra

- Janela do mapa `zonemap_ref` (e portanto de **todos** os backtests de
  referência: `bt_overlay`, `cmodel_ref080`) cobre só
  **2026-11-25 → 2026-12-15** (~15 pregões, 18 dias com entrada). Os
  23.650 barras desde 2025-12-15 são quase todas irrelevantes: nenhum trade
  antes de 2026-11-25 (zonas do mapa só existem no período do mapa).
- O modelo ativo (`zone_model_v2`) foi treinado em
  **2025-12-29 → 2026-12-14** — ou seja, **a janela de backtest está
  DENTRO do treino**: o +47.8R do C@0.80 é in-sample para o modelo.
- Split temporal da janela em 2 metades é impossível sem código: warmup
  (850 barras) já consome ~9 pregões.
- Conclusão metodológica: **validação OOS do C só é possível (a)** no
  nível de classificação via walk-forward OOF, **(b)** em segmento
  pré-treino com outro mapa (ano completo `zonemap_bigmap`), e
  **(c)** com dados NOVOS (2026-12-15 em diante) — dataset termina em
  15/12 e o mapa `zonemap_ref` vence em 20/12.

## 1. Threshold — validação fora da amostra (walk-forward OOF)

Método: mesmos 7 folds do treino do ativo (expanding, embargo 41 barras),
`train_fold` sem retreino de artefato, varredura de limiar 0.30–0.95 sobre
as previsões OOF calibradas (100.671 amostras, base REJECT 44.1%).
Dataset `zone_dataset_20261217.csv` (colunas congeladas às 22 features do
meta do ativo — o `FEATURE_COLUMNS` atual tem 25 e não existe nesse csv).

| Limiar | n OOF | Precision | Recall | F1 |
|---:|---:|---:|---:|---:|
| 0.40 (ótimo F1) | 50.127 | 66.1% | 74.8% | 0.702 |
| 0.50 | 39.160 | 72.8% | 64.2% | 0.682 |
| 0.70 | 21.211 | 86.2% | 41.2% | 0.558 |
| **0.80** | **13.523** | **92,8%** | 28,3% | 0.434 |
| 0.90 | 7.743 | 97,1% | 17,0% | 0.289 |

- **0.80 é justificado OOS:** precision 92,8% e **estável em todos os 7
  meses** (0,91–0,95); ECE por fold 0,016–0,042 (bem calibrado, 6/7 folds
  com método `none`). `p_raw` vs `p_cal` @0.80 idêntico (0,931/0,928).
- O ótimo de F1 é 0.40 — irrelevante para trading (queremos precisão de
  entrada, não recall).
- Curva de trade na janela de referência (spread 0,20, hmin/p50):
  0,70 → +38,1R | 0,75 → +42,1R | **0,80 → +47,8R** | 0,85 → +41,4R |
  0,90 → +47,6R | 0,95 → +51,8R. **Ruidosa e não-monótona** (aumentar o
  limiar pode trocar a zona próxima por uma mais distante — re-seleção),
  então 0,80…0,95 são estatisticamente equivalentes na amostra: **não
  calibrar o threshold atrás de 51,8R** (overfit de 1 ponto da curva).
- Veredito: **manter 0,80** (mesmo valor do `InpAIScoreMin` em teste na
  Fortuna). Não perseguir 0,95.

## 2. Evidência OOS de trade (ano completo, mapa bigmap, split pré-treino)

`zonemap_bigmap` cobre 2022→2029; rodei o backtest ano completo com o
modelo (relatório `output/escala/cmodel_bigmap_year.md`, gitignored) e
separei entradas antes de 2025-12-29 (fora do treino do modelo = OOS real
de tempo) das demais:

| Modo | OOS pré-treino | No treino |
|---|---|---|
| B-teto (oracle) | n85 +6,48R PF1,09 | n429 −20,03R PF0,95 |
| B-heurística | n70 −0,46R PF0,99 | n398 +1,43R PF1,00 |
| **C-modelo @0,80** | **n134 +8,52R PF1,07** | n711 −62,25R PF0,90 |

- **O modelo não desmoriza fora da amostra:** no segmento pré-treino o C
  foi o melhor dos três (+8,52R vs +6,48 do oracle e −0,46 da heurística).
- Mas o **ambiente ano-inteiro é marginal para todos** (até o oracle fica
  com WR 13–16% e ~0 de PF): geometria de saída hmin + zonas do bigmap não
  monetizam o label como na janela calibrada do `zonemap_ref`. O que
  domina o resultado é o **mapa/geometria**, não o modelo.
- Cuidado de leitura: o "no treino" do bigmap é ruim (−62R) porque são
  zonas/entradas diferentes das do `zonemap_ref` (mesmo calendário, mapa
  outro) — não é o mesmo comércio do +47,8R.

## 3. Por que o C perde (janela de referência, C@0,80 = 223 trades,
+47,76R, WR 35,4%, DD 11,0R)

### 3.1 Perde em dias/regime, não em score

- Consistência diária: **55,6% dias+ (10/18)** vs 87,5% da B-heurística.
- Top 5 piores dias do C vs B-heurística no mesmo dia:
  2026-12-03: C −6,14 vs B +2,92 | 11-26: −6,11 vs −3,05 |
  12-10: −3,54 vs +3,59 | 12-06: −2,06 vs 0,00 | 11-30: −1,70 vs +4,74.
- As perdas se **aglomeram** (H13 SELL 4 perdas seguidas 02–03/12; H6 SELL
  07–09/12; D7 SELL 07–11/12): o C re-entra repetidamente na mesma
  zona/dia sem custo de dia (sem `--max-trades-per-day`), ~12 entradas/dia
  vs 8 da heurística.

### 3.2 Score satura — calibrado para o label, não para o trade

- 162/223 trades estão em score ≥0,90 (muitos 0,95–0,96 **também nos
  perdedores**); faixas: [0,80–0,85) n29 +9,98R WR41% | [0,85–0,90) n32
  +1,93R WR31% | [0,90+] n162 +35,85R WR35%.
- Precision OOF 93% (label REJECT em 40 barras) convive com WR de trade
  35%: **label ≠ trade** — SL 0,5 ATR + TP hmin + custos (5,65R pagos)
  têm geometria própria. O score diz "a zona reage", não "este trade dá
  lucro".

### 3.3 Features: o modelo não enxerga regime

- Importance do treino: `bars_since_touch` 39,8% + `dist_atr` 32,3% = 72%
  do ganho; `h1_bias` 1,2%, `ema9_21_state` 0,3%, `angle_ratio` 1,0%.
- Entradas vencedoras vs perdedoras (janela ref):
  `bars_since_touch` média 5,0 vs **0,16** (perdedores entram na
  **primeira** toque), `touch_count_200` 21,0 vs **27,2** (zonas mais
  contestadas), `dist_atr` +0,045 vs −0,004 (vencedores entram um pouco
  fora do nível), `vol_ratio` 1,57 vs 1,69.
- Direção: BUY +29,17R (WR 37,8%) vs SELL +18,59R (WR 33,0%) — SELL mais
  fraco, coerente com perdas concentradas em zonas SELL, mas ambos
  positivos.
- **Lacuna:** não há feature de tendência/regime com peso — o modelo não
  pode evitar o dia em que zonas SELL falham em sequência.

### 3.4 Gates (ma_cross, ltf) — NÃO funcionam como filtro do C

Aplicando os gates do `DEFAULT_HEUR_GATES` (D36) sobre as entradas do
C@0,80 (mesmo m15 cortado, mesmos contextos do backtest):

| Filtro | Passa | Bloqueado |
|---|---|---|
| ma_cross + ltf (AND) | n86 **+23,03R** PF1,42 | n137 **+24,73R** PF1,27 |
| só ma_cross | n118 +29,76R PF1,39 | n105 +17,99R PF1,25 |
| só ltf | n147 +37,61R PF1,40 | n76 +10,15R PF1,19 |

- Ligar os gates D36 ao C **corta o netR pela metade** (47,8 → 23,0R)
  embora melhore PF — os gates foram calibrados na seleção da
  B-heurística, não na do modelo. **Não wirear** (mesmo espírito do D41:
  combos de gates prometem e DROPam).

### 3.5 Piores zona/dir — teto diagnóstico (in-sample, risco de overfit)

- Piores: H13 SELL n12 −6,90R (WR17%) | H6 SELL n9 −5,53R | D7 SELL n7
  −4,45R | H17 SELL n4 −4,09R | D4/H18/D0 BUY n3 cada −3,09R.
- Diagnóstico `--block-zone-dirs H13:-1,H6:-1,D7:-1,H17:-1` @0,80:
  **C: 210 trades, WR 40,0%, PF 1,62, +80,23R, DD 9,77R** (vs +47,76R /
  DD 11,01R) — e a B-heurística também sobe (+41,5 → +58,0R).
- **Isto é pós-hoc** (as 4 zonas foram escolhidas por serem as piores
  MESMA amostra): serve como teto, não como regra. Só vira regra se
  houver **causa** (ex.: filtro de regime/lado da tendência para SELL)
  e validação em amostra nova.

## 4. Recomendações (nenhuma exige código agora)

1. **Threshold: manter 0,80** — validado OOS (precision 92,8% estável
   nos 7 folds); curva de trade ruidosa acima disso = não calibrar.
2. **Não ligar gates `ma_cross,ltf` no C** — halva o netR (§3.4).
3. **Não adotar block das 4 zonas** sem regra causal + validação (§3.5).
4. Candidatos causais para próxima rodada de estudo (com teste antes de
   código, §4.1 do AGENTS):
   - **teto de entradas/dia do C** (`--max-trades-per-day` já existe no
     CLI — barato de testar, ataca o cluster de perdas §3.1);
   - **cooldown por zona** (não re-entrar na mesma zona/dia após SL);
   - **feature de regime** (tendência H1/direção) — ataca a causa real
     §3.3; pesar `h1_bias`/`ema9_21_state` no treino.
5. **Validação definitiva = dado novo:** dataset termina 2026-12-15,
   modelo treina até 14/12 e `zonemap_ref` vence 20/12 — a janela de
   referência está esgotada; próximos trades já são OOS de tempo. Sem
   isso, qualquer afinação nova é in-sample.

## 5. Evidências (relatórios em `VisionMap/output/escala/` — gitignored)

- `cmodel_ref080.{md,json}` — janela ref, C@0,80 + sweep fino 0,70–0,95.
- `cmodel_bigmap_year.{md,json}` — ano completo bigmap + modelo, split OOS.
- `diag_block_worst{,_c080}.{md,json}` — bloqueio das 4 piores zonas
  (B e C).
- Walk-forward OOF: script em `%TEMP%\opencode\wf_oof_threshold.py`
  (não escreve no repo); análise de trades/gates/features:
  `%TEMP%\opencode\cmodel_analysis.py`.
- Reprodutir: `python -m VisionMap.python.backtest_compare --since
  2025-12-15 --spread 0.20 --model-min-score 0.80 --sweep
  0.70,0.75,0.80,0.85,0.90,0.95 --no-overlay --report ...`

## 6. Guardrails de dia — sweep2026-12-20 (opção a do ai.txt; só CLI
existente, NENHUM código alterado)

Mesmo harness (spread 0,20, hmin/p50, sweep 0,70–0,95, `--no-overlay`),
três famílias de guarda já implementadas em `backtest_compare`:
`--max-trades-per-day` (cap), `--daily-loss-limit-r` (stop-day, dll) e
`--max-consec-losses` (mcl). Janela ref + ano bigmap; relatórios em
`output/escala/cmodel_{cap03,cap05,cap08,dll2,dll3,dll4,mcl3,mcl4,
bigmap_dll2,bigmap_dll3,bigmap_cap3}.{md,json}` (gitignored). Split
pré-treino/no-treino pelo mesmo corte `TRAIN_START=2025-12-29 09:00`
do §2 (script `%TEMP%\opencode\split_guard.py`).

### 6.1 Janela ref (mapa calibrado; baseline C@0,80 = n223 / PF 1,32 /
+47,76R / DD 11,01 — B-heur +41,50R)

| Variante | C n | C PF | C netR | C DD | B-heur netR | Oracle netR |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 223 | 1,32 | **+47,76** | 11,01 | +41,50 | +36,64 |
| cap 3/dia | 51 | 1,30 | +10,57 | 6,58 | +10,89 | +5,83 |
| cap 5/dia | 80 | 1,27 | +14,78 | 11,93 | +13,69 | +24,33 |
| cap 8/dia | 121 | 1,18 | +15,06 | 13,59 | +17,54 | +37,20 |
| dll −2R | 139 | **1,44** | +40,37 | 12,37 | +21,53 | +28,46 |
| dll −3R | 167 | 1,37 | +41,01 | 12,54 | +16,40 | +26,21 |
| dll −4R | 174 | 1,29 | +33,82 | 15,61 | +23,95 | +32,36 |
| mcl 3 | 99 | 1,22 | +15,25 | 9,03 | +4,66 | +26,15 |
| mcl 4 | 134 | 1,12 | +11,44 | 15,89 | +18,03 | +35,42 |

- **Cap bruto destrói o netR** (47,8 → 10,6/14,8/15,1R): nas 18 dias
  densos do ref (~12 entradas/dia do C) a cauda removida era **líquida
  positiva** — a hipótese §3.1 "muitas entradas/dia" **não se sustenta
  como regra brava**. %dias+ sobe um pouco só no cap 3 (55,6→66,7%),
  longe de compensar.
- **mcl (perdas consecutivas) também DROP** em qualquer valor.
- **dll −2R/−3R é o mais honesto da família**: PF 1,32→1,44/1,37,
  expectativa 0,21→0,29/0,25, netR −15% (47,8→40,4/41,0), DD igual.
  Mas é ajuste na MESMA janela calibrada (in-sample) e **machuca a
  B-heurística ainda mais** (41,5→21,5/16,4R) — sinal de que a janela
  ref é densa e lucrativa e qualquer corte de entrada ali corta ganho.

### 6.2 Ano bigmap (baseline C@0,80 = n845 / PF 0,93 / −53,74R /
DD 106,95 — B-heur +0,97R, oracle −13,55R)

| Variante | C n | C PF | C netR | C DD | B-heur netR | Oracle netR |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 845 | 0,93 | −53,74 | 106,95 | +0,97 | −13,55 |
| dll −2R | 406 | 1,12 | **+42,06** | 38,83 | +48,29 | −19,22 |
| dll −3R | 527 | 1,08 | +36,25 | 40,66 | +42,99 | −12,50 |
| cap 3/dia | 495 | 1,12 | **+50,93** | 29,00 | +59,00 | +2,40 |

- No ano inteiro as guards **viram** o resultado (C −53,7 → +36..51R,
  DD 107→29..41; B-heur +1 → +43..59R) — mas o ano é a mistura dos
  dois segmentos do §2; ver o split.

### 6.3 Split temporal (o teste que decide)

| Run | C pré-treino (OOS real) | C no-treino | B-heur pré | B-heur no-treino |
|---|---|---|---|---|
| baseline | **+8,52R** (n134) | −62,25R (n711) | −0,46R (n70) | +1,43R (n398) |
| dll −2R | +2,92R (n73) | +39,15R (n333) | −8,16R (n52) | +56,44R (n250) |
| dll −3R | +2,92R (n96) | +33,33R (n431) | +1,98R (n64) | +41,01R (n307) |
| cap 3 | +1,81R (n97) | +49,12R (n398) | −3,18R (n64) | +62,18R (n293) |

- **Todo o ganho das guards vem do segmento tardio** (onde se concentram
  os dias-cluster de perda §3.1); **no OOS real de tempo (pré-treino)
  elas são neutras a negativas** (C +8,5 → +1,8..+2,9; B-heur −0,5 →
  −8,2..+2,0) — a cauda cortada lá era líquida.
- O salto da B-heur no segmento tardio (+1,4 → +41..62R) prova que o
  efeito **não é do modelo** (heur não treina): é propriedade do fluxo
  de trades daquele regime — útil, mas **regime-específico, não
  demonstrado como regra causal estável**.

### 6.4 Veredito do sweep

1. **`--max-trades-per-day` bruto: DROP** (destrói a janela ref; ganho
   só no segmento tardio do ano).
2. **`--max-consec-losses`: DROP** (pior em tudo).
3. **`--daily-loss-limit-r −2/−3: CANDIDATO, não wirear** — única
   família que melhora PF/expectativa sem colapsar, efeito parecido em
   B-heur/C (não é overfit do modelo), mas **sem replicação no OOS
   pré-treino** e parâmetro escolhido na mesma amostra.
4. **Nenhuma guarda entra em produção agora.** Critério de promoção =
   regra escolhida *a priori* que melhora **os dois segmentos** e depois
   **valida em dado novo** (§4.5, opção c do ai.txt) — a amostra atual
   está esgotada, qualquer escolha aqui é in-sample.
5. **Cooldown por zona** (§4.4, re-entrar na mesma zona/dia após SL)
   segue pendente de teste — exige código novo em `simulate` + teste
   (§4.1); dado o veredito acima, só faz sentido junto com a validação
   em amostra nova, não isolado nesta janela.
