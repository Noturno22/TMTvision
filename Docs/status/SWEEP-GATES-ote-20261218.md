# SWEEP DE GATE — `ote` vs R1 pura (custos)

> Gerado: 2026-12-18T01:21:00.108038Z | periodo 2025-07-18 05:45:00 -> 2026-12-15 04:45:00 | 33346 barras M15 | warmup=850 | fonte=all | spread=0.2
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 169 | 27 |
| Win rate | 33.1% | 22.2% |
| PF (R) | 1.21 | 0.59 |
| netR (liquido) | 24.22 | -8.90 |
| Total R bruto | 27.89 | -8.25 |
| Custos (R) | 3.67 | 0.64 |
| Max drawdown (R) | 21.83 | 10.04 |
| Expectativa (R/trade) | 0.143 | -0.329 |

**Veredito: INCONCLUSIVO** — n_trades=27 < 50 (calibrar janela/sep. antes de DROP; §8)

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.
