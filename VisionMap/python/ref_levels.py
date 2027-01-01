"""Calibração por mapa: níveis REF + âncoras de tempo (D16).

Ground truth da Fase 0 (gate D2/D10):
- `REF_LEVELS`: 26 níveis transcritos à mão de `magic/mapa até 21 dez.png`
  (original em `PythonAI/tests/test_gann_map.py:13-19`; copiado para o
  VisionMap ser autocontido — D15).
- `REF_LEVELS_BIG_VIEW`: 19 rótulos transcritos do `magic/mapa big view.png`
  (o fit ref-driven do principal não serve para mapas com refs esparsos —
  ver `HANDOFF-REF-BIGVIEW.md`; decisão D16).
- `REF_LEVELS_BIGMAP`/`TIME_ANCHORS_BIGMAP`: 16 caixas pretas do eixo de
  preço + 11 âncoras do eixo de datas de `magic/bigmap até 2030.png`
  (mapa-mãe do XAUUSD até 2030; medição 2026-12-18; fit s/px=224238.6,
  0.3853 px/dia ≈140.7 px/ano, resíduo máx 1.24px ≈0.5 dia).
- Passo 2 (2026-12-20, `HANDOFF-VISIONMAP-DIAGONAIS-PASSO2-20261220.md`):
  3 mapas de diagonais de `magic/diagonais/` — M5 (2 linhas), M15 (5) e
  M30 (7) — com `REF_LEVELS_M5/M15/M30`, `TIME_ANCHORS_M5/M15/M30` e
  `ROI_OVERRIDES` novos. Taxa do fit = 1.00 nos 3 (evidência OCR +
  matching de string inteira + interpolação no handoff §3).
- Fase 2 (2026-12-20, `HANDOFF-FASE2-CALIBRACAO-M5H1-20261220.md`): mapa
  4h `magic/diagonais/new estudo.png` — `REF_LEVELS_NEW_ESTUDO` (5 linhas,
  OCR + consistência linear do fit), `TIME_ANCHORS_NEW_ESTUDO` (8 caixas
  pretas do eixo de datas; 3 com data oculta resolvida pelo fit x↔índice
  H1, resíduo máx 1.35px) e `ROI_OVERRIDES` (y0=46 p/ incluir a linha
  y50-53; needle único, sem colisão).
- **Ordem dos needles importa:** o stem do M5 (`mapa estudi de reacao a
  linhas`) é *prefixo* do stem do M15 (`... - continue`) — o needle do
  M15 DEVE vir antes do M5 em `_MAP_DISPATCH`/`ROI_OVERRIDES` (match =
  `needle in key`, primeira ocorrência vence).
- Minmap M5 (2026-12-20, `HANDOFF-MINMAP-M5-20261220.md`): mapa TradingView
  5min `magic/Minmap_m5/m5.png` (1322x699, janela 17-19/12/2026) —
  `REF_LEVELS_MINMAP_M5` (11 refs do eixo esquerdo; lstsq y→preço
  a=-0.143370 b=3723.5557, resíduo máx 0.63px; o badge vermelho do preço
   atual y=456 ficou de fora) e `TIME_ANCHORS_MINMAP_M5` (7 âncoras do
   rodapé — só a sessão contínua de 18/12; as 3 de gap valem no relógio
   de parede e ficam em `TIME_ANCHORS_MINMAP_M5_WALLCLOCK_ONLY`; x =
   posição do TICK, lstsq resíduo máx 0.49px, escala
   0.53634 px/min = 2.682 px/barra M5 — ver comentário acima das âncoras
   p/ a conversão texto→tick). O rótulo cortado da borda esquerda
  (lê "18:25" mas o fit coloca 19:25 — Δ60min) foi EXCLUído. Needle "m5" =
  stem do arquivo; único em `magic/**` (nenhum outro stem contém "m5";
  "m30" não casa).
- Estudo reação 23–24/12 (2026-12-25,
  `VisionMap/study/diagonais/estudo de reação em diagonais (vermelho) e
  resistencia e suporte.png`, 1319x703): `REF_LEVELS_ESTUDO_REACAO`
  (11 linhas h do eixo direito — lstsq y→preço a=-0.156795 b=3673.8658,
  resíduo máx 0.56px rms 0.31px; a 12ª caixa preta y=669.37 = literal
  3567.613 confirmado por recorte, mas NÃO tem linha horizontal e fica
  8.28px fora do fit de 11 = rótulo flutuante (hipótese last-price),
  excluída como o badge vermelho 3636.758 e os rótulos cinza de tick),
  `TIME_ANCHORS_ESTUDO_REACAO` (6 caixas do rodapé, tick = centro da
  caixa; literais confirmados — o plano dizia 05:15 mas a imagem mostra
  **05:00**, único que fecha o fit) e `ROI_OVERRIDES`
  ((0,0,1264,675): detect_chart_roi devolve x1=1073 e corta o eixo de
  preço — caixas começam em x=1266, calha em 1265, rodapé em y≥677).
  **Parada diária ~1h no eixo** (21:45→05:00 = 196px = 6.27h trading vs
  7.25h wall = eixo é tempo de barras, 22:00–23:00 comprimido): fits
  por dia 31.264/31.221 px/h (resid ≤0.20px), os 6 juntos no wall-clock
  = 30.193 px/h resid máx 14.43px ≈27.6min (melhor reta única; dia
  sozinho erraria ~59min no outro) — quando o dataset cobrir 23–24/12,
  `fit_x_by_bar` ajusta os 6 por índice de barra (≈2.605 px/bar M5,
  linear) com resíduo ~0.
- Minmap M15 grande (2026-12-26,
  `HANDOFF-TOUCH-AUDIT-GRANDE-M15-20261225.md` §7): mapa
  `magic/Minmap_m15/XAUUSD_M15 17.12 TO 25.12.2026 .png` (1319x703,
  janela 17–25/12/2026, nonce 280feb26) — `REF_LEVELS_MINMAP_M15_BIG`
  (16 linhas h do eixo — 14 pretas full-width + as 2 bordas do retângulo
  R/S; lstsq y→preço a=-0.236430 b=3723.987, resíduo máx 0.479px rms
  0.222) e `TIME_ANCHORS_MINMAP_M15_BIG` (6 rótulos sólidos do rodapé,
  centro do texto = centro de barra inteiro, resid 0.266px,
  2.405056 px/bar M15) + `ROI_OVERRIDES` (0,0,1264,675). Convenção do
  rodapé = centro do TEXTO (centro-caixa dá resid 1.7px); blue2
  25/12 06:30 (pill da hora atual) fora do índice do CSV = excluída.
- Cort 1 (2026-12-30, teste IA diagonais+horizontais em USD): mapa
  `magic/Bigmap2030/Cort 1.png` (1287x546, XAUUSD 1D OANDA, janela
  04/12/2023 → ~fev/2025) — `REF_LEVELS_CORT1` (4 caixas pretas do
  eixo de preço 2610.291/2587.495/2275.070/2010.558; y = centro das
  linhas 122/134/299/440, lstsq y→preço a=-1.886711 b=2840.1730,
  resíduo máx 0.52px; nas 2 caixas isoladas o centro da caixa dá
  0.06px) e `TIME_ANCHORS_CORT1` (4 caixas pretas do rodapé —
  "Mon 04 Dec '23"/"Mon 22 Apr '24"/"Tue 18 Jun '24"/"Tue 31 Dec '24",
  centros x=64.5/431.0/587.0/1112.5; as 4 verticais desenhadas batem
  com elas em ≤1.5px). O eixo é tempo de BARRAS (dias úteis, fds
  comprimido): fit x↔dias úteis resid máx 1.26px vs 4.28px no
  relógio de parede — overlay/touch usam `fit_x_by_bar` com o dataset
  M15 cobrindo a janela (calendário só como fallback). `ROI_OVERRIDES`
  (0,0,1227,514): detect_chart_roi devolve x1=1110 (para na vertical
  de 31/12) e corta o eixo de preço (caixas em x≥1229), as linhas h
  (que terminam em x=1227) e as diagonais; y1=514 antes das caixas de
  data (y≥517). Needle "cort 1" único (varredura 2026-12-30).
- `map_calibration(path)` devolve `(ref_levels, time_anchors)` por mapa;
  default = mapa principal.
"""
from pathlib import Path

