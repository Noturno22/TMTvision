# PLANO — Exugar losses + corrigir `[Invalid stops]` (mapa até 21 dez) — 2026-12-22

> Stream A (CEO). Status: **PROPOSTA (sem mudança de código/estratégia aplicada)**.
> Regra §4.1: decisão do usuário antes de wiring em `VisionMap/**` ou `MQL5/**`.
> Evidência detalhada: `Docs/status/ANALISE-EXUGAR-LOSSES-20261222.md`.
> Handoff A/B: `Docs/status/HANDOFF-TESTES-AB-20261221.md`.

## 1. Problema (o que o usuário viu)

- Overlays `VisionMap/output/overlays/bt_overlay__{C_modelo,B_heuristica,B_teto_oracle}.png`
  **já estão desenhados sobre `magic/mapa até 21 dez.png`** (triângulo=entrada,
  linha=saída, verde=win, vermelho=loss, cheio=diagonal, vazio=horizontal) —
  mas mostram **muitos losses**.
- Run A (tester MT5, GUI, XAUUSDc M15 01-18/12, dep 1000 lev 1:1000, mode=7
  AI=true ScoreMin=0.0): **75 trades, WR 58.7%, PF 1.49, net +102.78, maxDD 37.67,
  71 `[Invalid stops]`** (ordens rejeitadas pelo broker).
- Run B (headless, mode=2 AI=false, mesmos 160 inputs): 20 trades, WR 65%,
  PF 2.39, net +40.40, maxDD 11.93, **0** `[Invalid stops]`.
- Os PNGs `VisionMap/output/test_runs/run{A,B}_*.png` são **curva de equity**
  (log do tester), não overlay no mapa — por isso não servem para ver entrada/saída no mapa.

## 2. Causa raiz (confirmada no backtest reproduzido)

Baseline reproduzido exato (`backtest_compare`, `bt_overlay.json`, spread 0.2,
`hmin/p50`, gates `ma_cross,ltf`, source all, m15 cortado em 2026-12-15 04:45):

| Modo | N | WR | PF | netR | SL | SL<=2 barras |
|---|---:|---:|---:|---:|---:|---:|
| B_teto_oracle | 108 | 40.7% | 1.56 | +36.64 | 64 | 23 (36%) |
| B_heuristica | 133 | 39.8% | 1.51 | +41.50 | 80 | 51 (64%) |
| C_modelo | 250 | 33.6% | 1.22 | +38.12 | 166 | 101 (61%) |

- **SL colado na entrada**: `SL<=2 barras` (<=30 min) = 61–64% de TODOS os SLs
  e concentra o prejuízo (C_modelo −103.9R; B_heur −52.5R).
- Risco `|entry-sl| < 6 USD` (pior quintil, C_modelo): n=50, WR 18.0%, PF 0.62,
  net −16.0R. Faixa boa `7.4–9.4 USD`: WR 52%, PF 2.64, net +40.3R.
- Isso explica também os **71 `[Invalid stops]`**: SL a poucos pontos da entrada
  no XAUUSDc (conta cent) viola stop level/freeze do broker (ou fica no ruído).
  `NormalizeStops` existe (`MQL5/Engines/TradeEngine.mqh:74-132`, chamado em
  `Quan5.mq5:1296` e antes do send), mas **não impõe piso mínimo de risco** —
  só afasta SL/TP do mínimo do broker; um SL "válido" mas minúsculo (ruído)
  passa e morre em 1-2 barras.

Hipóteses a confirmar no log do Run A (stream B / dono MQL5):
1. SL calculado muito pequeno (zona muito perto do preço) → rejeitado como invalid stops.
2. `SYMBOL_TRADE_STOPS_LEVEL`/`FREEZE_LEVEL` reportado como 0 no symbol info → `NormalizeStops` retorna sem ajustar.
3. SL normalizado fica do lado errado / preço moveu entre normalize e send.
4. Diferença A vs B: mode=7 gera entradas com SL mais apertado que mode=2.

## 3. O que NÃO é a causa (testado, rejeitado)

- hora 06–07: -15.6R no C_modelo mas +3.9R no B_heur (inconsistente/overfit).
- quinta-feira: -24.4R só no C_modelo (regime de 1 ano, frágil).
- zona D vs H: D ruim no C_modelo (-0.8R) mas boa no B_heur (+17.6R).
- `--model-reaction`: piora C_modelo (38.1 -> 19.95R).
- score>=0.9 sozinho: melhora (38.1 -> 47.6R PF 1.30) mas mantém 107 SL<=2b.

