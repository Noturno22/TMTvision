# SWEEP DE GATE — `ote` vs R1 pura (custos)

> Gerado: 2026-12-21T13:04:35.231817Z | periodo 2025-07-18 04:45:00 -> 2026-12-20 23:00:00 | 33691 barras M15 | warmup=850 | fonte=all | spread=0.2
> Parametros ote: band=[0.5, 0.79] leg=1.0xATR (D45)
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 209 | 59 |
| Win rate | 33.0% | 30.5% |
| PF (R) | 1.14 | 0.98 |
| netR (liquido) | 19.46 | -0.71 |
| Total R bruto | 24.39 | 0.78 |
| Custos (R) | 4.93 | 1.49 |
| Max drawdown (R) | 21.62 | 18.62 |
| Expectativa (R/trade) | 0.093 | -0.012 |

**Veredito: DROP** — netR -0.71 < baseline 19.46; PF 0.98 < baseline 1.14

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.
