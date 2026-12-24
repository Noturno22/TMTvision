# R6 C2 ? Enrichment Report

**Data:** 2026-12-18  
**Autor:** Stream A (CEO / opencode)  
**Status:** C2 conclu?da (offline, sem mudan?a operacional)  

## Fontes
- Trades (oficial): `C:\Users\Fortuna\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\quan5_fortuna_trades_r6.htm`
- M15: `dataset/XAUUSD_M15.csv` (33346 barras, 2025-07-18 05:45:00 -> 2026-12-15 04:45:00)
- H1: `dataset/XAUUSD_H1.csv` (8343 barras, 2025-07-18 05:00:00 -> 2026-12-15 04:00:00)
- M5: `dataset/XAUUSD_M5.csv` (100001 barras, 2025-07-18 05:55:00 -> 2026-12-15 04:55:00)
- Zonemap: `VisionMap/python/zones/zonemap_ref.json` (sha256=dadd79630647cdeac911a42aa4c329f6f8cf6f9632caf4f4f302cbd6634f746c)

## Metodologia (causal / sem lookahead)
- Parser HTML MT5 UTF-16 (mesma l?gica do audit R6): ordens+deals, reconstru??o por order id, valida??o de integridade.
- ?ncora temporal CAUSAL: `forming_bar_open = floor(entry_time_server, TF)`; ?ltima barra fechada = `open < forming_bar_open` (sem?ntica `resolve_closed_index`). A barra em forma??o nunca ? usada.
- Features de barra (R): ATR14/EMA/sess?o/retornos/regime calculados s? com dados at? a barra ancorada.
- Features de zona/mapa (R*): `FeatureBuilder` + `ZoneMapSource` no zonemap atual; match por `zone_id` na barra M15 ancorada. Dependem da vers?o do zonemap (hash registrado).
- SMC (BOS/CHoCH/sweep): n?o emitido (proxy n?o congelado; M3-T1 pendente).
- Spread/MAE/MFE/slippage/trailing: n?o reconstru?dos (captura futura C).
- Timezone: timestamps MT5 server naive; nenhuma convers?o UTC inferida.

## Integridade / testes
| teste | resultado |
|---|---|
| rows==249 | PASS |
| buy==124 | PASS |
| sell==125 | PASS |
| net==392.64 | PASS |
| gross==395.62 | PASS |
| pf==1.6243 | PASS |
| entry_order_id unique | PASS |
| position_seq unique | PASS |
| no future m15 | PASS |
| no future h1 | PASS |
| no future m5 | PASS |
| missing_fields when null zf_dist_atr | PASS |
| original cols preserved | PASS |
| deterministic reload rows | PASS |
| CSV SHA-256 | `827a008216259aa857c096a2a4562ed3f7876f8ae5b5bfa93ed96fb146eb9388` |

## Cobertura
| campo | presentes | % |
|---|---:|---:|
| m15_bar_time | 249 | 100.0% |
| h1_bar_time | 249 | 100.0% |
| m5_bar_time | 249 | 100.0% |
| atr14_m15 | 229 | 92.0% |
| atr14_h1 | 228 | 91.6% |
| h1_bias_reconstructed | 228 | 91.6% |
| ema9_21_state_m15 | 229 | 92.0% |
| ret_m15_4 | 229 | 92.0% |
| regime_m15_ret4 | 229 | 92.0% |
| zf_dist_atr | 226 | 90.8% |
| zf_confluence_count | 226 | 90.8% |
| zf_touch_count_200 | 226 | 90.8% |

- Contexto M15/H1/M5 dispon?vel: 229/228/229 de 249 (92.0%/91.6%/92.0%).
- Contexto H1+M15+M5 simult?neo: 226 de 249 (90.8%).

