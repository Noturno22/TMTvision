# SWEEP DE GATE — `rsi_div` vs R1 pura (custos)

> Gerado: 2026-12-18T12:25:00.670415Z | periodo 2025-07-18 05:45:00 -> 2026-12-15 04:45:00 | 33346 barras M15 | warmup=850 | fonte=all | spread=0.2
> Protocolo: 1 gate por vez, filtro AND sobre a R1 (baseline intacta), MESMO harness/simulador nos dois lados.

| Metrica | R1 pura (baseline) | R1+gate |
|---|---|---|
| N trades | 169 | 42 |
| Win rate | 33.1% | 42.9% |
| PF (R) | 1.21 | 1.87 |
| netR (liquido) | 24.22 | 21.26 |
| Total R bruto | 27.89 | 22.21 |
| Custos (R) | 3.67 | 0.95 |
| Max drawdown (R) | 21.83 | 6.58 |
| Expectativa (R/trade) | 0.143 | 0.506 |

**Veredito: INCONCLUSIVO** — n_trades=42 < 50 (calibrar janela/sep. antes de DROP; §8)

Criterio KEEP (congelado): netR >= baseline E PF >= baseline, n_trades >= 50, maxDD <= 1.2x baseline; spread de teste 0.20.

---

**NOTA (2026-12-21, D48+D49):** este run é o DEFAULT D27 (só o par mais
recente) e segue INCONC (n=42). O ciclo do gate fechou com a grade de
janela de idade pré-registrada em D48 → run G1 `age_bars=48` **CONCLUSIVO
n=142 → KEEP** (PF 1.29 / netR +27.47 / maxDD 12.53 vs baseline
209/1.14/+19.46/21.62): ver `SWEEP-GATES-rsi_div_g1_age48-20261221.md`
+ `DECISIONS.md` D49.
