# Fase 4 — Tabela de saída condicional (OOF 2026-03..2026-12) (2026-12-28)

> Estudo OOF — **sem alteração de `DEFAULT_*` e sem `DECISIONS.md`**.
> Promoção real só pode ocorrer na Fase 5 (protocolo D24) se o braço
> for candidato e passar na checagem D24 contra baseline re-medida.

## 1. Protocolo (congelado antes do run)

- **Janela OOS:** 10 folds mensais `2026-03`..`2026-12` (treino inicial `min_train_months=6` meses).
- **Embargo duplo:** no timestamp (walk-forward expanding mensal) **e** em `bar_index` (`>= 97` barras M15 entre último treino e 1ª barra de teste — elimina o atalho de fim de semana); labels usam só barras `<= i+96` do treino (`min_te_bar - 97 >= max_train_bar + 96` garante que nenhuma barra de label cruza `min_te_bar`).
- **Labels (treino):** walk único 96 barras com SL primeiro em `sl_ref` (`level ∓ 0,5*ATR`, SL de linha de produção) e `tp_ref` (TP `hmin/p50` da barra `i`); barras `i+1` até a barra **anterior** ao evento acumulam MFE/MAE (barras do evento excluídas — sem viés intra-barra); censuras excluídas do fit.
- **Chave causal:** `(direcao, conf_band, angle_band, kind_alvo)` com backoff L3→L2→L1→L0, `MIN_N=30` em todo nível e na raiz, shrinkage com prior do pai em float64 não arredondado (`K_PRIOR=30`).
- **Alvo/stop (`cond`):** `target = mfe_p50` da célula, `stop = min(stp_linha, mae_p50)`; `cond_line` mantém `stop = stp_linha`. Ambos com guarda `MIN_RR=1.5` **sem epsilon**.
- **Simulação:** spread `0.20`, piso de risco D50/D51 `6.0`, `max_open=1`, gates `ma_cross,ltf`, `MAX_HOLD_BARS=96`, SL antes de TP em toda barra (inclusive na abertura da barra seguinte à entrada).
- **Simulação contínua por mapa:** cada braço roda contínuo em cada um dos 5 mapas no M15 completo (`34045` barras, `2025-07-18 04:45:00` → `2026-12-24 18:30:00`), com sinais restritos a meses de fold; Janela A e B filtram trades por `entry_time` após a simulação (posições abertas numa janela ficam nela mesmo que fechem na seguinte).
- **Braços pré-registrados:** **B0_hmin** = baseline D38 ativo (hmin/p50, SL de linha, TP min(linha,p50)); **C1_cond** = tabela condicional cond (alvo mfe50, stop min(stp_linha,mae50)), fallback linha; **C2_cond_line** = tabela condicional só alvo (cond_line: stop de linha), fallback linha; **C3_cond_hmin** = tabela condicional cond com fallback hmin/p50 (guarda MIN_RR).

## 2. Veredito congelado (§6 da análise §4.1)

- **Veredito:** `nao_promover`.
- **`promote_default`:** `False` (Fase 4 nunca promove default).
- **Braços aptos nos 3 recortes:** `{'C1_cond': False, 'C2_cond_line': False, 'C3_cond_hmin': False}`
- **Justificativa:** Nenhum braço condicional superou B0 (hmin/p50) simultaneamente nos 3 recortes (OOS full, Janela A, Janela B) nos 4 critérios congelados (netR B0=155.39R, PF=1.264, DD=38.44R, n=833). Tabela condicional NÃO promovida.

**Critérios congelados (todos simultâneos):** `apta_fase5(X)` exige `netR_X > netR_B0`, `PF_X >= PF_B0`, `maxDD_X <= maxDD_B0` e `n_X >= n_B0` em **OOS completo, Janela A e Janela B**, além de `n >= 50` global em B0 e em X. Desempate do candidato: maior `netR` OOS completo → maior `PF` OOS completo → ordem fixa `C2_cond_line, C3_cond_hmin, C1_cond`.

## 3. Métricas OOS por recorte

### OOS completo

| Braço | Trades | netR (R) | PF | maxDD (R) | Win% | Hold med | %time | 4 critérios vs B0 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| B0_hmin | 833 | 155.39 | 1.26 | 38.44 | 30.7% | 4.0 | 1.9% |
| C1_cond | 529 | 139.09 | 1.37 | 32.03 | 31.4% | 3.0 | 2.8% | não |
| C2_cond_line | 830 | 159.84 | 1.27 | 51.98 | 30.6% | 4.0 | 2.8% | não |
| C3_cond_hmin | 531 | 122.56 | 1.33 | 32.03 | 32.0% | 3.0 | 1.9% | não |

### Janela A (2026-03-01 → 2026-07-31)

