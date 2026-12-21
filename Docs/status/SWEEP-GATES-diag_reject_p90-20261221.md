# SWEEP DE GATE — `diag_reject` vs R1 pura (custos)

> Gerado: 2026-12-21T11:28:01.727688Z | periodo 2025-07-18 04:55:00 -> 2026-12-20 23:00:00 | 101034 barras M15 | warmup=850 | fonte=all | spread=0.2
> Parametros diag_reject: min=0.9 P(REJECT) | scores=47388
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 1200 | 1157 |
| Win rate | 17.2% | 17.1% |
| PF (R) | 1.04 | 1.06 |
| netR (liquido) | 39.01 | 62.73 |
| Total R bruto | 88.20 | 111.53 |
| Custos (R) | 49.19 | 48.80 |
| Max drawdown (R) | 71.75 | 72.25 |
| Expectativa (R/trade) | 0.033 | 0.054 |

**Veredito: KEEP**

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.
