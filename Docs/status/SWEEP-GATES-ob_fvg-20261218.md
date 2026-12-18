# SWEEP DE GATE — `ob_fvg` vs R1 pura (custos)

> Gerado: 2026-12-18T07:50:20.008535Z | periodo 2025-07-18 05:45:00 -> 2026-12-15 04:45:00 | 33346 barras M15 | warmup=850 | fonte=all | spread=0.2
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 169 | 135 |
| Win rate | 33.1% | 31.1% |
| PF (R) | 1.21 | 1.13 |
| netR (liquido) | 24.22 | 11.94 |
| Total R bruto | 27.89 | 14.72 |
| Custos (R) | 3.67 | 2.78 |
| Max drawdown (R) | 21.83 | 26.93 |
| Expectativa (R/trade) | 0.143 | 0.088 |

**Veredito: DROP** — netR 11.94 < baseline 24.22; PF 1.13 < baseline 1.21; maxDD 26.93 > 1.2x baseline 21.83

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.
