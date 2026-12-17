"""Fontes de zonas: ZoneMap (tz-aware do JSON) × barras naive + fallback D6."""
from __future__ import annotations

import numpy as np
import pandas as pd

from VisionMap.python.zone_sources import GridAutoSource, ZoneMapSource


def _bars(n=300, start="2026-11-20") -> pd.DataFrame:
    idx = pd.date_range(start, periods=n, freq="15min")
    rng = np.random.default_rng(3)
    close = 3600.0 + np.cumsum(rng.normal(0, 1.0, n))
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


def _zonemap_aware(t0: str, t1: str) -> dict:
    return {
        "$schema": "visionmap.zonemap.v1",
        "version": 1,
        "source": "<synthetic-aware>",
        "created_at": "2026-01-01T00:00:00Z",
        "price_scale": {"min": 3500.0, "max": 3700.0, "step": 10.0,
                        "y_top": 0, "y_bottom": 400, "a": -0.5, "b": 4000.0},
        "time_range": {"start": t0, "end": t1},
        "time_scale": {"start": t0, "end": t1,
                       "x_left": 0, "x_right": 1000,
                       "step_px": 10.0, "step_bars": 4.0},
        "horizontals": [{"id": "H0", "price": 3650.0, "pixel_y": 700.0,
                         "support_px": 900, "confidence": 0.9}],
        "verticals": [],
        "diagonals": [],
        "zones": [],
        "validation": {"ref_levels_matched": 1, "ref_levels_total": 1,
                       "match_rate": 1.0, "passed": True,
                       "discarded_candidates": 0},
    }


def test_aware_time_range_vs_naive_bars_does_not_crash():
    """Regressão: JSON real da Fase 0 usa '...Z' (aware); barras MT5 são naive."""
    m15 = _bars()
    zm = _zonemap_aware("2026-11-21T00:00:00Z", "2026-11-21T06:00:00Z")
    src = ZoneMapSource(zm, m15.index, fallback=GridAutoSource(m15))
    zones_in = src.zones_at(100)     # 2026-11-21 01:00 -> dentro
    zones_out = src.zones_at(200)    # 2026-11-22 -> fora, fallback
    assert zones_in and all(z.source == "zonemap" for z in zones_in)
    assert zones_out and all(z.source == "grid_auto" for z in zones_out)


def test_wall_clock_digits_preserved_without_tz_conversion():
    """tz deve ser REMOVIDO (dígitos intactos), não convertido p/ outro fuso."""
    m15 = _bars()
    zm = _zonemap_aware("2026-11-21T00:00:00Z", "2026-11-21T06:00:00Z")
    src = ZoneMapSource(zm, m15.index, fallback=None)
    assert src.t0 == pd.Timestamp("2026-11-21 00:00:00")
    assert src.t1 == pd.Timestamp("2026-11-21 06:00:00")
    assert src.t0.tzinfo is None
    assert not src.in_range(0)        # 2026-11-20 00:00 < início do range
    assert src.in_range(96)           # 2026-11-21 00:00: início do range
    assert src.in_range(100)          # 2026-11-21 01:00: dentro
    assert not src.in_range(200)      # 2026-11-22: fora
