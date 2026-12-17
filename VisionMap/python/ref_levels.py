"""Calibração por mapa: níveis REF + âncoras de tempo (D16).

Ground truth da Fase 0 (gate D2/D10):
- `REF_LEVELS`: 26 níveis transcritos à mão de `magic/mapa até 21 dez.png`
  (original em `PythonAI/tests/test_gann_map.py:13-19`; copiado para o
  VisionMap ser autocontido — D15).
- `REF_LEVELS_BIG_VIEW`: 19 rótulos transcritos do `magic/mapa big view.png`
  (o fit ref-driven do principal não serve para mapas com refs esparsos —
  ver `HANDOFF-REF-BIGVIEW.md`; decisão D16).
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

# Dispatch por substring do stem (lowercase) — D16.
_MAP_DISPATCH = {
    "mapa big view": (REF_LEVELS_BIG_VIEW, TIME_ANCHORS_BIG_VIEW),
}


def map_calibration(path):
    """`(ref_levels, time_anchors)` do mapa; default = principal."""
    key = Path(str(path)).stem.lower()
    for needle, calibration in _MAP_DISPATCH.items():
        if needle in key:
            return calibration
    return REF_LEVELS, TIME_ANCHORS
