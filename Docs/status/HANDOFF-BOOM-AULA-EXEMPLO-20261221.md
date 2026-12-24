# HANDOFF — Validação das anotações manuais de `magic/magicboom/aula_exemplo.png`

- **Stream:** A (CEO) — análise só-leitura da imagem da stream B (`magic/**` intocado).
- **Sessão:** 2026-12-21 (sessões 1–5 interrompidas pelo usuário "salve e
  pare"; sessão 4b paralela gravou §3.1 circles; esta grava a sessão 5 =
  pergunta do §2.6f respondida no §2.6g).
- **Nada commitado** nesta sessão (docs só com pedido — §3/§4 do AGENTS).

## 1. Objetivo (pedido do usuário)

Provar que a estratégia manual **boom_vision/clockmagic** mostrada em
`aula_exemplo.png` funciona e é lucrativa. Semântica confirmada pelo usuário:

- **entrada** = círculo **fechado** (filled), **saída** = círculo **aberto** (hollow);
- **vermelho = venda**, **verde = compra** (amarelo = marcação auxiliar, 2 ocorrências);
- as **linhas verticais vermelhas** são os horários "boom" desenhados à mão;
- pergunta do usuário: *"os horários foram editados para −1h?"* (Angola/UTC−1 vs horário da corretora).

Vereditos anteriores em registro (não mudam com esta análise):
`ANALISE-BOOM-CLOCK-20261221.md` → **clockmagic = SEM EDGE** (4 baterias +
placebo P=1,000; **bateria 1b já testou shift −1h**, ratio 0,99–1,00, veredito
inalterado); `ANALISE-BOOM-VISION-20261221.md` → **boom_vision** = sinal real
(controles morrem) mas backtest honesto falhou 6/8 (n=115<150, PF 1,04<1,20).

## 2. Calibração da imagem (CONCLUÍDA e travada)

Imagem: 4890×2061 RGBA, plot x<4790, y≈90–1985 (faixa x≥4795 = eixo de preço).

### 2.1 Eixo Y (preço) — exato

- Labels a cada 121,6 px = $10; **y=181 ↔ 3740**, y=1154 ↔ 3660;
- linha pontilhada do badge y≈1180 ↔ **3657,895** (confirmação);
- escala **12,16 px/$**; `price(y) = 3740 − (y−181)/12.16`.
- Verificação: menor pavio preto y≈1697 → 3615,3 ≈ low do dataset 3613,4 ✓.

### 2.2 Eixo X (tempo) — fit 2D completo (`%TEMP%\opencode\fit2d.py`)

Varredura p ∈ [2,70; 3,05] × t0 ∈ [1050; 1350] sobre envelope de candles
pretos × OHLC do dataset (Dec15–16):

- **melhor: p = 2,955 px/min, t0 = 1218 = 2026-12-15 20:18**, erro mediano
  top **$1,37** / bot **$1,54** (top-10 todos com p≈2,94–2,97, t0≈1211–1224 —
  mínimo nítido, robusto; p=2,80 da hipótese alternativa fica **fora** do top-10);
- `t(x) = 1218 + x/2.955` (minutos desde 2026-12-15 00:00).
- Confirmações: pavio baio x3578–3599 ↔ 16:32–16:40 (low 16:35 = 3613,4 ✓);
  x3860–3862 ↔ 18:05 (low 18:05 = 3614,864 ✓).

### 2.3 Linhas verticais = grade **regreço = main −1h** (RESPOSTA AO USUÁRIO)

- 24 linhas, espaçamento ≈132,4 px = **44,8 min ≈ 45 min** (jitter de desenho
  manual, diffs 129–137 px e 262–270 = 2×); fase **≡15 mod 45**;
- linha x=302 → 22:00 Dez15; linha **sólida** x=701 → **Dec16 00:15**;
- conjunto ≡15 mod 45 = lista **regreço** (`00:15+45k` do `clockmagic.txt`) =
  **main (`01:15+45k`) deslocado −1h**.
