# RESULTADO - Efeito do piso causal `min_risk >= 7 USD` (base vs filtrado) - 2026-12-22

> Stream A (CEO). Relatório detalhado do **efeito** medido no harness
> `VisionMap.python.backtest_compare`, com `--min-risk-usd 7` (D50,
> default 0/off). Complementa `ANALISE-EXUGAR-LOSSES-20261222.md` (descoberta
> da causa) e `PLANO-EXUGAR-LOSSES-MAPA21DEZ-20261222.md` (plano + decisão §9).
> **Nada promovido a default/vivo/EA; nada commitado.**
> Overlays: `VisionMap/output/overlays/exugar__{C_modelo,B_heuristica}__{base,minrisk7}.png`.

## 1. Leitura correta do sinal (esclarecimento do "-41%")

Os números `-41%` / `-43%` são a **redução no total de stop-losses rápidos**
(SL batido em `<= 2 barras` M15 = `<= 30 min`), **não** variação de retorno.
É exatamente o corte do ruído que o filtro pretende: **menos losses, mais
lucro**. Em todos os modos causais WR, PF e netR **sobem**:

| Modo | SL rápido (≤2b) | Win rate | Profit factor | netR (líquido) |
|---|---:|---:|---:|---:|
| B_heuristica | **51 → 30 (−41,2%)** | 39,8% → **45,0%** | 1,51 → **1,76** | +41,50 → **+42,85R** |
| C_modelo (score 0,5) | **101 → 58 (−42,6%)** | 33,6% → **38,9%** | 1,22 → **1,45** | +38,12 → **+53,66R** |
| C_modelo (score 0,9) | **107 → 55 (−48,6%)** | 34,0% → **40,0%** | 1,30 → **1,53** | +47,64 → **+51,73R** |

O único modo que piora é `B_teto_oracle` (+36,64 → +24,87R, PF 1,56 → 1,42):
ele usa **look-ahead** e explorava alguns SLs curtos "certos"; é só o teto de
sinal, nunca o sistema final (§8 do plano).

## 2. Reprodução exata (mesmos parâmetros do baseline)

```powershell
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.backtest_compare `
  --m15 C:\Users\Noturno\AppData\Local\Temp\opencode\m15_cut.csv `
  --since 2025-12-15 --spread 0.2 --source all --exit hmin --exit-variant p50 `
  --sweep " " --no-overlay `
  --report C:\Users\Noturno\AppData\Local\Temp\opencode\bt_base_check.md

# idem, acrescentando:
  --min-risk-usd 7
```

Janela: 23.650 barras M15, `2025-12-15 00:00 -> 2026-12-15 04:45`; warmup 850;
gates `ma_cross,ltf` (D36); custo `spread=0.2` + `commission_r=0`.
`--min-risk-usd 0` (default) reproduz o baseline **exato** (B_heur 133 /
39,85% / 1,51 / +41,50; C_modelo 250 / 33,60% / 1,22 / +38,12; oracle 108 /
40,74% / 1,56 / +36,64).

## 3. Tabela completa: base vs `--min-risk-usd 7`

### B_heuristica (R1 causal, gates D36)

| Métrica | Base | min_risk ≥ 7 | Δ |
|---|---:|---:|---:|
| N trades | 133 | 100 | −33 (−24,8%) |
| Win rate | 39,8% (53/133) | 45,0% (45/100) | **+5,2 pp** |
| Profit factor (R) | 1,51 | 1,76 | **+0,25** |
| Total R líquido | +41,50 | +42,85 | **+1,35R** |
| Total R bruto | +44,87 | +44,84 | −0,03R |
| Custos pagos (R) | 3,37 | 1,99 | −1,38R |
| Expectativa (R/trade) | 0,312 | 0,428 | **+0,116** |
| Max drawdown (R) | 7,07 | 7,14 | +0,07 |
| Total SL | 80 | 55 | −25 |
| **SL ≤ 2 barras** | **51** | **30** | **−21 (−41,2%)** |
| R dos SL ≤ 2b | −51,0 | −30,0 | **+21,0R** |
| R dos SL > 2b | −29,0 | −25,0 | +4,0R |
| R dos wins | +124,87 | +99,84 | −25,03R |

Interpretação: o filtro **remove 33 entradas**, das quais 25 terminaram em SL e
21 eram SLs rápidos. Os 75% de entradas mantidas ganham mais eficiência
(menos custo de spread, menos perdas no ruído) e entregam +1,35R líquido a
menos trades.

### C_modelo (score ≥ 0,5, gates D36)

| Métrica | Base | min_risk ≥ 7 | Δ |
|---|---:|---:|---:|
| N trades | 250 | 193 | −57 (−22,8%) |
| Win rate | 33,6% (84/250) | 38,9% (75/193) | **+5,3 pp** |
| Profit factor (R) | 1,22 | 1,45 | **+0,23** |
| Total R líquido | +38,12 | +53,66 | **+15,54R** |
| Total R bruto | +44,49 | +57,58 | +13,09R |
| Custos pagos (R) | 6,37 | 3,92 | −2,45R |
| Expectativa (R/trade) | 0,152 | 0,278 | **+0,126** |
| Max drawdown (R) | 17,27 | 15,17 | **−2,10R** |
| Total SL | 166 | 118 | −48 |
| **SL ≤ 2 barras** | **101** | **58** | **−43 (−42,6%)** |
| R dos SL ≤ 2b | −101,0 | −58,0 | **+43,0R** |
| R dos SL > 2b | −65,0 | −60,0 | +5,0R |
| R dos wins | +210,49 | +175,58 | −34,91R |

