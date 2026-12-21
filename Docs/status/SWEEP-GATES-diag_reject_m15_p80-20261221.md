# SWEEP DE GATE — `diag_reject` vs R1 pura (custos)

> Gerado: 2026-12-21T05:03:10.778285Z | periodo 2025-07-18 04:45:00 -> 2026-12-20 23:00:00 | 33691 barras M15 | warmup=850 | fonte=all | spread=0.2
> Parametros diag_reject: min=0.8 P(REJECT) | scores=27434
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 660 | 660 |
| Win rate | 17.9% | 17.9% |
| PF (R) | 1.12 | 1.12 |
| netR (liquido) | 63.97 | 63.97 |
| Total R bruto | 79.01 | 79.01 |
| Custos (R) | 15.03 | 15.03 |
| Max drawdown (R) | 49.85 | 49.85 |
| Expectativa (R/trade) | 0.097 | 0.097 |

**Veredito: KEEP**

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.

**NOTA (2026-12-21, D43):** este KEEP e TRIVIAL/falso como evidencia —
gated == baseline porque o criterio e de igualdade e o gate bloqueou
**0 trades** (mesma causa do M5; o diagnostico quantitativo — 915
diagonais, P(REJECT) 0.824-0.964 — foi feito no dominio M5, D43).
Veredito honesto: **NAO PROMOVER** (gate sem poder de filtragem na
grade testada) — `VisionMap/DECISIONS.md` D43 +
`HEUR-GATES-20261217.md` §8.