- **Conclusão: SIM, as linhas da imagem estão no horário editado −1h**
  (= regreço). Atenção: as baterias já testaram ambos os shifts (0 e −1h) e o
  veredito SEM EDGE não muda — a imagem responde a pergunta do usuário, mas
  não muda o veredito.

### 2.4 Anomália pendente — borda esquerda

Comps pretos finos em y413–490, x21–159 (preço 3716–3721) mapeiam para
20:25–21:12 Dez15, onde o dataset tem highs **3712,7 → 3706,6** (max da janela
19:30–21:30 = **3723,275 às 20:00**). Desvio $5–14. Hipóteses: (a) feature não
é candle (texto/watermark), (b) feed da imagem (OANDA) diverge ali, (c) t0 local.
**Crop salvo e NÃO interpretado:** `%TEMP%\opencode\crop_topleft.png`
(região 0,370–320,560 ampliada 3×). O fit global ($1,37 mediano) mantém
t0=20:18 como melhor explicação — tratar a anomalia como local.

### 2.5 RETOMADA 2026-12-21 (sessão 2) — crop interpretado + eixo do rodapé

**(a) `crop_topleft.png` INTERPRETADO (pendência fechada):** a região
0,370–320,560 ampliada 3× mostra — além das velas pretas — as **anotações
do usuário**: círculo **verde cheio** (entrada buy) em ≈(40,513) → preço
**3712,7**, linha verde até círculo **verde oco** (saída) em ≈(132,385) →
preço **3722,2**, e **círculo vermelho cheio** (entrada sell) em ≈(170,481)
→ 3715,5 com linha vermelha descendo. **Os "comps pretos finos" da anomalia
são velas reais** (bodies/wicks medidos: w=7px, h=10–74px, ex. x125–131
y413–486) — a hipótese (a) "não é candle (texto/watermark)" cai.

**(b) Eixo X CONFIRMADO pelo rodapé (independente do fit de candles):**
21 ticks vermelhos em y1974–1980, dx=265px (89,7 min) / 134px (45,3 min)
→ **p=2,955 px/min** e com t0=1218 caem **todos** em horários ≡15 mod 45
(22:00 · 23:30 · 00:15 · 01:00 · 02:30 · 04:00 … 19:00) — a grade **nativa
do gráfico é a grade regreço (main−1h)**, confirmação independente da
resposta já dada ao usuário. t0≠1218 quebra os labels (daria 21:02, 22:32…).

**(c) Anomalia restante = divergência de feed, NÃO deslocamento de tempo:**
com o fit correto, as velas do trecho x15–460 (20:23–21:54) mostram topo
**3716–3721** onde o dataset tem highs **≤3716,6 caindo para 3706,6** (pico
de $14 em x125–158 ↔ 21:00–21:10: image 3720,7 vs data 3706,6). O pico do
dataset (3723,3 às 20:00–20:10) está **fora da janela da imagem** (x<0,
t0=20:18) e não pode ser conferido. Encaixe alternativo t0≈1160 (−58min)
dá med 0,00 no trecho, mas é **vetado pelos ticks do rodapé** → tratar como
feed OANDA×dataset divergente na janela (a diferença ~$2–6 já notada,
aqui até $14 no spike). Anotações do usuário batem com −1h (entrada 3712,7
= low 19:30 = 3712,6; saída 3722,2 ≈ high 20:00 = 3723,3 — comprar na
baixa/vender na alta = semântica correta) — **coincidência estrutural a
conferir na retomada** (ver §4 item 0).

### 2.6 RETOMADA 2026-12-21 (sessão 3) — item 0: coincidência −1h CONFERIDA

**Resultado do item 0: a coincidência −1h é REAL nas anotações e nas velas
da borda esquerda, mas o eixo do gráfico (ticks + verticais) continua
t0=1218 em toda a largura — há uma quebra estrutural em x≈500 ainda não
explicada. O veredito SEM EDGE não muda (baterias já testaram −1h).**