REF_LEVELS = [
    3854.275, 3839.676, 3826.315, 3800.340, 3782.555, 3768.453,
    3747.545, 3729.477, 3712.269, 3696.367, 3676.381, 3667.243,
    3641.010, 3622.692, 3613.750, 3597.699, 3580.000, 3560.000,
    3547.943, 3534.595, 3513.555, 3498.300, 3481.199, 3463.323,
    3440.000, 3426.918,
]

# 19 caixas de rótulo do big view (20 linhas h; y=413 tem DUAS caixas —
# 3667.165 preta + 3670.575 cinza — e 563/569 não têm rótulo legível).
# Resíduo do fit y→preço com os 19 pontos: máx |3.2| < 10 (transcrição ok).
REF_LEVELS_BIG_VIEW = [
    4228.589, 4197.145, 3962.441, 3909.175, 3827.640,
    3744.792, 3727.163, 3691.521, 3670.575, 3667.165,
    3646.684, 3626.645, 3608.050, 3588.118, 3562.043,
    3507.173, 3487.836, 3472.469, 3445.004,
]

# Aula "1. XUUSD h1 ..." (diagonais 2026-12-18): 13 refs do eixo direito.
# Montagem + fit de extrapolação (a=-1.158917, b=4131.5025) arbitrou leituras
# deslocadas 1 caixa; fit full 12 pts (sem a tracejada y=373) resíduo máx 4.96.
# Não reusar REF_LEVELS_BIG_VIEW (divergem em 3745/3667/3588).
REF_LEVELS_XUUSD_AULA = [
    3962.441, 3909.175, 3827.640, 3745.732, 3727.363, 3698.830,
    3693.521, 3667.365, 3646.684, 3626.645, 3608.050, 3588.338, 3562.042,
]

