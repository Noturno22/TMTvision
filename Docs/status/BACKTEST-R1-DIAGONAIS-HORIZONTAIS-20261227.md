# BACKTEST COMPARATIVO - VisionMap Fase 1

> Gerado: 2026-12-27T14:53:18.654827Z periodo 2025-07-18 04:45:00 -> 2026-12-20 23:00:00 | 33691 barras M15 | warmup=850 | ZoneMap+grid (D6)
> Saida: R1 hibrida `--exit hmin` variante p50 (D38): SL = da linha (0.5*ATR alem da zona, stop curto 0,5-1,5 ATR), TP = o mais proximo entre a 1a linha alem de MIN_RR e o alvo da tabela com guarda MIN_RR (sem ela, TP de linha); diagonais com célula calibrada; horizontais/sem spec = linha; populacao = linha. Demais modos: linha (time-stop=96 barras).
> Custos: NENHUM (metricas brutas) - usar com spread real antes de concluir que lucra.

Aviso: Modo B-teto usa label futuro (look-ahead) por construcao - mede APENAS o teto do sinal das features. Nunca e o sistema final (Fase 2 = modelo sem futuro).

| Metrica | A - regras fixas | B-teto (oracle) | B-heuristica |
|---|---|---|---|
| N trades | 0.00 | 127.00 | 137.00 |
| Win rate | 0.00% | 39.37% | 40.88% |
| Avg ganho (R) | 0.00 | 2.31 | 2.23 |
| Profit factor (R) | 0.00 | 1.50 | 1.55 |
| Total R | 0.00 | 38.35 | 44.09 |
| Expectativa (R/trade) | 0.00 | 0.30 | 0.32 |
| Max drawdown (R) | 0.00 | 9.93 | 12.45 |

## Criterio da Fase 1 (sec 7)

- **B-heuristica > A** -> as features tem sinal sem look-ahead
- B-teto > A -> ha teto de melhoria para o modelo da Fase 2
- **C-modelo >= B-heuristica** -> modelo agrega valor causal

## Notas

- Sinais por modo: A_fixo=0, B_teto_oracle=991, B_heuristica=253
- Fonte de zonas: {'zonemap': 569}
- Filtro de fonte: all
- Confluencia minima (A): 0
- Score minimo (C): 0.5
- Reacao de vela exigida (C): False
- Gates heur (AND na R1): ma_cross, ltf
- Saida da R1: hibrida hmin/p50 (SL de linha, TP com guarda MIN_RR)

## Historico de entradas (PNG)

> Triangulo na entrada + linha ate a saida sobre a imagem do mapa: verde=win, vermelho=loss; cheio=diagonal, vazado=horizontal. Win-rate por tipo de zona na legenda.

- `C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5\VisionMap\output\overlays\BACKTEST-R1-DIAGONAIS-HORIZONTAIS-20261227__B_teto_oracle.png`
- `C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5\VisionMap\output\overlays\BACKTEST-R1-DIAGONAIS-HORIZONTAIS-20261227__B_heuristica.png`

## Consistencia diaria (liquido, por dia de entrada)

| Modo | Dias | Dias+ | Dias- | Dias=0 | %dias+ |
|---|---:|---:|---:|---:|---:|
| A - regras fixas | 0 | 0 | 0 | 0 | 0.0% |
| B-teto (oracle) | 20 | 11 | 9 | 0 | 55.0% |
| B-heuristica | 19 | 14 | 5 | 0 | 73.7% |

## Piores zona/dir (B-heuristica, diagnostico)

| Zona | Dir | N | Wins | NetR |
|---|---:|---:|---:|---:|
| H13 | SELL | 8 | 0 | -8.00 |
| D7 | SELL | 8 | 1 | -4.46 |
| H17 | SELL | 4 | 0 | -4.00 |
| H5 | BUY | 8 | 2 | -1.72 |
| D2 | SELL | 4 | 1 | -1.32 |
| H6 | BUY | 8 | 2 | -1.16 |
| H10 | SELL | 8 | 3 | 0.10 |
| H15 | BUY | 3 | 1 | 0.58 |
| H18 | SELL | 4 | 1 | 1.19 |
| H7 | BUY | 6 | 3 | 1.77 |

## Contribuicao por fonte de zonas

> zonemap = mapa desenhado (Fase 0). Periodo do mapa cobre so o fim da amostra (D6: fallback).

| Modo | Fonte | N trades | Win rate | PF (R) | Total R |
|---|---|---|---|---|---|
| B-heuristica | zonemap | 137 | 40.9% | 1.55 | 44.09 |
| B-teto (oracle) | zonemap | 127 | 39.4% | 1.50 | 38.35 |

## Retorno por tipo de zona (R1, desdobramento diagonal x horizontal)

> B-heuristica (R1) com gates `ma_cross,ltf`, saida hmin/p50, sem custos.

| Tipo de zona | N trades | Win rate | Net R | PF (R) |
|---|---:|---:|---:|---:|
| diagonal | 39 | 46.2% | +17.80 | 1.86 |
| horizontal | 98 | 38.8% | +26.30 | 1.44 |
| **total** | **137** | **40.9%** | **+44.09** | **1.55** |

- Diagonais: menos trades, melhor win rate e PF (46.2% / 1.86).
- Horizontais: volume maior e netR maior no agregado, mas PF menor (1.44) e pior zona = H13 SELL (8 trades, 0 wins, -8.00R).