**(a) Conferência anotação × dataset (com e sem offset −60 min):**

| Anotação | x | preço | eixo (t0=1218) | dataset no eixo | t−60 | dataset t−60 |
|---|---|---|---|---|---|---|
| verde cheio (buy F) | 40 | 3712,7 | 20:31 | H 20:30 = 3712,685 (Δ$0,02) | 19:31 | **L 19:30 = 3712,612 (Δ$0,09)** |
| verde oco (buy H) | 132 | 3722,2 | 21:02 | H = 3706,852 (**Δ$15,4 ✗**) | 20:02 | **H 20:05 = 3721,614 (Δ$0,6); H 20:00 = 3723,275 (Δ$1,1)** |
| vermelho cheio (sell F) | 170 | 3715,5 | 21:15 | H = 3709,569 (**Δ$5,9 ✗**) | 20:15 | **barra 20:15 H 3716,608 / L 3714,799 CONTÉM 3715,5 ✓** |

- 2 de 3 anotações (saída buy, entrada sell) **só batem com −1h** (erram
  $6–15 no eixo); a entrada buy bate nos dois (3712,7 é level tocado como
  low 19:30 **e** high 20:30 — coincidência de nível, não decide).
- Semântica confere: comprar no low 19:30 / vender perto do high 20:00-20:05.

**(b) Fit regional novo (envelope de candles pretos × dataset) — quebra em x≈500:**

- Região esquerda x15–460: melhor **t0=1156–1157** (err med 1,60) vs
  t0=1218 (err 8,49). Livre (t0, off): **t0=1156, off=−0,50, err 1,65** —
  deslocamento de **tempo** explica melhor que deslocamento de preço
  (off livre só = err 4,37).
- Região direita x460+: melhor **t0=1218** (err 2,71); t0=1157 dá err 13,9.
- Varredura por janelas de 100 px: x0–500 → t0 ≈ 1136–1160; x500–4790 →
  t0 ≈ 1213–1225 (**quase constante 1218**) → salto de **+61 min em x≈500**.
- **Coincidência notável:** o dataset **não tem barras 21:55→23:00 de
  Dez15** (gap diário de 65 min — igual Dez10/14/16/17; em Jul2025 o gap
  era 20:55→22:00 = diferença de DST do próprio break). x≈500 ≈ 23:07 no
  eixo (t0=1218) e o salto de t0 (61 min) ≈ comprimento do gap (65 min).
  Hipótese: o gráfico comprime/omite o break diário no meio da imagem, **ou**
  o feed/dataset tem discontinuidade ali.

**(c) Ticks do rodapé — linha localizada com precisão (corrige o `ticks.py`):**

- Os ticks estão em **y1974–1978** (grupos de 4–13 px, dx ≈132 px = 45 min);
  **y1980–1994 = barra vermelha sólida** (n≈4660 px, largura toda) — scripts
  antigos miravam y1980+ e falhavam (só 1 grupo).
- Grupos à esquerda (x=38, 168, 300, 437, 566, 695, 832, 965, 1096…):
  com **t0=1218** caem ≡15 mod 45 (20:30 · 21:15 · 22:00 · 22:45 …);
  com t0=1157 cairiam ≡0 → **a fase do eixo favorece t0=1218 também na
  região esquerda** (falta refazer a checagem formal de fase com os centros
  dos grupos = pendência).

**(d) Contradição aberta (não resolvida — NÃO escrever veredito novo):**

- Eixo (ticks y1974–1978 + linhas verticais) = **t0=1218 em toda a largura**;
- Velas da região esquerda + anotações = **−1 h (t0≈1157)**;
- Salto em x≈500 ≈ gap diário do dataset (65 min).
- Hipóteses vivas: **(A)** divergência de feed (preço) na janela 20:23–21:54
  (§2.5c original); **(B)** deslocamento de tempo −1 h só no trecho esquerdo
  (fit 1,60 vs 8,49 + anotações batem) — impossível num gráfico real sem
  erro de relógio do feed/dataset; **(C)** o gráfico comprime o gap diário e
  ticks/verticais precisam ser reanalisados por segmento.
