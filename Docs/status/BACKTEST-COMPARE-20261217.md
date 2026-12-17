# BACKTEST COMPARATIVO — VisionMap Fase 1

> Gerado: 2026-12-17T02:30:57.428264Z · período 2025-12-15 00:00:00 → 2026-12-15 04:45:00 · 23650 barras M15 · warmup=850 · ZoneMap+grid (D6)
> Saida identica nos 3 modos: SL=0.5*ATR alem da zona, TP=1a linha alem de 1.5*risco, time-stop=96 barras, 1 posicao por vez, SL vence empate na mesma barra.

⚠️ **Modo B-teto usa label futuro (look-ahead) por construção** — mede APENAS o teto do sinal das features. Nunca é o sistema final (Fase 2 = modelo sem futuro).

| Métrica | A — regras fixas | B-teto (oracle) | B-heurística |
|---|---|---|---|
| Nº trades | 1496.00 | 2134.00 | 2978.00 |
| Win rate | 32.02% | 41.66% | 30.09% |
| Avg ganho (R) | 2.11 | 2.26 | 2.29 |
| Profit factor (R) | 1.00 | 1.61 | 0.99 |
| Total R | -1.69 | 764.11 | -27.14 |
| Expectativa (R/trade) | -0.00 | 0.36 | -0.01 |
| Max drawdown (R) | 45.31 | 27.43 | 111.57 |

## Critério da Fase 1 (§7)

- **B-heurística ≥ A** → as features têm sinal sem look-ahead
- B-teto ≫ A → há teto de melhoria para o modelo da Fase 2

## Notas

- Sinais por modo: A=7514, oracle=18132, heuristica=22390
- Fonte de zonas: {'grid_auto': 7875, 'zonemap': 507}
- Confluência mínima (A): 0
