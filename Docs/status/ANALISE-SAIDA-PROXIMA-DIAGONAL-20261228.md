# ANALISE — Saída ideal é "outra diagonal"? (Fase 2 do PLANO DIRECAO-SAIDA-R1)

> Stream A (CEO/opencode) — 2026-12-28. Entrega oficial da **§Fase 2** de
> `Docs/status/PLANO-APRENDIZADO-DIRECAO-SAIDA-R1-20261228.md`.
> **Experimento offline: nenhum default de produção tocado, nenhum veredito
> novo em `DECISIONS.md` (D54 segue como último).** Veredito de produto só
> entra via sweep/backtest OOS (protocolo D24, Fase 5).
> Números: `VisionMap/output/exit_study_20261228_tables.md` (gerado pelo
> próprio experimento, re-regenerável em ~5 s — ver §8).

## 0. Resumo executivo

1. **Nenhuma variante passa no critério congelado do PLANO §2** (netR **e**
   PF **e** maxDD, sem reduzir n, em ≥2 janelas): toda variante que vence
   netR/PF **piora o drawdown** nas duas janelas; as que melhoram DD perdem
   netR.
2. **A hipótese central «a saída ideal é outra diagonal» é INSTÁVEL:**
   vence forte no subconjunto de entradas em diagonal (87,13R vs 34,42R
   baseline = **2,5×**) e na janela antiga (131,86R vs 63,28R = **2,1×**),
   mas **falha na janela recente** (140,04R vs 194,10R = **−28%**, PF 1,24
   vs 1,36, DD 50,37 vs 32,63) = não generaliza.
3. **Melhor variante geral = `min/linha`** (273,98R vs baseline 257,38R,
   PF 1,24 vs 1,22) — vence netR+PF nas 2 janelas, **mas DD pior nas 2**
   (78,3 vs 68,9; 34,8 vs 32,6) e perde 33 entradas (células `conf=high`).
4. **Achado condicional mais útil para as Fases 3/4:** o ganho das variantes
   de linha vem **todo de `sell/low`** (121,87R → 163,61R) enquanto
   **`buy/low` degrada** (71,29R → 57,12R) e **`buy/high` é destrutivo**
   (−11,72R, PF 0,12, n=14) → direção × banda de confluência é chave de
   saída, não ruído.
5. **Recomendação: NÃO promover nenhuma variante.** Seguir Fase 3 (modelo
   causal de direção), Fase 4 (tabela condicional de saída com
   `kind-do-alvo`/direção como feature) e Fase 5 (sweep OOS D24 antes de
   qualquer veredito).

## 1. Método

| Item | Valor |
|---|---|
| População | **1586 entradas R1 reais** (`r1_entries_20261228.csv`, Fase 1.4) — sinais `gen_mode_heuristic` + gates D36 `ma_cross ∧ ltf` + piso `filter_min_risk=6.0` |
| Fontes (zonemap) | ref 250 · bigmap 548 · big_view 351 · minmap_m15big 47 · auto_20260515 390 |
| Mistura | buy 588 / sell 998 · horizontal 1145 / diagonal 441 · conf 0:307 1:978 2:268 3:33 |
| Dados | M15 merged 34130 barras (18/07/2025 → 24/12/2026 19:30); canônicos intactos |
| Matriz | **4 alvos × 3 stops + baseline `hmin`** (13 combos viáveis por entrada) |
| Alvos | `p50` = quantil p50 do MFE (sem guarda MIN_RR, D37) · `linha` = 1ª linha de **qualquer** `kind` além de MIN_RR·risk (=`_tp_beyond`, atual) · **`diag` = 1ª DIAGONAL além de MIN_RR·risk (hipótese)** · `min` = o mais próximo entre `diag` e `p50` sujeito à guarda MIN_RR (fallback `diag` → `p50`) |
| Stops | `linha` = |entry−sl| do sinal (SL_ATR_MULT, produção) · `mae50` = `stop_atr` da célula p50 · `min` = min(linha, mae50) |
| Walk | **first-touch 96 barras, SL PRIMEIRO** (espelho do `simulate`: `hit_sl` antes de `hit_tp`); empate intra-barra vira stop; timeout fecha no close da barra `i+96` |
| Custos | **spread 0,20** por trade (`r_net = r_gross − spread/risk`); sem comissão |
| Split temporal | mediana das entradas = **2026-07-10 14:07** → janela 1 = 793, janela 2 = 793 |
| Censura | entradas com <96 barras até o fim dos dados = right-censored (contadas à parte; **máx. 2 por combo**) |
| Sem lookahead | alvos vêm de `lines_ahead`/`tgt_p50` calculados na barra `i`; walk começa em `i+1` |