- Diagnósticos para a próxima: (i) fase formal dos ticks esquerda vs direita
  com centros dos grupos; (ii) cross-correlação envelope×dataset livre
  ±90 min com penalidade, esquerda isolada; (iii) checar se o bloco
  dataset 19:00–21:55 duplica/outro bloco (autocorrelação de preço);
  (iv) interpretar `ovl_left.png` (gerado, não lido).
  → **OS 4 FORAM EXECUTADOS — ver §2.6(f) (retomada sessão 4).**

**(e) Artefatos novos:** `%TEMP%\opencode\ovl_left.png` (overlay verde =
t0=1157 vs magenta = t0=1218 sobre crop x0–620/y300–760 — **interpretado
§2.6f(iv)**), `left_0_600.png`, `topleft_3x.png`, detecção de ticks
(grupos y1974–1978), varredura de gaps do dataset (374 gaps, todos normais:
fim de semana + break diário).

### 2.6f RETOMADA 2026-12-21 (sessão 4) — 4 diagnósticos EXECUTADOS

Script: `%TEMP%\opencode\diag4.py` (venv; 20 grupos de tick y1974–1978;
envelope pretos width≤16; dataset 101034 barras 2025-07-18→2026-12-20).

- **(i) Fase formal dos ticks (Rayleigh):** com **t0=1218** → fase média
  **14,8 min ≡15 mod 45** (r=0,997, p≈0); esquerda x<1600 (n=6) = **15,2**,
  direita (n=14) = 14,6 → **os dois lados na grade ≡15 = mesma grade das 24
  verticais**. Com t0=1157 → 43,8 (≈ grade ≡0, onde não há verticais).
  Cuidado de leitura: o espaçamento dos ticks é múltiplo de 45 min, então
  **qualquer** t0 concentra fase — o que discrimina é a identidade da grade:
  só t0=1218 é compatível com as verticais (§2.3). **Pendência do §2.6(c)
  fechada: eixo t0=1218 em toda a largura, formalmente.**
- **(ii) Cross-correlação envelope×dataset livre ±90 min:** esquerda x15–460
  → melhor **s=−61 (t0=1157), err 1,52** (h 1,07 + b 0,45); com **penalidade
  λ=0,02 e 0,05 → s=−59** (não é overfit de amplitude); s=0 → err 8,34.
  **Controle direito x460–4790 → s=0 (t0=1218), err 2,38** = método válido.
  Confirma §2.6(b) por método independente (3º).
- **(iii) Autocorr do bloco Dec15 19:00–21:55 (36 barras):** melhor match =
  ele mesmo (corr 1,000); top por mad = janelas adjacentes do mesmo dia
  (19:05 mad 1,05; 18:55 mad 1,08); **nenhum bloco duplicado fora** — melhor
  não-adjacente = 2025-09-12 13:15 (corr 0,940 mas **mad $62,65**); mad<2,3
  só em adjacentes/duplicatas do mesmo dia. **Dataset duplicado = REFUTADO.**
- **(iv) `ovl_left.png` interpretado:** o envelope **verde (t0=1157) abraça
  as velas** (top/bot colados no candle); **magenta (t0=1218) deslocado**
  para fora do candle → confirmação visual: esquerda = −61 min.

**Status das hipóteses após os 4 diagnósticos (contradição segue ABERTA,
nenhum veredito novo; SEM EDGE inalterado — baterias já testaram −1h):**

- **(A) divergência de feed (só preço)** → **enfraquece**: tempo vence
  preço (fit livre 1,65 vs 4,37; cross-corr err 1,52 em tempo).
- **(B) deslocamento de tempo −1h só no trecho esquerdo** → **segue a melhor
  explicação dos dados** (3 métodos independentes + anotações batem), mas
  **choca com o eixo** (i): ticks+verticais = 1218 nos dois lados; impossível
  num gráfico real sem erro de relógio do feed/dataset naquela janela.