## 4. Solução proposta (camadas, da mais segura à estrutural)

### Camada 1 — Piso mínimo de risco no SINAL (corta o ruído)  **[recomendada primeiro]**
Regra causal (conhecida na entrada): rejeitar sinal quando `|entry - sl| < MIN_RISK_USD`.

Backtest (mesmos params do baseline):

| Modo | Config | N | WR | PF | netR | SL<=2b |
|---|---|---:|---:|---:|---:|---:|
| B_heuristica | base | 133 | 39.8% | 1.51 | +41.50 | 51 |
| B_heuristica | **min_risk>=7** | 100 | **45.0%** | **1.76** | **+42.78** | 30 |
| C_modelo (score0.9) | base | 238 | 34.0% | 1.30 | +47.64 | 107 |
| C_modelo (score0.9) | **min_risk>=7** | 160 | **40.0%** | **1.53** | **+51.72** | 55 |
| C_modelo (score0.5) | base | 250 | 33.6% | 1.22 | +38.12 | 101 |
| C_modelo (score0.5) | min_risk>=7 | ~193 | ~36.3% | ~1.33 | ~+41.5 | ~77 |

- Implementação (stream A, VisionMap): parâmetro `--min-risk-usd` (default 0 =
  comportamento atual) em `backtest_compare.py` + filtro equivalente em
  `signal_r1.py`/caminho de sinal vivo (`heuristic_signal_at`/C_modelo) —
  **só com decisão do usuário**.
- Valor inicial proposto: **7 USD** (XAUUSD). Revalidar por símbolo/escala
  (conta cent: 7 USD de preço = $7 move no XAUUSD; confirmar unidade no broker).

### Camada 2 — Piso no EA / NormalizeStops (elimina `[Invalid stops]`)  **[PEDIDO stream B/MQL5]**
- Em `MQL5/Engines/TradeEngine.mqh::NormalizeStops` (dono B): além do
  stop/freeze level, impor `minRiskPrice = max(brokerMinDist, MIN_RISK_POINTS*point, k*ATR?)`.
  Se o SL resultante inverter a direção/ficar absurdo, **rejeitar o sinal**
  (não enviar ordem) e logar motivo explícito.
- Logar no `[Invalid stops]`: symbol, bid/ask, sl/tp pedido, sl/tp normalizado,
  stops_level, freeze_level, point, digits, spread — para fechar a hipótese.
- Confirmar se `NormalizeStops` está sendo chamado no caminho exato que gerou os 71
  (Run A mode=7). O PEDIDO já está em `dica.txt` (2026-12-21).

### Camada 3 — Confirmação/qualidade (só após 1+2 medidas)
- Re-rodar A/B no tester (mesma janela/dep/lev) e exigir `invalid_stops == 0`.
- Comparar PF/netR/DD com e sem `min_risk`.
- Só então avaliar score threshold (0.9 já ajuda) e gates — sem empilhar filtros cegos.

## 5. Critérios de aceite (objetivo, "resolve isso")

1. `invalid_stops == 0` no Run A repetido (mesma config, XAUUSDc M15 01-18/12).
2. `SL<=2 barras` cai >= 40% vs baseline nos modos causais (medido no harness).
3. PF/netR do B_heuristica e do C_modelo **não pioram** vs baseline com o filtro
   (baseline: B_heur 1.51/+41.5R, C_modelo 1.22/+38.1R).
4. Overlay no `mapa até 21 dez.png` regenerado pós-filtro mostra redução visível
   de marcadores vermelhos de SL rápido (comparar `exugar__*__base.png` vs
   `exugar__*__minrisk7.png`).
5. Sem regressão na suite: `.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q`.

## 6. Validação (como medir, reprodutível)

```powershell
# 1) baseline (já reproduzido)
.\PythonAI\.venv\Scripts\python.exe -m VisionMap.python.backtest_compare `
  --m15 C:\Users\Noturno\AppData\Local\Temp\opencode\m15_cut.csv `
  --since 2025-12-15 --spread 0.2 --source all --exit hmin --exit-variant p50 `
  --sweep " " --no-overlay --report C:\Users\Noturno\AppData\Local\Temp\opencode\bt_base.md

