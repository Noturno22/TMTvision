# GANN MAP — plano "profissional" (continuar de onde parou)

> Pedido: "GANN MAP — precisamos deixar isso realmente profissional".
> Escopo escolhido: **motor/estratégia (rework completo)** + **qualidade de código** +
> **Dashboard/UX (sem falha)** + **testar entradas e saídas**.
> Validação: **pytest (PythonAI) + compilação MQL5 (MetaEditor) + build do Dashboard**.

## Progresso (parado em 2026-12-15)

- [x] Plano pesquisado e salvo (este arquivo)
- [x] **Fase 1 (parcial)**: `strategies/gann/map.py::update()` ganhou o parâmetro opcional
       `atr15` (ATR causal pré-computado p/ walk-forward sem O(n²)). Só essa edição foi aplicada.
- [ ] **Fase 1 (resto) — PRÓXIMO PASSO**: rework de `strategies/gann/engine.py`
- [ ] Fase 1: `backtesting/backtester.py` → `trail_callback` opcional
- [ ] Fase 1: `tests/test_gann_engine.py` + estender `test_gann_map.py`
- [ ] Fase 2: `run_gann_validation.py`
- [ ] Fase 3: espelho MQL5
- [ ] Fase 4: status JSON + Dashboard
- [ ] Fase 5: validação final
- Git: nada commitado (branch `feature/boom-strategy`, alterações não staged como antes).


## Contexto (estado atual, pesquisa feita em 2026-12-15)

- Espelho Python↔MQL5 já existe:
  - `PythonAI/strategies/gann/{map,engine}.py`
  - `MQL5/Indicators/GannMap.mqh` + `MQL5/Engines/GannStrategyEngine.mqh`
  - Lógica atual: reação (piercing + fecho de volta) numa linha do mapa; SL = linha ± 0.5 ATR;
    TP = primeira linha além de minRR (1.5). Confluência vira `confidence = 3 + min(2, conf)`.
- Falta no motor: filtro de tendência H1, filtro de sessão, filtro de volume, quality score
  (gate `min_quality`), cap de SL em ATR, uso dos estados `TouchState` (REJECT/BREAK nunca usados).
- Não existe validação walk-forward do GANN (só unitário `PythonAI/tests/test_gann_map.py`).
- Dashboard: card GANN existe (`Dashboard/src/screens/StrategyScreen.tsx:15`) mas **sem painel do
  mapa** e **nenhum parâmetro GANN editável** em runtime (fora de `RuntimeParams`/`PARAM_KEYS`/
  `ParamsScreen`).
- Status JSON (`BuildStatusJson`, `MQL5/Quan5.mq5:510`) **não exporta** estado do mapa.
- Referência visual do mapa desenhado à mão: `magic/mapa até 21 dez.png`.
- Baseline de compilação: `Result: 0 errors, 16 warnings` (warnings pré-existentes em `UI\InfoPanel.mqh`).
- Compilador: `C:\Program Files\MetaTrader 5 EXNESS\MetaEditor64.exe`
  - `& "C:\Program Files\MetaTrader 5 EXNESS\MetaEditor64.exe" /compile:"MQL5\Quan5.mq5" /log:"quan5_compile.log"`
  - MetaEditor pode retornar `EXIT:1` mesmo com 0 errors — conferir o tail do log.
- Testes: cwd = `PythonAI`, `PythonAI\.venv\Scripts\python.exe -m pytest` (`pytest.ini`: testpaths=tests, pythonpath=.).
- Dataset real: `dataset/XAUUSD_{M5,M15,H1}.csv` (M15 ~2 MB).

## Fase 1 — Motor Python (fonte da verdade testável)

Arquivo: `PythonAI/strategies/gann/engine.py` (espelho depois no MQL5).

Rework de `evaluate()` mantendo o contrato sem look-ahead (`gmap.last_pos == i`):

1. **Filtro H1** (param `use_h1_bias=True`): espelho de `aurum/bias.py` — SMA20/50 + dead-zone
   0.10×ATR; long exige `bull`, short exige `bear`.
2. **Filtro de sessão** (param `sessions`, padrão None = off, estilo AURUM `_in_session`).
3. **Filtro de volume**: volume da barra vs mediana dos últimos 20 (razão ≥ 0.7, param).
4. **Quality score 0..6** → novo campo `GannSignal.quality`:
   - força do wick de rejeição + posição do fecho no range da barra;
   - confluência de linhas; RR realizado; alinhamento H1.
   - gate `min_quality` (default 3) recusa setup fraco.
5. **Cap de SL**: risco máximo `max_sl_atr × ATR15` (default 1.5) — recusa se exceder.
6. **Estados**: `touch_state` APPROACH/TOUCH entram no score (TOUCH = +1; APPROACH sem reação = sem sinal).
7. **Novo `run_gann(m15, ...)`** (padrão `run_aurum`/`run_boom`): itera barras M15, reancora o mapa
   só com dados ≤ i — **ATR pré-computado causal** (ewm de mão única: calcular uma vez e fatiar,
   evita O(n²)) — avalia e gera trades `entry_time/direction/entry/sl/tp/rr` para `run_backtest`.

Arquivo: `PythonAI/backtesting/backtester.py`:
- Adicionar callback opcional `trail_callback(open_pos, row) -> new_sl | None`
  (default `None` = comportamento atual, **zero regressão**). Usado na validação GANN para
  trailing por linha do mapa (SL arrasta para a linha atrás do preço, só acima do SL atual e do BE).

## Fase 2 — Validação de entradas e saídas (walk-forward)