- **(C) gráfico comprime o gap diário** → **coincidência numérica forte**:
  salto +61 min ≈ gap 65 min; fronteira x≈500: dados esquerdos terminam
  ≈21:52 ≈ início do gap (21:55), direita começa ≈22:53 ≈ fim (23:00) —
  **mas** os labels são lineares (ticks ≡15 dos dois lados, sem pulo de +65)
  e o dado à direita bate com t0=1218 sem offset → **C sozinho não fecha**.
- ~~Próxima pergunta da retomada~~ **RESPONDIDA no §2.6g:** os labels do
  rodapé **pulavam** +60 min (o erro era do referencial, não dos labels) —
  C confirmada no eixo; só depois: `circles3` → P&L.

### 2.6g RETOMADA 2026-12-21 (sessão 5) — pergunta do §2.6f RESPONDIDA: os labels do rodapé PULAM o gap (+60 min)

**(a) Leitura direta dos labels de hora** (`label_montage.png`, 29 labels com
x-ranges; lidos 13): 19:30@173 · 21:00@436 · 00:15@840 · 02:30@1239 ·
07:45@2170 · 08:30@2301 · 10:00@2571 · 10:45@2701 · 14:30@3368 ·
16:00@3633 · 16:45@3766 · 17:30@3898 · 20:30@4428.

- Δx/Δt ≈ **2,95 px/min** em todos os pares **exceto 21:00→00:15**:
  Δx = 404 px = 137 min de eixo para **195 min de relógio** → o relógio
  adianta **+58 ≈ +60 min** (salto exato +60 = 399 px — Δ5 px de jitter).
- Fase dos labels: **pré-gap ≡0 mod 45** (19:30, 21:00), **pós-gap ≡15**
  (00:15, 02:30, 07:45, 10:00…) → pulo de fase **+15 ≡ +60 min** ✓.
- **t0 por leitura direta dos labels: esq = 1113 · dir = 1171** (pulo +58 no
  mesmo x≈460–500 do pulo das velas).

**(b) "Eixo t0=1218 em toda a largura" era CIRCULAR:**
posições de ticks/verticais = grade **uniforme de x** (não codificam salto
de valor); Rayleigh com t0 fixo dá fase ≡15 trivialmente (§2.6f(i)); as
leituras do §2.3 (x=302→22:00, x=701→00:15) derivam do próprio t0=1218.
**§2.6f(i) enfraquece** — o eixo não é evidência contra o pulo.

**(c) Hipótese C CONFIRMADA no eixo:** labels + velas pulam **no mesmo x**
(gap comprimido na imagem). **B dissolve** (não há choque); **A vive só
pela anomalia de preço §2.5c.**

**(d) Anomalia nova — labels = dataset −45 min (constante, não 60):**
offset medido **43,9 min (esq) / 45,3 (dir)** com os ticks. Reenquadramento
das anotações "−1h" do §2.6: no **relógio das velas** (t0=1157) batem **sem
offset** (Δ0–3 min); em relação aos labels estes ficam **−45 min atrás**
(Δ0–4 min). **Aberto:** (1) o `dataset/XAUUSD_M5.csv` pode estar **+45**
(checar origem/fuso do feed); (2) feeds com relógios diferentes; (3) **gap
da imagem = 60 min vs dataset = 65 min** (coerente com os diffs de preço
$2–6 já vistos). Baterias testaram 0 e −1h; **−45 não foi testado** —
veredito novo exige o processo de gate (§2 do AGENTS); aqui só registro.
**SEM EDGE inalterado.**

**(e) Oddidades pendentes:**
- **6× "Wed 16 Dec '26" idênticos** (x518–762, 916–1160, 1449–1687,
  1847–2091, 3043–3288, 4104–4349) + "Wed 16" (1713, 2775, 2909, 4503) +
  "Dec '26" (246, 1313, 2377, 3441, 3970) — **não explicado**; leituras
  `cl_a/b/c` **NÃO confiáveis** (tool embaralhou imagens nesta sessão) →
  **reler os date labels na retomada**.
