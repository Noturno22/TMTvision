# SWEEP DE GATE — `diag_angle` vs R1 pura (custos)

> Gerado: 2026-12-20T12:41:35.595797Z | periodo 2025-07-18 05:45:00 -> 2026-12-15 04:45:00 | 33346 barras M15 | warmup=850 | fonte=all | spread=0.2
> Parametros diag_angle: angle_min=30.0 graus | excluidas=D2
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 174 | 162 |
| Win rate | 35.1% | 36.4% |
| PF (R) | 1.24 | 1.31 |
| netR (liquido) | 28.15 | 32.72 |
| Total R bruto | 32.18 | 36.49 |
| Custos (R) | 4.03 | 3.76 |
| Max drawdown (R) | 14.48 | 14.02 |
| Expectativa (R/trade) | 0.162 | 0.202 |

**Veredito: KEEP**

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.
