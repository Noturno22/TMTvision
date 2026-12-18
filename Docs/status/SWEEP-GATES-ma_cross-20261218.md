# SWEEP DE GATE — `ma_cross` vs R1 pura (custos)

> Gerado: 2026-12-18T13:07:27.257418Z | periodo 2025-07-18 05:45:00 -> 2026-12-15 04:45:00 | 33346 barras M15 | warmup=850 | fonte=all | spread=0.2
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 169 | 131 |
| Win rate | 33.1% | 35.1% |
| PF (R) | 1.21 | 1.29 |
| netR (liquido) | 24.22 | 25.45 |
| Total R bruto | 27.89 | 28.59 |
| Custos (R) | 3.67 | 3.14 |
| Max drawdown (R) | 21.83 | 11.73 |
| Expectativa (R/trade) | 0.143 | 0.194 |

**Veredito: KEEP**

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.
