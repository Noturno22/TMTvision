"""d55_direction_test.evaluate — guard de kind + kinds/warmup (§5 passo 7 do
HANDOFF-DH-ANGLE-REEXTRACT-20261231).

Fixture: 400 barras M15 sintéticas (base 3650, faixa ±1.5) + zonemap com
H0 (3600) e 2 diagonais SEM `angle_deg` no range 2026-11-20→2026-11-24T04Z:
D0 sobe 3560→3640 (price_at crescente), D1 desce 3640→3560 (decrescente).
Toques programados — a banda da vela intersecta SÓ a linha alvo:

| barra | linha | pz    | close | lado   | quadrant esperado |
|-------|-------|-------|-------|--------|-------------------|
| 250   | H0    | ~3600 | 3599  | abaixo | "" (nunca sell)   |
| 260   | D0    | ~3612 | 3613  | acima  | buy (rising)      |
| 270   | D0    | ~3614 | 3613  | abaixo | "" (cruzado)      |
| 280   | D1    | ~3584 | 3583  | abaixo | sell (falling)    |
| 290   | D1    | ~3582 | 3583  | acima  | "" (cruzado)      |

Regressão: antes do guard, H0 lado=abaixo virava `quadrant="sell"`
(bool("")=False do price_rising vazio) — §1 do handoff.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parents[3]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from VisionMap.python.d55_direction_test import evaluate
from VisionMap.python.zone_sources import ZoneMapSource

# barras âncora dos toques programados (todas >= 200, guard de evaluate)
BAR_H0_ABAIXO = 250
BAR_D0_ACIMA = 260
BAR_D0_ABAIXO = 270
BAR_D1_ABAIXO = 280
BAR_D1_ACIMA = 290


def _bars(n=400, start="2026-11-20") -> pd.DataFrame:
    """Base 3650 (fora de toda linha) com 5 toques de 1 barra."""
    close = np.full(n, 3650.0)
    close[BAR_H0_ABAIXO] = 3599.0   # H0 3600  -> abaixo
    close[BAR_D0_ACIMA] = 3613.0    # D0 ~3612 -> acima
    close[BAR_D0_ABAIXO] = 3613.0   # D0 ~3614 -> abaixo
    close[BAR_D1_ABAIXO] = 3583.0   # D1 ~3584 -> abaixo
    close[BAR_D1_ACIMA] = 3583.0    # D1 ~3582 -> acima
    idx = pd.date_range(start, periods=n, freq="15min")
    return pd.DataFrame(
        {"open": close.copy(), "high": close + 1.5, "low": close - 1.5,
         "close": close, "volume": np.full(n, 1000.0)},
        index=idx,
    )


def _zonemap(tmp_path) -> str:
    """H0 3600 + D0 (rising) + D1 (falling), sem angle_deg (fallback slope)."""
    zm = {
        "$schema": "visionmap.zonemap.v1",
        "version": 1,
        "source": "<synthetic>",
        "created_at": "2026-01-01T00:00:00Z",
        "price_scale": {"min": 3400.0, "max": 4000.0, "step": 10.0,
                        "y_top": 0, "y_bottom": 600, "a": -1.0, "b": 4000.0},
        "time_range": {"start": "2026-11-20T00:00:00Z",
                       "end": "2026-11-24T04:00:00Z"},
        "time_scale": {"start": "2026-11-20T00:00:00Z",
                       "end": "2026-11-24T04:00:00Z",
                       "x_left": 0, "x_right": 1000,
                       "step_px": 10.0, "step_bars": 4.0},
        "horizontals": [{"id": "H0", "price": 3600.0, "pixel_y": 400.0,
                         "support_px": 900, "confidence": 1.0}],
        "verticals": [],
        # y=440 -> 3560, y=360 -> 3640 (price = -y + 4000)
        "diagonals": [
            {"id": "D0",
             "from": {"x": 0.0, "y": 440.0},
             "to": {"x": 1000.0, "y": 360.0}},
            {"id": "D1",
             "from": {"x": 0.0, "y": 360.0},
             "to": {"x": 1000.0, "y": 440.0}},
        ],
        "zones": [],
        "validation": {"ref_levels_matched": 1, "ref_levels_total": 1,
                       "match_rate": 1.0, "passed": True,
                       "discarded_candidates": 0},
    }
    p = tmp_path / "zonemap_dh.json"
    p.write_text(json.dumps(zm), encoding="utf-8")
    return str(p)


def _evaluate(tmp_path, **kw) -> list[dict]:
    return evaluate(_bars(), _zonemap(tmp_path), "syn", **kw)


def _row(rows: list[dict], bar: int) -> dict:
    hits = [r for r in rows if r["bar_index"] == bar]
    assert len(hits) == 1, f"esperava 1 toque na barra {bar}, veio {len(hits)}"
    return hits[0]


def test_evaluate_guard_horizontal_nunca_vira_sell(tmp_path):
    """POSITIVO: H0 lado=abaixo -> quadrant '' (regressão: dava 'sell')."""
    rows = _evaluate(tmp_path, kinds=("diagonal", "horizontal"))
    h = _row(rows, BAR_H0_ABAIXO)
    assert h["zone_kind"] == "horizontal"
    assert h["quadrant"] == ""
    # baseline intacta pelo guard: naive continua 'sell' (só quadrant é guardado)
    assert h["lado"] == "abaixo"
    assert h["naive"] == "sell"


def test_evaluate_diagonal_rising_acima_vira_buy(tmp_path):
    """POSITIVO: diagonal sem angle_deg, price_at crescente, acima -> buy."""
    m15 = _bars()
    src = ZoneMapSource(_zonemap(tmp_path), m15.index)
    d0 = next(z for z in src.zones_at(BAR_D0_ACIMA) if z.id == "D0")
    # diagonal REALMENTE inclinada (fallback de slope em price_rising_at)
    assert d0.angle_deg is None
    assert d0.price_at(BAR_D0_ACIMA) > d0.price_at(BAR_D0_ACIMA - 1)

    rows = _evaluate(tmp_path, kinds=("diagonal", "horizontal"))
    r = _row(rows, BAR_D0_ACIMA)
    assert r["zone_kind"] == "diagonal"
    assert r["lado"] == "acima"
    assert r["quadrant"] == "buy"


def test_evaluate_diagonal_espelhos_e_cruzados(tmp_path):
    """POSITIVO: falling+abaixo -> sell; cruzados (rising+abaixo,
    falling+acima) -> quadrant ''. NEGATIVE: sem esses lados nunca vira
    buy/sell."""
    m15 = _bars()
    src = ZoneMapSource(_zonemap(tmp_path), m15.index)
    d1 = next(z for z in src.zones_at(BAR_D1_ABAIXO) if z.id == "D1")
    assert d1.angle_deg is None
    assert d1.price_at(BAR_D1_ABAIXO) < d1.price_at(BAR_D1_ABAIXO - 1)

    rows = _evaluate(tmp_path, kinds=("diagonal", "horizontal"))
    espelho = _row(rows, BAR_D1_ABAIXO)
    assert espelho["zone_kind"] == "diagonal"
    assert espelho["lado"] == "abaixo"
    assert espelho["quadrant"] == "sell"
    # cruzado 1: rising + abaixo -> nenhum quadrante
    cruz1 = _row(rows, BAR_D0_ABAIXO)
    assert cruz1["lado"] == "abaixo" and cruz1["quadrant"] == ""
    # cruzado 2: falling + acima -> nenhum quadrante
    cruz2 = _row(rows, BAR_D1_ACIMA)
    assert cruz2["lado"] == "acima" and cruz2["quadrant"] == ""


def test_evaluate_rec_tem_zone_kind(tmp_path):
    """POSITIVO: cada rec carrega zone_kind coerente com a linha tocada."""
    rows = _evaluate(tmp_path, kinds=("diagonal", "horizontal"))
    assert len(rows) == 5
    esperado = {
        BAR_H0_ABAIXO: ("H0", "horizontal"),
        BAR_D0_ACIMA: ("D0", "diagonal"),
        BAR_D0_ABAIXO: ("D0", "diagonal"),
        BAR_D1_ABAIXO: ("D1", "diagonal"),
        BAR_D1_ACIMA: ("D1", "diagonal"),
    }
    for bar, (zid, kind) in esperado.items():
        r = _row(rows, bar)
        assert r["zone_kind"] == kind
        assert r["zone_id"] == zid
        # guard de âncora do evaluate (i >= 200, i + 96 < n)
        assert r["bar_index"] >= 200


def test_evaluate_default_kinds_nao_retorna_h0(tmp_path):
    """POSITIVO: default kinds=('diagonal',) não devolve toques de H0;
    com os 2 kinds o toque de H0 aparece (prova que existe e é só o filtro)."""
    padrao = _evaluate(tmp_path)
    assert padrao
    assert all(r["zone_kind"] == "diagonal" for r in padrao)
    assert all(r["zone_id"] != "H0" for r in padrao)
    assert len(padrao) == 4          # 2 toques D0 + 2 toques D1

    ambos = _evaluate(tmp_path, kinds=("diagonal", "horizontal"))
    assert len(ambos) == 5
    assert any(r["zone_id"] == "H0" for r in ambos)
