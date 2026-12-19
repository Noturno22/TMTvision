"""Fontes de zonas: ZoneMap (tz-aware do JSON) — sem grid_auto."""
from __future__ import annotations

import numpy as np
import pandas as pd

from VisionMap.python.zone_sources import ZoneMapSource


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
    src = ZoneMapSource(zm, m15.index)
    zones_in = src.zones_at(100)     # 2026-11-21 01:00 -> dentro
    zones_out = src.zones_at(200)    # 2026-11-22 -> fora
    assert zones_in and all(z.source == "zonemap" for z in zones_in)
    assert zones_out == []


def test_wall_clock_digits_preserved_without_tz_conversion():
    """tz deve ser REMOVIDO (dígitos intactos), não convertido p/ outro fuso."""
    m15 = _bars()
    zm = _zonemap_aware("2026-11-21T00:00:00Z", "2026-11-21T06:00:00Z")
    src = ZoneMapSource(zm, m15.index)
    assert src.t0 == pd.Timestamp("2026-11-21 00:00:00")
    assert src.t1 == pd.Timestamp("2026-11-21 06:00:00")
    assert src.t0.tzinfo is None
    assert not src.in_range(0)        # 2026-11-20 00:00 < início do range
    assert src.in_range(96)           # 2026-11-21 00:00: início do range
    assert src.in_range(100)          # 2026-11-21 01:00: dentro
    assert not src.in_range(200)      # 2026-11-22: fora


def test_diagonal_price_sane_for_us_and_ns_index():
    """Regressão: pandas >= 3 traz o índice em datetime64[us].

    `_ts_ns` convertia `astype("int64")` direto (µs) e misturava com
    `_t_left/_t_right` em ns (`Timestamp.value`) — a reta da diagonal
    extrapolava para centenas de milhares e o filtro `max_dist_atr` do
    walker descartava TODAS as diagonais do zonemap.
    """
    for unit in ("us", "ns"):
        m15 = _bars(n=300, start="2026-11-20")
        idx = m15.index.astype(f"datetime64[{unit}]")
        zm = _zonemap_aware("2026-11-21T00:00:00Z", "2026-11-24T00:00:00Z")
        zm["diagonals"] = [{
            "id": "D0",
            "from": {"x": 0.0, "y": 0.0},
            "to": {"x": 1000.0, "y": 400.0},
            "ratio": 1.0,
        }]
        src = ZoneMapSource(zm, idx)
        i = 100  # 2026-11-21 01:00 — dentro do time_range (72h de range)
        diags = [z for z in src.zones_at(i) if z.kind == "diagonal"]
        assert diags, f"unit={unit}: diagonal ativa esperada na barra {i}"
        # price_scale a=-0.5, b=4000: y 0→400 ⇒ preço 4000→3800 no tempo.
        # barra i = 1h após t0 = 1/72 do range ⇒ 4000 − 200/72.
        esperado = 4000.0 - 200.0 / 72.0
        got = diags[0].price_at(i)
        assert abs(got - esperado) < 0.5, f"unit={unit}: price_at={got}"


def _zonemap_short_diagonal() -> dict:
    """Mapa 72h com diagonal desenhada so nos primeiros 25% do range.

    x 0->250 de x_left=0..x_right=1000 => segmento cobre 0..18h do range
    (2026-11-21 00:00..18:00). Barras alem de index 168 estao fora.
    """
    zm = _zonemap_aware("2026-11-21T00:00:00Z", "2026-11-24T00:00:00Z")
    zm["diagonals"] = [{
        "id": "D0",
        "from": {"x": 0.0, "y": 0.0},
        "to": {"x": 250.0, "y": 100.0},
        "ratio": 1.0,
    }]
    return zm


def test_diagonal_price_nan_outside_drawn_segment():
    """Regress�o: price_fn extrapolava a reta INFINITAMENTE.

    A diagonal so existe entre `from`->`to`. Fora do segmento o preco deve
    ser NaN e a zona nao pode aparecer em `zones_at` - senao o walker emite
    `zone_price=NaN` (abs(close-nan) > x e False -> linha nao descartada),
    `dir_to_zone` vira 0 e touch_audit registra toque sem linha nenhuma
    (29% dos toques de zonemap_xuusd_aula eram fantasma).
    """
    m15 = _bars(n=300, start="2026-11-20")
    src = ZoneMapSource(_zonemap_short_diagonal(), m15.index)

    i_in, i_out = 120, 250   # 03:00 (dentro) vs 2026-11-22 14:30 (fora)

    # dentro: zona presente e preco finito
    z_in = [z for z in src.zones_at(i_in) if z.kind == "diagonal"]
    assert z_in, "diagonal esperada dentro do segmento"
    assert np.isfinite(z_in[0].price_at(i_in))

    # fora: ausente de zones_at (nao vaza p/ walker/backtest/sinais)
    z_out = [z for z in src.zones_at(i_out) if z.kind == "diagonal"]
    assert z_out == [], "diagonal fora do segmento nao pode estar em zones_at"
    # a horizontal do mapa continua la (só a diagonal e recortada)
    assert any(z.kind == "horizontal" for z in src.zones_at(i_out))

    # price_fn direto (line_groups/_touch_mask usam ele): NaN fora
    d = src.line_groups()[1][0]
    assert np.isnan(d.price_at(i_out)), "price_at fora do segmento deve ser NaN"
    assert np.isfinite(d.price_at(i_in))
    assert d.t_lo is not None and d.t_hi is not None and d.t_lo < d.t_hi


def test_touch_mask_ignores_phantom_diagonal():
    """`touch_d_200` nao pode contar toque onde a diagonal nao foi desenhada."""
    from VisionMap.python.feature_builder import FeatureBuilder, _touch_mask

    m15 = _bars(n=300, start="2026-11-20")
    src = ZoneMapSource(_zonemap_short_diagonal(), m15.index)
    builder = FeatureBuilder(m15)
    d = src.line_groups()[1][0]

    # janela inteira ALEM do segmento (termina no index 168)
    mask_fora = _touch_mask(builder, 250, 299, [d])
    assert mask_fora.size == 50
    assert not mask_fora.any(), "toque fora do segmento nao pode contar"

    # janela coberta pelo segmento: comportamento preservado (sem NaN)
    mask_dentro = _touch_mask(builder, 96, 168, [d])
    assert mask_dentro.size == 73
    assert not np.isnan(mask_dentro).any()
