# CALIBRACAO DE GATE — `ma_cross_ltf_liq_sweep` vs R1 pura (custos)

> Gerado: 2026-12-21T02:56:29.973625Z | periodo 2025-07-18 04:45:00 -> 2026-12-20 23:00:00 | 33691 barras M15 | warmup=850 | fonte=all | spread=0.2
> §8 do handoff: com n_trades < 50 no default, calibrar janela (2–6 barras) e sep. mínima (0.5→0.25·ATR) ANTES de concluir. Mesmo harness nos dois lados; baseline R1 pura única p/ toda a grade.

| janela | sep (ATR) | N trades | WR | PF (R) | netR | maxDD (R) | Veredito |
|---|---|---|---|---|---|---|---|
| 3 | 0.5 | 16 | 43.8% | 1.80 | 7.39 | 3.07 | INCONCLUSIVO |
| 2 | 0.5 | 12 | 41.7% | 1.72 | 5.15 | 2.06 | INCONCLUSIVO |
| 4 | 0.5 | 17 | 41.2% | 1.62 | 6.37 | 3.07 | INCONCLUSIVO |
| 5 | 0.5 | 19 | 36.8% | 1.35 | 4.31 | 3.07 | INCONCLUSIVO |
| 6 | 0.5 | 19 | 36.8% | 1.35 | 4.31 | 3.07 | INCONCLUSIVO |
| 3 | 0.25 | 20 | 40.0% | 1.50 | 6.14 | 5.84 | INCONCLUSIVO |
| 2 | 0.25 | 16 | 37.5% | 1.38 | 3.91 | 3.79 | INCONCLUSIVO |
| 4 | 0.25 | 21 | 38.1% | 1.38 | 5.12 | 5.84 | INCONCLUSIVO |
| 5 | 0.25 | 23 | 34.8% | 1.20 | 3.07 | 5.84 | INCONCLUSIVO |
| 6 | 0.25 | 24 | 33.3% | 1.12 | 2.03 | 5.84 | INCONCLUSIVO |

**Veredito final: INCONCLUSIVO** — nenhuma configuração da grade atingiu n_trades >= 50 (default n=16)

Baseline R1 pura (única): n=209, PF 1.14, netR 19.46, maxDD 21.62.

Regra de escolha quando o default é INCONCLUSIVO: entre as configurações conclusivas (n >= 50), vale a MAIS CONSERVADORA (menor alívio em relação ao default). Se nenhuma conclusiva -> INCONCLUSIVO final.