## Missing fields mais frequentes
| campo | ocorr?ncias | motivo |
|---|---:|---|
| bos_m15_state | 249 | SMC proxy n?o congelado (M3-T1) ? n?o emitido |
| choch_m5_state | 249 | SMC proxy n?o congelado (M3-T1) ? n?o emitido |
| sweep_recent | 249 | SMC proxy n?o congelado (M3-T1) ? n?o emitido |
| spread_points_entry | 249 | captura futura (C) |
| spread_points_exit | 249 | captura futura (C) |
| slippage_entry_points | 249 | captura futura (C) |
| slippage_exit_points | 249 | captura futura (C) |
| mae_price | 249 | captura futura (C) |
| mfe_price | 249 | captura futura (C) |
| mae_r | 249 | captura futura (C) |
| mfe_r | 249 | captura futura (C) |
| mae_time | 249 | captura futura (C) |
| mfe_time | 249 | captura futura (C) |
| mae_mfe_method | 249 | captura futura (C) |
| trailing_events_count | 249 | captura futura (C) |
| sl_modifications | 249 | captura futura (C) |
| zf_dist_atr | 23 | indispon?vel/condicionado (ver provenance) |
| zf_dist_step | 23 | indispon?vel/condicionado (ver provenance) |
| zf_dir_to_zone | 23 | indispon?vel/condicionado (ver provenance) |
| zf_touch_count_200 | 23 | indispon?vel/condicionado (ver provenance) |
| zf_touch_count_50 | 23 | indispon?vel/condicionado (ver provenance) |
| zf_bars_since_touch | 23 | indispon?vel/condicionado (ver provenance) |
| zf_touch_rejected_before | 23 | indispon?vel/condicionado (ver provenance) |
| zf_touch_broken_before | 23 | indispon?vel/condicionado (ver provenance) |
| zf_h1_bias | 23 | indispon?vel/condicionado (ver provenance) |
| zf_session | 23 | indispon?vel/condicionado (ver provenance) |
| zf_hour | 23 | indispon?vel/condicionado (ver provenance) |
| zf_atr14 | 23 | indispon?vel/condicionado (ver provenance) |
| zf_vol_ratio | 23 | indispon?vel/condicionado (ver provenance) |
| zf_bar_range_atr | 23 | indispon?vel/condicionado (ver provenance) |
| zf_confluence_count | 23 | indispon?vel/condicionado (ver provenance) |
| zf_nearest_line_dist | 23 | indispon?vel/condicionado (ver provenance) |
| zf_diagonal_nearby | 23 | indispon?vel/condicionado (ver provenance) |
| zf_angle_ratio | 23 | indispon?vel/condicionado (ver provenance) |
| zf_ema9_21_state | 23 | indispon?vel/condicionado (ver provenance) |
| zf_swing_high_dist | 23 | indispon?vel/condicionado (ver provenance) |
| zf_swing_low_dist | 23 | indispon?vel/condicionado (ver provenance) |
| zf_in_range | 23 | indispon?vel/condicionado (ver provenance) |
| zf_node_dist_atr | 23 | indispon?vel/condicionado (ver provenance) |
| zf_touch_h_200 | 23 | indispon?vel/condicionado (ver provenance) |

## Limita??es / riscos
- Dataset termina 2026-12-15 04:45:00; 20 trades (pos 230-249, 2026-12-15 06:00:26 a 2026-12-18 01:00:28) ficam sem contexto MTF/zona por falta de cobertura hist?rica (marcado missing; sem preenchimento stale).
- S?mbolo dataset `XAUUSD` vs relat?rio `XAUUSDc`; alinhamento temporal/pre?o plaus?vel mas sem prova de identidade de feed.
- Timezone server MT5 desconhecida (naive).
- Zona features (R*) dependem do zonemap atual (hash no CSV/proveni?ncia); podem divergir do zonemap efetivo do run R6.
- `regime_m15_ret4` usa limiar 0.15% do audit (explorat?rio/p?s-hoc) ? apenas contexto, n?o filtro.
- SMC/MAE/MFE/spread/slippage ausentes por design.

## Artefacto
- `VisionMap/output/r6_trades_enriched.csv` (249 linhas, 77 colunas)