# ANALISE �?" Boom clock janela TradingView (2026-12-10 00:15 -> 2026-12-21 13:00)

- **Data:** 2026-12-21
- **Stream:** A (CEO) | **Fonte pedida:** https://www.tradingview.com/chart/nBAayVGV/?symbol=OANDA%3AXAUUSD (booms tracados em tempo real)
- **Janela pedida:** 2026-12-10 00:15:00 ate 2026-12-21 13:00:00 (America/Sao_Paulo rotulos do TradingView; clockmagic = horarios de Angola/UTC-1 conforme clockmagic.txt)
- **Status:** estudo local concluido; chart TradingView interativo nao e raspavel por fetch (pagina dinamica). Nada commitado.

## Dados usados
- `dataset/XAUUSD_M5.csv` (UTC, 2025-07-18 04:55 -> 2026-12-20 23:00). **Cobertura real da janela:** 2026-12-10 00:15 -> 2026-12-20 23:00 (**1918 barras M5**). O trecho 2026-12-20 23:00 -> 2026-12-21 13:00 **nao existe no CSV** (gap/fim do dataset).
- `magic/magicboom/clockmagic.txt` (marks 29 + retorno 31 + regreco 1; total 61 slots unicos de grade 45min/quarter-hour).
- Baseline/metodo consistente com `Docs/status/ANALISE-BOOM-CLOCK-20261221.md` (excursao 60min a frente / ATR14; baseline = quarter-hours mensuraveis nao-marcados; placebo = 1000 sorteios do mesmo tamanho).

## Resultado (janela)
- Barras boom na janela: **410** (marks 195, retorno 208, regreco 7).
- Excursao 60min (range/ATR14): media **3.563** (mediana 3.106, P(range>=3 ATR)=53.2%, mean|ret|=1.683 ATR).
- Baseline quarter-hours nao-marcados (mesma janela): n=226, media **3.672** (mediana 3.29, P(>=3)=55.3%, mean|ret|=1.832).
- **Razao mark/base = 0.97** (marks piores que baseline na janela).
- Placebo (1000 sorteios aleatorios de quarter-hours, mesmo tamanho): ratio medio 1.00, p95 1.022, **observado 0.989** (abaixo da media aleatoria).

| set | n | mean range/ATR60 | mean |ret|/ATR60 | n(range>=3 ATR) |
|---|---:|---:|---:|---:|
| marks | 195 | 3.526 | 1.676 | 101 |
| regreco | 7 | 4.517 | 1.924 | 7 |
| retorno | 208 | 3.565 | 1.681 | 110 |

Maiores movimentos (confirmam que "grandes movimentos" existem, mas tambem ocorrem fora/nao exclusivos aos marks): 2026-12-10 12:30/12:45 (11.7/11.6 ATR), 2026-12-16 12:45/12:30, 2026-12-15 13:15 (9.9 ATR). Menores: madrugadas 03:00-03:45 (~1.3-1.5 ATR).

## Leitura honesta
- Na janela pedida os horarios clockmagic **nao superam** baseline aleatoria (ratio 0.97; placebo 0.989). Isso **confirma** o veredito SEM EDGE de `ANALISE-BOOM-CLOCK-20261221.md` nesta janela especifica.
- O que o TradingView mostra "tracado em tempo real" pode ajudar como **rotulo visual humano** (quais marks o operador escolheu/ignorou), mas para virar treino reproduzivel precisamos dos marks exportados (tempo + direcao + entrada/saida), nao so do chart dinamico.

## Para treinar melhor (usando o TradingView)
1. Exportar do chart os marks da janela (lista CSV/texto: `timestamp,direcao,entrada,saida,tag`) ou salvar screenshots por evento em `magic/magicboom/new/` (nomes com data/hora). Sem export, o chart nao entra no pipeline.
2. Repetir este estudo por **sessao** (Asia/Londres/NY) e por **condicional** (mark + chegou em zona VisionMap) — bateria 1d anterior ja mostrou condicional 2x2 mark+zona como a celula mais quieta; vale re-testar so nesta janela quando houver labels do TV.
3. Completar o CSV ate 2026-12-21 13:00 (refresh MT5) para fechar a janela pedida.
4. Se houver labels de direcao do TV, medir hit-rate direcional separado de magnitude (ate aqui direcao ~50/50).
## Adendo — execução "go" (2026-12-21)

Artefatos gerados (sem commit):
- `VisionMap/output/boom_window_20261210_20261221_marks.csv` (410 linhas = cada barra boom da janela com range/ret/ATR/sessão).
- Este estudo de janela: `Docs/status/ANALISE-BOOM-JANELA-20261210-20261221.md`.

Leitura por sessão/hora (mesma janela, range 60min/ATR14):
- Asia n=132 mean 3.34 (p>=3 ATR 51.5%) | London n=112 mean **4.09** (63.4%) | NY n=147 mean 3.28 (44.2%) | Late n=19 mean 4.21.
- Horas mais fortes: 00:00 (5.05), 07:15-bloco (07:00 mean 4.51), **12:00 (6.71, n=21, maior)**, 13:00 (4.78). Fracas: 03:00 (2.18), 15:00 (2.48), 16:00 (2.72), 19:00 (2.69).
- Nota: isso é magnitude "o que acontece depois do slot", não edge vs baseline por sessão (o global já deu ratio 0.97). Horas fortes (London open/12:00/13:00) coincidem com sessões voláteis — viés de sessão, não prova de edge do relógio.

Cruzamento com os trades boom_vision na janela (4 trades, todos em marks NÃO exatos do relógio, exceto 05:00):
- 2026-12-10 03:55 LONG R+1.47 (entre 03:45/04:15) — mark vizinho 03:45 range 3.8 ATR.
- 2026-12-10 14:35 LONG R-1.01 (entre 14:15/14:45) — 14:45 range 3.73.
- 2026-12-14 05:00 LONG R+1.44 (mark exato 05:00, range 3.54).
- 2026-12-17 07:25 SHORT R+1.44 (entre 07:15/07:30) — 07:15 range 4.27 (forte).
=> Nos 4 casos havia movimento real perto do mark, mas a direção foi decidida pela estrutura (boom_vision), não pelo relógio; 3/4 nem caíram em slot exato. Consistente com: relógio = sem edge; estrutura = sinal.

Limite: janela curta (7 dias úteis, 10-18/12) e falta 20/12 23:00->21/12 13:00 no CSV. Para "treinar melhor no TradingView" de forma reproduzível, falta exportar do chart os marks (timestamp,direcao,entrada,saida) — o chart não é raspável.