# Bigmap até 2030: 16 caixas pretas do eixo de preço (medição 2026-12-18;
# caixas cinzas do eixo — 5500/5000/.../2500 e o preço atual 3697.860 —
# não têm linha desenhada e ficam de fora; resíduo do fit y→preço ≤3px).
REF_LEVELS_BIGMAP = [
    5602.181, 5266.821, 5196.913, 4930.856, 4799.047, 4600.594,
    4401.828, 4269.805, 4107.119, 3952.466, 3606.718, 3204.338,
    2942.508, 2610.291, 2281.957, 2007.940,
]

# Diagonais M5 (`mapa estudi de reacao a linhas.png`, 1275x536): 2 linhas
# ref; fit y→preço a=-0.149977 step=25.721, 2/2 rate=1.00, max dy 0.00px.
REF_LEVELS_M5 = [
    3693.521, 3667.800,
]

# Diagonais M15 (`... - continue.png`, 1288x574): 5 linhas ref;
# fit a=-0.250957 step=23.418, 5/5 rate=1.00, max dy 0.24px.
REF_LEVELS_M15 = [
    3722.430, 3693.521, 3667.684, 3646.684, 3626.645,
]

# Diagonais M30 (`1. XUUSD m30 - boas reaçõ es....png`, 1293x547): 7 linhas
# ref; fit a=-0.399003 step=20.360, 7/7 rate=1.00, max dy 0.44px.
REF_LEVELS_M30 = [
    3745.732, 3727.363, 3693.521, 3667.365, 3646.684,
    3626.645, 3608.050,
]

# Fase 2 4h (`new estudo.png`, 1285x543): 5 linhas h; OCR confirmou 4228.589
# (o "4278" ambíguo quebra o fit linear — resíduo ≤1.3px com 4228), 4167.409,
# 3962.441, 3909.175 e 3827.640; grid cinza do TV e badge 3865.700 (preço
# atual) excluídos.
REF_LEVELS_NEW_ESTUDO = [
    4228.589, 4167.409, 3962.441, 3909.175, 3827.640,
]

# Minmap M5 (`Minmap_m5/m5.png`, 1322x699): 11 linhas h do eixo esquerdo,
# detectadas com o ROI (1,1,1264,678) — as 12ª (y=456) é o badge vermelho do
# preço atual (3656.931) e fica de fora. lstsq y→preço: a=-0.143370,
# b=3723.5557, resíduo máx 0.63px (o pior é 0.09$); y=670.5 confirmada como
# ref de verdade (tirá-la não muda o fit: a=-0.143353, máx 0.65px).
REF_LEVELS_MINMAP_M5 = [
    3719.380, 3711.678, 3703.935, 3696.357, 3688.697, 3682.392,
    3673.357, 3664.166, 3650.371, 3642.653, 3627.413,
]

# Estudo reação 23–24/12 (`estudo de reação em diagonais (vermelho) e
# resistencia e suporte.png`, 1319x703): 11 linhas h do eixo direito
# (9 pretas + 2 cinzas y=96/288 — ambas com suporte full-width em
# dark<180, que é o threshold do detector). Ordem = y crescente.
# lstsq y→preço: a=-0.156795 b=3673.8658, resíduo máx 0.56px rms 0.31px.
# FORA: 12ª caixa y=669.37 (literal 3567.613 confirmado; 8.28px fora do
# fit, sem linha horizontal = rótulo flutuante), badge vermelho 3636.758
# e rótulos cinza de tick do eixo (3616.000/3596.000/…).
REF_LEVELS_ESTUDO_REACAO = [
    3669.012, 3658.707, 3643.500, 3628.539, 3618.172, 3605.719,
    3598.052, 3593.014, 3582.963, 3580.030, 3577.218,
]

# Âncoras de tempo da aula (pixels medidos; caixas B1/B3/B4 centradas ±0.2 px).
TIME_ANCHORS_XUUSD_AULA = [
    (53.0, "2026-11-09T00:00:00+00:00"),
    (141.7, "2026-11-10T00:00:00+00:00"),
    (505.5, "2026-11-16T01:00:00+00:00"),
    (592.5, "2026-11-17T00:00:00+00:00"),
    (681.5, "2026-11-18T00:00:00+00:00"),
    (772.0, "2026-11-19T00:00:00+00:00"),
    (846.5, "2026-11-19T19:00:00+00:00"),
    (948.0, "2026-11-22T23:00:00+00:00"),
    (1042.0, "2026-11-24T00:00:00+00:00"),
    (1132.0, "2026-11-25T00:00:00+00:00"),
]

