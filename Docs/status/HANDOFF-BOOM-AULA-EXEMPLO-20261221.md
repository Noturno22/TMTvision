# HANDOFF — Validação das anotações manuais de `magic/magicboom/aula_exemplo.png`

- **Stream:** A (CEO) — análise só-leitura da imagem da stream B (`magic/**` intocado).
- **Sessão:** 2026-12-21, interrompida pelo usuário ("PARAR SALVAR PARA CONTINUAR DEPOIS").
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

## 4. Próximos passos exatos (retomada)

0. **(novo) Conferir a coincidência −1h das anotações** (§2.5c): entrada
   3712,7 = low 19:30 e saída 3722,2 ≈ high 20:00 — se for real (e não
   acaso do feed), as anotações do usuário foram feitas em relógio −1h
   **e** batem com o dataset; decidir se isso muda alguma coisa no
   veredito (as baterias já testaram −1h → provável que não).
1. ~~Ler `%TEMP%\opencode\crop_topleft.png`~~ **FEITO (§2.5a)** — são velas
   reais + anotações; anomalia = divergência de feed (§2.5c).
2. **Rodar template matching otimizado** (ROI/oaconvolve) para achar **todos**
   os círculos (filled + hollow, vermelho/verde/amarelo).
3. Para cada círculo: `(x,y) → (t,p)` com p=2,955 / t0=1218 → confrontar com o
   pivot real do `dataset/XAUUSD_M5.csv` (H/L da barra em ±5 min, ±$3).
4. **Parear entrada(filled)→saída(hollow) mesma cor em ordem temporal** →
   P&L por trade ($/oz; buy = saída−entrada, sell = entrada−saída) + **distância
   em minutos da entrada até a vertical mais próxima** (teste ±5/±10 min).
5. **Relatório honesto ao usuário:** 1 dia de gráfico = piloto, não prova;
   cruzar com o veredito SEM EDGE já registrado; nada de `DECISIONS.md` novo
   sem passar pelo processo de gate (§2 do AGENTS).

## 5. Scripts e artefatos (todos em `%TEMP%\opencode\` salvo exceto onde indicado)

- Calibração/fit: `fit2d.py` (2D — definitivo), `fit.py`, `errscan.py`,
  `verify.py`, `calib.py`, `calib2.py`, `probe_aula.py`, `probe2..9.py`.
- Círculos: `circles.py`, `circles2.py` (erosão r=2), `circles3.py`
  (template matching — **timeout, precisa otimizar**).
- Crops: `crop_left.png`, `crop_low.png`, `crop_topleft.png` (**interpretado
  §2.5a**), `anom_zoom.png`, `leftzone.png`, `axis_l.png`/`axis_m.png`/
  `axis_r.png` (rodapé — §2.5b).
- Dados: `dataset/XAUUSD_M5.csv` (Dec15–16 = 552 barras; feed difere da imagem
  em ~$2–6 nos extremos).
- Convenção: venv `.\PythonAI\.venv\Scripts\python.exe`; scripts com
  `-Timeout` alto (o `circles3.py` estourou 120 s).

## 6. Bloqueios / cuidados

- Não editar `magic/**` (stream B); análise é leitura + arquivos em Temp.
- Sujo alheio intacto: `MQL5/**`, `Dashboard/**`, `Config/**`, `magic/**`,
  `mapnew/`, `a.txt`, `ai.txt`, `_tmp_patch7.py`.
- Nada commitado nesta sessão; docs entram em commit só com pedido do usuário.
