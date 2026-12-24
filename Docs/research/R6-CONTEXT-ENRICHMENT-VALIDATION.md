# R6 — Context Enrichment & Validation (missão de engenharia/investigação)

**Data:** 2026-12-18 (planejamento)  
**Autor:** Stream A (CEO / opencode)  
**Status:** PROPOSTA / READ-ONLY (nenhuma decisão operacional alterada)  
**Base:** `Docs/research/R6-DEEP-PERFORMANCE-AUDIT.md`, `Docs/status/BACKLOG-EXECUCAO-2026-12-18.md` (M1/M3/M4/M5), `VisionMap/DECISIONS.md` D38/D40/D41.

## 0) Guardrails

- Nenhum código, parâmetro, gate, zonemap, modelo, Risk Engine ou config operacional alterado.
- Nenhuma hipótese abaixo vira filtro/regra sem evidência OOS pré-registrada + decisão humana.
- R6 é amostra única (n=249, 2026.11.25–2026.12.19, XAUUSDc M15, PF 1.62, +392.64 USD). Sinais do audit são exploratórios.

## 1) O que o R6 provou / não provou (baseline)

| Item | Estado | Evidência |
|---|---|---|
| Lucro real reconciliado | confirmado | soma exits+swap = 392.64 (`R6-DEEP-PERFORMANCE-AUDIT.md` §3) |
| Mecanismo de lucro | confirmado (mecânico) | 42 TP +697.20; 83 SL vencedores (trailing) +324.32; 124 SL perdedores -628.86 (§4) |
| BUY > SELL estável | **não confirmado** | MW p=0.169; bootstrap diff média [-1.374;+2.983] (§5) |
| SELL em alta M15 4 barras é fraco | **B (exploratório)** | n=26, -106.06, WR 23.1%, q_BH=0.0119; cobertura 195/249; pós-hoc (§10/§12) |
| H1 bias / BOS M15 / CHoCH M5 explicam perdas | **C (indisponível)** | join features-trade só 6/249, todos BUY vencedores (§9) |
| Spread/custos explicam | **C/E** | swap medido -2.98; spread ausente (§3/§11) |
| Duração explica | **D (mecânico)** | vencedoras duram mais por TP/trailing (§7/§11) |

## 2) Inventário de features — reconstruível vs. captura obrigatória

Legenda: **R** = reconstruível historicamente (sem lookahead) a partir de dados existentes; **R*** = reconstruível, mas com ressalva; **C** = precisa captura em novos runs; **N** = não reconstruível confiável.