| Braço | Trades | netR (R) | PF | maxDD (R) | Win% | Hold med | %time | 4 critérios vs B0 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| B0_hmin | 352 | 28.73 | 1.11 | 38.44 | 27.6% | 4.0 | 1.1% |
| C1_cond | 260 | 28.69 | 1.15 | 32.03 | 30.0% | 3.0 | 0.8% | não |
| C2_cond_line | 353 | 20.86 | 1.08 | 51.98 | 27.5% | 4.0 | 1.7% | não |
| C3_cond_hmin | 260 | 18.52 | 1.10 | 32.03 | 30.4% | 3.0 | 0.4% | não |

### Janela B (2026-08-01 → 2026-12-31)

| Braço | Trades | netR (R) | PF | maxDD (R) | Win% | Hold med | %time | 4 critérios vs B0 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| B0_hmin | 481 | 126.66 | 1.38 | 28.81 | 33.1% | 4.0 | 2.5% |
| C1_cond | 269 | 110.40 | 1.60 | 26.09 | 32.7% | 3.0 | 4.8% | não |
| C2_cond_line | 477 | 138.98 | 1.42 | 27.10 | 32.9% | 4.0 | 3.6% | não |
| C3_cond_hmin | 271 | 104.04 | 1.56 | 23.19 | 33.6% | 4.0 | 3.3% | não |

## 4. Folds walk-forward e amostra de treino

| Mês OOS | n treino bruto | n treino válido (não cens.) | gap mín. (barras) | células na tabela | L0 / L1 / L2 / L3 |
|---|---:|---:|---:|---:|---:|
| 2026-03 | 176 | 176 | 137 | 7 | 1 / 2 / 2 / 2 |
| 2026-04 | 255 | 255 | 117 | 9 | 1 / 2 / 3 / 3 |
| 2026-05 | 308 | 308 | 135 | 11 | 1 / 2 / 4 / 4 |
| 2026-06 | 586 | 586 | 101 | 15 | 1 / 4 / 5 / 5 |
| 2026-07 | 784 | 784 | 517 | 15 | 1 / 4 / 5 / 5 |
| 2026-08 | 802 | 802 | 417 | 15 | 1 / 4 / 5 / 5 |
| 2026-09 | 835 | 835 | 265 | 16 | 1 / 4 / 5 / 6 |
| 2026-10 | 889 | 889 | 183 | 16 | 1 / 4 / 5 / 6 |
| 2026-11 | 931 | 931 | 100 | 16 | 1 / 4 / 5 / 6 |
| 2026-12 | 1151 | 1151 | 98 | 20 | 1 / 4 / 8 / 7 |

`n treino válido` exclui labels `censored` e não-finitos (entradas perto do corte cujas 96 barras cruzariam para além do embargo são **removidas inteiras** se censuradas, e além disso o embargo de 97 barras afasta o último treino de `min_te_bar` por mais que as 96 barras do walk máximo).

## 5. Cobertura da tabela condicional e transparência dos sinais

| Braço | Sinais OOS (pré-piso / pós-piso / trades) | % L3 | % L2 | % L1 | % L0 | % fallback | % sinais c/ SL ou TP ≠ B0 |
|---|---|---:|---:|---:|---:|---:|---:|
| B0_hmin | 1933 / 1423 / 833 | — | — | — | — | — | 0% (baseline) |
| C1_cond | 1933 / 773 / 529 | 12.9% | 2.6% | 2.2% | 4.4% | 77.9% | 32.7% |
| C2_cond_line | 1933 / 1423 / 830 | 2.9% | 1.0% | 0.6% | 0.1% | 95.4% | 17.1% |
| C3_cond_hmin | 1933 / 773 / 531 | 12.9% | 2.6% | 2.2% | 4.4% | 77.9% | 22.1% |

`fallback` = chave sem spec válida ou `target_atr < MIN_RR*stop_atr` (cai no fallback do braço, `linha` ou `hmin`). `% sinais c/ SL ou TP ≠ B0` mede sobre sinais finais do braço casados com B0 em `(entry_bar, zone_id)`.

## 6. Concentração do delta vs B0 (pares por `(zonemap, entry_bar)`)

| Candidato | Δ netR total | Δ pareado | R só cand. | R só base | Pares melhoram / pioram | Top-1 Δ | % ganho bruto em top1 / top5 | % TP alterado (melhora / piora) | FRÁGIL 1-trade |
|---|---:|---:|---:|---:|---|---:|---|---|---|
| C1_cond | -16.31 | 7.78 | 0.19 | 24.27 | 30 / 79 (de 433) | 6.53 | 8.9% / 32.5% | 34.9% (19.9% / 52.3%) | **SIM** |
| C2_cond_line | 4.45 | -1.96 | 6.39 | -0.01 | 23 / 15 (de 823) | 6.53 | 11.5% / 44.9% | 18.8% (14.8% / 9.7%) | **SIM** |
| C3_cond_hmin | -32.83 | -11.20 | 0.19 | 21.83 | 20 / 76 (de 435) | 3.62 | 8.5% / 38.4% | 22.8% (20.2% / 76.8%) | **SIM** |

