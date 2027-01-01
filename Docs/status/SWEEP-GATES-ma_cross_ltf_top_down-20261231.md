# SWEEP DE GATE — `ma_cross_ltf_top_down` vs R1 pura (custos)

> Gerado: 2026-12-31T02:15:55.676911Z | periodo 2025-07-18 04:45:00 -> 2026-12-20 23:00:00 | 33691 barras M15 | warmup=850 | fonte=all | spread=0.2
> Parametros top_down: fast=10d slow=30d bias D1 (D58)
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 209 | 53 |
| Win rate | 33.0% | 24.5% |
| PF (R) | 1.14 | 0.84 |
| netR (liquido) | 19.46 | -6.68 |
| Total R bruto | 24.39 | -5.31 |
| Custos (R) | 4.93 | 1.37 |
| Max drawdown (R) | 21.62 | 16.78 |
| Expectativa (R/trade) | 0.093 | -0.126 |

**Veredito: DROP** — netR -6.68 < baseline 19.46; PF 0.84 < baseline 1.14

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.
