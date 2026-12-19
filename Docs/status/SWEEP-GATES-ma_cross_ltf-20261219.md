# SWEEP DE GATE — `ma_cross_ltf` vs R1 pura (custos)

> Gerado: 2026-12-19T19:53:26.430876Z | periodo 2025-07-18 05:45:00 -> 2026-12-15 04:45:00 | 33346 barras M15 | warmup=850 | fonte=all | spread=0.2
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 173 | 133 |
| Win rate | 34.1% | 39.1% |
| PF (R) | 1.17 | 1.45 |
| netR (liquido) | 19.58 | 37.29 |
| Total R bruto | 23.58 | 40.67 |
| Custos (R) | 3.99 | 3.37 |
| Max drawdown (R) | 19.51 | 8.95 |
| Expectativa (R/trade) | 0.113 | 0.280 |

**Veredito: KEEP**

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.