# Diagonais M5: px = centro da caixa/linha vertical do eixo de datas.
# Validado contra dataset/XAUUSD_M15.csv: 92.5px/3h (gap 22:00h 61.5px = 24
# barras M5 ✓); âncoras >2026-12-15 04:45 ficam fora do índice do dataset
# (touch_audit._bar_position → None) e são puladas — sobram 4 válidas.
TIME_ANCHORS_M5 = [
    (214, "2026-12-14T18:00:00+00:00"),
    (306.5, "2026-12-14T21:00:00+00:00"),
    (368, "2026-12-15T00:00:00+00:00"),
    (460, "2026-12-15T03:00:00+00:00"),
    (552.5, "2026-12-15T06:00:00+00:00"),
    (644.5, "2026-12-15T09:00:00+00:00"),
    (738, "2026-12-15T12:00:00+00:00"),
    (830, "2026-12-15T15:00:00+00:00"),
    (922, "2026-12-15T18:00:00+00:00"),
    (1014, "2026-12-15T21:00:00+00:00"),
    (1107.5, "2026-12-16T00:00:00+00:00"),
    (1196, "2026-12-16T03:00:00+00:00"),
]

# Diagonais M15: 40.5px/3h = 3.375 px/barra M15 ✓ (dataset seg–qui 92 barras,
# sex 88, sáb 0, dom 4 abre 23:00 — eixo = índice de barra, fds ausente).
TIME_ANCHORS_M15 = [
    (101, "2026-12-14T13:30:00+00:00"),
    (234, "2026-12-15T00:00:00+00:00"),
    (274.5, "2026-12-15T03:00:00+00:00"),
    (316.5, "2026-12-15T06:00:00+00:00"),
    (358, "2026-12-15T09:00:00+00:00"),
    (400.5, "2026-12-15T12:00:00+00:00"),
    (442.5, "2026-12-15T15:00:00+00:00"),
    (483.5, "2026-12-15T18:00:00+00:00"),
    (553.5, "2026-12-16T00:00:00+00:00"),
    (594.5, "2026-12-16T03:00:00+00:00"),
    (636.5, "2026-12-16T06:00:00+00:00"),
    (678, "2026-12-16T09:00:00+00:00"),
    (720.5, "2026-12-16T12:00:00+00:00"),
    (761.5, "2026-12-16T15:00:00+00:00"),
    (803.5, "2026-12-16T18:00:00+00:00"),
    (873, "2026-12-17T00:00:00+00:00"),
    (914, "2026-12-17T03:00:00+00:00"),
    (956, "2026-12-17T06:00:00+00:00"),
    (998, "2026-12-17T09:00:00+00:00"),
    (1039.5, "2026-12-17T12:00:00+00:00"),
    (1081.5, "2026-12-17T15:00:00+00:00"),
    (1123.5, "2026-12-17T18:00:00+00:00"),
    (1165, "2026-12-17T21:00:00+00:00"),
    (1207, "2026-12-18T00:00:00+00:00"),
]

# Diagonais M30: sem XAUUSD_M30.csv — gap inferido do M15 (597→825 = 92
# barras sex × 2.478 = 228px ✓; 825+44×2.4565 ≈ 933 ≈ 934 primeira barra
# dom 12/20 23:00 ✓; 1062→1142 = 32 barras (16h) = 80px ✓).
TIME_ANCHORS_M30 = [
    (62, "2026-12-09T07:00:00+00:00"),
    (141, "2026-12-10T00:00:00+00:00"),
    (254, "2026-12-11T00:00:00+00:00"),
    (423.5, "2026-12-14T12:00:00+00:00"),
    (597, "2026-12-16T00:00:00+00:00"),
    (721, "2026-12-17T02:00:00+00:00"),
    (825, "2026-12-18T00:00:00+00:00"),
    (933, "2026-12-20T23:00:00+00:00"),
    (1062, "2026-12-22T00:00:00+00:00"),
    (1142, "2026-12-22T16:00:00+00:00"),
]

# Fase 2 4h: 8 caixas pretas do eixo de datas de `new estudo.png`. As 5
# primeiras legíveis direto (OCR/visual); b6/b7/b8 tinham a data coberta pelas
# caixas vizinhas — resolvidas pelo fit x↔índice do dataset XAUUSD_H1
# (escala 1.653 px/barras H1, resid máx 1.35px, rms 0.66px): centro medido
# pelo fim do texto (b6/b7) e pelo tick+borda (b8). b6/b7/b8 batem ≤3px com
# 2026-11-10 18:00 / 11-12 18:00 / 11-13 22:00.
TIME_ANCHORS_NEW_ESTUDO = [
    (146.5, "2026-10-07T21:00:00+00:00"),
    (304.5, "2026-10-14T01:00:00+00:00"),
    (494.5, "2026-10-21T01:00:00+00:00"),
    (736.5, "2026-10-29T09:00:00+00:00"),
    (977.0, "2026-11-06T18:00:00+00:00"),
    (1055.0, "2026-11-10T18:00:00+00:00"),
    (1131.0, "2026-11-12T18:00:00+00:00"),
    (1173.5, "2026-11-13T22:00:00+00:00"),
]

