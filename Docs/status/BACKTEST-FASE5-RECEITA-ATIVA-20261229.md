# BACKTEST COMPARATIVO - VisionMap Fase 1

> Gerado: 2026-12-29T12:40:54.180313Z periodo 2025-07-18 04:45:00 -> 2026-12-20 23:00:00 | 33691 barras M15 | warmup=850 | ZoneMap+grid (D6)
> Saida: R1 hibrida `--exit hmin` variante p50 (D38): SL = da linha (0.5*ATR alem da zona, stop curto 0,5-1,5 ATR), TP = o mais proximo entre a 1a linha alem de MIN_RR e o alvo da tabela com guarda MIN_RR (sem ela, TP de linha); diagonais com célula calibrada; horizontais/sem spec = linha; populacao = linha. Demais modos: linha (time-stop=96 barras).
> Custos por trade: spread=0.2 (preco) + comissao=0.0 R -> metricas LIQUIDAS

Aviso: Modo B-teto usa label futuro (look-ahead) por construcao - mede APENAS o teto do sinal das features. Nunca e o sistema final (Fase 2 = modelo sem futuro).

| Metrica | A - regras fixas | B-teto (oracle) | B-heuristica |
|---|---|---|---|
| N trades | 0.00 | 127.00 | 137.00 |
| Win rate | 0.00% | 39.37% | 40.88% |
| Avg ganho (R) | 0.00 | 2.29 | 2.21 |
| Profit factor (R) | 0.00 | 1.46 | 1.50 |
| Total R | 0.00 | 35.88 | 41.06 |
| Expectativa (R/trade) | 0.00 | 0.28 | 0.30 |
| Max drawdown (R) | 0.00 | 10.21 | 13.04 |
| Total R bruto | 0.00 | 38.35 | 44.09 |
| Custos pagos (R) | 0.00 | 2.47 | 3.04 |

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

## Consistencia diaria (liquido, por dia de entrada)

| Modo | Dias | Dias+ | Dias- | Dias=0 | %dias+ |
|---|---:|---:|---:|---:|---:|
| A - regras fixas | 0 | 0 | 0 | 0 | 0.0% |
| B-teto (oracle) | 20 | 11 | 9 | 0 | 55.0% |
| B-heuristica | 19 | 14 | 5 | 0 | 73.7% |

## Piores zona/dir (B-heuristica, diagnostico)

| Zona | Dir | N | Wins | NetR |
|---|---:|---:|---:|---:|
| H13 | SELL | 8 | 0 | -8.18 |
| D7 | SELL | 8 | 1 | -4.66 |
| H17 | SELL | 4 | 0 | -4.08 |
| H5 | BUY | 8 | 2 | -1.91 |
| D2 | SELL | 4 | 1 | -1.42 |
| H6 | BUY | 8 | 2 | -1.34 |
| H10 | SELL | 8 | 3 | -0.10 |
| H15 | BUY | 3 | 1 | 0.51 |
| H18 | SELL | 4 | 1 | 1.10 |
| H7 | BUY | 6 | 3 | 1.66 |

## Contribuicao por fonte de zonas

> zonemap = mapa desenhado (Fase 0). Periodo do mapa cobre so o fim da amostra (D6: fallback).

| Modo | Fonte | N trades | Win rate | PF (R) | Total R |
|---|---|---|---|---|---|
| B-heuristica | zonemap | 137 | 40.9% | 1.50 | 41.06 |
| B-teto (oracle) | zonemap | 127 | 39.4% | 1.46 | 35.88 |
