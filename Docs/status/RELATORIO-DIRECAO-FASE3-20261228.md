# RESULTADO — Fase 3: modelo causal de DIREÇÃO (OOF walk-forward)

> Gerado por `VisionMap/python/direction_model.py` em `2026-12-28T21:41:03.472370+00:00`. Sem alteração de produção, sem promoção, sem `DECISIONS.md` (D54 segue último).

**Veredito Fase 3 (critérios congelados §5/§6): `INSUFICIENTE` → NÃO integrar / NÃO promover.** Contestadas OOF: **n = 0** (mínimo exigido 100).

## 1. Achado estrutural: barras contestadas são zero por construção

- Dataset de candidatos: **4339** linhas em **4339** pares `(zonemap, bar_index)` distintos (**1 candidato por `(zonemap, bar_index)`**; 3924 `bar_index` distintos; **0 barras com os 2 lados** mesmo ANTES dos gates).
- Elegíveis (`gates_ok ∧ min_risk_ok`): **1586** ({'sell': 998, 'buy': 588}), `rule_pick=1` em **1586**; paridade `rule_pick ∧ eligible` ≡ `entry_rows` verificada (mesmas 1586 linhas e preços).
- **Causa estrutural (`backtest_compare._reaction`):** buy exige `l <= lv + tol ∧ c > lv ∧ c >= o`; sell exige `h >= lv - tol ∧ c < lv ∧ c <= o` (com `lv` abaixo do close no buy e acima no sell). Buy e sell na MESMA barra só coexistem se `c == o` (doji exato) E a amplitude da barra cobrir os dois níveis — não ocorre no M15 real. Como `o`/`c` são iguais para todos os zonemaps no mesmo `bar_index`, **também não há buy de um mapa e sell de outro na mesma barra**.
- Consequência para a Fase 3: na barra `i` a reação da vela já fixa o lado candidato; o modelo aprende `P(target antes do stop | features)` **desse lado** (qualidade/confiança da direção), não escolha entre buy/sell opostos na mesma barra. Com n=0 < 100, o aceite primário é **insuficiente** (§6) — nunca 'venceu'.

## 2. Desfechos da população elegível e embargo

- First-touch 96 **SL primeiro** com `sl`/`tp` do sinal (hmin/p50): target=424, stop=1126 (inclui empates intra-barra), timeout=36 (dos quais right-censored=0).
- Classificação usa só os **1550** resolvidos (base rate target = 0.2735); timeouts entram só em `r_net` (spread 0.20, saída no close de `i+96`) das métricas de política.
- Embargo aplicado por `bar_index` ≥ 97 barras (gaps reais por fold: min=100, max=580). Sem esse reforço o corte só por tempo de `model.walkforward_splits` deixaria gaps de 12–31 barras em 2026-06/2026-11 (vazamento de rótulo de 96 barras).

## 3. Baseline (c) — v2 ativo

- Status **ok**: `zone_model_v2`, 22 features do meta, calibrador do meta = `none` (com H1 real na geração do CSV).
- Ressalva temporal: booster v2 fixo ativo (sem retreino nos folds — D39); treinado em dados até ~17/12/2026, então meses OOF anteriores a esse corte não são OOS temporais estritos para o v2 fixo.

## 4. Primária — barras contestadas (§5)

| Política | n escolhas | win-rate (r_net>0) | target% | netR (R) | R médio |
|---|---|---|---|---|---|
| model | 0 | — | — | — | — |
| baseline_a | 0 | — | — | — | — |
| baseline_b | 0 | — | — | — | — |
| baseline_c | 0 | — | — | — | — |

## 5. Secundária — probabilidade OOF nos resolvidos elegíveis (§5)

| Método | n | base rate | AUC OOF | AUC médio folds | acc@0.5 / regra | Brier | ECE |
|---|---|---|---|---|---|---|---|
| model | 1383 | 0.2950 | 0.5705 | 0.5681 | 0.6891 | 0.2204 | 0.0773 |
| model_raw | 1383 | 0.2950 | 0.5668 | — | 0.6963 | 0.2252 | 0.1246 |
| baseline_a | 1383 | 0.2950 | 0.5265 | 0.5000 | 0.2950 | 0.2189 | 0.0998 |
| baseline_b | 1383 | 0.2950 | 0.5239 | 0.4749 | 0.6999 | 0.2218 | 0.1020 |
| baseline_c | 1383 | 0.2950 | 0.4775 | 0.4995 | 0.2950 | 0.6037 | 0.6261 |