## 7. Desempenho por mês (netR / PF / n)

| Mês | B0_hmin | C1_cond | C2_cond_line | C3_cond_hmin |
|---|---|---|---|---|
| 2026-03 | 25.41 / 1.70 / 48 | 10.83 / 1.24 / 60 | 34.73 / 2.01 / 49 | 10.83 / 1.24 / 60 |
| 2026-04 | -26.30 / 0.26 / 37 | -13.35 / 0.48 / 31 | -21.72 / 0.39 / 37 | -13.35 / 0.48 / 31 |
| 2026-05 | -0.07 / 1.00 / 159 | 7.17 / 1.09 / 110 | -17.27 / 0.85 / 157 | 4.37 / 1.06 / 110 |
| 2026-06 | 40.57 / 1.69 / 93 | 31.20 / 2.01 / 52 | 36.00 / 1.59 / 95 | 23.82 / 1.77 / 52 |
| 2026-07 | -10.88 / 0.24 / 15 | -7.16 / 0.00 / 7 | -10.88 / 0.24 / 15 | -7.16 / 0.00 / 7 |
| 2026-08 | 9.24 / 1.41 / 27 | 13.48 / 2.46 / 12 | 9.24 / 1.41 / 27 | 13.48 / 2.46 / 12 |
| 2026-09 | 11.39 / 1.38 / 35 | 7.96 / 1.27 / 34 | 13.09 / 1.44 / 34 | 10.86 / 1.37 / 35 |
| 2026-10 | 18.32 / 1.74 / 34 | 26.79 / 2.24 / 28 | 25.11 / 1.94 / 34 | 16.34 / 1.80 / 28 |
| 2026-11 | 44.24 / 1.45 / 143 | 51.44 / 1.79 / 102 | 51.10 / 1.55 / 138 | 53.06 / 1.81 / 103 |
| 2026-12 | 43.48 / 1.28 / 242 | 10.71 / 1.18 / 93 | 40.43 / 1.26 / 244 | 10.30 / 1.17 / 93 |

## 8. Desempenho por zonemap (netR / PF / maxDD / n)

| Zonemap | B0_hmin | C1_cond | C2_cond_line | C3_cond_hmin |
|---|---|---|---|---|
| auto_20260515 | 15.27 / 1.13 / 25.37 / 188 | 0.19 / 1.00 / 19.78 / 131 | 16.15 / 1.13 / 25.37 / 189 | 0.19 / 1.00 / 19.78 / 131 |
| big_view | 59.26 / 1.40 / 15.52 / 218 | 63.12 / 1.72 / 9.21 / 133 | 74.65 / 1.52 / 11.18 / 214 | 55.50 / 1.64 / 9.21 / 134 |
| bigmap | 26.32 / 1.12 / 34.83 / 262 | 49.77 / 1.32 / 32.03 / 191 | 17.32 / 1.08 / 50.97 / 261 | 41.28 / 1.27 / 32.03 / 192 |
| minmap_m15big | 13.81 / 1.90 / 5.14 / 28 | 10.59 / 2.72 / 1.03 / 14 | 13.81 / 1.90 / 5.14 / 28 | 10.59 / 2.72 / 1.03 / 14 |
| ref | 40.74 / 1.49 / 13.04 / 137 | 15.42 / 1.41 / 12.58 / 60 | 37.91 / 1.45 / 11.34 / 138 | 15.00 / 1.40 / 12.58 / 60 |

## 9. Notas de implementação e integridade

- `EXIT_TABLE`/`VARIANT_SPEC`/`exit_for` (D37) e defaults `hmin`/`p50` (D38) **inalterados**; `diag_exit --check` legado preservado.
- `live_features.py` **não foi editado** (permanece em `sujo alheio`): `r1_signal` já delega validação e cálculo a `signal_r1.heuristic_signal_at` e captura `ValueError` retornando `None`; defaults `hmin`/`p50` inalterados. A docstring de `live_features.r1_signal` lista apenas modos antigos, mas comportamento passa por pass-through testado.
- `EXIT_COND_TABLE` embutida (full-sample) serve **somente** para referência e CLI local default; no OOS deste relatório cada barra `i` resolve apenas a `table` do fold do seu mês (`resolver_from_folds`), que nunca cai na tabela full-sample quando o mês não está nos folds (`{}`).
