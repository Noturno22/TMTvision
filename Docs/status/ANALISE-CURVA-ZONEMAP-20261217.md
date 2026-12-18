# ANALISE — Curva de threshold so Zonemap (2026-12-17)

> Resposta a "limiar é o que? zonemap venceu?" + contexto da sessão.
> Dados: `Docs/status/BACKTEST-COMPARE-ZONEMAP-20261217.{md,json}`
> (spread 0,20, `--source zonemap`, limiares 0,50–0,95, janela 2025-07-18 → 2026-12-15).

## O que é "limiar"

Limiar = `min_score` do modo C (C-modelo). O modelo atribui a cada candidato
de zona uma nota `p_reject` (probabilidade de a zona virar REJECT = dar
reação). Só entra como sinal quem tem **score ≥ limiar**.

A curva 0,50 → 0,95 usa o **mesmo modelo, um passe unico** — muda só o
corte de quem é aceito (re-selecao: no corte alto a zona mais proxima
reprova e a proxima passa).

## Curva de threshold (C-modelo, so zonemap, spread 0,20)

| limiar | N trades | Win rate | PF (R) | Expectativa | Total R |
|---|---|---|---|---|---|
| 0,50 | 197 | 35,5% | 1,37 | +0,243 | +47,9 |
| 0,55 | 197 | 35,5% | 1,37 | +0,243 | +47,9 |
| 0,60 | 197 | 35,5% | 1,37 | +0,243 | +47,9 |
| 0,65 | 197 | 35,5% | 1,37 | +0,243 | +47,9 |
| 0,70 | 197 | 35,5% | 1,37 | +0,243 | +47,9 |
| 0,75 | 190 | 34,7% | 1,33 | +0,220 | +41,7 |
| 0,80 | 188 | 35,6% | 1,39 | +0,259 | +48,6 |
| 0,85 | 205 | 33,7% | 1,29 | +0,194 | +39,7 |
| **0,90** | 219 | 36,5% | 1,46 | **+0,299** | **+65,4** |
| 0,95 | 201 | 35,3% | 1,43 | +0,286 | +57,6 |

- **Sem monotonicidade**: 0,90 dar MAIS trades que 0,50 (219 vs 197) vem da
  re-selecao de candidatos, nao de "limiar maior = menos entradas".
- 0,50–0,70 identicos = nenhum candidato com score nessa faixa (notas
  concentradas ~0,5+ ou bem acima).
- **Nao cravar "0,90 e o melhor"** com uma janela so — efeito de amostra.

## Zonemap venceu? Em duas perguntas

### 1. Zonemap vs grid_auto — SIM, esmagadoramente

| fonte | C-modelo Total R | veredito |
|---|---|---|
| grid_auto (grade automatica) | **−331R** | destrói (5498 trades, PF 0,92) |
| zonemap (mapa desenhado) | **+47,9R** | unica fonte positiva |

- Run anterior com todas as fontes (`BACKTEST-COMPARE-CUSTOS-20261217`):
  A −26,7R, B-heur −6,9R, C −277,9R no agregado — puxados para baixo pelo
  grid_auto. No breakdown, zonemap ja aparecia: C zonemap +52,9R/193 trades
  (consistente com +47,9R/197 aqui; warmup mudou 850 → 200 no refactor
  em andamento).
- **Conclusao operacional: o sinal so existe no mapa mao. Sem mapa, o
  modelo nao serve.**

### 2. C-modelo vs as outras regras (dentro do zonemap) — SIM, passou

| modo | N trades | PF (R) | Total R liq. | Expectativa |
|---|---|---|---|---|
| A — regras fixas | 79 | 1,52 | +24,0 | +0,30 |
| B-heuristica | 169 | 1,21 | +24,2 | +0,14 |
| B-teto (oracle, look-ahead) | 117 | 1,85 | +56,9 | +0,49 |
| **C-modelo** | 197 | 1,37 | **+47,9** | +0,243 |

- Criterio Fase 1 sec 7: **B-heur > A** PASSA (+24,2 > +24,0, apertado);
  **C ≥ B-heur** PASSA (+47,9 ≈ 2x +24,2); teto do oracle +56,9R — o
  modelo captura boa parte do teto.
- Max drawdown do C: 8,26R (vs 21,83R da B-heur).

## Ressalvas fortes (nao comemorar ainda)

1. **Look-ahead do mapa**: o zonemap foi desenhado com preco a vista
   (26 dias de mapa no fim da amostra). Se o olho ja "viu" o futuro,
   +47,9R esta inflado. Isto e a principal duvida pendente.
2. **Janela unica**: 1 curva, 1 periodo. Falta janela walk-forward
   (o plano manda: se sobrar positivo apos custo em janela restrita →
   investiga; se nao → descarta modelo, fica heuristica/breakeven).
3. **Vitoria apertada sobre A/B-heur** em numero pequeno de trades (79–197).
4. **Nao ha limiar "vencedor"** estavel na curva — 0,90 pode ser sorte.

## Commits desta sessão

| commit | conteudo | verificacao |
|---|---|---|
| `ee01f38` | guard do /ai/score, calibracao, contratos, re-treino semanal + ai.py | 96 passed worktree limpo |
| `797b24b` | `--source zonemap\|grid_auto\|all` + filter_source + 2 testes | 98 passed worktree limpo |
| `439fdfc` | relatorio BACKTEST-COMPARE-ZONEMAP-20261217 (.md+.json) | — |

Suíte final arvore principal: **97 passed** (outra sessao removeu 1 teste no
refactor do zone_sources — `zone_walker.py`/`zone_sources.py` seguem
**uncommitted**, feitos por outra sessao em paralelo).

## Pendencias

- **Toggle CPythonBridgeAI**: fix compilado (ex5 20:40 > fontes); EA offline.
  `resumeAI` pendente no control file do tester sera consumido no proximo
  boot — conferir badge "ativa" + log `[Control] command 'resumeAI'`.
- Decisao sobre o modelo: so apos a corrida walk-forward restrita a
  `source=zonemap` (curva acima e o insumo, nao o veredito final).
