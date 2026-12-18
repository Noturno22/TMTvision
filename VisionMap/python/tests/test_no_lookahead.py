"""Contrato no-look-ahead (fase1 §1): anomalia futura não muda features passadas."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from VisionMap.python.feature_builder import FEATURE_COLUMNS
from VisionMap.python.zone_sources import ZoneMapSource
from VisionMap.python.zone_walker import collect_rows

I_REF = 300
I_ANOMALY = I_REF + 50


def _make_m15(n=600, seed=7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = 3600.0 + np.cumsum(rng.normal(0.0, 1.2, n))
    open_ = np.roll(close, 1)
    open_[0] = close[0]
    high = np.maximum(open_, close) + rng.uniform(0.2, 2.5, n)
    low = np.minimum(open_, close) - rng.uniform(0.2, 2.5, n)
    vol = rng.integers(800, 4000, n).astype(float)
    idx = pd.date_range("2026-06-01", periods=n, freq="15min")
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": vol},
        index=idx,
    )


def _make_h1(n=400, seed=11) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = 3600.0 + np.cumsum(rng.normal(0.0, 4.0, n))
    open_ = np.roll(close, 1)
    open_[0] = close[0]
    high = np.maximum(open_, close) + rng.uniform(1.0, 8.0, n)
    low = np.minimum(open_, close) - rng.uniform(1.0, 8.0, n)
    vol = rng.integers(3000, 12000, n).astype(float)
    idx = pd.date_range("2026-06-01", periods=n, freq="60min")
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": vol},
        index=idx,
    )


def _zonemap_for(m15: pd.DataFrame) -> dict:
    t0 = m15.index[0] - pd.Timedelta(hours=1)
    t1 = m15.index[-1] + pd.Timedelta(hours=1)
    a, b = -0.5, 4000.0
    return {
        "$schema": "visionmap.zonemap.v1",
        "version": 1,
        "source": "<synthetic>",
        "created_at": "2026-01-01T00:00:00Z",
        "price_scale": {"min": 3500.0, "max": 3700.0, "step": 10.0,
                        "y_top": 0, "y_bottom": 400, "a": a, "b": b},
        "time_range": {"start": t0.isoformat(), "end": t1.isoformat()},
        "time_scale": {"start": t0.isoformat(), "end": t1.isoformat(),
                       "x_left": 0, "x_right": 1000,
                       "step_px": 10.0, "step_bars": 4.0},
        "horizontals": [
            {"id": "H0", "price": 3650.0, "pixel_y": 700.0,
             "support_px": 900, "confidence": 0.9},
            {"id": "H1", "price": 3550.0, "pixel_y": 900.0,
             "support_px": 900, "confidence": 0.9},
        ],
        "verticals": [],
        "diagonals": [
            {"id": "D0", "anchor": "bot",
             "from": {"x": 0.0, "y": 380.0}, "to": {"x": 1000.0, "y": 20.0},
             "ratio": 1.0, "ratio_estimated": False, "angle_deg": 45.0,
             "support_px": 800, "confidence": 0.9},
        ],
        "zones": [],
        "validation": {"ref_levels_matched": 2, "ref_levels_total": 2,
                       "match_rate": 1.0, "passed": True,
                       "discarded_candidates": 0},
    }


def _features_up_to(m15, h1, source) -> pd.DataFrame:
    df = collect_rows(m15, h1, source, n_label=20, warmup=60, labeling=False)
    df = df[df["bar_index"] <= I_REF]
    return (
        df.sort_values(["bar_index", "zone_id"])
          .reset_index(drop=True)
          [["bar_index", "zone_id"] + FEATURE_COLUMNS]
    )


def _spike_future(m15: pd.DataFrame) -> pd.DataFrame:
    out = m15.copy()
    sl = slice(I_ANOMALY, I_ANOMALY + 3)
    out.iloc[sl, out.columns.get_loc("high")] *= 100.0
    out.iloc[sl, out.columns.get_loc("low")] *= 100.0
    out.iloc[sl, out.columns.get_loc("close")] *= 100.0
    return out


def test_future_anomaly_does_not_change_past_features():
    m15 = _make_m15()
    h1 = _make_h1()
    zm = _zonemap_for(m15)
    src_a = ZoneMapSource(zm, m15.index)
    src_b = ZoneMapSource(zm, _spike_future(m15).index)

    feats_a = _features_up_to(m15, h1, src_a)
    feats_b = _features_up_to(_spike_future(m15), h1, src_b)

    assert len(feats_a) > 0
    pd.testing.assert_frame_equal(feats_a, feats_b, check_exact=True)


def test_rows_beyond_ref_do_differ_after_spike():
    m15 = _make_m15()
    h1 = _make_h1()
    zm = _zonemap_for(m15)
    src_a = ZoneMapSource(zm, m15.index)
    src_b = ZoneMapSource(zm, _spike_future(m15).index)

    def _future(source, frame):
        df = collect_rows(frame, h1, source, n_label=20, warmup=60, labeling=False)
        df = df[df["bar_index"] >= I_ANOMALY]
        return (df.sort_values(["bar_index", "zone_id"]).reset_index(drop=True)
                  [["bar_index", "zone_id"] + FEATURE_COLUMNS])

    fa = _future(src_a, m15)
    fb = _future(src_b, _spike_future(m15))
    assert len(fa) > 0 and len(fb) > 0
    try:
        pd.testing.assert_frame_equal(fa, fb, check_exact=True)
    except AssertionError:
        return
    raise AssertionError("anomalia futura NÃO mudou features futuras")


def test_zonemap_outside_range_returns_no_zones():
    m15 = _make_m15(n=200)
    zm = _zonemap_for(m15)
    zm["time_range"]["end"] = m15.index[99].isoformat()
    zm["time_scale"]["end"] = m15.index[99].isoformat()
    src = ZoneMapSource(zm, m15.index)
    assert all(z.source == "zonemap" for z in src.zones_at(50))
    assert src.zones_at(150) == []
