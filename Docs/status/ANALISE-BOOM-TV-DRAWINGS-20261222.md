# ANALISE — Booms reais do chart TradingView `nBAayVGV` (OANDA:XAUUSD)

- **Data:** 2026-12-22
- **Stream:** A (CEO) | estudo/análise dos `clockmagic` / `boomagic` desenhados no TV
- **Fonte:** login no Edge+Playwright (`%TEMP%\opencode\tv-profile-edge`) → endpoint
  `charts-storage.tradingview.com/charts-storage/get/layout/nBAayVGV/sources/batch/symbol`
  devolve **todos os 762 desenhos** do chart com `time_t` (epoch Unix), `price`, `linecolor`.
  Chart timezone = `Etc/UTC` (confirmado em `chartproperties`).
- **Artefatos:** `VisionMap/output/boom_tv/tv_nBAayVGV_drawings.csv` (762),
  `VisionMap/output/boom_tv/tv_red_verts_window.csv` (55), screenshots `tv_00..14_back.png`.

## 1. O que está desenhado (762 ferramentas)

| Tipo | n | 1º (UTC) | último (UTC) |
|---|---:|---|---|
| LineToolFibTimeZone | 400 | 2022-11-03 21:00 | 2026-12-21 01:45 |
| LineToolVertLine | 274 | 2023-12-03 22:00 | 2028-01-02 22:00 |
| LineToolHorzLine | 39 | 2025-05-07 21:00 | 2026-12-17 00:30 |
| LineToolTrendLine | 34 | 2022-11-02 21:00 | 2026-12-17 00:45 |
| LineToolRectangle | 8 | 2026-11-23 22:00 | 2026-11-27 10:00 |
| LineToolCircle | 7 | 2026-11-23 22:00 | 2026-12-15 20:00 |

Verticais: **152 vermelhas** (`rgba(242,54,69,1)`) + 23 pretas. Na janela pedida
(10/12 00:15 → 21/12 13:00 UTC) há **55 verticais vermelhas** (46 caem em barra M5
exata do dataset; 6 são após o fim do CSV em 20/12 23:00).

## 2. Grade real das verticais vermelhas (UTC)

- Fase mod 45 min (todas as 152): **15 → 63**, **0 → 49**, **30 → 38** (concentração
  em quarter-hours, com 2 resíduos 25 = desenho manual).
- Espaçamentos na janela (moda): **45 min (17×)**, 90 (7×), 30 (5×), 60 (4×) —
  confirma a **grade de 45 min** do `clockmagic.txt` (marks = `01:15+45k`,
  retorno = `00:00+45k`, regressão = `00:15`).
- Match direto (UTC, shift 0) com as listas de `clockmagic.txt`:
  `marks` 13/55, `retorno` 10/55, `regreco` 1/55; com shift +60: `marks` 23/55;
  com shift −60: `retorno` 26/55. Ou seja: as verticais do chart **são** a grade
  45-min do clockmagic, mas desenhadas à mão com jitter e misturando as 3 listas
  (sem preencher todos os slots).

## 3. Teste de edge nas marcas REAIS do chart (janela)

Metodologia idêntica à `ANALISE-BOOM-CLOCK-20261221.md`: excursão 60 min à frente
normalizada por ATR14, baseline = quarter-hours não marcados na mesma janela,
placebo = 2000 sorteios do mesmo tamanho.

- Verticais vermelhas do TV (48 mensuráveis): mean range/ATR **3.421**,
  mediana 3.379, P(≥3 ATR) 56.2%, mean|ret| 1.504 ATR.
- Baseline quarter-hours (n=592): mean **3.615**, mediana 3.124, P(≥3) 53.7%,
  mean|ret| 1.750 ATR.
- **Razão = 0.946**; placebo observado 0.950, p=0.79 (marcas abaixo da média aleatória).

> **Conclusão honesta:** usando as marcas reais desenhadas no TradingView (não a
> grade teórica), **não há edge de magnitude nos horários**: o movimento após as
> verticais é estatisticamente indistinguível (ligeiramente menor) de um quarter-hour
> aleatório. Confirma os 4 baterias anteriores de `ANALISE-BOOM-CLOCK-20261221.md`.

## 4. O que ADICIONA ao estudo (vs análise anterior)

1. **Ground truth das marcas:** agora temos os 762 objetos exatos (tempo, preço,
   cor) — não mais dependência de OCR/visual; permite успо cruzar com o dataset
   sem inventar horários.
2. **Os círculos (entrada/saída do boom_vision):** só **2 na janela recente**
   (2026-12-15 14:30 preto/vermelho, 2026-12-15 19:00 verde `rgba(8,153,129)`);
   os outros 5 são de 2026-11-23 (zona de 3615). Compatível com `boom_vision` =
   sinal raro baseado em estrutura, não no relógio.
3. **Horizontais/trendlines** (39/34, até 17/12): são o mapa de zonas/estrutura
   feito à mão — é aqui que está a leitura do mercado (domínio do VisionMap),
   não na grade de 45 min.

## 5. Próximo passo (estudo, sem entradas)

- Cruzar os **pontos de reação dos círculos/horizontais/trendlines** (preço+tempo
  reais do TV) com o dataset M5 para medir MFE/MAE e verificar se a *estrutura*
  desenhada à mão tem edge (o `boom_vision` teve sinal real mas backtest 6/8 falhou).
- Se quiser, replicar o teste §3 por sessão (Asia/London/NY) e com desconto de spread.
## 6. Adendo — pontos de estrutura desenhada à mão (2026-12-22)

Cruzamento dos pontos (horizontais/trendlines/círculos do TV) na janela com o M5
(range 60min/ATR14): **20 pontos mensuráveis, mean 3.95 ATR, P(≥3 ATR)=75%**
(vs 53.7% do baseline de quarter-hours). Horários de reação concentrados em
**15/12 14:30·16:00·19:00·20:00** e **17/12 00:30·00:45** (os mesmos dias de
grandes movimentos da janela: 15/12 13:15 = 9.85 ATR, 16/12 12:30/12:45 ≈10 ATR).

Leitura: os pontos onde o operador **marcou estrutura** caem em momentos de
maior energia do que as verticais do relógio (3.95 vs 3.42 ATR; 75% vs 56% ≥3).
É consistente com a tese de `ANALISE-BOOM-VISION` e com o handoff
`HANDOFF-BOOM-AULA-EXEMPLO` (§1/§5): **a leitura do mapa/estrutura é o que tem
sinal; a grade clockmagic de 45 min não**. Ressalva: n=20 pontos (não independentes,
vários são extremos do mesmo objeto/dia) — piloto, não prova estatística.

Ferramenta reutilizável (pronta para o próximo chat): `%TEMP%\opencode\tvstore.js`
captura todos os desenhos via `charts-storage` com o perfil logado;
`tv_nBAayVGV_drawings.csv` é a ground truth persistida.
