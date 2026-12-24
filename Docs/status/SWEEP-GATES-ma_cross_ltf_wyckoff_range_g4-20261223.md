# SWEEP DE GATE — `ma_cross_ltf_wyckoff_range` vs R1 pura (custos)

> Gerado: 2026-12-23T11:20:15.478010Z | periodo 2025-07-18 04:45:00 -> 2026-12-20 23:00:00 | 33691 barras M15 | warmup=850 | fonte=all | spread=0.2
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 209 | 159 |
| Win rate | 33.0% | 35.8% |
| PF (R) | 1.14 | 1.27 |
| netR (liquido) | 19.46 | 28.49 |
| Total R bruto | 24.39 | 32.67 |
| Custos (R) | 4.93 | 4.18 |
| Max drawdown (R) | 21.62 | 19.90 |
| Expectativa (R/trade) | 0.093 | 0.179 |

**Veredito: KEEP**

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.