# Minmap M5: x = posição do TICK no eixo (não o centro do texto). Duas
# convenções de rótulo coexistem no rodapé — medir as duas e converter p/ tick:
#   * caixas pretas (centro do texto de hora medido): tick = centro_texto − 36,25
#     (a caixa fica à direita do tick; na vermelha, v-line em 634,5 vs texto 671,5);
#   * rótulos cinza sem caixa (22:00, dia "18", 07:30): tick = centro_texto.
# lstsq x↔tempo: a = 111,869 s/px = 0,53634 px/min = 2,682 px/barra M5,
# resíduo máx 0,49px nos 10 pontos medidos. Confirmações: as 10 v-lines do
# rodapé caem todas nos ticks previstos (426 → 08:30 e 951,5 → 00:49 batem com
# os 2 rótulos ilegíveis), e a vertical vermelha 634,5 ↔ 15:00.
#
# SÓ 7 ENTRAM NA LISTA: `touch_audit.fit_x_by_bar` ajusta x ~ BARRA_INDEX, e
# bar_index NÃO é linear no tempo quando há gap (parada diária 22:00–23:00 e
# fim de semana). Medido em 2026-12-20:
#   10 âncoras (c/ sábado)      → slope 3,2587  resid máx 188,97 px  ✗
#    8 âncoras (c/ 17/12 22:00) → slope 2,7278  resid máx  20,36 px  ✗
#    7 âncoras (só 18/12)       → slope 2,6813  resid máx   0,42 px  ✓ (=2,6817 esperado)
# Os 3 fora (17/12 22:00 = parada diária; 19/12 04:05 e 07:30 = sábado, sem
# barras) continuam MEDIDOS e válidos no relógio de parede (fit_time_scale dá
# o MESMO slope com eles — ficam registrados aqui p/ reuso) e por isso NÃO
# entram: só poluiriam o fit por barra. `fit_time_scale` com os 7 extrapola
# x=1 e x=1264 na mesma reta (time_range do zonemap inalterado).
# Excluído também: rótulo cortado da borda esquerda (lê "18:25", tick≈5,4,
# mas o fit coloca 19:25 ali — Δ60min; rótulo de borda deslocado).
# TODAS as âncoras são > 2026-12-15 (fim do dataset antigo) — válidas desde o
# refresh de 2026-12-20 (HANDOFF-MINMAP-M5 §3).
TIME_ANCHORS_MINMAP_M5 = [
    (152.5, "2026-12-18T00:00:00+00:00"),
    (213.75, "2026-12-18T01:55:00+00:00"),
    (321.25, "2026-12-18T05:15:00+00:00"),
    (509.25, "2026-12-18T11:05:00+00:00"),
    (635.25, "2026-12-18T15:00:00+00:00"),
    (761.25, "2026-12-18T18:55:00+00:00"),
    (843.75, "2026-12-18T21:30:00+00:00"),
]
# Medidos, válidos no relógio de parede, FORA da lista (gap p/ o bar_index):
#   (88.0,   "2026-12-17T22:00:00+00:00"),  # parada diária 22:00–23:00
#   (1056.25,"2026-12-19T04:05:00+00:00"),  # sábado — sem barras
#   (1166.0, "2026-12-19T07:30:00+00:00"),  # sábado — sem barras
#   (464.0,  "2026-12-18T08:30:00+00:00"),  # rótulo ilegível (v-line 426)
#   (985.0,  "2026-12-19T00:50:00+00:00"),  # rótulo ilegível (v-line 951,5)
TIME_ANCHORS_MINMAP_M5_WALLCLOCK_ONLY = [
    (88.0, "2026-12-17T22:00:00+00:00"),
    (1056.25, "2026-12-19T04:05:00+00:00"),
    (1166.0, "2026-12-19T07:30:00+00:00"),
]

# Estudo reação 23–24/12: 6 caixas pretas do rodapé (tick = centro da
# caixa; a 1ª é cortada na borda esquerda, caixa full −52..59 → c=3.5,
# consistente com o fit resid 0.16px). Literais confirmados por recorte:
# o plano dizia 05:15 mas a imagem mostra **05:00** (único que fecha
# 31.264 px/h no grupo do 23/12). O eixo comprime a parada diária
# ~1h (21:45→05:00 = 6.27h trading vs 7.25h wall): fits por dia
# 31.264/31.221 px/h (resid ≤0.20px); os 6 juntos no wall-clock =
# 30.193 px/h resid máx 14.43px ≈27.6min = melhor reta única p/ o
# fallback (dia sozinho erraria ~59min no outro dia). Dataset M15 fecha
# 2026-12-20 23:00 → ainda NÃO cobre estas âncoras (fit_x_by_bar = None,
# overlay cai no wall-clock); quando cobrir, o ajuste por índice de barra
# é linear (≈2.605 px/bar M5) e os 6 entram com resíduo ~0.
TIME_ANCHORS_ESTUDO_REACAO = [
    (3.5, "2026-12-23T02:45:00+00:00"),
    (269.0, "2026-12-23T11:15:00+00:00"),
    (597.5, "2026-12-23T21:45:00+00:00"),
    (793.5, "2026-12-24T05:00:00+00:00"),
    (926.5, "2026-12-24T09:15:00+00:00"),
    (1074.5, "2026-12-24T14:00:00+00:00"),
]

