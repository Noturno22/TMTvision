# BACKTEST COMPARATIVO - VisionMap Fase 1

> Gerado: 2026-12-30T23:57:42.888830Z periodo 2023-11-14 23:00:00 -> 2025-03-09 23:00:00 | 30923 barras M15 | warmup=850 | ZoneMap+grid (D6)
> Saida: R1 hibrida `--exit hmin` variante p50 (D38): SL = da linha (0.5*ATR alem da zona, stop curto 0,5-1,5 ATR), TP = o mais proximo entre a 1a linha alem de MIN_RR e o alvo da tabela com guarda MIN_RR (sem ela, TP de linha); diagonais com célula calibrada; horizontais/sem spec = linha; populacao = linha. Demais modos: linha (time-stop=96 barras).
> Custos por trade: spread=0.2 (preco) + comissao=0.0 R -> metricas LIQUIDAS

Aviso: Modo B-teto usa label futuro (look-ahead) por construcao - mede APENAS o teto do sinal das features. Nunca e o sistema final (Fase 2 = modelo sem futuro).

| Metrica | A - regras fixas | B-teto (oracle) | B-heuristica |
|---|---|---|---|
| N trades | 0.00 | 59.00 | 3.00 |
| Win rate | 0.00% | 3.39% | 0.00% |
| Avg ganho (R) | 0.00 | 1.95 | 0.00 |
| Profit factor (R) | 0.00 | 0.07 | 0.00 |
| Total R | 0.00 | -52.92 | -3.09 |
| Expectativa (R/trade) | 0.00 | -0.90 | -1.03 |
| Max drawdown (R) | 0.00 | 52.66 | 2.06 |
| Total R bruto | 0.00 | -51.60 | -3.00 |
| Custos pagos (R) | 0.00 | 1.32 | 0.09 |

## Criterio da Fase 1 (sec 7)

- **B-heuristica > A** -> as features tem sinal sem look-ahead
- B-teto > A -> ha teto de melhoria para o modelo da Fase 2
- **C-modelo >= B-heuristica** -> modelo agrega valor causal

## Notas

- Sinais por modo: A_fixo=0, B_teto_oracle=877, B_heuristica=3
- Fonte de zonas: {'zonemap': 1983}
- Filtro de fonte: all
- Confluencia minima (A): 0
- Score minimo (C): 0.5
- Reacao de vela exigida (C): False
- Gates heur (AND na R1): ma_cross
- Saida da R1: hibrida hmin/p50 (SL de linha, TP com guarda MIN_RR)

## Historico de entradas (PNG)

> Triangulo na entrada + linha ate a saida sobre a imagem do mapa: verde=win, vermelho=loss; cheio=diagonal, vazado=horizontal. Win-rate por tipo de zona na legenda.

- `C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5\VisionMap\output\overlays\BACKTEST-CORT1-20261231__B_teto_oracle.png`
- `C:\Users\Noturno\AppData\Roaming\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5\Quan5\VisionMap\output\overlays\BACKTEST-CORT1-20261231__B_heuristica.png`

## Consistencia diaria (liquido, por dia de entrada)

| Modo | Dias | Dias+ | Dias- | Dias=0 | %dias+ |
|---|---:|---:|---:|---:|---:|
| A - regras fixas | 0 | 0 | 0 | 0 | 0.0% |
| B-teto (oracle) | 36 | 2 | 34 | 0 | 5.6% |
| B-heuristica | 3 | 0 | 3 | 0 | 0.0% |

## Piores zona/dir (B-heuristica, diagnostico)

| Zona | Dir | N | Wins | NetR |
|---|---:|---:|---:|---:|
| H0 | SELL | 3 | 0 | -3.09 |

## Contribuicao por fonte de zonas

> zonemap = mapa desenhado (Fase 0). Periodo do mapa cobre so o fim da amostra (D6: fallback).

| Modo | Fonte | N trades | Win rate | PF (R) | Total R |
|---|---|---|---|---|---|
| B-heuristica | zonemap | 3 | 0.0% | 0.00 | -3.09 |
| B-teto (oracle) | zonemap | 59 | 3.4% | 0.07 | -52.92 |

## Analise comparativa (CEO, 2026-12-31 — prevalece sobre a tabela acima)

> Relatorio principal = variante **piso D51 `min_risk_usd=6.0`** (default
> XAUUSD, decisao do handoff). Variante baseline **D50 `min_risk_usd=0`** em
> `BACKTEST-CORT1-20261231-minrisk0.md` (TREINO nao especificou o piso —
> executados os 2 como previsto na decisao em aberto do handoff §2).

### Convencao de relógio (proposta 2.1 EXECUTADA antes do run)

- CSVs `VisionMap/python/datasets/XAUUSD_{M15,H1}_202311_202503.csv`
  regenerados em **UTC puro** (fetch corrigido: epoch sem `tz_convert`);
  prova de preco shift +0: M15 jun/24 **1825/1825 exact maxdiff 0**,
  dez/23 1836/1836, H1 abr/24 483/483 — identico ao `dataset/` OLD.
- `zonemap_cort1.json` re-extraido: **REF 4/4 rate=1.0 passed, H=4 V=4 D=4**;
  `fit_x_by_bar` contra o index UTC: **max_resid 0,92px** (<1 barra).
- Efeitos: `session`/`hour` (hortas D13 em UTC), `h1_bias` e borda de dia
  agora em base identica aos modelos/OLD; modo C fica alinhavel no futuro.

### Comparativo das 2 variantes de `--min-risk-usd`

