"""Features por zona×barra — fase1-walker-features.md §9 (test_features)."""
from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd
import pytest

from VisionMap.python.feature_builder import (
    FEATURE_COLUMNS,
    FeatureBuilder,
    map_context,
    session_of,
)
from VisionMap.python.market_data import bias_direction
from VisionMap.python.zone_sources import ZoneMapSource, Zone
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


def test_h1_bias_is_causal_on_m5_primary():
    # H1 sobe 400 barras e cai 40 em seguida -> vira bear em algum H1;
    # o corte do bias tem que ser o fechamento real da barra M5 (open+5min),
    # nunca open+15min (bug que puxaria o H1 futuro das :45/:50/:55).
    n_up, n_dn = 400, 40
    up = 3600.0 + np.arange(n_up) * 1.0
    dn = up[-1] - 1.0 - np.arange(1, n_dn + 1) * 10.0
    close = np.concatenate([up, dn])
    h1 = pd.DataFrame(
        {"open": close - 1.0, "high": close + 0.5,
         "low": close - 1.5, "close": close,
         "volume": np.full(len(close), 5000.0)},
        index=pd.date_range("2026-01-01", periods=len(close), freq="h"),
    )
    start = h1.index[400]
    n_m5 = 360  # 30h: cobre a virada (~barra 410) com margem
    m5_close = close[400] + np.arange(n_m5) * 0.1
    m5 = pd.DataFrame(
        {"open": m5_close - 0.1, "high": m5_close + 0.5,
         "low": m5_close - 0.5, "close": m5_close,
         "volume": np.full(n_m5, 1000.0)},
        index=pd.date_range(start, periods=n_m5, freq="5min"),
    )
    b = FeatureBuilder(m5, h1)
    direction = bias_direction(h1, fast=21, slow=210)
    closed = h1.index + pd.Timedelta(hours=1)

    def causal(step_min: int) -> list[int]:
        out = []
        for t in m5.index:
            pos = int(np.searchsorted(
                closed, t + pd.Timedelta(minutes=step_min),
                side="right",
            )) - 1
            v = direction.iloc[pos] if pos >= 0 else "neutral"
            out.append({"bull": 1, "bear": -1}.get(v, 0))
        return out

    want = causal(5)
    assert list(b.h1_bias) == want, "bias M5 não é causal (open+5min)"
    # as barras em que open+15min puxaria H1 futuro existem na janela:
    # sem isso o teste passaria mesmo com o bug (corte nunca divergiria)
    assert want != causal(15), "janela do bug (open+15min) não exercitada"


def test_dataset_manifest(tmp_path):
    m15 = _m15(n=300)
    # zonemap sintético cobrindo todo o período do m15
    t0 = m15.index[0] - pd.Timedelta(hours=1)
    t1 = m15.index[-1] + pd.Timedelta(hours=1)
    zm = {
        "$schema": "visionmap.zonemap.v1",
        "version": 1,
        "source": "<synthetic>",
        "created_at": "2026-01-01T00:00:00Z",
        "price_scale": {"min": 3500.0, "max": 3700.0, "step": 10.0,
                        "y_top": 0, "y_bottom": 400, "a": -0.5, "b": 4000.0},
        "time_range": {"start": t0.isoformat(), "end": t1.isoformat()},
        "time_scale": {"start": t0.isoformat(), "end": t1.isoformat(),
                       "x_left": 0, "x_right": 1000,
                       "step_px": 10.0, "step_bars": 4.0},
        "horizontals": [{"id": "H0", "price": 3600.0, "pixel_y": 700.0,
                         "support_px": 900, "confidence": 0.9}],
        "verticals": [], "diagonals": [], "zones": [],
        "validation": {"ref_levels_matched": 1, "ref_levels_total": 1,
                       "match_rate": 1.0, "passed": True,
                       "discarded_candidates": 0},
    }
    src = ZoneMapSource(zm, m15.index)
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


# ------------------------------------------------------------------ Fase 2a

