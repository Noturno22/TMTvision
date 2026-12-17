# BACKTEST COMPARATIVO - VisionMap Fase 1

> Gerado: 2026-12-17T22:06:45.509561Z periodo 2025-07-18 05:45:00 -> 2026-12-15 04:45:00 | 33346 barras M15 | warmup=200 | ZoneMap+grid (D6)
> Saida identica nos modos: SL=0.5*ATR alem da zona, TP=1a linha alem de 1.5*risco, time-stop=96 barras, 1 posicao por vez, SL vence empate na mesma barra.
> Custos por trade: spread=0.2 (preco) + comissao=0.0 R -> metricas LIQUIDAS

Aviso: Modo B-teto usa label futuro (look-ahead) por construcao - mede APENAS o teto do sinal das features. Nunca e o sistema final (Fase 2 = modelo sem futuro).

| Metrica | A - regras fixas | B-teto (oracle) | B-heuristica | C-modelo |
|---|---|---|---|---|
| N trades | 79.00 | 117.00 | 169.00 | 197.00 |
| Win rate | 40.51% | 43.59% | 33.14% | 35.53% |
| Avg ganho (R) | 2.20 | 2.43 | 2.49 | 2.54 |
| Profit factor (R) | 1.52 | 1.85 | 1.21 | 1.37 |
| Total R | 24.02 | 56.93 | 24.22 | 47.94 |
| Expectativa (R/trade) | 0.30 | 0.49 | 0.14 | 0.24 |
| Max drawdown (R) | 7.66 | 11.16 | 21.83 | 8.26 |
| Total R bruto | 25.22 | 59.23 | 27.89 | 52.41 |
| Custos pagos (R) | 1.19 | 2.30 | 3.67 | 4.47 |

## Criterio da Fase 1 (sec 7)

- **B-heuristica > A** -> as features tem sinal sem look-ahead
- B-teto > A -> ha teto de melhoria para o modelo da Fase 2
- **C-modelo >= B-heuristica** -> modelo agrega valor causal

## Notas

- Sinais por modo: A_fixo=380, B_teto_oracle=981, B_heuristica=591, C_modelo=1289
- Fonte de zonas: {'zonemap': 546}
- Filtro de fonte: zonemap
- Confluencia minima (A): 0
- Score minimo (C): 0.5
- Reacao de vela exigida (C): False

## Curva de threshold - C-modelo

> Passe unico do modelo; cada limiar so re-seleciona os candidatos (mesma regra: zona mais proxima com p >= limiar).

| limiar | N trades | Win rate | PF (R) | Expectativa | Total R |
|---|---|---|---|---|---|
| 0.50 | 197 | 35.5% | 1.37 | 0.243 | 47.94 |
| 0.55 | 197 | 35.5% | 1.37 | 0.243 | 47.94 |
| 0.60 | 197 | 35.5% | 1.37 | 0.243 | 47.94 |
| 0.65 | 197 | 35.5% | 1.37 | 0.243 | 47.94 |
| 0.70 | 197 | 35.5% | 1.37 | 0.243 | 47.94 |
| 0.75 | 190 | 34.7% | 1.33 | 0.220 | 41.71 |
| 0.80 | 188 | 35.6% | 1.39 | 0.259 | 48.63 |
| 0.85 | 205 | 33.7% | 1.29 | 0.194 | 39.71 |
| 0.90 | 219 | 36.5% | 1.46 | 0.299 | 65.40 |
| 0.95 | 201 | 35.3% | 1.43 | 0.286 | 57.56 |

## Contribuicao por fonte de zonas

> zonemap = mapa desenhado (Fase 0); grid_auto = grid gerado. Periodo do mapa cobre so o fim da amostra (D6: fallback).

| Modo | Fonte | N trades | Win rate | PF (R) | Total R |
|---|---|---|---|---|---|
| A - regras fixas | zonemap | 79 | 40.5% | 1.52 | 24.02 |
| B-heuristica | zonemap | 169 | 33.1% | 1.21 | 24.22 |
| B-teto (oracle) | zonemap | 117 | 43.6% | 1.85 | 56.93 |
| C-modelo | zonemap | 197 | 35.5% | 1.37 | 47.94 |
