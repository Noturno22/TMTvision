# SWEEP DE GATE — `diag_reject` vs R1 pura (custos)

> Gerado: 2026-12-21T11:43:47.988441Z | periodo 2025-07-18 04:45:00 -> 2026-12-20 23:00:00 | 33691 barras M15 | warmup=850 | fonte=all | spread=0.2
> Parametros diag_reject: min=0.95 P(REJECT) | scores=14775
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 209 | 216 |
| Win rate | 33.0% | 34.3% |
| PF (R) | 1.14 | 1.23 |
| netR (liquido) | 19.46 | 33.76 |
| Total R bruto | 24.39 | 39.10 |
| Custos (R) | 4.93 | 5.33 |
| Max drawdown (R) | 21.62 | 16.08 |
| Expectativa (R/trade) | 0.093 | 0.156 |

**Veredito: KEEP**

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.