## 2. Critério de aceite (congelado antes dos runs — PLANO §2)

> A variante vence o baseline atual em **netR E PF E drawdown**, **sem
> reduzir o número de entradas** por hold longo, em **≥2 janelas/out-of-sample**.

Baseline = `linha/hmin` (saída de produção: SL de linha, TP híbrido
hmin/p50), mesmo população, mesmo walk, spread 0,20.

## 3. Tabelas (íntegras de `exit_study_20261228_tables.md`)

> colunas: `n` · tgt% (atingiu alvo) · stop% · to% (timeout) · cens ·
> med bars (hold mediano) · avg ret_atr · **netR** · **PF** · **maxDD (R)**
> · exp R/trade. Ordenado: baseline primeiro, depois por netR.

### 3.1 Completo (1586 entradas)

| stop | target | n | tgt% | stop% | to% | cens | med bars | avg ret_atr | netR | PF | maxDD | exp R |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| linha | hmin | 1586 | 26.7 | 71.0 | 2.3 | 0 | 4 | 0.158 | **257.38** | **1.22** | **68.87** | 0.162 |
| min | linha | 1553 | 24.6 | 71.8 | 3.6 | 0 | 4 | 0.171 | **273.98** | 1.24 | 78.28 | 0.176 |
| linha | linha | 1586 | 24.5 | 72.0 | 3.5 | 0 | 4 | 0.166 | 273.97 | 1.23 | 79.30 | 0.173 |
| min | diag | 1176 | 12.5 | 80.2 | 7.3 | 1 | 5 | 0.215 | 271.90 | 1.28 | 88.30 | 0.231 |
| linha | diag | 1200 | 12.2 | 80.5 | 7.2 | 1 | 5 | 0.200 | 260.59 | 1.26 | 100.22 | 0.217 |
| min | p50 | 1553 | 24.0 | 75.8 | 0.3 | 2 | 5 | 0.163 | 244.58 | 1.20 | 59.27 | 0.157 |
| min | min | 1553 | 25.7 | 74.1 | 0.2 | 1 | 5 | 0.165 | 244.02 | 1.21 | 54.06 | 0.157 |
| mae50 | min | 1490 | 25.8 | 67.9 | 6.4 | 2 | 13 | 0.259 | 241.04 | 1.23 | 54.37 | 0.162 |
| linha | p50 | 1553 | 24.0 | 75.7 | 0.3 | 2 | 5 | 0.160 | 240.61 | 1.20 | 60.44 | 0.155 |
| linha | min | 1577 | 25.4 | 74.4 | 0.2 | 1 | 5 | 0.152 | 229.12 | 1.19 | 66.15 | 0.145 |
| mae50 | linha | 1546 | 25.5 | 66.6 | 8.0 | 1 | 12 | 0.187 | 202.77 | 1.19 | 46.90 | 0.131 |
| mae50 | diag | 1143 | 13.8 | 71.9 | 14.3 | 2 | 18 | 0.279 | 198.23 | 1.24 | 46.90 | 0.173 |
| mae50 | p50 | 1553 | 33.9 | 65.3 | 0.8 | 2 | 12 | 0.177 | 187.89 | 1.18 | 48.14 | 0.121 |

### 3.2 zone_kind = diagonal (441 entradas — subconjunto da hipótese)

