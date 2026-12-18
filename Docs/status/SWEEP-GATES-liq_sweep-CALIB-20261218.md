# CALIBRACAO DE GATE — `liq_sweep` vs R1 pura (custos)

> Gerado: 2026-12-18T00:39:13.623105Z | periodo 2025-07-18 05:45:00 -> 2026-12-15 04:45:00 | 33346 barras M15 | warmup=850 | fonte=all | spread=0.2
> §8 do handoff: com n_trades < 50 no default, calibrar janela (2–6 barras) e sep. mínima (0.5→0.25·ATR) ANTES de concluir. Mesmo harness nos dois lados; baseline R1 pura única p/ toda a grade.

| janela | sep (ATR) | N trades | WR | PF (R) | netR | maxDD (R) | Veredito |
|---|---|---|---|---|---|---|---|
| 3 | 0.5 | 42 | 28.6% | 0.95 | -1.58 | 10.27 | INCONCLUSIVO |
| 2 | 0.5 | 36 | 27.8% | 0.93 | -1.74 | 9.35 | INCONCLUSIVO |
| 4 | 0.5 | 45 | 26.7% | 0.86 | -4.65 | 10.27 | INCONCLUSIVO |
| 5 | 0.5 | 49 | 24.5% | 0.77 | -8.78 | 13.30 | INCONCLUSIVO |
| 6 | 0.5 | 52 | 25.0% | 0.83 | -6.90 | 13.81 | DROP |
| 3 | 0.25 | 48 | 22.9% | 0.66 | -12.85 | 17.82 | INCONCLUSIVO |
| 2 | 0.25 | 41 | 22.0% | 0.63 | -11.99 | 18.95 | INCONCLUSIVO |
| 4 | 0.25 | 52 | 21.2% | 0.60 | -16.93 | 20.87 | DROP |
| 5 | 0.25 | 57 | 21.1% | 0.58 | -19.13 | 23.07 | DROP |
| 6 | 0.25 | 61 | 21.3% | 0.63 | -18.28 | 22.22 | DROP |

**Veredito final: DROP** — default (janela=3, sep=0.5) inconclusivo (n=42); conclusiva mais conservadora janela=4 sep=0.25: netR -16.93 < baseline 24.22; PF 0.60 < baseline 1.21

Baseline R1 pura (única): n=169, PF 1.21, netR 24.22, maxDD 21.83.

Regra de escolha quando o default é INCONCLUSIVO: entre as configurações conclusivas (n >= 50), vale a MAIS CONSERVADORA (menor alívio em relação ao default). Se nenhuma conclusiva -> INCONCLUSIVO final.
