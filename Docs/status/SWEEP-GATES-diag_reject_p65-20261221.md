# SWEEP DE GATE — `diag_reject` vs R1 pura (custos)

> Gerado: 2026-12-21T04:23:38.011670Z | periodo 2025-07-18 04:55:00 -> 2026-12-20 23:00:00 | 101034 barras M15 | warmup=850 | fonte=all | spread=0.2
> Parametros diag_reject: min=0.65 P(REJECT) | scores=47388
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 1200 | 1200 |
| Win rate | 17.2% | 17.2% |
| PF (R) | 1.04 | 1.04 |
| netR (liquido) | 39.01 | 39.01 |
| Total R bruto | 88.20 | 88.20 |
| Custos (R) | 49.19 | 49.19 |
| Max drawdown (R) | 71.75 | 71.75 |
| Expectativa (R/trade) | 0.033 | 0.033 |

**Veredito: KEEP**

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.

**NOTA (2026-12-21, D43):** este KEEP e TRIVIAL/falso como evidencia —
gated == baseline porque o criterio e de igualdade e o gate bloqueou
**0 trades**. Diagnostico fechado (D43): 915/2421 sinais R1 do M5 sao
diagonais com cobertura 100% nos scores, mas P(REJECT) do modelo
nessas diagonais vai de 0.824 a 0.964 (p50 0.951) -> todos passam em
todos os limiares da grade {0.5, 0.65, 0.8}. Veredito honesto:
**NAO PROMOVER** (gate sem poder de filtragem na grade testada) —
`VisionMap/DECISIONS.md` D43 + `HEUR-GATES-20261217.md` §8.