| stop | target | n | tgt% | stop% | to% | cens | med bars | avg ret_atr | netR | PF | maxDD | exp R |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| linha | hmin | 441 | 28.3 | 71.7 | 0.0 | 0 | 4 | 0.107 | **34.42** | **1.11** | **66.89** | 0.078 |
| linha | diag | 424 | 9.9 | 80.7 | 9.4 | 1 | 5 | 0.209 | **87.13** | 1.25 | 75.26 | 0.206 |
| min | diag | 414 | 9.9 | 80.7 | 9.4 | 1 | 5 | 0.199 | 80.26 | 1.23 | 71.18 | 0.194 |
| linha | linha | 441 | 20.2 | 75.3 | 4.5 | 0 | 4 | 0.135 | 51.01 | 1.15 | 79.97 | 0.116 |
| min | linha | 431 | 20.0 | 75.4 | 4.6 | 0 | 4 | 0.129 | 47.50 | 1.14 | 75.89 | 0.110 |
| linha | min | 441 | 24.3 | 75.5 | 0.2 | 1 | 5 | 0.124 | 42.74 | 1.13 | 66.13 | 0.097 |
| min | min | 431 | 24.4 | 75.4 | 0.2 | 1 | 5 | 0.110 | 36.44 | 1.11 | 61.60 | 0.085 |
| mae50 | diag | 406 | 11.3 | 74.1 | 14.5 | 1 | 14 | 0.067 | 35.38 | 1.12 | 92.34 | 0.087 |
| linha | p50 | 431 | 22.7 | 76.8 | 0.5 | 2 | 5 | 0.097 | 32.79 | 1.10 | 67.67 | 0.076 |
| min | p50 | 431 | 22.5 | 77.0 | 0.5 | 2 | 5 | 0.090 | 31.08 | 1.09 | 67.22 | 0.072 |
| mae50 | linha | 427 | 21.3 | 70.5 | 8.2 | 0 | 12 | -0.029 | 20.64 | 1.07 | 78.61 | 0.048 |
| mae50 | min | 409 | 23.7 | 70.2 | 6.1 | 1 | 12 | -0.033 | 8.82 | 1.03 | 76.10 | 0.022 |
| mae50 | p50 | 431 | 31.1 | 68.2 | 0.7 | 2 | 11 | -0.037 | 5.61 | 1.02 | 70.15 | 0.013 |

### 3.3 zone_kind = horizontal (1145 entradas)

| stop | target | n | tgt% | stop% | to% | cens | med bars | avg ret_atr | netR | PF | maxDD | exp R |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| linha | hmin | 1145 | 26.1 | 70.7 | 3.1 | 0 | 4 | 0.178 | **222.96** | **1.27** | **54.65** | 0.195 |
| mae50 | min | 1081 | 26.5 | 67.0 | 6.5 | 1 | 13 | 0.369 | **232.22** | 1.32 | 49.29 | 0.215 |
| min | linha | 1122 | 26.4 | 70.4 | 3.2 | 0 | 4 | 0.187 | 226.48 | 1.28 | 50.55 | 0.202 |
| linha | linha | 1145 | 26.1 | 70.7 | 3.1 | 0 | 4 | 0.178 | 222.96 | 1.27 | 54.65 | 0.195 |
| min | p50 | 1122 | 24.5 | 75.3 | 0.2 | 0 | 6 | 0.191 | 213.50 | 1.25 | 40.82 | 0.190 |
| linha | p50 | 1122 | 24.5 | 75.3 | 0.2 | 0 | 6 | 0.183 | 207.82 | 1.24 | 41.27 | 0.185 |
| min | min | 1122 | 26.2 | 73.6 | 0.2 | 0 | 5 | 0.186 | 207.58 | 1.25 | 37.54 | 0.185 |
| min | diag | 762 | 13.9 | 79.9 | 6.2 | 0 | 6 | 0.224 | 191.65 | 1.31 | 56.60 | 0.252 |
| linha | min | 1136 | 25.8 | 74.0 | 0.2 | 0 | 5 | 0.163 | 186.38 | 1.22 | 39.02 | 0.164 |
| mae50 | p50 | 1122 | 34.9 | 64.2 | 0.9 | 0 | 12 | 0.259 | 182.28 | 1.25 | 39.52 | 0.162 |
| mae50 | linha | 1119 | 27.1 | 65.1 | 7.9 | 1 | 12 | 0.270 | 182.14 | 1.25 | 47.03 | 0.163 |
| linha | diag | 776 | 13.5 | 80.4 | 6.1 | 0 | 6 | 0.194 | 173.46 | 1.27 | 65.46 | 0.224 |
| mae50 | diag | 737 | 15.2 | 70.7 | 14.1 | 1 | 19 | 0.396 | 162.85 | 1.31 | 47.03 | 0.221 |

> Nota: em horizontais `linha/hmin` ≡ `linha/linha` (idênticos linha a
> linha) porque a saída hmin usa a célula calibrada **só em diagonais** —
> em horizontais/sem spec o TP é a linha (regra do `backtest_compare`).