# 2) overlay visual (já gerado)
#   VisionMap/output/overlays/exugar__C_modelo__base.png
#   VisionMap/output/overlays/exugar__C_modelo__minrisk7.png
#   VisionMap/output/overlays/exugar__B_heuristica__base.png
#   VisionMap/output/overlays/exugar__B_heuristica__minrisk7.png

# 3) suite
.\PythonAI\.venv\Scripts\python.exe -m pytest VisionMap/python/tests -q
```

## 7. Artefatos gerados (não commitados)

- `Docs/status/ANALISE-EXUGAR-LOSSES-20261222.md` (evidência numérica)
- `Docs/status/RESULTADO-EXUGAR-LOSSES-MINRISK7-20261222.md` (efeito detalhado base vs filtrado, leitura do sinal de −41% = queda de SLs rápidos, não de retorno)
- `Docs/status/PLANO-EXUGAR-LOSSES-MAPA21DEZ-20261222.md` (este plano)
- `VisionMap/output/overlays/exugar__{C_modelo,B_heuristica}__{base,minrisk7}.png`
- scripts temp: `%TEMP%\opencode\exugar.py`, `exugar_robust.py`, `exugar_robust_all.py`

## 8. Riscos / honestidade

- **Sem prova out-of-sample** para o corte: `grid_auto` removido; só `zonemap_ref`
  (2025-12-15 -> 2026-12-15) cobre o fim da amostra. O filtro é causal/estrutural
  (remove SL no ruído), não otimizado por PnL, mas precisa de validação em outra janela/símbolo.
- **B_teto_oracle piora** com o filtro (36.6 -> 24.9R) — o oracle explora SLs
  curtos "certos"; filtro é para modos causais, não para o teto.
- **Unidade do piso** (7 USD preço XAUUSD) deve ser confirmada para XAUUSDc/cent
  e para outros símbolos (EURUSD tem escala diferente) — por isso o parâmetro deve
  ser configurável, não hardcoded.
- Mudar `MQL5/**` é **stream B** (PEDIDO; Fortuna tem permissão mas decisão/coordenação aqui é do dono+usuário).

## 9. Decisão (2026-12-22, CEO / stream A) — APROVADO camadas 1+2, default OFF

Decisão de produto registrada também em `VisionMap/DECISIONS.md` (D50) e
`dica.txt`. Nada de default/vivo/EA alterado, nada commitado.

1. **SIM** — `--min-risk-usd` (default 0/off) implementado no harness VisionMap
   (stream A): `DEFAULT_MIN_RISK_USD`, `filter_min_risk` aplicado a todos os
   modos + sweep + `meta`, e parâmetro equivalente (default 0) em
   `signal_r1.heuristic_signal_at` e `live_features.r1_signal` (paridade
   preservada). 2 testes novos (positivo/negativo + paridade), suíte VisionMap
   **370 passed**. Reprodução real (`m15_cut.csv`, spread 0.2, hmin/p50, gates
   `ma_cross,ltf`): default 0 = baseline exato; `--min-risk-usd 7` →
   B_heur 133→100 / WR 45,0% / PF 1.51→1.76 / +41,50→+42,85R;
   C_modelo(0.5) 250→193 / PF 1.22→1.45 / +38,12→+53,66R;
   B_teto(oracle) 108→97 / PF 1.56→1.42 / +36,64→+24,87R (piora esperada do
   teto, não é modo causal).
2. **SIM** — `PEDIDO:` registrado/em reforço em `dica.txt` à stream B/MQL5:
   piso de risco configurável em `NormalizeStops` + rejeição explícita de sinal
   se SL inverter + log detalhado do `[Invalid stops]` + confirmação do caminho
   dos 71 do Run A (mode=7). Critério: `invalid_stops == 0` e PF/netR sem
   piora no tester; sem mudança de default do EA antes da validação.
3. **Referência:** XAUUSDc (conta cent), dep 1000, lev 1:1000, Run A GUI —
   piso inicial **7 USD de preço XAUUSD** (~700 points se `point=0.01`, a
   confirmar no broker). Parâmetro configurável por símbolo/conta (EURUSD tem
   escala própria); sem OOS, não promover a default/vivo/EA antes de validação
   em outra janela/símbolo (§8).