def _ctx_zonemap(m15: pd.DataFrame, *, horizontals, diagonals,
                 nodes=None) -> dict:
    """Zonemap sintético p/ `map_context` (H/D/nós configuráveis)."""
    t0 = m15.index[0] - pd.Timedelta(hours=1)
    t1 = m15.index[-1] + pd.Timedelta(hours=1)
    return {
        "$schema": "visionmap.zonemap.v1",
        "version": 1,
        "source": "<synthetic-ctx>",
        "created_at": "2026-01-01T00:00:00Z",
        "price_scale": {"min": 3500.0, "max": 3700.0, "step": 10.0,
                        "y_top": 0, "y_bottom": 400, "a": -0.5, "b": 4000.0},
        "time_range": {"start": t0.isoformat(), "end": t1.isoformat()},
        "time_scale": {"start": t0.isoformat(), "end": t1.isoformat(),
                       "x_left": 0, "x_right": 1000,
                       "step_px": 10.0, "step_bars": 4.0},
        "horizontals": horizontals,
        "verticals": [],
        "diagonals": diagonals,
        "zones": [],
        "nodes": nodes or [],
        "validation": {"ref_levels_matched": 1, "ref_levels_total": 1,
                       "match_rate": 1.0, "passed": True,
                       "discarded_candidates": 0},
    }


def _flat_m15(n=120, start="2026-03-02") -> pd.DataFrame:
    """Barras planas (ATR=2) — cenário controlado de toques."""
    close = np.full(n, 3600.0)
    return pd.DataFrame(
        {"open": close.copy(), "high": np.full(n, 3601.0),
         "low": np.full(n, 3599.0), "close": close,
         "volume": np.full(n, 1000.0)},
        index=pd.date_range(start, periods=n, freq="15min"),
    )


def test_node_causality_and_signal():
    """Nó só vale a partir da própria barra; sinal = (close − nó)/ATR."""
    m15 = _flat_m15()
    b = FeatureBuilder(m15)
    i_node = 60
    # nó ACIMA do preço na barra 60 → node_dist_atr negativo
    node_price = float(b.close[i_node]) + 2.0 * float(b.atr14[i_node])
    zm = _ctx_zonemap(
        m15, horizontals=[], diagonals=[],
        nodes=[{"id": "N0", "pixel_x": 100.0, "pixel_y": 200.0,
                "price": node_price,
                "time": m15.index[i_node].isoformat(),
                "lines": ["D0", "H0"], "kinds": ["D", "H"]}],
    )
    src = ZoneMapSource(zm, m15.index)

    # antes da barra do nó: sem nó elegível → NaN (nunca look-ahead)
    assert math.isnan(map_context(src, b, i_node - 1)["node_dist_atr"])
    # a partir da própria barra (inclusive): valor com sinal
    ctx = map_context(src, b, i_node)
    assert ctx["node_dist_atr"] == pytest.approx(-2.0, abs=1e-9)
    # depois: continua elegível (nó é permanente)
    assert math.isfinite(map_context(src, b, i_node + 30)["node_dist_atr"])


def test_node_without_time_is_always_eligible():
    m15 = _flat_m15()
    b = FeatureBuilder(m15)
    i = 30
    node_price = float(b.close[i]) - 3.0 * float(b.atr14[i])
    zm = _ctx_zonemap(
        m15, horizontals=[], diagonals=[],
        nodes=[{"id": "N0", "pixel_x": 1.0, "pixel_y": 2.0,
                "price": node_price, "time": None,
                "lines": ["D0", "H0"], "kinds": ["D", "H"]}],
    )
    src = ZoneMapSource(zm, m15.index)
    # sem calibração de tempo → elegível desde o início
    ctx = map_context(src, b, i)
    assert ctx["node_dist_atr"] == pytest.approx(3.0, abs=1e-9)


