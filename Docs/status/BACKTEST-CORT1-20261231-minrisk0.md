# BACKTEST COMPARATIVO - VisionMap Fase 1

> Gerado: 2026-12-31T00:14:04.227166Z periodo 2023-11-14 23:00:00 -> 2025-03-09 23:00:00 | 30923 barras M15 | warmup=850 | ZoneMap+grid (D6)
> Saida: R1 hibrida `--exit hmin` variante p50 (D38): SL = da linha (0.5*ATR alem da zona, stop curto 0,5-1,5 ATR), TP = o mais proximo entre a 1a linha alem de MIN_RR e o alvo da tabela com guarda MIN_RR (sem ela, TP de linha); diagonais com célula calibrada; horizontais/sem spec = linha; populacao = linha. Demais modos: linha (time-stop=96 barras).
> Custos por trade: spread=0.2 (preco) + comissao=0.0 R -> metricas LIQUIDAS

Aviso: Modo B-teto usa label futuro (look-ahead) por construcao - mede APENAS o teto do sinal das features. Nunca e o sistema final (Fase 2 = modelo sem futuro).

| Metrica | A - regras fixas | B-teto (oracle) | B-heuristica |
|---|---|---|---|
| N trades | 0.00 | 120.00 | 78.00 |
| Win rate | 0.00% | 10.00% | 14.10% |
| Avg ganho (R) | 0.00 | 6.12 | 6.58 |
| Profit factor (R) | 0.00 | 0.64 | 1.00 |
| Total R | 0.00 | -40.41 | 0.03 |
| Expectativa (R/trade) | 0.00 | -0.34 | 0.00 |
| Max drawdown (R) | 0.00 | 53.91 | 22.92 |
| Total R bruto | 0.00 | -33.05 | 6.11 |
| Custos pagos (R) | 0.00 | 7.36 | 6.08 |

## Criterio da Fase 1 (sec 7)

- **B-heuristica > A** -> as features tem sinal sem look-ahead
- B-teto > A -> ha teto de melhoria para o modelo da Fase 2
- **C-modelo >= B-heuristica** -> modelo agrega valor causal

## Notas

- Sinais por modo: A_fixo=0, B_teto_oracle=1509, B_heuristica=137
- Fonte de zonas: {'zonemap': 1983}
- Filtro de fonte: all
- Confluencia minima (A): 0
- Score minimo (C): 0.5
- Reacao de vela exigida (C): False
- Gates heur (AND na R1): ma_cross
- Saida da R1: hibrida hmin/p50 (SL de linha, TP com guarda MIN_RR)

## Historico de entradas (PNG)

> Triangulo na entrada + linha ate a saida sobre a imagem do mapa: verde=win, vermelho=loss; cheio=diagonal, vazado=horizontal. Win-rate por tipo de zona na legenda.

- `C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5\VisionMap\output\overlays\BACKTEST-CORT1-20261231-minrisk0__B_teto_oracle.png`
- `C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5\VisionMap\output\overlays\BACKTEST-CORT1-20261231-minrisk0__B_heuristica.png`

## Consistencia diaria (liquido, por dia de entrada)

| Modo | Dias | Dias+ | Dias- | Dias=0 | %dias+ |
|---|---:|---:|---:|---:|---:|
| A - regras fixas | 0 | 0 | 0 | 0 | 0.0% |
| B-teto (oracle) | 48 | 10 | 38 | 0 | 20.8% |
| B-heuristica | 33 | 8 | 25 | 0 | 24.2% |

## Piores zona/dir (B-heuristica, diagnostico)

| Zona | Dir | N | Wins | NetR |
|---|---:|---:|---:|---:|
| H0 | SELL | 25 | 2 | -12.68 |
| D3 | BUY | 11 | 1 | -8.44 |
| D0 | SELL | 13 | 2 | -1.48 |
| H1 | SELL | 5 | 1 | -1.19 |
| H0 | BUY | 4 | 1 | 0.28 |
| H3 | SELL | 7 | 1 | 1.13 |
| H1 | BUY | 7 | 1 | 5.84 |
| H2 | BUY | 3 | 2 | 19.75 |

## Contribuicao por fonte de zonas

> zonemap = mapa desenhado (Fase 0). Periodo do mapa cobre so o fim da amostra (D6: fallback).

| Modo | Fonte | N trades | Win rate | PF (R) | Total R |
|---|---|---|---|---|---|
| B-heuristica | zonemap | 78 | 14.1% | 1.00 | 0.03 |
| B-teto (oracle) | zonemap | 120 | 10.0% | 0.64 | -40.41 |

## Pos-script USD

> Conversao R -> USD (risco = `|entry - sl|` em USD, convencao D51): este relatorio
> (piso 0) B-heuristica = **+17,19 USD** (78 trades), B-teto oracle = **-474,48 USD**.
> Tabela completa e metodo: secao «Pos-script USD» de `BACKTEST-CORT1-20261231.md`.
