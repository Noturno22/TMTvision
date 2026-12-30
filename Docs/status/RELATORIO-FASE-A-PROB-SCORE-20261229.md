# Fase A — score causal `p` + gatilho HFT condicional · 2026-12-29

> **`INSUFICIENTE_CALIBRACAO`** · calibração = `INSUFICIENTE` · critérios congelados em `Docs/status/ANALISE-D55-HFT-PROBABILIDADE-20261229.md` §3. Nenhum default, `DECISIONS.md` (D56), `/score` ou `MQL5/**` alterado.

## 1. População e protocolo

- 1404 sinais R1 dedup em 5 mapas ({'ref': 253, 'bigmap': 539, 'big_view': 332, 'minmap_m15big': 0, 'auto_20260515': 390}); OOF = 1228 sinais / 1202 resolvidos (target antes do stop, walk 96 SL-primeiro); `τ = 0.5` retém **18** sinais OOS.
- Base rate OOF resolvido = 0.28; AUC OOF pooled = 0.58; Brier = 0.20; ECE = 0.08; média folds = 0.61.
- Allowlist fechada (16 features): d55_quadrant, d55_breakout, d55_rsi_signed, d55_poc_dist_atr, angle_deg, lado, rr, risk_atr, dist_level_atr, atr14, h1_bias_aligned, ema9_21_aligned, bar_range_atr, touch_count_50, bars_since_touch, in_range.
- Embargo ≥ 97 barras M15 em `bar_index`, logístico + Platt fitado só em `tr_val` de cada fold.

## 2. Calibração (§3.4)

| critério | valor |
|---|---|
| AUC(model) > AUC(constante) em ≥ 8/10 folds | 6/10 → NO |
| decis monotônicos | NO |
| `p ≥ 0.5` retém n ≥ 50 | n=18 → NO |

| mês | n_res | AUC model | AUC const | Brier | base train | calib |
|---|---:|---:|---:|---:|---:|---|
| 2026-03 | 77 | 0.63 | 0.50 | 0.16 | 0.10 | none |
| 2026-04 | 53 | 0.52 | 0.50 | 0.04 | 0.12 | none |
| 2026-05 | 285 | 0.50 | 0.50 | 0.25 | 0.11 | platt |
| 2026-06 | 172 | 0.52 | 0.50 | 0.22 | 0.21 | platt |
| 2026-07 | 17 | — | — | 0.00 | 0.23 | platt |
| 2026-08 | 28 | 0.95 | 0.50 | 0.09 | 0.23 | platt |
| 2026-09 | 49 | 0.88 | 0.50 | 0.08 | 0.23 | none |
| 2026-10 | 45 | 0.49 | 0.50 | 0.21 | 0.22 | platt |
| 2026-11 | 211 | 0.58 | 0.50 | 0.21 | 0.22 | platt |
| 2026-12 | 265 | 0.44 | 0.50 | 0.23 | 0.24 | platt |

### 2.1 Decis OOF (por `p`)

| decil | n | p médio | win% real |
|---|---:|---:|---:|
| 1 | 121 | 0.014 | 0.124 |
| 2 | 120 | 0.071 | 0.092 |
| 3 | 120 | 0.144 | 0.283 |
| 4 | 120 | 0.216 | 0.342 |
| 5 | 120 | 0.275 | 0.375 |
| 6 | 120 | 0.323 | 0.283 |
| 7 | 120 | 0.354 | 0.383 |
| 8 | 120 | 0.371 | 0.317 |
| 9 | 120 | 0.391 | 0.275 |
| 10 | 121 | 0.452 | 0.331 |

## 3. Lucro OOF contra B0 (§3.5, D24 adaptado)

Critério: `netR ≥`, `PF ≥`, `n ≥ 50`, `maxDD ≤ 1,2×`, **sem queda de n** em `oof_full`, `oof_H1`, `oof_H2`.

### 3.1 oof_full

| braço | n | netR | PF | maxDD | WR | D24+no_drop | veredito |
|---|---:|---:|---:|---:|---:|---|---|
| B0 | 612 | 65.95 | 1.14 | 45.34 | 27.1% | — | baseline |
| A4 scale-out cond | 612 | 65.95 | 1.14 | 45.34 | 27.1% | OK/OK/OK/OK/OK | FAIL |

### 3.2 oof_H1

| braço | n | netR | PF | maxDD | WR | D24+no_drop | veredito |
|---|---:|---:|---:|---:|---:|---|---|
| B0 | 309 | 4.32 | 1.02 | 45.34 | 24.6% | — | baseline |
| A4 scale-out cond | 309 | 4.32 | 1.02 | 45.34 | 24.6% | OK/OK/OK/OK/OK | FAIL |

### 3.3 oof_H2

| braço | n | netR | PF | maxDD | WR | D24+no_drop | veredito |
|---|---:|---:|---:|---:|---:|---|---|
| B0 | 303 | 61.63 | 1.28 | 28.81 | 29.7% | — | baseline |
| A4 scale-out cond | 303 | 61.63 | 1.28 | 28.81 | 29.7% | OK/OK/OK/OK/OK | FAIL |

### 3.4 A5 scalp overlay (custo base = spread 0.20 + comissão 0.05R/perna)

| escopo | n | netR B0 | netR A5 | PF A5 | maxDD A5 | veredito |
|---|---:|---:|---:|---:|---:|---|
| oof_full | 612 | 65.95 | 64.06 | 1.14 | 46.51 | FAIL |
| oof_H1 | 309 | 4.32 | 3.14 | 1.01 | 46.51 | FAIL |
| oof_H2 | 303 | 61.63 | 60.91 | 1.28 | 29.35 | FAIL |

### 3.5 Sensibilidade de custo HFT (grid)

| spread | comissão R/perna | A5 PASS em 3/3 | netR oof_full A5 |
|---|---:|---|---:|
| 0.20 | 0.00 | nao | 64.28 |
| 0.20 | 0.05 | nao | 64.06 |
| 0.20 | 0.10 | nao | 63.83 |
| 0.30 | 0.00 | nao | 64.20 |
| 0.30 | 0.05 | nao | 63.97 |
| 0.30 | 0.10 | nao | 63.75 |
| 0.50 | 0.00 | nao | 64.03 |
| 0.50 | 0.05 | nao | 63.81 |
| 0.50 | 0.10 | nao | 63.58 |

## 4. Conclusão

`INSUFICIENTE_CALIBRACAO`. Se calibração = `INSUFICIENTE`, o projeto para antes de qualquer wiring HFT (§3.4). Nada promovido, nada commitado.