### 3.4 Janela 1 (timestamp ≤ 2026-07-10 14:07 — 793 entradas)

| stop | target | n | tgt% | stop% | to% | cens | med bars | avg ret_atr | netR | PF | maxDD | exp R |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| linha | hmin | 793 | 23.5 | 74.8 | 1.8 | 0 | 4 | 0.055 | **63.28** | **1.10** | **68.87** | 0.080 |
| min | diag | 444 | 5.2 | 85.6 | 9.2 | 0 | 5 | 0.244 | **131.86** | 1.34 | 78.28 | 0.297 |
| linha | diag | 453 | 5.1 | 85.9 | 9.1 | 0 | 5 | 0.214 | 121.42 | 1.31 | 79.30 | 0.268 |
| mae50 | diag | 436 | 5.3 | 73.2 | 21.6 | 0 | 21 | 0.323 | 92.99 | 1.29 | 45.24 | 0.213 |
| mae50 | linha | 770 | 22.3 | 67.9 | 9.7 | 0 | 12 | 0.175 | 77.73 | 1.15 | 45.24 | 0.101 |
| min | linha | 775 | 21.2 | 75.7 | 3.1 | 0 | 4 | 0.079 | 73.16 | 1.12 | 78.28 | 0.094 |
| linha | linha | 793 | 20.9 | 76.0 | 3.0 | 0 | 4 | 0.070 | 69.90 | 1.11 | 79.30 | 0.088 |
| mae50 | min | 753 | 20.2 | 70.9 | 8.9 | 0 | 14 | 0.143 | 58.42 | 1.11 | 45.24 | 0.078 |
| min | min | 775 | 21.5 | 78.3 | 0.1 | 0 | 5 | 0.040 | 41.68 | 1.07 | 52.43 | 0.054 |
| min | p50 | 775 | 21.2 | 78.7 | 0.1 | 0 | 5 | 0.032 | 34.23 | 1.06 | 59.27 | 0.044 |
| linha | p50 | 775 | 21.2 | 78.7 | 0.1 | 0 | 5 | 0.024 | 30.63 | 1.05 | 60.16 | 0.040 |
| linha | min | 784 | 21.3 | 78.6 | 0.1 | 0 | 5 | 0.020 | 28.91 | 1.05 | 60.43 | 0.037 |
| mae50 | p50 | 775 | 31.2 | 67.7 | 1.0 | 0 | 12 | 0.042 | 22.08 | 1.04 | 48.14 | 0.028 |

### 3.5 Janela 2 (timestamp > 2026-07-10 14:07 — 793 entradas)

| stop | target | n | tgt% | stop% | to% | cens | med bars | avg ret_atr | netR | PF | maxDD | exp R |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| linha | hmin | 793 | 30.0 | 67.2 | 2.8 | 0 | 4 | 0.261 | **194.10** | **1.36** | **32.63** | 0.245 |
| min | p50 | 778 | 26.7 | 72.9 | 0.4 | 2 | 6 | 0.294 | **210.35** | 1.36 | 29.22 | 0.270 |
| linha | p50 | 778 | 26.9 | 72.8 | 0.4 | 2 | 6 | 0.295 | 209.97 | 1.36 | 29.56 | 0.270 |
| linha | linha | 793 | 28.0 | 68.0 | 4.0 | 0 | 5 | 0.262 | 204.06 | 1.37 | 35.78 | 0.257 |
| min | min | 778 | 29.8 | 69.9 | 0.3 | 1 | 5 | 0.289 | 202.35 | 1.36 | 28.73 | 0.260 |
| min | linha | 778 | 28.0 | 67.9 | 4.1 | 0 | 4 | 0.262 | 200.82 | 1.37 | 34.77 | 0.258 |
| linha | min | 793 | 29.4 | 70.4 | 0.3 | 1 | 5 | 0.282 | 200.21 | 1.35 | 34.14 | 0.252 |
| mae50 | min | 737 | 31.5 | 64.7 | 3.8 | 2 | 13 | 0.378 | 182.62 | 1.38 | 46.22 | 0.248 |
| mae50 | p50 | 778 | 36.5 | 62.9 | 0.6 | 2 | 12 | 0.311 | 165.81 | 1.33 | 37.64 | 0.213 |
| min | diag | 732 | 16.9 | 76.9 | 6.1 | 1 | 5 | 0.198 | **140.04** | 1.24 | 50.37 | 0.191 |
| linha | diag | 747 | 16.6 | 77.2 | 6.2 | 1 | 6 | 0.191 | 139.17 | 1.24 | 61.26 | 0.186 |
| mae50 | linha | 776 | 28.6 | 65.2 | 6.2 | 1 | 12 | 0.200 | 125.04 | 1.24 | 44.21 | 0.161 |
| mae50 | diag | 707 | 19.1 | 71.1 | 9.8 | 2 | 15 | 0.253 | 105.24 | 1.21 | 71.03 | 0.149 |

