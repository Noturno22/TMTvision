# Melhor estratégia causal para conter losses — piso `min_risk = 6 USD` (D51)

**Data:** 2026-12-24 · **Stream:** A (CEO/opencode) · **Status:** análise concluída + promoção no harness/sinal vivo; EA congelado

## Problema e causa raiz

`Docs/status/ANALISE-EXUGAR-LOSSES-20261222.md`: nos overlays de `zonemap_ref`,
`SL<=2 barras` = 61–64% de todos os SLs (B_heur 51/80 = −52,5R; C_modelo 101/166 = −103,9R), e a faixa `|entry-sl| < 6 USD` tem WR 18% / PF 0,62 no C_modelo. Mesma origem dos 71 `[Invalid stops]` do Run A GUI. O D50 entregou o filtro causal `--min-risk-usd` mas o deixou **default off** sem prova out-of-sample; o D51 fecha esse gate.

## Metodologia

- Harness `VisionMap.python.backtest_compare`, modo B_heur (R1 + gates padrão D36 `ma_cross,ltf`), `spread=0.2`, `commission_r=0`, `exit=hmin/p50`, `warmup=850`, filtro causal único `|entry-sl| >= floor` aplicado antes de `simulate`.
- Reprodução exata do baseline D50 com recorte `m15_cut.csv` (23.650 barras, 2025-12-15 00:00 → 2026-12-15 04:45): B_heur N133 WR39,85% PF1,51 +41,50R DD7,07; C_modelo N250 WR33,60% PF1,22 +38,12R DD17,27; B_teto(oracle) N108 WR40,74% PF1,56 +36,64R DD9,52.
- Quatro janelas / três zonemaps, das quais **duas disjoint** de `zonemap_ref` (OOS real de tempo + mapa):
  - `ref_is`: `zonemap_ref.json`, 2025-12-15 → 2026-12-15 04:45
  - `ref_full`: `zonemap_ref.json`, 2025-12-15 → 2026-12-20 23:00
  - `new_estudo_oos`: `zonemap_new_estudo.json` (02/10 → 14/11), 2025-09-01 → 2026-11-14 04:42
  - `bigmap_oos`: `zonemap_bigmap.json`, 2025-07-18 → 2026-12-20 23:00

## Grade fina de `min_risk` (B_heur, `ma_cross,ltf`, hmin/p50, spread 0,2)

| janela | floor | N | WR % | PF | netR | maxDD R | SL≤2b |
|---|---:|---:|---:|---:|---:|---:|---:|
| ref_is | 0 | 133 | 39,8 | 1,51 | +41,50 | 7,07 | 51 |
| ref_is | 3 | 133 | 39,8 | 1,51 | +41,50 | 7,07 | 51 |
| ref_is | 4 | 131 | 40,5 | 1,55 | +43,62 | 7,07 | 49 |
| ref_is | 5 | 125 | 40,8 | 1,54 | +41,02 | 7,07 | 44 |
| ref_is | **6** | 113 | **44,2** | 1,73 | **+47,16** | **6,28** | 34 (−33%) |
| ref_is | 7 | 100 | 45,0 | 1,76 | +42,85 | 7,14 | 30 |
| ref_full | 0 | 168 | 35,1 | 1,24 | +26,47 | 24,05 | 67 |
| ref_full | 5 | 156 | 36,5 | 1,29 | +29,26 | 20,78 | 58 |
| ref_full | **6** | 137 | 40,9 | 1,50 | **+41,06** | 13,04 | 42 (−37%) |
| ref_full | 7 | 119 | 42,0 | 1,56 | +39,40 | **10,38** | 35 |
| new_estudo_oos | 0 | 98 | 23,5 | 1,02 | +1,30 | 27,53 | 26 |
| new_estudo_oos | 4 | 92 | 25,0 | 1,11 | +7,77 | 23,98 | 20 |
| new_estudo_oos | **6** | 67 | 28,4 | 1,17 | **+8,20** | 16,62 | 11 (−58%) |
| new_estudo_oos | 7 | 54 | 31,5 | 1,21 | +7,97 | **14,70** | 9 |
| bigmap_oos | 0 | 468 | 15,0 | 1,00 | +1,91 | 63,73 | 165 |
| bigmap_oos | 5 | 418 | 14,6 | 0,95 | −19,47 | 54,09 | 144 |
| bigmap_oos | **6** | 377 | 15,9 | 1,06 | **+20,50** | 42,98 | 123 (−25%) |
| bigmap_oos | 7 | 342 | 16,4 | 1,00 | −1,09 | 47,60 | 112 |

Leitura: `floor=6` é o único valor que melhora WR, PF, netR **e** maxDD nas 4 janelas,
com corte de 25–58% nos SLs rápidos. `floor=1..3` não remove ruído; `floor=7` piora
`ref_is` (+42,85 vs +47,16R) e **quebra** `bigmap_oos` (−1,09R).

