# R6 — Data Capture & Instrumentation (próxima missão)

**Data:** 2026-12-18  
**Autor:** Stream A (CEO / opencode)  
**Status:** PROPOSTA (spec de instrumentação; **nenhuma mudança operacional/código aplicada**)  
**Depende de:** `Docs/research/R6-CONTEXT-ENRICHMENT-VALIDATION.md`  
**Objetivo:** preparar a recolha dos dados que faltam para validar R6/R7+ com evidência causal (sem lookahead), sem alterar decisão operacional.

## 0) Guardrails

- Não alterar gates, thresholds, zonemap, modelo, Risk Engine, sizing ou fluxo de execução.
- Instrumentação = observabilidade/auditoria; decisão de trading permanece igual.
- MQL5 está pausado (AGENTS §1.1): mudanças em `MQL5/**` só por PEDIDO/designação do dono B; este doc define o contrato.
- Campos não disponíveis não são inferidos (spread/MAE/MFE/slippage = `null` + reason).

## 1) Lacunas confirmadas (R6)

| Lacuna | Impacto | Estado atual |
|---|---|---|
| Spread por operação | custo real desconhecido (audit: C/E) | não capturado no HTML/log |
| MAE/MFE | qualidade de entrada/saída/stop desconhecida | não capturado |
| Slippage (pedido vs executado) | custo/qualidade de execução desconhecido | não capturado |
| Contexto H1/M15/M5 no momento da decisão | hipóteses H1/BOS/CHoCH não testáveis (join 6/249) | parcial |
| Proveniência/associação decisão↔sinal↔execução | impossível auditar cadeia causal | parcial (zone_decisions_tester sem join robusto) |

## 2) Contrato de captura (por operação fechada)

Chave de correlação: `run_id + position_id` (fallback: `ticket`; fallback final: `symbol+magic+entry_time_server+entry_price+volume` com hash).

### 2.1 Identidade/tempo
- `run_id` (string; ex.: `R7_20261220_xauusdc_m15`), `build_id`/EA version, `symbol`, `tf_signal`, `magic`, `strategy_mode`.
- `position_id`, `order_request_id`, `deal_entry_id`, `deal_exit_id`.
- `decision_time_utc`, `entry_time_server`, `exit_time_server`, `duration_sec`.

### 2.2 Decisão/sinal (momento da decisão)
- `decision_id` (UUID/idempotency), `signal_id`, `bar_time_m15`, `bar_time_h1`, `bar_time_m5` (todas as barras FECHADAS usadas; regra = última barra com open < decision_time/bar_time).
- `side_requested` (buy/sell/none), `side_filled`.
- `zone_id`, `zone_kind`, `zone_price`, `source`.
- `model_version`, `model_pin`, `features_hash`, `score_setup/p_reject`, `action`, `approve`.
- `gates_active[]`, `gates_pass{}` (bool por gate), `gate_reason`.
- `reason_codes[]` (pilar/clock/bias/structure/confirmation/risk/data).
- `latency_ms_score`, `latency_ms_decision`.

### 2.3 Contexto de mercado (snapshot causal)
- `bid`, `ask`, `spread_points`, `spread_price` no request; idem no fill.
- `atr14_m15`, `atr14_h1`, `bar_range_atr_m15`, `vol_ratio_m15`.
- `h1_bias`, `ema9_21_state`, `ret_m15_4/12/48`, `regime_m15` (derivado offline; armazenar inputs).
- `dist_atr`, `dist_step`, `confluence_count`, `nearest_line_dist`, `diagonal_nearby`, `angle_ratio`.
- `swing_high_dist`, `swing_low_dist`, `in_range`.

### 2.4 Execução/custos
- `entry_price_requested`, `entry_price_filled`, `exit_price`, `sl_requested`, `tp_requested`, `sl_filled`, `tp_filled`.
- `slippage_entry_points = (entry_filled-entry_requested)*sign*point_inv`; `slippage_exit_points`.
- `volume`, `commission`, `swap`, `profit_gross`, `profit_net`.
- `spread_cost_est = spread_points * tick_value_per_point * volume` (marcar `estimated`).

### 2.5 MAE/MFE (instrumentação)
- `mae_price`, `mfe_price`, `mae_r`, `mfe_r`, `mae_time`, `mfe_time`.
- `mae_mfe_method`: `tick` | `m1` | `m5_bar` | `unavailable`.
- Cálculo: amostrar enquanto posição aberta; normalizar por risco inicial `R = |entry - sl|`.
- Se indisponível: `null` + `mae_mfe_method=unavailable` (nunca inferir).

### 2.6 Saída/gestão
- `exit_reason`: `tp|sl|trailing_sl|time|manual|risk|broker|unknown`.
- `trailing_events_count`, `be_event` (bool), `sl_modifications[]` (time, old_sl, new_sl, reason).
- `hold_bars_m15`.