### 3.6 Condicional `linha/hmin` (baseline — direção × banda conf)

| direcao | conf | n | netR | PF |
|---|---|---|---|---|
| buy | high | 14 | **-11.72** | **0.12** |
| buy | low | 476 | 71.29 | 1.20 |
| buy | mid | 98 | 9.85 | 1.14 |
| sell | high | 19 | 18.89 | 2.42 |
| sell | low | 809 | **121.87** | 1.21 |
| sell | mid | 170 | 47.19 | 1.42 |

### 3.7 Condicional `min/linha` (melhor variante geral)

| direcao | conf | n | netR | PF |
|---|---|---|---|---|
| buy | low | 476 | 57.12 | 1.16 |
| buy | mid | 98 | 4.85 | 1.07 |
| sell | low | 809 | **163.61** | 1.28 |
| sell | mid | 170 | 48.40 | 1.42 |

> `buy/high` e `sell/high` (33 entradas = `conf=3`) **não geram combo
> `min/linha` viável** (nenhuma linha/p50 além de MIN_RR·risk) — daí o
> n total 1553 = 1586 − 33.

### 3.8 Condicional `linha/linha`

| direcao | conf | n | netR | PF |
|---|---|---|---|---|
| buy | high | 14 | -11.72 | 0.12 |
| buy | low | 476 | 57.12 | 1.16 |
| buy | mid | 98 | 4.85 | 1.07 |
| sell | high | 19 | 18.89 | 2.42 |
| sell | low | 809 | 156.43 | 1.27 |
| sell | mid | 170 | 48.40 | 1.42 |

## 4. Análise

### 4.1 Critério × variante (veredito do experimento)

| Variante (completo) | netR vs 257,38 | PF vs 1,22 | maxDD vs 68,87 | Janela 1 vs 63,28 | Janela 2 vs 194,10 | n | Veredito §2 |
|---|---|---|---|---|---|---|---|
| `min/linha` | **273,98 ✓** | **1,24 ✓** | 78,28 ✗ | 73,16 ✓ (PF 1,12 ✓, DD 78,28 ✗) | 200,82 ✓ (PF 1,37 ✓, DD 34,77 ✗) | 1553 (−33) | **FALHA** — DD pior nas 2 janelas |
| `linha/linha` | 273,97 ✓ | 1,23 ✓ | 79,30 ✗ | 69,90 ✓ (DD 79,30 ✗) | 204,06 ✓ (DD 35,78 ✗) | 1586 = | **FALHA** — DD pior nas 2 |
| `min/diag` (hipótese) | 271,90 ✓ | **1,28 ✓** | 88,30 ✗ | 131,86 ✓ (DD 78,28 ✗) | **140,04 ✗ (−28%)** | 1176 (−410) | **FALHA** — DD, n e janela 2 |
| `linha/diag` | 260,59 ✓ | 1,26 ✓ | **100,22 ✗** | 121,42 ✓ (DD 79,30 ✗) | **139,17 ✗** | 1200 (−386) | **FALHA** |
| `min/p50` | 244,58 ✗ | 1,20 ✗ | 59,27 ✓ | 34,23 ✗ | 210,35 ✓ | 1553 | **FALHA** — netR/PF |
| `mae50/min` | 241,04 ✗ | 1,23 ✓ | 54,37 ✓ | 58,42 ✗ | 182,62 ✗ | 1490 | **FALHA** — netR |

**Padrão estrutural:** no conjunto completo **não existe variante com
netR > baseline E maxDD ≤ baseline** — quem reduz DD (`min/p50`,
`min/min`, `mae50/*`) perde netR; quem ganha netR (`linha/*`, `min/linha`)
piora DD. Isso sozinho já fecha o critério §2 para a Fase 2.