| Feature / campo | Classe | Fonte possível | Ressalva anti-lookahead / qualidade |
|---|---|---|---|
| OHLCV M15/H1/M5 por barra | R | `dataset/XAUUSD_{M15,H1,M5}.csv` | CSV termina 2026-12-15; R6 vai até 2026-12-19 (gap 4 dias). Precisa estender dataset. Validar com `PythonAI/marketdata/validator.py` + `time_normalize.py` (M1-T2/T3/T4). |
| ATR14 M15/H1, bar_range_atr, vol_ratio | R | `VisionMap/python/feature_builder.py` / `market_data.atr` | Causal por barra fechada. Recalcular com mesma fórmula/janela. |
| Sessão/hora/dia (servidor) | R* | timestamp do trade/barra | Timezone do MT5 não confirmado no audit; normalizar por M1-T4 antes de comparar. |
| EMA9/21 state, ema distances | R | `FeatureBuilder` | Causal. |
| Swings high/low dist, in_range | R | `FeatureBuilder` (pivô fractal 2-2, lag 2) | Causal por construção (confirmado após lag). |
| h1_bias (direção H1) | R | `FeatureBuilder`/`market_data.bias_direction` + H1 CSV | Causal se usar H1 fechada <= bar_time. Registrar `h1_bar_time` usado. |
| Regime M15 (retorno N barras) | R | M15 CSV | Definir N/janela congelada; cálculo só com barras fechadas anteriores à entrada. |
| dist_atr/dist_step/confluence/diag_nearby/angle_ratio/node_dist_atr/touch_* | R* | `FeatureBuilder` + `zone_sources.ZoneMapSource` + zonemap | Requer o **mesmo zonemap** do run (`VisionMap/python/zones/zonemap_ref.json` / versão usada). Se zonemap mudou, não é o mesmo contexto. |
| Zone id/kind/price/side/SL/TP/entry/exit/profit/swap | R | relatório MT5 HTML (`quan5_fortuna_trades_r6.htm`) | Já usado no audit; parse determinístico. |
| BOS/CHoCH/sweep/FVG (SMC) | R* | `PythonAI/strategies/aurum/structure.py` (primitivos) | Reconstructível como **proxy**, mas definições não congeladas (M3-T1 pendente). Não promover como "SMC formal" sem spec/teste no-lookahead. |
| Spread no momento da entrada/saída | C | não existe no HTML/log atual | Capturar por trade (bid/ask/spread_points) no EA/logger. |
| Slippage real / preço pedido vs executado | C | não existe | Capturar request/filled price + desvio. |
| Commission/taxas por trade (se houver) | C/R* | report mostra 0; spec broker pode mudar | Capturar no log; reconciliar com spec XAUUSD (M5-T1). |
| ATR/volatilidade snapshot no instante do sinal | R* | recalculável de barras; mas melhor capturar | Recalcular = ok; capturar evita drift de fórmula. |
| Modelo/score/gates ativos por trade | R* | `zone_decisions_tester.csv` tem parcial | Hoje join só 6/249. Capturar `decision_id`, `features_hash`, `model_version`, `gates`, `score_setup`, `action`, `reason`. |
| H1/M15/M5 snapshot causal por trade (IDs de barras) | C | não capturado | Registrar `m15_bar_time`, `h1_bar_time`, `m5_bar_time` usados (últimas fechadas). |
| Contexto de decisão (por que entrou/não entrou) | C | parcial em logs | Registrar reason codes/gate pass-fail por pilar. |
| MAE/MFE intra-trade real | N/C | não no HTML | Precisa tick/M1 ou amostragem durante posição; M1 não está no dataset. |
| Estado de trailing/BE por evento | C | só resultado final visível | Capturar eventos de modificação SL/TP. |
| Latência bridge/IA | C | logs parciais | Capturar `latency_ms` por decisão (já existe em zone_decisions). |

## 3) Features reconstruíveis historicamente (sem lookahead) — especificação

### 3.1 Reconstrução direta (segura)
Para cada trade do R6 (entry_time, side, zone_id, entry, sl, tp):
1. **Ancorar barra M15 fechada**: última barra com `open_time < entry_time` (nunca a barra em formação). Usar `VisionMap/python/live_features.py:resolve_closed_index` como referência de semântica.
2. **Ancorar H1/M5 fechadas**: última H1/M5 com close <= M15 entry bar open; sem futuro (M1-T6).
3. **Recalcular features VisionMap**: `FeatureBuilder(m15,h1).build_row(...)` + `ZoneMapSource` com zonemap da run; mesmas colunas de `FEATURE_COLUMNS`.
4. **Recalcular regime/trend**: retorno M15 de 4 barras anteriores (`ret_4 = close[i]/close[i-4]-1`) e 12/48 barras; classificar com limiares pré-registrados.
5. **Recalcular SMC proxy (opcional, marcado PROXY)**: pivôs/BOS/sweep via `PythonAI/strategies/aurum/structure.py` sobre janelas fechadas; guardar `spec_version=proxy_v0`.

### 3.2 Reconstrução condicionada
- **Join trade↔zone_decision**: só vale quando `bar_time` e `zone_id` batem e `features_hash` confere; hoje 6/249. Não imputar.
- **Dataset até 2026-12-19**: necessário estender M15/H1/M5 (hoje termina 2026-12-15). Sem extensão, marcar trades 2026-12-16..19 como `context_missing`.
- **Zonemap**: fixar hash/path da zonemap usada no R6. Se desconhecido, reconstrução de features de zona fica `R*`.

### 3.3 Não reconstruir (proibido inferir)
- Spread, slippage, fill latency, MAE/MFE tick-level, estado interno de trailing, motivo exato de bloqueio por trade sem log.