# Minmap M15 grande (`Minmap_m15/XAUUSD_M15 17.12 TO 25.12.2026 .png`,
# 1319x703): 16 linhas h do eixo — 14 pretas full-width (dark<60 com
# suporte >=300 em x300..1000) + as 2 bordas do retângulo R/S (topo 1px
# em y596, base 2px em y607-608; fill cinza + tracejado magenta y602
# não são linha). Literais de price_boxes/labels/bands (nonce 280feb26);
# FORA: badges3.590.309 (flutuante, sem linha), 3.643.436 (preço atual),
# 3.636.758 (vermelho, suporte 306<400), 3.570.782 (azul, sem linha) e
# ticks cinza do eixo (3.710,000/3.690,000/3.650,000/…).
# lstsq y→preço (centro-de-pixel): a=-0.236430 b=3723.987, resíduo máx
# 0.479px rms 0.222. A borda base entrou com y=608.93: o literal
# 3580.030 é confirmado pelo rótulo do eixo (centro 609.0) e pelo fit
# das outras 15 (608.93); o centro geométrico da borda de 2px (608.0)
# daria 0.80px — borda do retângulo não é a linha de preço. 3593.014
# entrou com y=554.07 (centro subpixel da preta554 + antialias553).
REF_LEVELS_MINMAP_M15_BIG = [
    3719.380, 3706.926, 3694.030, 3681.671, 3669.012, 3658.707,
    3643.500, 3628.539, 3618.172, 3605.719, 3598.052, 3593.014,
    3582.963, 3580.030, 3577.218, 3567.613,
]

# Cort 1 (`magic/Bigmap2030/Cort 1.png`, 1287x546): 4 caixas pretas do
# eixo de preço (medição 2026-12-30; rótulos conferidos nos recortes).
# y = centro da linha desenhada (122/134/299/440; a 2587.495 é
# tracejada, ocupa só a linha y=134): lstsq y→preço a=-1.886711
# b=2840.1730, resíduo máx 0.52px (centro das caixas isoladas 300.0/
# 440.5 dá 0.06px). FORA: rótulos cinza do eixo (2750.000/2550.000/…)
# que não têm linha desenhada.
REF_LEVELS_CORT1 = [
    2610.291, 2587.495, 2275.070, 2010.558,
]

# Minmap M15 grande: 6 rótulos SÓLIDOS do rodapé, tick = centro do TEXTO
# (convenção centro-caixa dá resid máx 1.718px; centro-texto = 0.266px).
# Todos caem em índice de barra INTEIRO (1886/1929/1972/2057/2149/2249)
# = literais conferidos pelo fit conjunto; slope 2.405056 px/bar M15,
# x=0 → 17/12 ~16:37 (o rótulo 18:00 do usuário fica em x=13.3 =
# margem esquerda do plot). FORA da lista: rótulos cortados (F01L1/L2,
# F03L1/L3/L4 — x derivado do fit, sem informação nova) e blue2
# 25/12 06:30 (pill da hora atual, fora do índice do CSV = fit ignora).
# A parada diária ~1h não polui: o fit é por ÍNDICE DE BARRA (sólidos
# de 18/12 a 24/12, 6 dias, resid máx 0.266px = linear).
TIME_ANCHORS_MINMAP_M15_BIG = [
    (218.0, "2026-12-18T16:15:00+00:00"),
    (321.0, "2026-12-21T04:00:00+00:00"),
    (424.5, "2026-12-21T14:45:00+00:00"),
    (629.0, "2026-12-22T13:00:00+00:00"),
    (850.0, "2026-12-23T13:00:00+00:00"),
    (1091.0, "2026-12-24T15:00:00+00:00"),
]

# Cort 1: 4 caixas pretas do eixo de datas (centro da caixa = tick;
# medição 2026-12-30, literais conferidos nos recortes). As 4 verticais
# desenhadas (x=64/431 tracejada/586/1112) batem com os ticks em
# ≤1.5px. O eixo é tempo de BARRAS (dias úteis; fds ausentes): fit
# x↔dias úteis (feriados US) resid máx 1.26px; fit no relógio de
# parede dá 4.28px (04/12→22/04) — usar fit_x_by_bar com o dataset
# M15 que cobre a janela (2023-11→2025-03).
TIME_ANCHORS_CORT1 = [
    (64.5, "2023-12-04T00:00:00+00:00"),
    (431.0, "2024-04-22T00:00:00+00:00"),
    (587.0, "2024-06-18T00:00:00+00:00"),
    (1112.5, "2024-12-31T00:00:00+00:00"),
]

