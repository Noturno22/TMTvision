# BACKTEST COMPARATIVO - VisionMap Fase 1

> Gerado: 2026-12-19T10:33:33.684819Z periodo 2025-07-18 05:45:00 -> 2026-12-15 04:45:00 | 33346 barras M15 | warmup=850 | ZoneMap+grid (D6)
> Saida identica nos modos: SL=0.5*ATR alem da zona, TP=1a linha alem de 1.5*risco, time-stop=96 barras, 1 posicao por vez, SL vence empate na mesma barra.
> Custos por trade: spread=0.2 (preco) + comissao=0.0 R -> metricas LIQUIDAS

Aviso: Modo B-teto usa label futuro (look-ahead) por construcao - mede APENAS o teto do sinal das features. Nunca e o sistema final (Fase 2 = modelo sem futuro).

| Metrica | A - regras fixas | B-teto (oracle) | B-heuristica | C-modelo |
|---|---|---|---|---|
| N trades | 81.00 | 117.00 | 177.00 | 228.00 |
| Win rate | 39.51% | 43.59% | 32.77% | 36.40% |
| Avg ganho (R) | 2.10 | 2.32 | 2.26 | 2.48 |
| Profit factor (R) | 1.39 | 1.76 | 1.08 | 1.38 |
| Total R | 18.72 | 51.21 | 9.44 | 57.21 |
| Expectativa (R/trade) | 0.23 | 0.44 | 0.05 | 0.25 |
| Max drawdown (R) | 8.41 | 12.19 | 21.49 | 11.01 |
| Total R bruto | 19.90 | 53.55 | 13.22 | 63.04 |
| Custos pagos (R) | 1.18 | 2.33 | 3.79 | 5.83 |

## Criterio da Fase 1 (sec 7)

- **B-heuristica > A** -> as features tem sinal sem look-ahead
- B-teto > A -> ha teto de melhoria para o modelo da Fase 2
- **C-modelo >= B-heuristica** -> modelo agrega valor causal

## Notas

- Sinais por modo: A_fixo=455, B_teto_oracle=997, B_heuristica=654, C_modelo=1184
- Fonte de zonas: {'zonemap': 507}
- Filtro de fonte: zonemap
- Confluencia minima (A): 0
- Score minimo (C): 0.8
- Reacao de vela exigida (C): False
- Gates heur (AND na R1): nenhum (R1 pura)

## Curva de threshold - C-modelo

> Passe unico do modelo; cada limiar so re-seleciona os candidatos (mesma regra: zona mais proxima com p >= limiar).

| limiar | N trades | Win rate | PF (R) | Expectativa | Total R |
|---|---|---|---|---|---|
| 0.40 | 253 | 34.0% | 1.24 | 0.160 | 40.50 |
| 0.50 | 253 | 34.0% | 1.24 | 0.160 | 40.50 |
| 0.60 | 253 | 34.0% | 1.24 | 0.160 | 40.50 |
| 0.70 | 253 | 34.0% | 1.24 | 0.160 | 40.50 |
| 0.80 | 228 | 36.4% | 1.38 | 0.251 | 57.21 |

## Consistencia diaria (liquido, por dia de entrada)

| Modo | Dias | Dias+ | Dias- | Dias=0 | %dias+ |
|---|---:|---:|---:|---:|---:|
| A - regras fixas | 15 | 9 | 6 | 0 | 60.0% |
| B-teto (oracle) | 16 | 10 | 6 | 0 | 62.5% |
| B-heuristica | 16 | 9 | 7 | 0 | 56.2% |
| C-modelo | 18 | 11 | 7 | 0 | 61.1% |

## Piores zona/dir (C-modelo, diagnostico)

| Zona | Dir | N | Wins | NetR |
|---|---:|---:|---:|---:|
| H13 | SELL | 12 | 2 | -6.90 |
| H6 | SELL | 9 | 1 | -5.53 |
| D7 | SELL | 5 | 0 | -5.14 |
| H17 | SELL | 4 | 0 | -4.09 |
| D4 | BUY | 3 | 0 | -3.09 |
| H18 | BUY | 3 | 0 | -3.09 |
| D0 | BUY | 3 | 0 | -3.09 |
| H5 | BUY | 11 | 3 | -1.27 |
| H9 | BUY | 4 | 1 | -1.20 |
| H3 | SELL | 3 | 1 | -0.39 |

## Contribuicao por fonte de zonas

> zonemap = mapa desenhado (Fase 0). Periodo do mapa cobre so o fim da amostra (D6: fallback).

| Modo | Fonte | N trades | Win rate | PF (R) | Total R |
|---|---|---|---|---|---|
| A - regras fixas | zonemap | 81 | 39.5% | 1.39 | 18.72 |
| B-heuristica | zonemap | 177 | 32.8% | 1.08 | 9.44 |
| B-teto (oracle) | zonemap | 117 | 43.6% | 1.76 | 51.21 |
| C-modelo | zonemap | 228 | 36.4% | 1.38 | 57.21 |
