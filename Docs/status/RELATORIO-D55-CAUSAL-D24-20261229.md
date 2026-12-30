# D55 causal — teste limpo sob protocolo D24 · 2026-12-29

> **Veredito D24 (`combined` = regra D55 como gate AND): `DROP`; `breakout_filtered`: `DROP`** (critério congelado em `Docs/status/ANALISE-D55-CAUSAL-D24-20261229.md` §6). Nenhum default alterado; `DECISIONS.md` só recebe veredito novo se a análise concluir KEEP ou DROP conclusivo em ambas as metades com `n ≥ 50`.

## 1. Protocolo

- M15: `dataset/XAUUSD_M15.csv` (33691 barras) · M5: `dataset/XAUUSD_M5.csv` · H1: `dataset/XAUUSD_H1.csv`
- Receita ativa: R1 + `ma_cross,ltf` + `hmin/p50`, piso `min_risk=6.0`, `max_open=1`, spread `0.2`.
- Gate D55 = AND sobre a R1 (nunca troca lado): `quadrant` (LTA+acima→buy, LTB+abaixo→sell) ou `breakout_filtered` (fora do quadrante, close além da linha + RSI14 ≥/≤50 + POC atrás do preço, lookback 200 ≤ i).
- Painel de 5 mapas simulados **separadamente**; `pooled_*` dedup por `(entry_bar, direction)` para não inflar `n` com mapas manuais sobrepostos.
- OOS: H1=2025-09,2025-10,2025-11,2025-12,2026-01,2026-02,2026-03,2026-04 · H2=2026-05,2026-06,2026-07,2026-08,2026-09,2026-10,2026-11,2026-12; folds mensais=2026-03,2026-04,2026-05,2026-06,2026-07,2026-08,2026-09,2026-10,2026-11,2026-12.
- Critério D24: `netR ≥ B0`, `PF ≥ B0`, `n ≥ 50`, `maxDD ≤ 1,2× B0`, KEEP exige também `netR > B0` e sem queda de `n` em H1, H2 e pooled_full.

## 2.1 pooled_full

| braço | n | netR | PF | maxDD | WR | D24 (netR/PF/n50/DD) | veredito |
|---|---:|---:|---:|---:|---:|---|---|
| B0 | 734 | 52.93 | 1.09 | 45.34 | 24.9% | — | baseline |
| naive | 734 | 52.93 | 1.09 | 45.34 | 24.9% | OK/OK/OK/OK | FAIL |
| quadrant | 499 | 54.40 | 1.15 | 44.07 | 26.9% | OK/OK/OK/OK | FAIL |
| breakout_filtered | 208 | -14.07 | 0.92 | 31.26 | 22.1% | NO/NO/OK/OK | FAIL |
| combined | 631 | 48.56 | 1.10 | 49.24 | 25.2% | NO/OK/OK/OK | FAIL |

## 2.2 pooled_H1

| braço | n | netR | PF | maxDD | WR | D24 (netR/PF/n50/DD) | veredito |
|---|---:|---:|---:|---:|---:|---|---|
| B0 | 207 | -13.90 | 0.92 | 42.98 | 15.0% | — | baseline |
| naive | 207 | -13.90 | 0.92 | 42.98 | 15.0% | OK/OK/OK/OK | FAIL |
| quadrant | 115 | -27.43 | 0.73 | 40.03 | 13.9% | NO/NO/OK/OK | FAIL |
| breakout_filtered | 67 | -13.81 | 0.77 | 25.41 | 13.4% | OK/NO/OK/OK | FAIL |
| combined | 165 | -28.65 | 0.80 | 44.74 | 14.5% | NO/NO/OK/OK | FAIL |

## 2.3 pooled_H2

| braço | n | netR | PF | maxDD | WR | D24 (netR/PF/n50/DD) | veredito |
|---|---:|---:|---:|---:|---:|---|---|
| B0 | 527 | 66.83 | 1.17 | 30.30 | 28.8% | — | baseline |
| naive | 527 | 66.83 | 1.17 | 30.30 | 28.8% | OK/OK/OK/OK | FAIL |
| quadrant | 384 | 81.83 | 1.30 | 22.67 | 30.7% | OK/OK/OK/OK | FAIL |
| breakout_filtered | 141 | -0.26 | 1.00 | 21.75 | 26.2% | NO/NO/OK/OK | FAIL |
| combined | 466 | 77.21 | 1.23 | 28.28 | 29.0% | OK/OK/OK/OK | FAIL |

## 2.4 maps_full

| braço | n | netR | PF | maxDD | WR | D24 (netR/PF/n50/DD) | veredito |
|---|---:|---:|---:|---:|---:|---|---|
| B0 | 906 | 132.86 | 1.20 | 42.98 | 28.0% | — | baseline |
| naive | 906 | 132.86 | 1.20 | 42.98 | 28.0% | OK/OK/OK/OK | FAIL |
| quadrant | 593 | 102.90 | 1.24 | 47.48 | 29.2% | NO/OK/OK/OK | FAIL |
| breakout_filtered | 237 | -9.03 | 0.95 | 27.83 | 24.1% | NO/NO/OK/OK | FAIL |
| combined | 773 | 114.81 | 1.20 | 45.88 | 28.3% | NO/OK/OK/OK | FAIL |

## 3. Por mapa (full, B0 vs combined)

| mapa | sinais B0 | B0 n/netR/PF/DD | combined n/netR/PF/DD |
|---|---:|---|---|
| ref | 253 | 137 / 41.06 / 1.50 / 13.04 | 114 / 19.41 / 1.26 / 12.03 |
| bigmap | 539 | 377 / 20.50 / 1.06 / 42.98 | 315 / 20.96 / 1.08 / 44.74 |
| big_view | 332 | 204 / 56.03 / 1.40 / 15.52 | 165 / 64.28 / 1.60 / 13.39 |
| minmap_m15big | 0 | 0 / 0.00 / 0.00 / 0.00 | 0 / 0.00 / 0.00 / 0.00 |
| auto_20260515 | 390 | 188 / 15.27 / 1.13 / 25.37 | 179 / 10.15 / 1.09 / 20.39 |

**Nota de cobertura:** minmap_m15big gerou `0` sinais R1 elegíveis (`ma_cross ∧ ltf` + piso `6.0`) no M15 canônico; não entra no pooled nem altera o comparativo pareado, mas fica registrado como mapa sem amostra nesta janela.

## 4. Conclusão

`combined` = **DROP** nos recortes decisivos (pooled_H1, pooled_H2, pooled_full). Ver detalhes em `VisionMap/output/d55_causal_d24_summary.json` e trades em `VisionMap/output/d55_causal_d24_trades.csv`. Nada commitado; defaults e `DECISIONS.md` intactos neste run.