| Metrica (B-heuristica) | D51 piso 6.0 (este arquivo) | D50 piso 0 (minrisk0) |
|---|---:|---:|
| Sinais (pos-gate `ma_cross`) | 3 | 137 |
| N trades | 3 | 78 |
| Win rate | 0,0% | 14,1% |
| PF (R) | 0,00 | 1,00 |
| Total R | −3,09 | **+0,03** |
| Max DD (R) | 2,06 | 22,92 |
| B-teto oracle Total R | −52,92 (59t) | −40,41 (120t) |
| A_fixo | 0 | 0 |

- **Piso D51 = 6.0 USD e REGIME-dependente:** calibrado p/ XAUUSD 2025-26
  (ATR M15 maior); na janela 2023-11→2025-03 (ouro 1957..2954, ATR M15
  menor) o risco `|entry−sl|` da saida de linha cai quase sempre abaixo de
  6 USD → **137 → 3 sinais (97,8% cortados)**. Contagem por gate: R1 pura
  246 → `ma_cross` 137 → piso 6.0 → **3**. Documentado; nao mudar D51 so
  por esta janela (D51 segue para o regime atual; veredicto abaixo vale
  para as 2 variantes).
- **Veredito Fase 1 (sec 7), consistente nas 2 variantes:**
  - `B-heuristica > A`: A_fixo = 0 em ambas; sem piso B-heur = +0,03R
    (PF 1,00) → tecnicamente acima de A, **mas sem economia relevante**.
  - `B-teto > A`: **FALSO nas 2 variantes** (−52,92R / −40,41R vs A=0) —
    **nao ha teto de melhoria** → sem base para Fase 2 (modelo) neste
    mapa+ janela.
  - Causa estrutural: mapa 1D com **poucas linhas e gaps grandes**
    (H0→H1 = 23,5 USD; H1→H2 = 312 USD) × ATR M15 pequeno → alvo da
    saida hmin/p50 (1a linha alem de MIN_RR) distante; time-stop 96
    barras domina (oracle: WR 3,4–10%, avg win ~2–6R, maioria time-stop).
    Entradas sao coerentes (precos conferidos vs feed real, ex.: SELL
    H0 2606,2 em 12/11/2024).
- **Conclusao:** backtest Cort 1 = **resultado nulo/ruim, nao promove
  nada** (nenhum gate, default ou modelo muda). Registro honesto; o mapa
  nao entra em nenhum pipeline.

### Proveniencia / qualidade

- Run `--heur-gate ma_cross --spread 0.20 --no-model --exit hmin/p50`,
  min_risk default D51 neste arquivo; `--report`/`.json` por variante;
  overlays em `VisionMap/output/overlays/BACKTEST-CORT1-20261231*`.
- Suíte `VisionMap/python/tests`: **510 passed, 8 failed** — as 8 falhas
  sao o **WIP TV MAPAS parado** (§(C) do STOP 23:50: testes desatualizados
  `max_page_width`/`bw`/estilo em `test_tv_drawings_to_zonemap.py`;
  codigo de producao sujo da outra janela, intocado aqui);
  `test_zone_extractor`/`ref_levels` verdes.
- Conferencia visual do overlay da extracao: **FEITA 2026-12-31**
  (`cort1_overlay_check.png` lido: banner `H=4 V=4 D=4 REF 4/4
  passed=True`, 4 verdes sobre as 4 caixas de preco 2.610,291 /
  2.587,495 / 2.275,070 / 2.010,558, 4 V nas caixas de data
  04/12/23–31/12/24, 4 diagonais coerentes; `PASSADO|FUTURO` amarelo =
  `chart_center` px 1120,8 do extractor, por design) — confirmacao
  final do usuario pendente.

## Pos-script USD (pedido do usuario, 2026-12-31)

> Conversao dos resultados para USD usando a convencao do proprio repo
> (D51 `min_risk_usd`): risco por trade = `|entry - sl|` em USD (unidade
> de preco XAUUSD, mesma base do filtro de piso). `net_usd = Σ risco_i ×
> r_net_i` (liquido, ja com spread 0.20). Extraido dos `.json` deste
> relatorio.

| Variante / modo | N trades | Total R | Risico por trade (USD) | Net USD |
|---|---:|---:|---|---:|
| **D51 piso 6.0** — A_fixo | 0 | 0,00 | — | 0,00 |
| **D51 piso 6.0** — B-teto (oracle) | 59 | −52,92 | 6,03 .. 38,19 | **−595,61** |
| **D51 piso 6.0** — B-heuristica | 3 | −3,09 | 6,28 .. 7,17 | **−20,78** |
| **D50 piso 0** — A_fixo | 0 | 0,00 | — | 0,00 |
| **D50 piso 0** — B-teto (oracle) | 120 | −40,41 | 0,86 .. 38,19 | **−474,48** |
| **D50 piso 0** — B-heuristica | 78 | +0,03 | 1,25 .. 7,17 | **+17,19** |

- Leitura: sem piso (D50) a B-heuristica termina **+17,19 USD** em
  ~4 meses de janela (78 trades, PF 1,00 — praticamente empate, nao e
  base para promocao); com piso D51 so 3 trades e **−20,78 USD**; os
  oracles (look-ahead) perdem **−595,61 / −474,48 USD** = o teto e
  negativo em USD, reforando o veredito **sem teto / nada promove**.
- Limite da conversao: preco XAUUSD em USD/onça; se o lote do EA
  (100 oz) for aplicado, multiplicar por 100 (ex.: D50 B-heur =
  +1.719 USD por lote cheio). Piso D51 = regime 2025-26, nao mudar so
  por esta janela (ver «Analise comparativa» acima).
