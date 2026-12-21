# SWEEP DE GATE — `rsi_div` vs R1 pura (custos)

> Gerado: 2026-12-21T14:06:35.178074Z | periodo 2025-07-18 04:45:00 -> 2026-12-20 23:00:00 | 33691 barras M15 | warmup=850 | fonte=all | spread=0.2
> Parametros rsi_div: age=48 barras (D48) | default = so o par mais recente (D27)
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 209 | 142 |
| Win rate | 33.0% | 35.2% |
| PF (R) | 1.14 | 1.29 |
| netR (liquido) | 19.46 | 27.47 |
| Total R bruto | 24.39 | 30.92 |
| Custos (R) | 4.93 | 3.45 |
| Max drawdown (R) | 21.62 | 12.53 |
| Expectativa (R/trade) | 0.093 | 0.193 |

**Veredito: KEEP**

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.