- ≥8 anotações novas (círculos) visíveis entre x≈400–980, além dos 3 do
  `crop_topleft`.
- Dígitos vermelhos (0,2,0,2,0,0,1,0,1,0) na faixa y1885–1985 —
  significado desconhecido.

**(f) Artefatos da sessão 5:** `label_montage.png` (29 labels + x-ranges),
`date_montage.png` (6× data idêntica), `lab_a/b/full.png`, `tl_0..5.png`,
`jump_candles.png` (velas contínuas na fronteira — gap comprimido, sem seam;
linha sólida x=701 confirmada), `jump_lab.png` (x400–1300 ticks+labels —
**GERADO, NÃO LIDO**), `above_band/l/m/r.png`.

## 3. Extração dos círculos (INCOMPLETA — onde parou)

Cores medidas: vermelho `(255,0,0)`, verde `(0,255,0)`, amarelo `(255,255,0)`
em (1760,904) e (2697,1162); centro de hollow = cinza `(205,205,205)` (fundo do
chart). Círculos tienen diâmetro ≈17–31 px; rim de hollow ≈6,3 px; linhas do
zigzag largura ≈5–6 px; linha sólida ≈10 px.

Feito até agora:

1. **Erosão disco r=6** (só filled, `probe4.py`): 14 verdes/12 vermelhos
   candidatos — mistura de círculos e stubs de linha.
2. **Erosão r=2 + filtro de forma** (`circles.py`/`circles2.py`): 8 círculos
   confiáveis — vermelhos filled (169,479) (1632,773) (1240,780) (3229,1297),
   vermelho hollow (286,634), verde filled (1499,849) (3625,1680), stub
   duvidoso (2723,1949). **Falta:** círculos absorbidos pelas comps gigantes
   do zigzag (ex. green em ≈(3897,1680), red hollow ≈(3495,1665)) e os 2
   amarelos.
3. **Template matching** (`circles3.py`, discos r8–15 + rings, threshold 0,80,
   NMS 16 px): **TIMEOUT 120 s** — `fftconvolve` 4890×2061 × 18 templates ×
   3 cores é lento demais. **Otimizar na retomada:** recortar só a ROI do plot
   (ou reduzir resolução 2×), usar `oaconvolve`, diminuir templates, ou fazer
   janela por região.

### 3.1 RETOMADA 2026-12-21 (sessão 4b) — template matching OTIMIZADO (circles4→6)

**Timeout resolvido:** matched-filter **por componente** (label por cor →
`fftconvolve` só no bbox+pad de cada componente, não na imagem inteira) —
159 templates × dezenas de comps rodam em segundos (`circles4.py`).

Evolução e filtros:

- **circles4** (TH 0,78, NMS 16): 140 dets — **~90 falsos na linha sólida
  x=701** (cor (242,54,69), d8 = 0,81 nela) + artefatos d7 sobre linhas
  (0,79–0,80).
- **circles5** (skip de comps linha + pureza do centro + NMS 20): 51 dets —
  limpa x701 via skip, mas **perdeu o hollow fino (131,386)** (melhor score =
  **r10_8 = 0,935**, rim de 2–3 px estava fora da grade de templates).
- **circles6** (grade completa: discos r7–15 + anéis ro7–25 rim 2–10 = 159
  templates; TH **0,85**; cluster 24 px por cor, rep = melhor score; F/H por
  fill do interior; skip `wid≤14 & hgt≥20`): **112 dets** =
  **65 falsos restantes em x701** (d7 = **0,89** na linha — os segmentos da
  linha entre velas têm bbox que **escapa** do skip; filtro de run testado e
  removido por risco em conectores horizontais) **+ 47 candidatos reais**:

| cor | F | H |
|---|---|---|
| green | 12 | 5 |
| red | 14 | 13 |
| yellow | 2 | 4 (anéis) |

