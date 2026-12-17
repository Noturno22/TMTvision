# BACKTEST COMPARATIVO - VisionMap Fase 1

> Gerado: 2026-12-17T20:10:56.670275Z periodo 2025-07-18 05:45:00 -> 2026-12-15 04:45:00 | 33346 barras M15 | warmup=850 | ZoneMap+grid (D6)
> Saida identica nos modos: SL=0.5*ATR alem da zona, TP=1a linha alem de 1.5*risco, time-stop=96 barras, 1 posicao por vez, SL vence empate na mesma barra.
> Custos por trade: spread=0.2 (preco) + comissao=0.0 R -> metricas LIQUIDAS

Aviso: Modo B-teto usa label futuro (look-ahead) por construcao - mede APENAS o teto do sinal das features. Nunca e o sistema final (Fase 2 = modelo sem futuro).

| Metrica | A - regras fixas | B-teto (oracle) | B-heuristica | C-modelo |
|---|---|---|---|---|
| N trades | 2108.00 | 2969.00 | 3889.00 | 5691.00 |
| Win rate | 31.97% | 40.69% | 30.91% | 29.20% |
| Avg ganho (R) | 2.13 | 2.25 | 2.29 | 2.33 |
| Profit factor (R) | 0.98 | 1.51 | 1.00 | 0.93 |
| Total R | -26.70 | 914.84 | -6.86 | -277.86 |
| Expectativa (R/trade) | -0.01 | 0.31 | -0.00 | -0.05 |
| Max drawdown (R) | 69.44 | 28.13 | 100.18 | 369.04 |
| Total R bruto | 17.70 | 991.41 | 99.01 | -99.45 |
| Custos pagos (R) | 44.40 | 76.57 | 105.87 | 178.41 |

## Criterio da Fase 1 (sec 7)

- **B-heuristica > A** -> as features tem sinal sem look-ahead
- B-teto > A -> ha teto de melhoria para o modelo da Fase 2
- **C-modelo >= B-heuristica** -> modelo agrega valor causal

## Notas

- Sinais por modo: A_fixo=10621, B_teto_oracle=25790, B_heuristica=15468, C_modelo=32306
- Fonte de zonas: {'grid_auto': 11410, 'zonemap': 507}
- Confluencia minima (A): 0
- Score minimo (C): 0.5

## Curva de threshold - C-modelo

> Passe unico do modelo; cada limiar so re-seleciona os candidatos (mesma regra: zona mais proxima com p >= limiar).

| limiar | N trades | Win rate | PF (R) | Expectativa | Total R |
|---|---|---|---|---|---|
| 0.50 | 5691 | 29.2% | 0.93 | -0.049 | -277.86 |
| 0.60 | 5691 | 29.2% | 0.93 | -0.049 | -277.86 |
| 0.70 | 5691 | 29.2% | 0.93 | -0.048 | -270.77 |
| 0.80 | 5618 | 29.6% | 0.96 | -0.032 | -180.02 |
| 0.85 | 5732 | 29.2% | 0.94 | -0.044 | -252.25 |
| 0.90 | 6021 | 29.5% | 0.96 | -0.029 | -173.37 |
| 0.95 | 5933 | 28.3% | 0.93 | -0.054 | -319.13 |

## Contribuicao por fonte de zonas

> zonemap = mapa desenhado (Fase 0); grid_auto = grid gerado. Periodo do mapa cobre so o fim da amostra (D6: fallback).

| Modo | Fonte | N trades | Win rate | PF (R) | Total R |
|---|---|---|---|---|---|
| A - regras fixas | grid_auto | 2032 | 31.5% | 0.96 | -55.38 |
| A - regras fixas | zonemap | 76 | 43.4% | 1.68 | 28.68 |
| B-heuristica | grid_auto | 3720 | 30.8% | 0.99 | -31.08 |
| B-heuristica | zonemap | 169 | 33.1% | 1.21 | 24.22 |
| B-teto (oracle) | grid_auto | 2848 | 40.6% | 1.50 | 859.80 |
| B-teto (oracle) | zonemap | 121 | 42.1% | 1.77 | 55.03 |
| C-modelo | grid_auto | 5498 | 28.9% | 0.92 | -330.79 |
| C-modelo | zonemap | 193 | 36.8% | 1.42 | 52.93 |