- `baseline_a` em `acc` usa a regra (`pred=1` em `rule_pick`, 0 no resto — spec §4a, dá o base rate daqui); AUC/Brier/ECE usam probabilidade constante = base rate do treino do fold. Nota: no CSV de candidatos todas as linhas têm `rule_pick=True` (1 por lado/mapa/barra), então `pred=1` em `rule_pick` é `pred=1` em todas as linhas → acc = base rate. O AUC OOF agregado de `p_a` (base rate do treino, crescente no tempo) sai >0,5 só por tendência de base rate entre meses — AUC intra-fold é 0,5 (`auc_fold_mean=0,5`).
- `baseline_c` usa `P(REJECT)` do v2 (score de qualidade de ZONA, valores ≈0,73–0,96 após passar o próprio gate D35), não probabilidade calibrada de `TP antes do SL` — por isso Brier/ECE altos são esperados e a leitura informativa para este target é o AUC (~0,48 ≈ aleatório). Além disso o booster v2 fixo não é OOS temporal estrito nos meses antigos (D39).

### 5.1 Calibração por decis de `p_model` (OOF resolvidos)

| Decil | n | faixa p_model | p médio | win% real (target) | netR (R, timeout no close) | R médio |
|---|---|---|---|---|---|---|
| 1 | 139 | 0.000–0.017 | 0.007 | 0.353 | 72.68 | 0.5229 |
| 2 | 138 | 0.017–0.096 | 0.048 | 0.239 | -33.75 | -0.2445 |
| 3 | 138 | 0.097–0.138 | 0.113 | 0.087 | -89.63 | -0.6495 |
| 4 | 140 | 0.138–0.240 | 0.193 | 0.271 | 15.40 | 0.1100 |
| 5 | 137 | 0.240–0.284 | 0.262 | 0.241 | -0.80 | -0.0058 |
| 6 | 138 | 0.284–0.320 | 0.303 | 0.290 | 6.70 | 0.0485 |
| 7 | 138 | 0.320–0.358 | 0.341 | 0.355 | 25.76 | 0.1867 |
| 8 | 138 | 0.359–0.390 | 0.375 | 0.362 | 23.93 | 0.1734 |
| 9 | 138 | 0.390–0.439 | 0.413 | 0.399 | 27.06 | 0.1961 |
| 10 | 139 | 0.439–0.920 | 0.511 | 0.353 | 7.34 | 0.0528 |

- **Leitura honesta:** mesmo com AUC OOF moderado, o score calibrado é **não monotônico nas caudas** — o decil mais baixo (previsto perto de 0%) não é o pior desfecho real, e a cauda alta de `p_model` não entrega expectância positiva forte. AUC agregado também mistura diferenças de base rate entre folds (ver tabela por fold em §7).

## 6. Suplementar (exploratório — NÃO altera o aceite §5): políticas de filtro nas linhas OOF elegíveis

Limiar 0,5 fixado a priori; spread 0,20; mesmas linhas OOF elegíveis para os 4. `max_open=1` usa `backtest_compare.simulate` (produção, hold ocupa a vaga e reduz n de trades quando hold é longo). Nota de cobertura do corte 0,5: `model` retém só a cauda com `p_model>=0,5` (Platt centraliza em torno do base rate ~0,27–0,30, então retém ~3,5% das linhas — n pequeno, comparado com `baseline_a` que toma 100% das elegíveis); `baseline_c` retém 100% (`p_c>=0,5` sempre aqui), ficando idêntica a `baseline_a` neste filtro de limiar (na primária de escolha (c) usa `max p_c`, não limiar).

### 6.1 `max_open=1` (1 posição por vez — régua econômica)