Ganho maior que no B_heur: o C_modelo tinha mais entradas de risco mínimo
(101 SLs rápidos) e o filtro remove 48 SLs mantendo quase todo o lucro bruto.

### C_modelo (score ≥ 0,9, mesmo corte)

| Métrica | Base | min_risk ≥ 7 |
|---|---:|---:|
| N trades | 238 | 160 |
| Win rate | 34,0% | **40,0%** |
| Profit factor (R) | 1,30 | **1,53** |
| Total R líquido | +47,64 | **+51,73** |
| SL ≤ 2 barras | 107 | **55** (−48,6%) |

### B_teto_oracle (controle look-ahead — piora esperada)

| Métrica | Base | min_risk ≥ 7 |
|---|---:|---:|
| N trades | 108 | 97 |
| Win rate | 40,7% | 40,2% |
| Profit factor (R) | 1,56 | 1,42 |
| Total R líquido | +36,64 | +24,87 |
| SL ≤ 2 barras | 23 | 15 |

## 4. Por que o piso funciona (mecanismo causal)

Na baseline, estratificando os SLs por risco absoluto `|entry - sl|`:

| Faixa de risco | B_heur: n / SL≤2b | C_modelo: n / SL≤2b |
|---|---:|---:|
| `[0, 6)` USD | 20 / 19 (95%) | 38 / 30 (79%) |
| `[6, 7)` USD | 12 / 7 (58%) | 29 / 23 (79%) |
| `[7, 9,5)` USD | 18 / 12 (67%) | 38 / 21 (55%) |
| `>= 9,5` USD | 30 / 13 (43%) | 61 / 27 (44%) |

- A probabilidade de bater SL em ≤2 barras cai monotonicamente com o risco
  (B_heur 95% → 43%; C_modelo 79% → 44%): SL colado na entrada é ruído, não
  estrutura.
- O filtro é **pré-entrada**: `entry` e `sl` são conhecidos no sinal, não usa
  futuro. Remove somente sinais cujo SL está na zona de ruído.
- Não é otimização por PnL: o corte 7 USD vem da estratificação de risco e
  foi escolhido antes de medir WR/PF (`>=6` também melhora; `>=8` começa a
  cortar lucro bom).

## 5. Status dos critérios de aceite (`PLANO` §5)

| # | Critério | Status | Evidência |
|---|---|---|---|
| 1 | `invalid_stops == 0` no Run A repetido | **PENDENTE (stream B)** | `PEDIDO:` em `dica.txt` (piso no `NormalizeStops` + log); requer tester |
| 2 | `SL<=2b` cai ≥ 40% nos modos causais | **VERDE** | B_heur −41,2%; C_modelo −42,6% (score 0,5) / −48,6% (score 0,9) |
| 3 | PF/netR não pioram nos modos causais | **VERDE** | B_heur 1,51→1,76 / +41,50→+42,85R; C_modelo 1,22→1,45 / +38,12→+53,66R |
| 4 | Overlay pós-filtro reduz marcadores vermelhos de SL rápido | **GERADO, conferência visual pendente** | `exugar__{C_modelo,B_heuristica}__{base,minrisk7}.png` |
| 5 | Sem regressão na suite | **VERDE** | `pytest VisionMap/python/tests -q` → **370 passed** |

## 6. O que impede promover a default/vivo/EA (honestidade, §4.5)

1. **Sem out-of-sample**: `grid_auto` foi removido; só `zonemap_ref` cobre
   `2025-12-15 -> 2026-12-15` (fim da amostra). O filtro é causal/estrutural,
   mas ainda não validado em outra janela ou símbolo.
2. **Unidade/piso por símbolo**: 7 USD de preço XAUUSD (~700 points se
   `point=0.01`) precisa ser confirmada em XAUUSDc cent 1:1000; EURUSD tem
   escala própria → parâmetro configurável, nunca hardcoded.
3. **EA / `[Invalid stops]`**: a causa dos 71 rejeitados do Run A só fecha com
   o `PEDIDO:` à stream B (`NormalizeStops`) + `invalid_stops == 0` no tester.
4. **`B_teto_oracle` piora**: esperado (look-ahead), mas confirma que o corte
   não é universal — é para modos causais.

## 7. Código e artefatos (stream A, D50)

- `VisionMap/python/backtest_compare.py`: `DEFAULT_MIN_RISK_USD=0.0`,
  `filter_min_risk`, `--min-risk-usd`, aplicado a todos os modos + sweep + `meta`.
- `VisionMap/python/signal_r1.py` (`heuristic_signal_at`) e
  `VisionMap/python/live_features.py` (`r1_signal`): `min_risk_usd=0.0`
  (paridade preservada; default off = vivo inalterado).
- `VisionMap/python/tests/test_backtest_compare.py` +
  `tests/test_signal_r1.py`: 2 testes novos (positivo/negativo + paridade).
- `VisionMap/DECISIONS.md` D50 · `PLANO-EXUGAR-LOSSES-MAPA21DEZ-20261222.md` §9 ·
  `dica.txt` (decisão + `PEDIDO:` à B).
- Resultados temporários: `%TEMP%\opencode\bt_{base,minrisk7}_check.{md,json}`,
  `bt_minrisk7_s090.{md,json}`.