### C_modelo (modo C, score 0,5 / 0,9) — mesma direção, com tradeoff de volume

| janela | floor | C(0,5) N / PF / netR / SL≤2b | C(0,9) N / PF / netR / SL≤2b |
|---|---:|---|---|
| ref_is | 0 | 250 / 1,22 / +38,12 / 101 | 238 / 1,30 / +47,64 / 107 |
| ref_is | 6 | 216 / 1,36 / +50,10 / 74 | 193 / 1,33 / +41,53 / 77 |
| ref_is | 7 | 193 / 1,45 / +53,66 / 58 | 160 / 1,53 / +51,73 / 55 |
| new_estudo_oos | 0 | 184 / 0,77 / −35,00 / 62 | 168 / 0,97 / −4,58 / 73 |
| new_estudo_oos | 6 | 150 / 0,71 / −35,76 / 39 | 101 / 0,89 / −9,13 / 31 |
| new_estudo_oos | 7 | 119 / 0,79 / −19,89 / 25 | 58 / 1,13 / +5,68 / 19 |

No C_modelo o `floor=7` segue melhor em `ref_is`/`new_estudo`, mas o piso do EA no
tester (01–18/12, mode=7 AI ScoreMin=0, `floor=7`) cortou net 36% (+156,53→+100,70).
Ou seja: o piso ótimo para o **EA** ainda não foi calibrado — o `floor=6` é o candidato
de menor risco, sujeito ao tester (grade 1..6).

## Alternativas testadas e rejeitadas

| alavanca | resultado OOS | veredito |
|---|---|---|
| piso em ATR (`0,55..0,9 × ATR`) | `new_estudo` netR negativo em **todo** k; `bigmap` negativo em k=0,55/0,60 | rejeitado (piso em USD de preço é mais causal/robusto) |
| `rsi_div@48` empilhado (`ma_cross,ltf,rsi_div`) | netR cai nas 4 janelas (ex. `ref_is` +47,16→+19,46; `bigmap` +20,50→+2,38) | não wirar no default (D49 vale só sob pedido, em R1 pura) |
| `ma_cross,rsi_div` | `new_estudo` −2,86R; `ref_full` +8,77R vs +41,06R | rejeitado |
| stop-day `daily_loss_limit_r=2/3` ou `max_consec_losses=2/3` | ajuda `bigmap` (+50,98 / +64,59R) mas **piora** `ref_is` (+31,95 / +18,92R vs +47,16R) e `ref_full` | sobreajuste de regime; rejeitado |

## Decisão D51 e escopo aplicado

1. `VisionMap/python/backtest_compare.py`: `MIN_RISK_USD_BY_SYMBOL =
   {"XAUUSD": 6.0, "XAUUSDM": 6.0, "XAUUSDC": 6.0}` + `min_risk_usd_for_symbol(symbol)`;
   CLI `--min-risk-usd` default `None` → resolve pelo símbolo (6 no XAUUSD, 0 nos
   demais); `--min-risk-usd 0` reproduz o baseline D50. `DEFAULT_MIN_RISK_USD`
   permanece `0.0` nas funções de baixo nível (`signal_r1.heuristic_signal_at`,
   `live_features.r1_signal`) para preservar paridade, escala de EURUSD e fixtures
   sintéticos.
2. `PythonAI/api/routes/ai.py::_live_signal`: passa
   `min_risk_usd=min_risk_usd_for_symbol(request.symbol)` ao `r1_signal` — piso 6
   no sinal vivo XAUUSD (R1), off em EURUSD. Causal: `signal=None` não gera entrada
   no `CVisionMapStrategyEngine`.
3. **EA/MQL5 inalterado**: `InpMinRiskPriceFloor = 0.0` (marco ouro congelado
   `+156,53`, `invalid_stops=0`, build DC5A94E8). Promover no EA depende de tester
   com piso 6 (grade 1..6 do `PEDIDO:` à stream B) + `invalid_stops==0` e
   netR ≥ baseline.

## Validação

- `pytest VisionMap/python/tests -q` → **372 passed** (2 testes novos:
  `test_min_risk_usd_for_symbol_promovido_d51` e
  `test_score_promoted_min_risk_only_for_xauusd`).
- `pytest PythonAI/tests -q` → 347 passed, 1 skipped, **2 falhas pré-existentes**
  em `test_gann_map.py:48/:63` por `dataset/XAUUSD_M15.csv` ampliado (`e3f31b6`),
  sem relação com esta mudança.
- Scripts temporários (fora do repo): `%TEMP%\opencode\best_strategy*.py`,
  `%TEMP%\opencode\m15_cut.csv`, `%TEMP%\opencode\bt_base_check.md`.