### 2.7 Proveniência
- `provenance=captured|reconstructed`, `dataset_version`, `zonemap_hash`, `spec_version`, `code_commit`.
- `context_complete` (bool), `missing_fields[]`.

## 3) Pontos de instrumentação (onde capturar)

| Camada | O que capturar | Dono/ação |
|---|---|---|
| MQL5 EA (TradeEngine/VisionMapStrategy/Risk) | decisão->ordem->deal; bid/ask/spread; requested/filled; SL/TP mods; MAE/MFE tracker; exit reason; IDs | **B (PEDIDO)**, MQL5 pausado — não editar agora |
| PythonAI `/ai/score` e `/ai/decision` | já loga decision/zone_decisions parcial; adicionar campos de correlação (`decision_id`, `run_id`, `bar_time_m5/h1`, `gates_pass`, `context_snapshot_hash`) | A (código futuro, com teste) |
| DB (`AIDecision`/novo `ExecutionFill`/`TradeRecord`) | persistir cadeia decisão-sinal-execução; idempotency unique | A/DBA (M2) |
| Artefato de run | `run_manifest.json` (run_id, symbol, tf, dates, EA build, zonemap hash, dataset version, commit, config hash) | A |
| Dataset | estender M15/H1/M5 até cobrir janela do run; validar M1-T2/T3/T4 | Fortuna/A |

## 4) Mapeamento para contratos existentes (delta mínimo)

- `VisionMap/python/schemas.py` `Decision/ZoneDecision`: já tem `features_hash`, `latency_ms`; falta `decision_id`, `run_id`, `bar_time_h1/m5`, `gates_pass`, `reason_codes`, `snapshot_ref`.
- `PythonAI/api/ai_contract.py` `AurumDecisionResponse`: já tem `idempotency_key`, `model_version`, `reason`; falta `decision_id` (=idempotency), `data_timestamps{m5,m15,h1}`, `pillar_status{}`, `context_complete/missing_fields`.
- `PythonAI/db/models.py` `AIDecision`: falta `decision_id` unique, `run_id`, `context_json`, `gates_json`, `data_timestamp_*`. `TradeRecord`: falta `run_id`, `position_id`, `spread_*`, `slippage_*`, `mae/mfe_*`, `exit_reason`, `provenance`.
- `VisionMap/python/artifacts/zone_decisions*.csv`: incluir `run_id,decision_id,bar_time_h1,bar_time_m5,gates,spread_points,context_complete`.

## 5) Critérios de aceite (instrumentação)

1. Para cada trade fechado: existe 1 registro com IDs de correlação preenchidos (`run_id+position_id`).
2. Cada trade tem `bar_time_m15/h1/m5` fechadas ou `context_missing` explícito.
3. Spread e slippage preenchidos ou `null+reason=unavailable` (nunca 0 inventado).
4. MAE/MFE preenchidos com método declarado, ou `unavailable`.
5. Join decisão↔execução determinístico (100% das entradas com decisão gerada).
6. `features_hash` reprodutível a partir do snapshot.
7. Validação: script de consistência acusa campos faltantes/duplicados/tempos fora de ordem.
8. Nenhuma mudança em comportamento de trading (diff funcional vazio fora de logging).

## 6) Plano de execução (fatiado)

| Fase | Entrega | Risco | Dependência |
|---|---|---|---|
| C0 | Spec (este doc) + schema CSV/JSON de log | baixo | nenhuma |
| C1 | Estender dataset XAUUSD M15/H1/M5 + validação M1 | baixo | export MT5 |
| C2 | Enriquecimento offline R6 (`trades_enriched.csv`) com campos reconstruíveis | baixo | C1 |
| C3 | Captura no PythonAI (decision_id/gates/bar_times/snapshot hash) + testes | médio | M2 parcial |
| C4 | Captura no MQL5 (spread/slippage/MAE-MFE/fill/mods) | médio (stream B) | PEDIDO + pausa levantada |
| C5 | Runner de auditoria de completude/correlação | baixo | C2/C3 |

## 7) Itens que exigem PEDIDO (fora do stream A)

- `MQL5/Engines/TradeEngine.mqh`, `VisionMapStrategyEngine.mqh`, `RiskEngine` logging: adicionar campos de execução/MAE-MFE/spread/slippage.
- `MQL5/Experts/Quan5.mq5`: manifest/run_id/config hash no início do run.
- Qualquer mudança em config de EA.

## 8) Próximo passo concreto (executável agora, sem tocar MQL5)

C2: script de enriquecimento offline R6 (reconstruível) gerando `VisionMap/output/r6_trades_enriched.csv` com provenance/missing_fields; usa HTML R6 + CSVs + zonemap + `FeatureBuilder`/`resolve_closed_index`. Não altera operação.
