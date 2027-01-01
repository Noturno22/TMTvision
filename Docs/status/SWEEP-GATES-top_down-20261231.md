# SWEEP DE GATE — `top_down` vs R1 pura (custos)

> Gerado: 2026-12-31T02:15:11.415886Z | periodo 2025-07-18 04:45:00 -> 2026-12-20 23:00:00 | 33691 barras M15 | warmup=850 | fonte=all | spread=0.2
> Parametros top_down: fast=10d slow=30d bias D1 (D58)
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 209 | 137 |
| Win rate | 33.0% | 28.5% |
| PF (R) | 1.14 | 1.03 |
| netR (liquido) | 19.46 | 2.72 |
| Total R bruto | 24.39 | 6.06 |
| Custos (R) | 4.93 | 3.34 |
| Max drawdown (R) | 21.62 | 13.89 |
| Expectativa (R/trade) | 0.093 | 0.020 |

**Veredito: DROP** — netR 2.72 < baseline 19.46; PF 1.03 < baseline 1.14

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.