### 4.2 Hipótese central («saída = outra diagonal») — subconjunto diagonal

- Baseline `linha/hmin`: **34,42R** (PF 1,11, DD 66,89, tgt 28,3%, n=441).
- `linha/diag`: **87,13R = 2,53×** (PF 1,25, tgt apenas 9,9% — ganho vem
  de RR alto nos poucos targets, stop 80,7%), `min/diag`: 80,26R.
- **Mas:** DD pior (75,26/71,18 vs 66,89), n cai 17–27 entradas (sem
  diagonal além de MIN_RR), e — decisivo — **na janela recente a família
  `*diag` é a pior do estudo** (140,04R PF 1,24 DD 50,37 vs baseline
  194,10R PF 1,36 DD 32,63).
- **Conclusão: a hipótese é real no subconjunto certo e no período certo,
  mas instável no tempo → não promovível como regra fixa.** Vira, no
  máximo, feature/entrada de tabela condicional (Fase 4).

### 4.3 Subconjunto horizontal

- Baseline 222,96R (PF 1,27, DD 54,65). Melhor = `mae50/min` **232,22R
  PF 1,32 DD 49,29** — vence os 3 critérios **no recorte**, porém:
  n cai 1145→1081 (−64), hold mediano 4→13 barras (4× mais tempo
  exposto = cláusula «sem reduzir n / hold longo» violada) e o corte é
  in-sample (1 janela só aqui).
- `min/diag` em horizontais: PF 1,31 mas n só 762/1145 (−33%) e netR
  191,65 < baseline → alvo diagonal não serve para a maioria das
  horizontais (esperado: poucas diagonais à frente com RR viável).

### 4.4 Estabilidade temporal

- **Janela 1 (≤07/10):** hipótese domina — `min/diag` 131,86R vs 63,28R
  (2,08×), PF 1,34 vs 1,10. Baseline fraco aqui (exp 0,080 R/trade).
- **Janela 2 (>07/10):** baseline é forte (194,10R PF 1,36 DD 32,63) e a
  hipótese perde em netR, PF **e** DD. Melhor do geral = `min/p50`
  (210,35R, PF 1,36 empatado, DD 29,22) — ganho modesto (+8,4%) vindo de
  stop/alvo p50, não de diagonal.
- **Nenhuma variante é vencedora nas 2 janelas em netR+PF+DD.**

### 4.5 Condicional (direção × banda) — o achado mais acionável

- **`buy/high` (conf=3, n=14) é destrutivo: −11,72R, PF 0,12** em todas as
  variantes de linha — a única célula sistematicamente ruim.
- **`sell/low` domina** (121,87R baseline) e é para onde vai o ganho das
  variantes de linha (`min/linha` → 163,61R, PF 1,28 = **+34%**).
- **`buy/low` degrada** com alvo de linha (71,29 → 57,12R, PF 1,20 → 1,16):
  o alvo hmin atual (p50 no TP) é **melhor para buys**; alvo de linha é
  **melhor para sells**.
- → **Direção × banda de confluência deve ser eixo da tabela condicional da
  Fase 4** (hoje `diag_exit.EXIT_TABLE` é 4 células direção×banda sem
  `kind-do-alvo`; `high` tem n=7 na calibração antiga e aqui se mostrou
  tóxico em buy).

### 4.6 Sanidade (subset `zonemap_ref` × BACKTEST-R1)

- Baseline do estudo só na fonte `ref` (250 entradas): **spread 0,20 →
  48,32R, PF 1,30, tgt 36,4%**; sem spread → 53,74R.
- `BACKTEST-R1` (spread 0, `max_open=1`, mesma heurística): **+44,09R,
  PF 1,55, 137 trades** — mesma ordem de grandeza (53,74 vs 44,09; a
  diferença é o `max_open=1` e o recorte de population) → pipeline
  consistente, sem anomalia.

## 5. Veredito do experimento (Fase 2)

> **NENHUMA variante promove.** Critério §2 falhou para as 13 combinações.
> A hipótese «saída ideal = outra diagonal» é **instável** (vence
> subconjunto diagonal + janela antiga, perde janela recente em netR, PF e
> DD). **`DECISIONS.md` permanece com D54 como último veredito** — nada a
> registrar até a Fase 5 (protocolo D24). Nenhum `DEFAULT_EXIT_MODE` /
> `DEFAULT_HEUR_GATES` alterado.