Novo `PythonAI/run_gann_validation.py` (espelho de `run_validation.py` / `run_boom_validation.py`):

- Chunks OOS 60d / warmup 30d (`oos_chunks`), backtest M5 com custos + BE opcional + trailing por linha.
- Métricas globais e por chunk (PF, Sharpe, win rate, DD) + **decomposição de saídas**:
  SL hit vs TP hit vs BE, por tipo de linha (H vs diagonal), por sessão.
- Critérios de aprovação iguais aos existentes: **PF > 1.3 e Sharpe > 1.2**.
- Relatório: `Backtests/Reports/gann-validation.md`.
- Grid rápido (`--min-quality`, `--min-rr`, `--no-h1`, `--sessions`) para achar config vencedora.
- Sem dataset real → marcar **PENDENTE-DADOS** (regra existida: nunca inventar resultado).

## Fase 3 — Espelho MQL5

1. `MQL5/Engines/GannStrategyEngine.mqh`: mesmos gates — H1 bias via `GetRates(PERIOD_H1)`
   (SMA20/50 + dead-zone), sessão por janela de horas, volume tick vs mediana, quality score,
   `min_quality`, cap ATR de SL. `LastReason()` detalhando gate que passou/recusou.
2. `MQL5/Config/RobotConfig.mqh` — inputs novos: `InpGannMinQuality`, `InpGannUseH1Bias`,
   `InpGannSessionStart/End`, `InpGannVolMinRatio`, `InpGannMaxSlAtr`
   (+ saneamento no bloco existente, linhas ~512–542).
3. **Runtime params GANN — checklist (5 lugares, padrão BOOM):**
   - `MQL5/Control/ControlChannel.mqh`: campos em `RuntimeParams` + `MergeParam` + `paramKeys[]`
   - `MQL5/Quan5.mq5`: default no init + `paramsJson` + `ApplyRuntimeConfig` → `g_gann.SetParameters(...)`
   - `PythonAI/api/schemas.py::ParamsModel`
   - `Dashboard/src/lib/types.ts::PARAM_KEYS`
   - `Dashboard/src/screens/ParamsScreen.tsx` grupo **GANN**
     (`gannMinRR`, `gannSlAtrMult`, `gannTouchTolAtr`, `gannMinQuality`)
   - **Armadilha clássica: esquecer o `paramsJson` → dashboard envia, EA ignora.**
4. `MQL5/Engines/TradeEngine.mqh` — gestão dedicada p/ `GANN_MAGIC`: após breakeven, trailing
   **por linha do mapa** (`m_gannMap.NearestLine` atrás do preço) em vez de trailing ATR;
   passo mínimo para não churn de modify.
5. `MQL5/Indicators/GannMap.mqh` — accessors p/ status: `LastClose()`, `ExportLevels(double&)`,
   manter espelho com `map.py`.

## Fase 4 — Dashboard/UX (sem falha)

1. Status JSON (`BuildStatusJson` em `MQL5/Quan5.mq5`): objeto `"gann"`:
   `{valid, top, bot, price, step, atr, levels:[...], nearestUp, nearestDown, touch, confluence, updated}`
   — só preenchido se `g_gannMap != NULL && Valid()`.
2. `Dashboard/src/lib/types.ts`: `GannStatus` + `ea.gann?` (**opcional** — payload antigo sem a
   chave não quebra).
3. Novo `Dashboard/src/components/GannPanel.tsx`: SVG defensivo — grade horizontal com níveis
   rotulados à direita (estilo `magic/mapa até 21 dez.png`), marcador do preço atual, nível
   acima/abaixo destacados, badges de touch/confluência.
   **Guardas**: `gann` ausente/inválido/`levels` vazio → `Empty` (nunca crash, nunca NaN no SVG).
4. `StrategyScreen.tsx`: renderizar `<GannPanel />` abaixo do grid.
5. `ParamsScreen.tsx`: grupo GANN (item 3 da Fase 3).

## Fase 5 — Validação da entrega

| Check | Comando | Aceite |
|---|---|---|
| Testes Python | cwd `PythonAI`: `.venv\Scripts\python.exe -m pytest` | verde, inclui testes novos |
| Testes novos | `tests/test_gann_engine.py`: gates (H1/sessão/volume), quality score, cap SL, sem look-ahead, `run_gann` gera trades, trailing callback; estender `test_gann_map.py` p/ accessors | — |
| Compilação MQL5 | MetaEditor CLI (comando acima) | `0 errors` (16 warnings baseline ok) |
| Dashboard | cwd `Dashboard`: `npm run build` + `npm run lint` | limpo |
| Validação GANN | `run_gann_validation.py` | relatório gerado; veredito honesto |

## Ordem de execução

1. Motor Python (engine + `run_gann` + backtester callback) → testes novos verdes
2. `run_gann_validation.py` → relatório (ajustar defaults se veredito rejeitar)
3. MQL5 (engine + inputs + runtime params + TradeEngine + accessors) → compila 0 errors
4. Status JSON + Dashboard (types, GannPanel, ParamsScreen) → build limpo
5. Docs: seção GANN em `PythonAI/README.md` + nota no status handoff

## Riscos / decisões

- **Re-ancoragem por barra**: ATR causal pré-computado + fatiamento mantém o contrato
  `last_pos == i` sem O(n²).
- **Paridade**: Python é a fonte testável; MQL5 espelha fórmula por fórmula (padrão BOOM).
- Se a validação rejeitar (PF ≤ 1.3), usar o relatório para tuning (`--grid`) — **não** mudar
  o critério de aprovação.
