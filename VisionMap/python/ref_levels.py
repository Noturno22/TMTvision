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

# Override de ROI por mapa (D17): detect_chart_roi acha x1=843 na aula porque
# a linha vertical do professor (x=844, col_den=0.934) engana a borda direita;
# gráfico real termina em x=1137 (gap 0.01 em 1138). Só (x0,y0,x1,y1) — y1=552
# é estável (detectado igual com x1=843/1137/1190).
ROI_OVERRIDES = {
    "xuusd h1": (0, 0, 1137, 552),
}

# Âncoras de tempo (x, data-hora do servidor, dígitos literais +00:00).
TIME_ANCHORS = [
    (1, "2026-11-25T00:00:00+00:00"),
    (1245, "2026-12-21T00:00:00+00:00"),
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
_MAP_DISPATCH = {
    "mapa big view": (REF_LEVELS_BIG_VIEW, TIME_ANCHORS_BIG_VIEW),
    "xuusd h1": (REF_LEVELS_XUUSD_AULA, TIME_ANCHORS_XUUSD_AULA),
    "bigmap": (REF_LEVELS_BIGMAP, TIME_ANCHORS_BIGMAP),
}


def map_calibration(path):
    """`(ref_levels, time_anchors)` do mapa; default = principal."""
    key = Path(str(path)).stem.lower()
    for needle, calibration in _MAP_DISPATCH.items():
        if needle in key:
            return calibration
    return REF_LEVELS, TIME_ANCHORS


def map_roi(path):
    """`(x0, y0, x1, y1)` de override do mapa, ou None (usar detect_chart_roi)."""
    key = Path(str(path)).stem.lower()
    for needle, roi in ROI_OVERRIDES.items():
        if needle in key:
            return roi
    return None