def test_touch_h_and_d_known_scenario():
    """Toques conhecidos: H em 70/80/90, D em 75/85 (contagem por barra)."""
    n = 120
    m15 = _flat_m15(n)
    h_bars, d_bars, late_h = (70, 80, 90), (75, 85), 110
    # H0=3610 e H1=3611: a barra que toca as DUAS conta 1
    for t in h_bars + (late_h,):
        m15.iloc[t, m15.columns.get_loc("high")] = 3611.0
    # diagonal com preço CONSTANTE 3580 (y=840 com a=-0.5, b=4000)
    for t in d_bars:
        m15.iloc[t, m15.columns.get_loc("low")] = 3580.0

    zm = _ctx_zonemap(
        m15,
        horizontals=[
            {"id": "H0", "price": 3610.0, "pixel_y": 780.0,
             "support_px": 900, "confidence": 0.9},
            {"id": "H1", "price": 3611.0, "pixel_y": 778.0,
             "support_px": 900, "confidence": 0.9},
        ],
        diagonals=[{"id": "D0", "anchor": "bot",
                    "from": {"x": 0.0, "y": 840.0},
                    "to": {"x": 1000.0, "y": 840.0},
                    "ratio": 1.0, "ratio_estimated": False,
                    "angle_deg": 45.0, "support_px": 800,
                    "confidence": 0.9}],
    )
    src = ZoneMapSource(zm, m15.index)
    b = FeatureBuilder(m15)
    assert src.range_lo == 0

    i = 95
    ctx = map_context(src, b, i)
    # 3 barras de H (70/80/90); barra 110 fora da janela; toque duplo = 1
    assert ctx["touch_h_200"] == 3
    # 2 barras de D (75/85)
    assert ctx["touch_d_200"] == 2

    # recorte ao range do mapa: começa depois → some o que é anterior
    zm2 = dict(zm)
    zm2["time_range"] = dict(zm["time_range"])
    zm2["time_range"]["start"] = m15.index[80].isoformat()
    src2 = ZoneMapSource(zm2, m15.index)
    assert src2.range_lo == 80
    ctx2 = map_context(src2, b, i)
    assert ctx2["touch_h_200"] == 2   # só as barras 80 e 90
    assert ctx2["touch_d_200"] == 1   # só a barra 85


def test_map_context_defaults_for_source_without_map():
    m15 = _flat_m15()
    b = FeatureBuilder(m15)

    # fonte None → defaults completos
    ctx = map_context(None, b, 30)
    assert math.isnan(ctx["node_dist_atr"])
    assert ctx["touch_h_200"] == 0 and ctx["touch_d_200"] == 0

    # duck-typed sem node_prices_at/line_groups → defaults
    class _SemMap:
        pass

    ctx = map_context(_SemMap(), b, 30)
    assert math.isnan(ctx["node_dist_atr"])
    assert ctx["touch_h_200"] == 0 and ctx["touch_d_200"] == 0

    # zonemap sem nodes: toques continuam, nó fica NaN
    zm = _ctx_zonemap(
        m15,
        horizontals=[{"id": "H0", "price": 3601.0, "pixel_y": 700.0,
                      "support_px": 900, "confidence": 0.9}],
        diagonals=[], nodes=None,
    )
    src = ZoneMapSource(zm, m15.index)
    ctx = map_context(src, b, 30)
    assert math.isnan(ctx["node_dist_atr"])
    assert ctx["touch_h_200"] >= 0 and ctx["touch_d_200"] == 0


def test_build_row_keeps_map_context_defaults_without_bar_feats():
    """build_row nunca emite linha sem as 3 colunas (defaults no início)."""
    m15 = _flat_m15()
    b = FeatureBuilder(m15)
    zone = _zone_at(3600.0)
    row = b.build_row(50, zone, [(zone.id, 3600.0, "horizontal", None)],
                      10.0, {})
    for col in ("node_dist_atr", "touch_h_200", "touch_d_200"):
        assert col in row
    assert math.isnan(row["node_dist_atr"])
    assert row["touch_h_200"] == 0 and row["touch_d_200"] == 0
    # colunas novas presentes e na ordem do contrato (25 features)
    assert FEATURE_COLUMNS[-3:] == ["node_dist_atr", "touch_h_200",
                                    "touch_d_200"]
    assert len(FEATURE_COLUMNS) == 25