## 4) Dataset por operação (schema proposto)

Chave primária lógica: `run_id + position_id` (ou `ticket` se disponível). Um registro = uma operação fechada.

| Grupo | Campos | Tipo | Fonte |
|---|---|---|---|
| Identidade | run_id, symbol, tf, magic, position_id, order_in_id, order_out_id | str/int | MT5 HTML/log |
| Tempo | entry_time_server, exit_time_server, entry_bar_m15, entry_bar_h1, entry_bar_m5, duration_min | datetime/int | HTML + barras fechadas |
| Trade | side, volume, entry_price, exit_price, sl, tp, profit_gross, swap, commission, profit_net | float/str | HTML |
| Zona/sinal | zone_id, zone_kind, zone_price, signal_source, strategy_mode, model_version, decision_id, features_hash | str | HTML + zone_decisions |
| Contexto preço | atr14_m15, atr14_h1, bar_range_atr_m15, vol_ratio_m15, spread_points_entry, spread_points_exit | float | R/C |
| Tendência/regime | h1_bias, ema9_21_state, ema50_slope, ret_m15_4, ret_m15_12, ret_m15_48, regime_m15 (up/down/sideways), in_range | float/str/int | R |
| Estrutura SMC (proxy) | bos_m15_state, choch_m5_state, sweep_recent, dist_swing_high_atr, dist_swing_low_atr, premium_discount_zone | str/float/bool | R* (proxy) |
| Zona/features mapa | dist_atr, dist_step, confluence_count, nearest_line_dist, diagonal_nearby, angle_ratio, node_dist_atr, touch_count_50/200, touch_h_200, touch_d_200, bars_since_touch, touch_rejected_before, touch_broken_before | float/int | R* |
| Execução | exit_reason (tp/sl/trailing/time/manual/unknown), mae_r, mfe_r, hold_bars_m15, trailing_events | str/float/int | C/N parcial |
| Qualidade | context_complete (bool), missing_fields[], dataset_version, zonemap_hash, spec_version | bool/list/str | derivado |

Regras:
- `context_complete=true` só quando campos críticos (barras MTF, atr, h1_bias, side, sl, entry, exit, zone_id) presentes e validados.
- Campos reconstruídos recebem `provenance=reconstructed`; capturados `provenance=captured`.
- Nunca preencher spread/MAE/MFE por inferência.

## 5) Protocolo de validação temporal (anti-lookahead / anti-overfit)

### 5.1 Desenho
- **Split temporal estrito** (sem shuffle): treino/calibração < validação < teste OOS. Ex.: por blocos mensais/sequenciais.
- **Walk-forward**: janelas rolantes (expanding ou sliding) com embargo >= `N_LABEL_BARS`/horizonte de saída para evitar vazamento de label.
- **Purga**: remover trades cujo intervalo [entry, exit] cruza fronteira do fold.
- **Unidade de avaliação**: trade fechado (não barra) para métricas de execução; barra/zona para métricas de sinal.
- **Baselines**: (B0) R1 atual sem filtro novo; (B1) filtro candidato; comparar por delta líquido, PF, DD, expectancy, n.

### 5.2 Métricas e gates
- Reportar: n, WR, PF, net R/USD, avg win/loss, expectancy, max DD, exposure, turnover, cost sensitivity (spread+slip).
- Incerteza: bootstrap por bloco temporal (não IID por trade se houver autocorrelação) + IC.
- Múltiplas hipóteses: BH-FDR (q<=0.10 exploratório, q<=0.05 para promoção).
- Robustez: efeito deve manter sinal em >=2 janelas OOS e não depender de top 1-2 trades.

### 5.3 Critérios de reprovação
- Melhora só in-sample / some em OOS.
- n < 30 no subconjunto afetado (baixa potência) => `INCONCLUSIVO`.
- Depende de campo não reconstruível/capturado.
- Exige lookahead (barra futura, zonemap futura, score calculado com futuro).

## 6) Teste da hipótese "SELL contra tendência" (pré-registro)