## 6. Recomendação (próximas fases do PLANO)

1. **Fase 3 — modelo causal de direção:** classificador binário com
   features estritamente da barra `i` (confluência, touch_stats, ângulo,
   `next_*`, gates), target = `sign(ret first-touch com saída calibrada)`
   ou `target antes do stop` (nunca `label`); baselines (a) lado da linha
   atual, (b) `|angle|` como confiança, (c) v2 atual; walk-forward mensal +
   `promotion_check same_dataset`. O achado §4.5 (buy high tóxico, sell/low
   dominante) é a motivação direta.
2. **Fase 4 — tabela condicional de saída:** substituir `EXIT_TABLE`
   (620 toques, 4 células) pela tabela escalada sobre as 1586 entradas
   reais, chave = **(direção, banda conf, faixa |angle|, kind-do-alvo)**
   com `MIN_N` + shrinkage + fallback para saída de linha; stop =
   `min(linha, mae50)` ou o vencer do experimento; guarda MIN_RR=1.5,
   MAX_HOLD=96, penalidade de hold longo (`max_open=1`).
3. **Fase 5 — validação D24:** sweep/backtest com spread 0,20 contra
   baseline re-medido, OOS por mês (não só a mediana), no-lookahead;
   **só com ganho marginal claro em netR+PF+DD sem queda de n** → veredito
   novo em `DECISIONS.md` (próximo número livre, reler o FIM) e promoção.
4. Itens derivados para considerar na Fase 4/5 (ainda sem decisão):
   corte `buy/high` (n=14, PF 0,12), hold longo do `mae50/*` (med 12–19
   barras), e o recorte por `kind × janela` (corte extra não gerado aqui —
   ver §7).

## 7. Limitações

- **Sem `max_open=1`:** todas as 1586 entradas são avaliadas de forma
  independente (sobreposição possível) → netR/DD em R não são comparáveis
  1:1 com o `BACKTEST-R1` (que usa `max_open=1`); comparar apenas
  **relativamente dentro deste estudo**.
- **Split = mediana temporal**, não OOS puro: thresholds da heurística e
  da tabela `diag_exit` foram calibrados no período completo (mesma
  limitação registrada no OOS dos KEEP). OOS real = Fase 5.
- **Alvo `p50` sem guarda MIN_RR (D37)** e `diag` só aceita linha com
  RR ≥ 1,5 → n varia por combo (1176–1586); combos com n menor são
  diretamente penalizados no netR bruto.
- **Censura pequena (≤2/combo)** mas `timeout%` chega a 21,6% em alguns
  combos (`mae50/diag` janela 1) = hold de 96 pode estar curto para alvos
  longos.
- Corte **kind × janela** (diagonal só na janela 2, etc.) não foi gerado —
  sairia do `exit_study.py` atual; pedido se a Fase 4 precisar.
- Spread fixo 0,20, sem comissão/slippage; ATR14 por barra de entrada.

## 8. Artefatos e reprodução

| Artefato | Caminho |
|---|---|
| Tabelas (origem dos números) | `VisionMap/output/exit_study_20261228_tables.md` |
| Por-trade (19069 linhas, auditoria) | `VisionMap/output/exit_study_20261228_trades.csv` |
| Entradas R1 (Fase 1.4) | `VisionMap/output/r1_entries_20261228.csv` (1586×45) |
| Experimento | `VisionMap/python/exit_study.py` (+ `tests/test_exit_study.py`, 8 testes) |
| Gerador de entradas | `VisionMap/python/r1_entry_study.py` (+ `tests/test_r1_entry_study.py`, 6 testes) |
| Plano | `Docs/status/PLANO-APRENDIZADO-DIRECAO-SAIDA-R1-20261228.md` |
| Suite na hora do run | VisionMap **428 passed** (82 s) |

Reprodução (~5 s; `tables.md` é o stderr do comando):

```powershell
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.exit_study `
  --entries VisionMap\output\r1_entries_20261228.csv `
  --m15 $env:TEMP\opencode\XAUUSD_M15_merged_20261228.csv `
  --spread 0.20 --out-trades VisionMap\output\exit_study_20261228_trades.csv
```

> Nada commitado nesta entrega (stage só com PEDIDO); dataset canônico
> intacto; API :8000 viva (não matar).
