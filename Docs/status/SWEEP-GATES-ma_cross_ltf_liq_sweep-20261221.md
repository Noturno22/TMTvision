# SWEEP DE GATE — `ma_cross_ltf_liq_sweep` vs R1 pura (custos)

> Gerado: 2026-12-21T02:48:23.482578Z | periodo 2025-07-18 04:45:00 -> 2026-12-20 23:00:00 | 33691 barras M15 | warmup=850 | fonte=all | spread=0.2
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 209 | 16 |
| Win rate | 33.0% | 43.8% |
| PF (R) | 1.14 | 1.80 |
| netR (liquido) | 19.46 | 7.39 |
| Total R bruto | 24.39 | 7.79 |
| Custos (R) | 4.93 | 0.41 |
| Max drawdown (R) | 21.62 | 3.07 |
| Expectativa (R/trade) | 0.093 | 0.462 |

**Veredito: INCONCLUSIVO** — n_trades=16 < 50 (calibrar janela/sep. antes de DROP; §8)

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.