# Override de ROI por mapa (D17): detect_chart_roi acha x1=843 na aula porque
# a linha vertical do professor (x=844, col_den=0.934) engana a borda direita;
# gráfico real termina em x=1137 (gap 0.01 em 1138). Só (x0,y0,x1,y1) — y1=552
# é estável (detectado igual com x1=843/1137/1190).
# Passo 2: nas 3 diagonais detect_chart_roi FALHA (x1=74/99/1139); x1 = borda
# direita real das linhas (onde começam os rótulos de preço): m5=1206,
# m15=1223, m30=1230; y1 inclui a última linha ref sem pegar o eixo de tempo.
# Validado: detect_horizontal_lines devolve EXATAMENTE as refs (nenhuma extra).
# ORDEM: needle do M15 ANTES do M5 (stem do M5 é prefixo do M15 — §docstring).
ROI_OVERRIDES = {
    "xuusd h1": (0, 0, 1137, 552),
    "diagonais - continue": (0, 0, 1223, 550),
    "mapa estudi de reacao a linhas": (0, 0, 1206, 507),
    "m30": (0, 0, 1230, 504),
    # Fase 2: y0=46 p/ incluir a linha y50-53 (4228.589) — detect_chart_roi
    # devolve y0=0 e corta em y0=54; y1=518 antes da faixa de tempo y521.
    "new estudo": (0, 46, 1171, 518),
    # Minmap M5: detect_chart_roi já devolve (1,1,1264,678); fixado aqui p/
    # documentar y1=678 — a faixa de rótulos de tempo fica em y679-697,
    # FORA do ROI (senão as caixas pretas viram "linhas h").
    "m5": (1, 1, 1264, 678),
    # Estudo reação 23–24/12: detect_chart_roi devolve (0,0,1073,675) e o
    # x1=1073 CORTA o eixo de preço (caixas em x=1266) e o plot (linhas
    # até x=1264; col 1265 = calha); y1=675 já certo (borda y=676,
    # rodapé y≥677 fica fora).
    "resistencia e suporte": (0, 0, 1264, 675),
    # Minmap M15 grande (mesmas dimensões do estudo 1319x703): calha em
    # x=1265 (eixo de preço começa em 1266), rodapé y>=677 — detect_chart_roi
    # cortaria no eixo. 2 needles: magic/ (espaços) + cópias do upload.
    "xauusd_m15 17.12 to 25.12": (0, 0, 1264, 675),
    "xauusd_m15_17.12_to_25.12": (0, 0, 1264, 675),
    # Cort 1: detect_chart_roi devolve (0,0,1110,545) — x1 para na
    # vertical de 31/12 e corta o eixo de preço (caixas x≥1229), o fim
    # das linhas h (x=1227) e as diagonais; y1=514 antes das caixas de
    # data (y≥517, senão viram "linha h"). y0=0 mantido (toolbar não
    # forma linha: densidade <0.5).
    "cort 1": (0, 0, 1227, 514),
}

# Âncoras de tempo (x, data-hora do servidor, dígitos literais +00:00).
# Principal = "mapa até 21 dez" (zonemap_ref). Medição 2026-12-20 (casamento
# envelope-das-velas da imagem x OHLC do dataset na janela 2026-11-25 →
# 2026-12-15 04:45): x = 0.653*bar − 2 (score 10.9px vs 1.3px do relógio
# wall-clock; fim dos dados em x=839 = última coluna com vela). As âncoras
# antigas (1245, 2026-12-21) ficavam FORA do índice M15 (dataset fecha
# 2026-12-15 04:45) → fit_x_by_bar descartava a 2ª âncora e o overlay de
# entradas caía no fallback de relógio (marcador deslocado até ~127px à
# direita no fim da janela; ver HANDOFF-OVERLAY-ENTRADAS-20261220.md).
# x=−2: bar0 (2026-11-25 00:00) cai 2px antes da borda esquerda da imagem.
TIME_ANCHORS = [
    (-2.0, "2026-11-25T00:00:00+00:00"),
    (839.0, "2026-12-15T04:45:00+00:00"),
]

# Big view: caixas pretas do eixo de datas (medidas 2026-12-17; ano '26
# confirmado nos 2 cantos; fit s/px≈10496 com resíduos ≤0.9px).
TIME_ANCHORS_BIG_VIEW = [
    (71, "2026-09-23T17:30:00+00:00"),
    (367, "2026-10-29T11:00:00+00:00"),
    (879, "2026-12-30T19:30:00+00:00"),
]

# Bigmap até 2030: rótulos do eixo de datas (10 caixas pretas + 1 cinza "Jul"
# alinhado com o fit; medição 2026-12-18). Escala 0.3853 px/dia ≈140.7 px/ano;
# resíduo do lstsq máx 1.24px (0.5 dia) — x=0 → 2022-09-19, x=924 → 2029-04-13.
TIME_ANCHORS_BIGMAP = [
    (41.0, "2023-01-01T00:00:00+00:00"),
    (110.0, "2023-07-01T00:00:00+00:00"),
    (181.0, "2024-01-01T00:00:00+00:00"),
    (244.5, "2024-06-17T00:00:00+00:00"),
    (320.0, "2024-12-30T00:00:00+00:00"),
    (392.5, "2025-07-07T00:00:00+00:00"),
    (462.0, "2026-01-01T00:00:00+00:00"),
    (531.0, "2026-07-01T00:00:00+00:00"),
    (623.5, "2027-02-23T00:00:00+00:00"),
    (698.5, "2027-09-06T00:00:00+00:00"),
    (775.5, "2028-03-21T00:00:00+00:00"),
]