**Hipótese H-D1 (exploratória, vinda do R6):** sinais SELL quando tendência M15 recente é de alta têm expectativa inferior ao baseline SELL.

### 6.1 Definição operacional (congelar antes de rodar)
- `ret_m15_4 = close_M15[i] / close_M15[i-4] - 1`, calculado na barra M15 fechada anterior à entrada.
- Regime alta: `ret_m15_4 > +0.15%` (mesmo limiar do audit, marcado pós-hoc) **OU** grade pré-registrada `{0.10%, 0.15%, 0.20%}` para sensibilidade.
- População: apenas trades SELL com `context_complete=true`.
- Comparador: SELL em regime não-alta no mesmo período.

### 6.2 Desenho do teste
1. **Pré-registrar**: limiares, períodos, símbolos, métrica primária (expectancy R e net USD), mínimo n.
2. **Reconstruir contexto** nos runs disponíveis (R6 + outros runs XAUUSDc/XAUUSD se existirem). Sem outros runs => `PENDENTE-DADOS`.
3. **Amostra mínima**: n>=30 por braço; se não atingir, parar em `INCONCLUSIVO`.
4. **Análise**: diferença de média/mediana, MW, bootstrap por bloco temporal, BH se testar múltiplos limiares.
5. **OOS**: walk-forward temporal; não usar o mesmo período que gerou a hipótese como prova final.
6. **Generalização**: repetir em EURUSD/XAUUSD outros períodos (quando dataset existir). Sem isso, não promover.

### 6.3 Decisão possível (somente após evidência)
- `REJECT_H`: sem efeito adverso consistente.
- `KEEP_H`: efeito adverso consistente OOS (vira candidato a guardrail, ainda sujeita a decisão humana).
- `INCONCLUSIVE`: amostra/cobertura insuficiente.
- **Proibido**: aplicar filtro no live por este único resultado R6.

## 7) Plano de implementação (engenharia, sem mudar operação)

| Passo | Entrega | Dono sugerido | Bloqueio |
|---|---|---|---|
| P1 | Estender `dataset/XAUUSD_{M15,H1,M5}.csv` até cobrir R6 (>=2026-12-19) + validar (M1-T2/T3) | Fortuna (TREINO:) / A | dados MT5 export |
| P2 | Script de reconstrução de contexto por trade (input: HTML MT5 + CSVs + zonemap) => `trades_enriched.csv` | A | P1 |
| P3 | Captura obrigatória em novos runs (spread, bar_times MTF, decision_id, gates, latency, reason) | B (MQL5) / A (API) | PEDIDO coordenação B/A |
| P4 | Runner de avaliação temporal (walk-forward + purga + BH + bootstrap bloco) | A/QR | P2 |
| P5 | Pré-registro H-D1 + execução OOS multi-janela | QR/A | P2/P4 |
| P6 | Relatório de veredito (sem alterar operação) | A | P5 |

## 8) Riscos / limites

- **Lookahead sutil**: usar H1/M5 não fechada ou barra M15 atual em vez da fechada.
- **Zonemap drift**: reconstrução com zonemap diferente do run invalida features de zona.
- **Survivorship de logs**: zone_decisions_tester.csv incompleto (6/249 join) não pode ser tratado como amostra representativa.
- **Timezone**: hora do servidor MT5 não confirmada; comparar sessão só após normalização.
- **Mudança de símbolo**: `XAUUSD` (dataset) vs `XAUUSDc` (tester) — validar escala/preço/contrato antes de join.
- **Overfit de threshold**: 0.15% veio do próprio R6; tratar como hipótese, não verdade.

## 9) Definição de pronto (para esta missão)

- [x] Features classificadas R/R*/C/N com fonte e ressalva.
- [x] Schema de dataset por operação definido.
- [x] Protocolo de validação temporal definido (walk-forward, purga, BH, OOS).
- [x] Teste H-D1 (SELL contra tendência) pré-registrado em nível de plano.
- [x] Nenhuma decisão operacional alterada.

**Próximo artefato executável:** `P2` (script de enriquecimento) + `P1` (estender dataset) — ambos sem tocar estratégia/gates.
