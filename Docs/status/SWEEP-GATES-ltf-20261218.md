# SWEEP DE GATE — `ltf` vs R1 pura (custos)

> Gerado: 2026-12-18T15:54:23.444722Z | periodo 2025-07-18 05:45:00 -> 2026-12-15 04:45:00 | 33346 barras M15 | warmup=850 | fonte=all | spread=0.2
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 177 | 173 |
| Win rate | 32.8% | 32.9% |
| PF (R) | 1.08 | 1.09 |
| netR (liquido) | 9.44 | 10.46 |
| Total R bruto | 13.22 | 14.16 |
| Custos (R) | 3.79 | 3.70 |
| Max drawdown (R) | 21.49 | 20.47 |
| Expectativa (R/trade) | 0.053 | 0.060 |

**Veredito: KEEP**

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.