**Achados:**

- **Amarelos = 6 marcas, não 2:** standalone `(1763,900)`, `(2697,1158)` +
  **4 anéis** em volta de entries: `(1239,780)`→rF(1241,779),
  `(1499,849)`→gF(1497,846), `(1632,772)`→rF(1632,773),
  `(3627,1680)`→gF(3625,1677).
- Hollows verde novos: **(131,386)** fino [fecha a pendência do §3.2],
  **(1189,738)** grande (antes classificado F errado — d7 no rim),
  **(393,533)**, (775,605), (4626,943).
- Sequência F→H por cor sugere pares, mas há F sem H visível na faixa
  x1500–3600 (gF1497, gF3625, rF1241/1632/2033/2161/2289…) → ou hollows
  faltando na detecção, ou pareamento não é "próximo H da mesma cor" —
  **conferir na montagem**.
- **Suspeitos p/ conferência:** rH(118,132) e rH(194,132) (y=132, topo),
  rF(3096,1334), rH(3358,1470) (fill 0,47), rH(3184,1452) (fill 0,39).

**Artefatos:** `circles6.json` (47+65) + **montagem
`%TEMP%\opencode\circles6_montage.png` — GERADA, NÃO INTERPRETADA**;
`chk_montage.png`/`chk_yellow6.png`/`chk_c2c3.png`/`chk_right_zone.png`
(verificações pontuais já lidas); crops `chk_g_*` já interpretados.

## 4. Próximos passos exatos (retomada)

0. ~~Conferir a coincidência −1h das anotações~~ **FEITO (§2.6):** a
   coincidência é **real** (saída buy e entrada sell só batem com −1h;
   fit regional esquerda = t0≈1157, direita = t0=1218, quebra em x≈500 ≈
   gap diário do dataset); eixo (ticks+verticais) continua t0=1218 →
   **contradição aberta, hipóteses A/B/C no §2.6(d)** — nada de veredito
   novo; baterias já testaram −1h → **veredito SEM EDGE inalterado**.
   ~~Restam 4 diagnósticos listados no §2.6(d) antes de fechar a questão.~~
   **4 diagnósticos EXECUTADOS (§2.6f, sessão 4):** eixo =1218 formal nos
   dois lados; cross-corr confirma −61 (penalizado −59); dataset duplicado
   **refutado**; `ovl_left` = verde abraça as velas. ~~Contradição segue
   ABERTA~~ → **RESOLVIDA no §2.6g (sessão 5):** labels do rodapé **pulam
   +60 min** no mesmo x≈460–500 → **C confirmada no eixo** (B dissolve; A
   só pela anomalia de preço §2.5c; §2.6f(i) enfraquece — "eixo 1218 em
   toda a largura" era circular). **Labels = dataset −45 min** (nova
   anomalia — checar origem/fuso do CSV; gap imagem 60 vs dataset 65).
   **Pendências da sessão 5:** reler date labels (`cl_a/b/c` não
   confiáveis) + ler `jump_lab.png` + checar offset −45 → depois
   `circles3` → P&L. **SEM EDGE inalterado.**
1. ~~Ler `%TEMP%\opencode\crop_topleft.png`~~ **FEITO (§2.5a)** — são velas
   reais + anotações; anomalia = divergência de feed (§2.5c).
2. ~~Rodar template matching otimizado~~ **PARCIAL (§3.1, sessão 4b):**
   `circles4→6.py` = **47 candidatos + 65 falsos**; pendências:
   (a) **filtrar os 65 falsos em x701** (bbox dos segmentos da linha escapa do
   skip `wid≤14` — medir bbox real ou filtro de run com margem >31 px para
   não matar círculos d≤31); (b) **interpretar `circles6_montage.png`**
   (112 cells — gerada, não lida); (c) confirmar suspeitos rH(118,132),
   rH(194,132), rF(3096,1334), rH(3358,1470), rH(3184,1452).
