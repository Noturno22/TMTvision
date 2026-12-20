# SWEEP DE GATE — `ma_cross_ltf_diag_angle` vs R1 pura (custos)

> Gerado: 2026-12-20T11:59:18.458030Z | periodo 2025-07-18 05:45:00 -> 2026-12-15 04:45:00 | 33346 barras M15 | warmup=850 | fonte=all | spread=0.2
> Parametros diag_angle: angle_min=30.0 graus | excluidas=-
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 174 | 124 |
| Win rate | 35.1% | 37.9% |
| PF (R) | 1.24 | 1.35 |
| netR (liquido) | 28.15 | 27.30 |
| Total R bruto | 32.18 | 30.46 |
| Custos (R) | 4.03 | 3.16 |
| Max drawdown (R) | 14.48 | 7.76 |
| Expectativa (R/trade) | 0.162 | 0.220 |

**Veredito: DROP** — netR 27.30 < baseline 28.15

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.
