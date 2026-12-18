"""Multi-zonemap (Fase C): costura de N ZoneMapSource por janela de tempo."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from VisionMap.python.feature_builder import FeatureBuilder, map_context
from VisionMap.python.zone_sources import (
    MultiZoneSource,
    ZoneMapSource,
    build_sources,
)
from VisionMap.python.zone_walker import iter_rows


def _bars(n=300, start="2026-11-20") -> pd.DataFrame:
    idx = pd.date_range(start, periods=n, freq="15min")
    rng = np.random.default_rng(7)
    close = 3660.0 + np.cumsum(rng.normal(0, 2.0, n))
    return pd.DataFrame(
        {
            "open": np.roll(close, 1),
            "high": close + rng.uniform(0.5, 2.0, n),
            "low": close - rng.uniform(0.5, 2.0, n),
            "close": close,
            "volume": rng.integers(500, 3000, n).astype(float),
        },
        index=idx,
    )


def _flat_bars(n=300, start="2026-11-20") -> pd.DataFrame:
    """Série quase-plana (3660 ± 0.05) p/ dist_step/ATR determinísticos."""
    idx = pd.date_range(start, periods=n, freq="15min")
    close = 3660.0 + 0.05 * np.sin(np.arange(n))
    return pd.DataFrame(
        {
            "open": close.copy(),
            "high": close + 0.05,
            "low": close - 0.05,
            "close": close,
            "volume": np.full(n, 1000.0),
        },
        index=idx,
    )


def _zm(t0: str, t1: str, horizontals: list[tuple[str, float]], *,
        step: float = 10.0, nodes: list[dict] | None = None,
        source: str = "<synthetic>") -> dict:
    return {
        "$schema": "visionmap.zonemap.v1",
        "version": 1,
        "source": source,
        "created_at": "2026-01-01T00:00:00Z",
        "price_scale": {"min": 3500.0, "max": 3700.0, "step": step,
                        "y_top": 0, "y_bottom": 400, "a": -0.5, "b": 4000.0},
        "time_range": {"start": t0, "end": t1},
        "time_scale": {"start": t0, "end": t1,
                       "x_left": 0, "x_right": 1000,
                       "step_px": 10.0, "step_bars": 4.0},
        "horizontals": [{"id": hid, "price": p, "pixel_y": 700.0,
                         "support_px": 900, "confidence": 0.9}
                        for hid, p in horizontals],
        "verticals": [],
        "diagonals": [],
        "zones": [],
        "nodes": nodes or [],
        "validation": {"ref_levels_matched": 1, "ref_levels_total": 1,
                       "match_rate": 1.0, "passed": True,
                       "discarded_candidates": 0},
    }


def _pair(m15: pd.DataFrame) -> MultiZoneSource:
    """Mapa A (00:00-06:00, step 10) + mapa B (12:00 em diante, step 25)."""
    a = ZoneMapSource(
        _zm("2026-11-20T00:00:00Z", "2026-11-20T06:00:00Z",
            [("H0", 4000.0)], step=10.0),
        m15.index, name="mapa_a",
    )
    b = ZoneMapSource(
        _zm("2026-11-20T12:00:00Z", "2026-11-23T00:00:00Z",
            [("H0", 3650.0)], step=25.0),
        m15.index, name="mapa_b",
    )
    return MultiZoneSource([a, b])


def test_multi_requires_at_least_one_source():
    with pytest.raises(ValueError):
        MultiZoneSource([])


def test_multi_zones_only_in_own_window_with_prefixed_ids():
    m15 = _bars()
    src = _pair(m15)

    zones_a = src.zones_at(10)          # 2026-11-20 02:30 -> só A
    assert [z.id for z in zones_a] == ["mapa_a:H0"]
    assert all(z.source == "mapa_a" for z in zones_a)

    assert src.zones_at(30) == []       # 07:30: gap entre os mapas

    zones_b = src.zones_at(60)          # 15:00 -> só B
    assert [z.id for z in zones_b] == ["mapa_b:H0"]
    assert all(z.source == "mapa_b" for z in zones_b)

    assert src.zones_at(299) == []      # 2026-11-23 00:45 > fim de B


def test_multi_step_at_and_zone_step_by_source():
    m15 = _bars()
    src = _pair(m15)
    assert src.step_at(10) == 10.0
    assert src.step_at(60) == 25.0
    assert src.zones_at(10)[0].step == 10.0
    assert src.zones_at(60)[0].step == 25.0


def test_multi_node_prices_union_without_window_gate():
    m15 = _bars()
    a = ZoneMapSource(
        _zm("2026-11-20T00:00:00Z", "2026-11-20T06:00:00Z",
            [("H0", 4000.0)],
            nodes=[{"id": "N0", "price": 3640.0, "time": None}]),
        m15.index, name="mapa_a",
    )
    b = ZoneMapSource(
        _zm("2026-11-20T12:00:00Z", "2026-11-23T00:00:00Z",
            [("H0", 3650.0)],
            nodes=[{"id": "N0", "price": 3700.0, "time": None}]),
        m15.index, name="mapa_b",
    )
    src = MultiZoneSource([a, b])
    prices = src.node_prices_at(60)
    assert sorted(prices.tolist()) == [3640.0, 3700.0]


def test_multi_touch_counts_clip_each_map_at_its_range_lo():
    """Toque da horizontal de B antes do início da janela de B NÃO conta.

    Regressão do recorte por-mapa: sem o `range_lo` de B, as barras 5/10/15
    (que tocam 3650 antes de B existir) entrariam na contagem.
    """
    n = 300
    idx = pd.date_range("2026-11-20", periods=n, freq="15min")
    close = np.full(n, 3660.0)
    high = close + 0.05
    low = close - 0.05
    # toques em 3650: barras 5/10/15 (antes de B) e 50/55 (dentro de B)
    for j in (5, 10, 15, 50, 55):
        close[j] = 3650.0
        high[j] = 3650.1
        low[j] = 3649.9
    m15 = pd.DataFrame(
        {"open": close.copy(), "high": high, "low": low, "close": close,
         "volume": np.full(n, 1000.0)},
        index=idx,
    )
    a = ZoneMapSource(
        _zm("2026-11-20T00:00:00Z", "2026-11-20T06:00:00Z",
            [("H0", 4000.0)]),          # nunca tocada
        m15.index, name="mapa_a",
    )
    b = ZoneMapSource(
        _zm("2026-11-20T12:00:00Z", "2026-11-23T00:00:00Z",
            [("H0", 3650.0)]),          # range_lo = barra 48
        m15.index, name="mapa_b",
    )
    src = MultiZoneSource([a, b])
    builder = FeatureBuilder(m15, None)

    h_early, _ = src.touch_counts_at(builder, 30)   # antes de B (barra 48)
    assert h_early == 0, "toque de B antes da janela de B não pode contar"

    h_late, _ = src.touch_counts_at(builder, 60)    # toques 50 e 55
    assert h_late == 2


def test_map_context_prefers_touch_counts_at():
    m15 = _bars()
    src = _pair(m15)
    builder = FeatureBuilder(m15, None)
    ctx = map_context(src, builder, 60)
    assert (ctx["touch_h_200"], ctx["touch_d_200"]) == src.touch_counts_at(
        builder, 60)


def test_build_sources_single_multi_and_empty(tmp_path):
    m15 = _bars()
    zm = _zm("2026-11-20T00:00:00Z", "2026-11-20T06:00:00Z",
             [("H0", 4000.0)])
    p1 = tmp_path / "mapa_ref.json"
    p1.write_text(json.dumps(zm), encoding="utf-8")
    p2 = tmp_path / "mapa_b.json"
    p2.write_text(json.dumps(zm), encoding="utf-8")

    single = build_sources([str(p1)], m15)
    assert isinstance(single, ZoneMapSource)
    assert single.source_name == "zonemap"      # 1 mapa: sem prefixo/nome

    multi = build_sources([str(p1), str(p2)], m15)
    assert isinstance(multi, MultiZoneSource)
    assert [s.source_name for s in multi.sources] == ["mapa_ref", "mapa_b"]

    with pytest.raises(ValueError):
        build_sources([], m15)
    with pytest.raises(ValueError):
        build_sources(None, m15)


def test_walker_iter_rows_multi_emits_both_windows_with_per_zone_step():
    """Janelas sobrepostas (12:00-18:00) com steps diferentes (10 vs 25).

    No overlap `step_at` devolveria 1ª fonte ativa (10), mas a linha de B
    tem que usar o step do mapa de B (25) — `Zone.step` por zona.
    """
    m15 = _flat_bars()
    a = ZoneMapSource(
        _zm("2026-11-20T00:00:00Z", "2026-11-20T18:00:00Z",
            [("H0", 3659.75)], step=10.0),
        m15.index, name="mapa_a",
    )
    b = ZoneMapSource(
        _zm("2026-11-20T12:00:00Z", "2026-11-23T00:00:00Z",
            [("H0", 3660.25)], step=25.0),
        m15.index, name="mapa_b",
    )
    src = MultiZoneSource([a, b])
    rows = list(iter_rows(m15, None, src, warmup=10, max_dist_atr=6.0))
    assert rows, "walker deve emitir linhas nas duas janelas"

    by_source: dict[str, list[dict]] = {}
    for r in rows:
        by_source.setdefault(r["source"], []).append(r)
    assert set(by_source) == {"mapa_a", "mapa_b"}
    assert all(r["zone_id"].startswith("mapa_a:") for r in by_source["mapa_a"])
    assert all(r["zone_id"].startswith("mapa_b:") for r in by_source["mapa_b"])
    assert max(r["bar_index"] for r in by_source["mapa_a"]) <= 72   # 18:00
    assert min(r["bar_index"] for r in by_source["mapa_b"]) >= 48   # 12:00

    overlap_b = [r for r in by_source["mapa_b"] if r["bar_index"] <= 72]
    assert overlap_b, "esperava linhas de B na janela sobreposta a A"
    for r in overlap_b:
        close = m15["close"].iloc[r["bar_index"]]
        assert r["dist_step"] == pytest.approx((close - 3660.25) / 25.0)
        assert src.step_at(r["bar_index"]) == 10.0   # 1ª ativa = A
    for r in by_source["mapa_a"]:
        close = m15["close"].iloc[r["bar_index"]]
        assert r["dist_step"] == pytest.approx((close - 3659.75) / 10.0)