| Política | n trades | win% | netR (R) | PF | maxDD (R) | exp (R/tr) | hold médio (barras) | sinais pré-vaga |
|---|---|---|---|---|---|---|---|---|
| model | 40 | 0.2250 | -11.54 | 0.64 | 13.70 | -0.2885 | 6.7 | 50 |
| baseline_a | 633 | 0.2701 | 58.89 | 1.12 | 45.34 | 0.0930 | 10.6 | 1410 |
| baseline_b | 16 | 0.2500 | 6.15 | 1.50 | 9.22 | 0.3846 | 10.6 | 25 |
| baseline_c | 655 | 0.2748 | 66.34 | 1.14 | 43.24 | 0.1013 | 10.2 | 1410 |

### 6.2 Independente (sem `max_open=1`, comparável à Fase 2)

| Política | n sinais | win% | netR (R) | PF | maxDD (R) | R médio | hold médio |
|---|---|---|---|---|---|---|---|
| model | 50 | 0.2800 | -7.14 | 0.81 | 18.89 | -0.1427 | 6.2 |
| baseline_a | 1410 | 0.3085 | 234.82 | 1.24 | 58.50 | 0.1665 | 10.6 |
| baseline_b | 25 | 0.3600 | 27.95 | 2.70 | 10.25 | 1.1180 | 16.2 |
| baseline_c | 1410 | 0.3085 | 234.82 | 1.24 | 58.50 | 0.1665 | 10.6 |

## 7. Por fold de teste

| Mês teste | n tr (res) | n te (res) | base tr | base te | gap emb (barras) | AUC mod | AUC b | AUC c | acc mod |
|---|---|---|---|---|---|---|---|---|---|
| 2026-03 | 167 | 77 | 0.0958 | 0.1818 | 137 | 0.4059 | 0.4405 | 0.4252 | 0.7922 |
| 2026-04 | 244 | 53 | 0.1230 | 0.0377 | 117 | 0.2157 | 0.5343 | 0.7353 | 0.9623 |
| 2026-05 | 297 | 295 | 0.1077 | 0.3220 | 135 | 0.4556 | 0.4221 | 0.5579 | 0.6475 |
| 2026-06 | 575 | 179 | 0.2139 | 0.3296 | 101 | 0.6429 | 0.4573 | 0.4977 | 0.6816 |
| 2026-07 | 771 | 17 | 0.2412 | 0.0000 | 580 | — | — | — | 1.0000 |
| 2026-08 | 788 | 28 | 0.2360 | 0.1429 | 417 | 0.7917 | 0.6042 | 0.4271 | 0.7857 |
| 2026-09 | 816 | 49 | 0.2328 | 0.1020 | 265 | 0.9364 | 0.1795 | 0.4318 | 0.8980 |
| 2026-10 | 865 | 45 | 0.2254 | 0.2889 | 201 | 0.5433 | 0.5769 | 0.5240 | 0.7111 |
| 2026-11 | 904 | 232 | 0.2279 | 0.3276 | 100 | 0.5533 | 0.5570 | 0.4235 | 0.6595 |
| 2026-12 | 1121 | 408 | 0.2471 | 0.3431 | 100 | 0.5681 | 0.5018 | 0.4729 | 0.6373 |

## 8. Decisão e próximos passos

- Checagens de aceite: `n_contested_ok`=False, `model_beats_a_netR_and_wr`=False, `model_beats_b_auc`=True, `model_beats_c_auc`=True, `no_catastrophe`=True.
- **Recomendação:** não integrar o classificador ao `signal_r1` e não mexer em `DEFAULT_HEUR_GATES`/`DECISIONS.md`. O critério congelado de escolha between-sides é estruturalmente inaplicável a esta R1 (0 contestadas). Se se quiser usar o score como **filtro de qualidade** (aceitar/rejeitar o lado que a reação da vela já deu), isso é uma hipótese NOVA que exige: (1) critério congelado antes do teste sobre população elegível (`max_open=1` OOS, netR/PF/DD sem queda indevida de n), (2) validação D24 (`sweep_gates`/`backtest_compare` OOS mensal com spread 0,20) na Fase 5 antes de qualquer veredito.
- **Fase 4 segue independente** (ANALISE §5/§7.6 e recomendação da Fase 2).