# Dispatch por substring do stem (lowercase) — D16.
# ORDEM: needle do M15 ("diagonais - continue") ANTES do M5 ("mapa estudi de
# reacao a linhas") — o stem do M5 é prefixo do M15 e `needle in key` vence
# pela primeira ocorrência (Passo 2, §docstring). "m30" é único.
_MAP_DISPATCH = {
    "mapa big view": (REF_LEVELS_BIG_VIEW, TIME_ANCHORS_BIG_VIEW),
    "xuusd h1": (REF_LEVELS_XUUSD_AULA, TIME_ANCHORS_XUUSD_AULA),
    "bigmap": (REF_LEVELS_BIGMAP, TIME_ANCHORS_BIGMAP),
    "diagonais - continue": (REF_LEVELS_M15, TIME_ANCHORS_M15),
    "mapa estudi de reacao a linhas": (REF_LEVELS_M5, TIME_ANCHORS_M5),
    "m30": (REF_LEVELS_M30, TIME_ANCHORS_M30),
    # Fase 2: needle único ("new estudo" não é substring de nenhum outro stem
    # nem contém needle existente) — posição no fim, sem efeito de ordem.
    "new estudo": (REF_LEVELS_NEW_ESTUDO, TIME_ANCHORS_NEW_ESTUDO),
    # Minmap M5: needle "m5" = stem de `magic/Minmap_m5/m5.png`; único em
    # magic/** (nenhum outro stem contém "m5"; "m30" não casa) — sem efeito
    # de ordem. Só não pode vir ANTES de um needle que casasse em "m5.png".
    "m5": (REF_LEVELS_MINMAP_M5, TIME_ANCHORS_MINMAP_M5),
    # Estudo reação 23–24/12: needle = trecho final do stem; casaria só
    # nas 2 cópias da MESMA imagem (`VisionMap/study/diagonais/` e
    # `magic/diagonais+/` — mesma calibração, desejável) e em nenhum
    # outro stem do repo (varredura 2026-12-25: 2/525); nenhum needle
    # existente casa neste stem — sem efeito de ordem.
    "resistencia e suporte": (REF_LEVELS_ESTUDO_REACAO, TIME_ANCHORS_ESTUDO_REACAO),
    # Minmap M15 grande: needles = janela completa — magic/ usa espaços
    # (1/694 imagens), cópias do upload usam underscores (3/694, todas a
    # MESMA imagem; varredura 2026-12-26). Nenhum needle existente casa
    # nestes stems nem vice-versa ("m5" não casa: "m15" não contém "m5")
    # — sem efeito de ordem.
    "xauusd_m15 17.12 to 25.12": (REF_LEVELS_MINMAP_M15_BIG, TIME_ANCHORS_MINMAP_M15_BIG),
    "xauusd_m15_17.12_to_25.12": (REF_LEVELS_MINMAP_M15_BIG, TIME_ANCHORS_MINMAP_M15_BIG),
    # Cort 1: needle = "cort 1" (stem de `magic/Bigmap2030/Cort 1.png`);
    # único no repo (varredura 2026-12-30: 1/… imagens) e nenhum needle
    # existente casa neste stem nem vice-versa — sem efeito de ordem.
    "cort 1": (REF_LEVELS_CORT1, TIME_ANCHORS_CORT1),
}


def map_calibration(path):
    """`(ref_levels, time_anchors)` do mapa; default = principal."""
    key = Path(str(path)).stem.lower()
    for needle, calibration in _MAP_DISPATCH.items():
        if needle in key:
            return calibration
    return REF_LEVELS, TIME_ANCHORS


# Deslocamento por ÍNDICE entre o rótulo da imagem e a vela do CSV (S3.4 do
# HANDOFF-TOUCH-AUDIT-GRANDE-M15): o relógio destas imagens está 1h atrás
# do broker — rótulo "09:15" identifica a vela CSV 10:15, logo
# x_imagem(barra j) = fit_sem_shift(j - 4). Aplicado na POSIÇÃO do índice
# (não ts+1h: no fim do dia o ts+1h cairia na pausa e erraria a posição).
# Default 0 = sem offset (mapas fora da lista mantêm o fit anterior).
TIME_ANCHOR_BAR_SHIFT = {
    # mesma ordem/needles de _MAP_DISPATCH (D16) — ver docstring lá.
    "resistencia e suporte": 4,
    "xauusd_m15 17.12 to 25.12": 4,
    "xauusd_m15_17.12_to_25.12": 4,
}


def map_bar_shift(path) -> int:
    """`+N` barras M15 entre rótulo da imagem e índice CSV do mapa (0 = sem offset)."""
    key = Path(str(path)).stem.lower()
    for needle, shift in TIME_ANCHOR_BAR_SHIFT.items():
        if needle in key:
            return int(shift)
    return 0


def map_roi(path):
    """`(x0, y0, x1, y1)` de override do mapa, ou None (usar detect_chart_roi)."""
    key = Path(str(path)).stem.lower()
    for needle, roi in ROI_OVERRIDES.items():
        if needle in key:
            return roi
    return None