3. Para cada círculo: `(x,y) → (t,p)` com p=2,955 / t0=1218 → confrontar com o
   pivot real do `dataset/XAUUSD_M5.csv` (H/L da barra em ±5 min, ±$3).
4. **Parear entrada(filled)→saída(hollow) mesma cor em ordem temporal** →
   P&L por trade ($/oz; buy = saída−entrada, sell = entrada−saída) + **distância
   em minutos da entrada até a vertical mais próxima** (teste ±5/±10 min).
   Cuidado §3.1: há F sem H visível na faixa x1500–3600 — pareamento pode
   não ser "próximo H da mesma cor"; conferir na montagem antes de codar.
5. **Relatório honesto ao usuário:** 1 dia de gráfico = piloto, não prova;
   cruzar com o veredito SEM EDGE já registrado; nada de `DECISIONS.md` novo
   sem passar pelo processo de gate (§2 do AGENTS).

## 5. Scripts e artefatos (todos em `%TEMP%\opencode\` salvo exceto onde indicado)

- Calibração/fit: `fit2d.py` (2D — definitivo), `fit.py`, `errscan.py`,
  `verify.py`, `calib.py`, `calib2.py`, `probe_aula.py`, `probe2..9.py`.
  Sessão 3: fit regional/janelas + gaps do dataset + ticks y1974–1978
  (scripts avulsos no Temp, mesmo padrão `fit2d.py`).
  Sessão 4: **`diag4.py`** = os 4 diagnósticos §2.6f (fase Rayleigh dos
  ticks, cross-corr ±90 min com penalidade, autocorr do bloco 19:00–21:55).
  Sessão 5: **`label_montage.png`** (29 labels de hora + x-ranges),
  `date_montage.png` (6× "Wed 16 Dec '26" idênticos), `lab_a.png`/
  `lab_b.png`/`lab_full.png`, `tl_0..5.png`, **`jump_candles.png`**
  (fronteira x≈500 — velas contínuas, gap comprimido, sem seam),
  **`jump_lab.png`** (x400–1300 ticks+labels — **GERADO, NÃO LIDO**),
  `above_band.png` + `above_l/m/r.png`.
- Círculos: `circles.py`, `circles2.py` (erosão r=2), `circles3.py`
  (template matching — timeout), **`circles4.py`** (matched-filter por
  componente — resolveu o timeout), **`circles5.py`** (skip de linha +
  pureza), **`circles6.py`** (grade completa 159 templates, TH 0,85 —
  saída **`circles6.json`** = 47+65; montagem **`circles6_montage.png`
  GERADA, NÃO INTERPRETADA**); verificações pontuais `chk_montage.png`,
  `chk_yellow6.png`, `chk_c2c3.png`, `chk_right_zone.png`, `chk_g_*.png`
  (estes interpretados).
- Crops: `crop_left.png`, `crop_low.png`, `crop_topleft.png` (**interpretado
  §2.5a**), `anom_zoom.png`, `leftzone.png`, `axis_l.png`/`axis_m.png`/
  `axis_r.png` (rodapé — §2.5b), **`left_0_600.png`, `topleft_3x.png`,
  `ovl_left.png` (interpretado §2.6f(iv))**.
- Dados: `dataset/XAUUSD_M5.csv` (Dec15–16 = 552 barras; feed difere da imagem
  em ~$2–6 nos extremos).
- Convenção: venv `.\PythonAI\.venv\Scripts\python.exe`; scripts com
  `-Timeout` alto (o `circles3.py` estourou 120 s; `circles4+` rodam em
  segundos).

## 6. Bloqueios / cuidados

- Não editar `magic/**` (stream B); análise é leitura + arquivos em Temp.
- Sujo alheio intacto: `MQL5/**`, `Dashboard/**`, `Config/**`, `magic/**`,
  `mapnew/`, `a.txt`, `ai.txt`, `_tmp_patch7.py`.
- Nada commitado nesta sessão; docs entram em commit só com pedido do usuário.
