# SWEEP DE GATE — `ma_cross_ltf_diag_reject` vs R1 pura (custos)

> Gerado: 2026-12-21T12:49:49.451559Z | periodo 2025-07-18 04:45:00 -> 2026-12-20 23:00:00 | 33691 barras M15 | warmup=850 | fonte=all | spread=0.2
> Parametros diag_reject: min=0.95 P(REJECT) | scores=14775
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 209 | 162 |
| Win rate | 33.0% | 33.3% |
| PF (R) | 1.14 | 1.17 |
| netR (liquido) | 19.46 | 18.34 |
| Total R bruto | 24.39 | 22.81 |
| Custos (R) | 4.93 | 4.46 |
| Max drawdown (R) | 21.62 | 21.21 |
| Expectativa (R/trade) | 0.093 | 0.113 |

**Veredito: DROP** — netR 18.34 < baseline 19.46

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.
