"""Features por zona×barra — fase1-walker-features.md §9 (test_features)."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from VisionMap.python.feature_builder import (
    FEATURE_COLUMNS,
    FeatureBuilder,
    session_of,
)
from VisionMap.python.zone_sources import GridAutoSource, Zone
from VisionMap.python.zone_walker import DATASET_COLUMNS, write_dataset


def _zone_at(price: float, zid: str = "ZT",
             kind: str = "horizontal", ratio: float | None = None) -> Zone:
    p = float(price)
    return Zone(
        id=zid, kind=kind, source="test", ratio=ratio,
        _price_fn=lambda idx, _p=p: np.full(
            np.asarray(idx).shape, _p, dtype=float
        ),
    )


def _m15(n=120, seed=5, start="2026-03-02") -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = 3600.0 + np.cumsum(rng.normal(0.0, 0.8, n))
    open_ = np.roll(close, 1)
    open_[0] = close[0]
    high = np.maximum(open_, close) + rng.uniform(0.2, 2.0, n)
    low = np.minimum(open_, close) - rng.uniform(0.2, 2.0, n)
    return pd.DataFrame(
        {
            "open": open_, "high": high, "low": low, "close": close,
            "volume": rng.integers(800, 4000, n).astype(float),
        },
        index=pd.date_range(start, periods=n, freq="15min"),
    )


def test_dist_atr_signal_and_dir_to_zone():
    # spec §4.1: dist_atr = (price - zone)/atr -> preço ACIMA da zona > 0;
    # dir_to_zone: +1 se zona acima do preço, -1 se abaixo
    m15 = _m15()
    b = FeatureBuilder(m15)
    i = 100
    close, atr_i = float(b.close[i]), float(b.atr14[i])
    assert atr_i > 0

    above = _zone_at(close + 2.0 * atr_i)          # zona acima do preço
    row_a = b.build_row(
        i, above, [(above.id, close + 2.0 * atr_i, "horizontal", None)],
        17.2, {},
    )
    assert row_a["dist_atr"] < 0
    assert abs(row_a["dist_atr"] + 2.0) < 1e-9
    assert row_a["dir_to_zone"] == 1
    assert abs(row_a["dist_step"] - (close - (close + 2.0 * atr_i)) / 17.2) < 1e-9

    below = _zone_at(close - 2.0 * atr_i)          # zona abaixo do preço
    row_b = b.build_row(
        i, below, [(below.id, close - 2.0 * atr_i, "horizontal", None)],
        17.2, {},
    )
    assert row_b["dist_atr"] > 0
    assert abs(row_b["dist_atr"] - 2.0) < 1e-9
    assert row_b["dir_to_zone"] == -1


def test_touch_count_known_scenario():
    # 3 toques conhecidos em 70/80/90; barra âncora 95
    n = 100
    flat_close = np.full(n, 3600.0)
    high = np.full(n, 3601.0)
    low = np.full(n, 3599.0)
    touch_bars = (70, 80, 90)
    for t in touch_bars:
        high[t] = 3610.0
    df = pd.DataFrame(
        {"open": flat_close, "high": high, "low": low, "close": flat_close,
         "volume": np.full(n, 1000.0)},
        index=pd.date_range("2026-03-02", periods=n, freq="15min"),
    )
    b = FeatureBuilder(df)
    i = 95
    zone = _zone_at(3610.0)
    tol = 0.25 * float(b.atr14[i])
    stats = b.touch_stats(i, zone, tol)
    assert stats["touch_count_50"] == 3
    assert stats["touch_count_200"] == 3
    assert stats["bars_since_touch"] == 5
    assert list(stats["_touch_bars"]) == list(touch_bars)

    # barra sem toque: count zera na janela
    stats_prev = b.touch_stats(60, zone, tol)
    assert stats_prev["touch_count_50"] == 0
    assert stats_prev["bars_since_touch"] == 9999


def test_session_of_blocks():
    assert session_of(0) == "asia"
    assert session_of(8) == "london"
    assert session_of(12) == "london"
    assert session_of(15) == "ny"
    assert session_of(21) == "ny"
    assert session_of(22) == "asia"
    assert session_of(23) == "asia"


def test_in_range_flat_vs_trending():
    n = 60
    # flat: range de 20 barras ~2 <= 2*ATR -> in_range=1
    flat = pd.DataFrame(
        {"open": np.full(n, 3600.0), "high": np.full(n, 3601.0),
         "low": np.full(n, 3599.0), "close": np.full(n, 3600.0),
         "volume": np.full(n, 1000.0)},
        index=pd.date_range("2026-03-02", periods=n, freq="15min"),
    )
    b_flat = FeatureBuilder(flat)
    assert int(b_flat.in_range[-1]) == 1

    # trend forte: range ~95 >> 2*ATR -> in_range=0
    close = 3600.0 + np.arange(n) * 5.0
    trend = pd.DataFrame(
        {"open": close - 5.0, "high": close + 1.0, "low": close - 1.0,
         "close": close, "volume": np.full(n, 1000.0)},
        index=pd.date_range("2026-03-02", periods=n, freq="15min"),
    )
    b_trend = FeatureBuilder(trend)
    assert int(b_trend.in_range[-1]) == 0


def test_h1_bias_maps_bull_from_rising_h1():
    # H1 em alta forte por 400 barras -> SMA21 > SMA210 -> bias +1 no M15
    n_h1 = 400
    h1_close = 3600.0 + np.arange(n_h1) * 1.0
    h1 = pd.DataFrame(
        {"open": h1_close - 1.0, "high": h1_close + 0.5,
         "low": h1_close - 1.5, "close": h1_close,
         "volume": np.full(n_h1, 5000.0)},
        index=pd.date_range("2026-01-01", periods=n_h1, freq="h"),
    )
    start = h1.index[300]
    n_m15 = 40
    m15_close = h1_close[300] + np.arange(n_m15) * 0.25
    m15 = pd.DataFrame(
        {"open": m15_close - 0.25, "high": m15_close + 0.5,
         "low": m15_close - 0.5, "close": m15_close,
         "volume": np.full(n_m15, 1000.0)},
        index=pd.date_range(start, periods=n_m15, freq="15min"),
    )
    b = FeatureBuilder(m15, h1)
    assert (b.h1_bias == 1).all(), f"esperava bias +1, viu {set(b.h1_bias)}"


def test_dataset_manifest(tmp_path):
    m15 = _m15(n=300)
    src = GridAutoSource(m15)
    csv_path, man_path, manifest = write_dataset(
        m15, None, src, tmp_path, warmup=40,
        naming_date="20260101", progress_every=0,
    )
    assert csv_path.exists() and man_path.exists()

    m = json.loads(man_path.read_text(encoding="utf-8"))
    assert m["schema"] == "visionmap.dataset.v1"
    assert m["rows"] > 0
    assert m["feature_columns"] == FEATURE_COLUMNS
    assert m["n_label_bars"] > 0 and "max_dist_atr" in m
    dist = m["label_distribution"]
    assert abs(sum(dist.values()) - 1.0) < 1e-6
    assert set(dist) == {"REJECT", "BREAK", "NONE"}

    df = pd.read_csv(csv_path)
    assert list(df.columns) == DATASET_COLUMNS
    assert len(df) == m["rows"]
    # colunas de features na ordem exata do contrato
    feat_cols = [c for c in df.columns if c in set(FEATURE_COLUMNS)]
    assert feat_cols == FEATURE_COLUMNS
