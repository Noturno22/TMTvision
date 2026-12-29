# Legenda — siglas dos estudos de diagonais (VisionMap)

Guia rapido para ler os PNGs/CSVs de `VisionMap/study/diagonais/` e os overlays de trade.

## 1) IDs do mapa (zonemap)
Cada objeto desenhado no mapa recebe um ID por tipo:

| Prefixo | Significado | Exemplo | O que representa |
|---|---|---|---|
| `D<n>` | Diagonal | `D0`, `D5`, `D9` | Linha diagonal (tendencia/canal Gann) numerada na ordem do zonemap. **Nao e um tipo fixo universal**: `D5` de um mapa nao e a mesma linha de outro mapa; o que define a linha sao `angle_deg`/`ratio`/ancora. |
| `H<n>` | Horizontal | `H0` | Nivel horizontal de preco (suporte/resistencia). |
| `V<n>` | Vertical | `V0` | Marcacao vertical de tempo. |
| `N<n>` | Node (no) | `N12` | Cruzamento/intersecao relevante (geralmente diagonal x horizontal/diagonal). |

No overlay de trades, o rotulo ao lado do marcador e o `zone_id` (ex.: `D2`) da zona tocada.

## 2) Diagonal: como ler `angle_deg`, `ratio`, `anchor`
Campos do zonemap (`diagonals[]`):

- `angle_deg`: inclinacao da diagonal no espaco da imagem.
  - **negativo** = preco sobe ao longo da linha (linha ascendente / LTA). Ex.: `-45`, `-26.57`, `-14.04`.
  - **positivo** = preco desce ao longo da linha (linha descendente / LTB). Ex.: `+14.04`, `+26.57`, `+45`, `+75.96`.
- `ratio`: razao de Gann da diagonal (velocidade preco x tempo). Equivalencia pratica:
  - `0.25` = 14.04 deg (lenta)
  - `0.5`  = 26.57 deg
  - `1.0`  = 45.00 deg (1x1)
  - `2.0`  = 63.43 deg
  - `4.0`  = 75.96 deg (rapida)
- `anchor`: origem da projecao (`bot` = ancora embaixo; `top` = ancora em cima). Nos mapas atuais: `bot` -> angulo negativo (sobe), `top` -> angulo positivo (desce).
- `from`/`to`: pontos (x,y) da linha na imagem.

Exemplo real (`zonemap_estudo_reacao.json`):
`D0 -45.0 1.0 bot` | `D1 -26.57 0.5 bot` | `D2 -26.57 0.5 bot` | `D3 -14.04 0.25 bot` | `D4 +14.04 0.25 top` | `D5 +14.04 0.25 top` | `D6 +26.57 0.5 top` | `D7 +26.57 0.5 top` | `D8 +45.0 1.0 top` | `D9 +75.96 4.0 top`.

## 3) Toque e reacao (labels do estudo)
Definicoes (ver `VisionMap/python/labels.py` e `VisionMap/python/touch_audit.py`):

- `touch` (toque): episodio em que o range da barra intersecta a faixa da zona (1 episodio = sequencia continua de contato; `bars_in_touch` = tamanho).
- `lado` (origem do preco): `acima` ou `abaixo` da zona no momento do toque.
- `price_rising`: inclinacao da diagonal no ponto (True = linha sobe / LTA; False = desce / LTB).
- `REJECT`: tocou a zona e rejeitou (moveu >= 0.5*ATR para longe, no lado de origem) antes de romper.
- `BREAK`: fechou do outro lado e permaneceu >= 0.5*ATR por >=2 barras (rompimento confirmado).
- `NONE`: nem rejeicao nem rompimento claro dentro da janela.
- `latencia_bars`: barras ate o evento. `reaction_atr`: deslocamento pos-evento em ATR. `wick_only`: toque so por pavio.

## 4) Direcao (D55 — vies probabilistico, nao regra fixa)
Regra causal testada (D55, para afinar; **nao e veredito**):

- `quadrant` (entrada preferencial): **BUY** quando LTA (`price_rising=True`) e o preco vem de cima (`lado=acima`); **SELL** quando LTB (`price_rising=False`) e vem de baixo (`lado=abaixo`).
- `breakout_filtered` (fora do quadrante, so com confirmacao): rompimento com **RSI** a favor (`rsi14>=50` BUY / `<=50` SELL) **e POC** atras do preco (POC abaixo para BUY, acima para SELL).
- `combined` = `quadrant` ou, se vazio, `breakout_filtered`.

Leitura correta: aumenta a **probabilidade**; nao garante e nao significa "nunca entrar" fora disso. O gate deve ser afinado (limiares RSI/POC, confluencia, regime/TF/angulo).

## 5) Siglas das metricas / overlay de trades
- `R` / `netR`: resultado em unidades de risco (risk unit). `+1R` = ganho igual ao risco; `-1R` = stop.
- `PF` (profit factor): soma dos ganhos / soma das perdas ( >1 melhor).
- `dir_acc` / `dir2`: acerto direcional por first-touch simetrico (alvo=stop=k*ATR), sem label.
- `p50` (D37): saida por alvo/stop em percentil (ATR) da perna; walk 96 barras; SL-first; spread considerado.
- `conf_score`: score de confluencia (0-3) usado para escolher saida p50.

No PNG de trades (`trades_trace_*`):
- marcador = ENTRADA; triangulo para cima = BUY, para baixo = SELL.
- linha = entrada -> saida (alvo/stop/timeout).
- **verde** = trade com `r_net > 0` (win); **vermelho** = `r_net < 0` (loss); cinza = 0.
- marcador cheio = zona diagonal; vazado = horizontal.
- legenda: `entradas win/loss netR` e win-rate por tipo (diagonal x horizontal).

## 6) PNGs novos (D55 combined, 2026-12-29)
Gerados em `VisionMap/output/` (M15 merged ate 2026-12-24, regra `combined`, walk=96, p50, SL-first, spread=0.20):

- `trades_trace_estudo_reacao_COMBINED_D55_20261229.png` — 6 trades, 1 win, net -3.75R.
- `trades_trace_minmap_m15big_COMBINED_D55_20261229.png` — 76 trades, 24 win, net +19.13R.
- `trades_trace_ref_COMBINED_D55_20261229.png` — 86 trades, 28 win, net -0.88R.
- `trades_trace_big_view_COMBINED_D55_20261229.png` — 204 trades, 73 win, net +44.00R.

Obs.: `auto_20260515` nao gerou PNG (zonemap auto sem `source` de imagem). Os numeros batem o CSV `VisionMap/output/d55_direction_test_20261229.csv`.

## 7) Nota de leitura (importante)
- `D9/D4/D6/D5` no estudo_reacao sao as diagonais listadas na secao 2 (ex.: D9 = +75.96deg ratio 4.0, muito inclinada). Stops "inaceitaveis" vistos nos PNGs antigos indicam que **direcao** (D55) ajuda, mas o **stop/gestao** ainda precisa de gate/afinacao (confirmacao RSI+POC+cruzamento de media+toque, e atencao a proxima diagonal que pode inverter/continuar o vies). Isso e materia de afinacao, nao de descarte do vies.
