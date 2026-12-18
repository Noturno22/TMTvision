# SWEEP DE GATE — `sr_strength` vs R1 pura (custos)

> Gerado: 2026-12-18T00:45:04.406009Z | periodo 2025-07-18 05:45:00 -> 2026-12-15 04:45:00 | 33346 barras M15 | warmup=850 | fonte=all | spread=0.2
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 169 | 60 |
| Win rate | 33.1% | 23.3% |
| PF (R) | 1.21 | 0.70 |
| netR (liquido) | 24.22 | -14.26 |
| Total R bruto | 27.89 | -12.97 |
| Custos (R) | 3.67 | 1.29 |
| Max drawdown (R) | 21.83 | 17.89 |
| Expectativa (R/trade) | 0.143 | -0.238 |

**Veredito: DROP** — netR -14.26 < baseline 24.22; PF 0.70 < baseline 1.21

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.
