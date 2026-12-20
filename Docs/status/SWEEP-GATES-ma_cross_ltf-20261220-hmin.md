# SWEEP DE GATE — `ma_cross_ltf` vs R1 pura (custos)

> Gerado: 2026-12-20T12:00:35.115266Z | periodo 2025-07-18 05:45:00 -> 2026-12-15 04:45:00 | 33346 barras M15 | warmup=850 | fonte=all | spread=0.2
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 174 | 133 |
| Win rate | 35.1% | 39.8% |
| PF (R) | 1.24 | 1.51 |
| netR (liquido) | 28.15 | 41.50 |
| Total R bruto | 32.18 | 44.87 |
| Custos (R) | 4.03 | 3.37 |
| Max drawdown (R) | 14.48 | 7.07 |
| Expectativa (R/trade) | 0.162 | 0.312 |

**Veredito: KEEP**

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.
