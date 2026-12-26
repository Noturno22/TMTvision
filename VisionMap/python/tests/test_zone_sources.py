"""Fontes de zonas: ZoneMap (tz-aware do JSON) — sem grid_auto."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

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

    # janela coberta pelo segmento (comportamento preservado, sem NaN)
    mask_dentro = _touch_mask(builder, 96, 168, [d])
    assert mask_dentro.size == 73
    assert not np.isnan(mask_dentro).any()


#-- modo espaco-X (time_anchors -> indice de barra, §8.10 opção D) -----------

def _bars_weekend() -> pd.DataFrame:
    """Barras qui.17/12 16:00 → ter.22/12 12:00 SEM sabado/domingo.

    Índice: 0..127 = qui16:00→sex23:45, 128 = seg00:00, 176 = seg12:00,
    188 = seg15:00, 272 = ter12:00 (273 barras).
    """
    idx = pd.date_range("2026-12-17 16:00", "2026-12-22 12:00", freq="15min")
    idx = idx[idx.day_of_week < 5]
    rng = np.random.default_rng(7)
    close = 3900.0 + np.cumsum(rng.normal(0, 1.0, len(idx)))
    return pd.DataFrame(
        {
            "open": np.roll(close, 1),
            "high": close + rng.uniform(0.5, 2.0, len(idx)),
            "low": close - rng.uniform(0.5, 2.0, len(idx)),
            "close": close,
            "volume": rng.integers(500, 3000, len(idx)).astype(float),
        },
        index=idx,
    )


def _zonemap_weekend(with_anchors: bool = True) -> dict:
    """Mapa cujo `time_scale` wall-clock atravessa o fim de semana (ERRADO p/
    o eixo real, que é linear no índice de barra) + âncoras corretas.

    âncoras: x=100 ↔ sex 18/12 12:00 (bar 80), x=900 ↔ seg 21/12 12:00
    (bar 176) → fit bar-space: slope 800/96, x=0 → bar 68 (seg 18/12 09:00).
    Diagonal x 100→900, y 0→400 (preço 4000→3800 com a=-0.5, b=4000).
    """
    zm = _zonemap_aware("2026-12-17T16:00:00Z", "2026-12-22T12:00:00Z")
    zm["roi"] = {"x0": 0, "y0": 0, "x1": 1000, "y1": 400}
    zm["diagonals"] = [{
        "id": "D0",
        "from": {"x": 100.0, "y": 0.0},
        "to": {"x": 900.0, "y": 400.0},
        "ratio": 1.0,
    }]
    if with_anchors:
        zm["time_anchors"] = [
            [100.0, "2026-12-18T12:00:00+00:00"],
            [900.0, "2026-12-21T12:00:00+00:00"],
        ]
    return zm


def test_time_anchors_bar_index_mode_overrides_wall_clock():
    """D2+D: com âncoras no JSON, preço/recorte/domínio vão por ÍNDICE de barra.

    No modo wall-clock a diagonal daria 3826.7 na barra de seg 12:00 (o
    relógio de parede ignora o gap de fim de semana); no índice de barra o
    valor correto é 3800.0 (§8.8: +21.5h/+14.3h de erro no time_range).
    """
    m15 = _bars_weekend()
    src = ZoneMapSource(_zonemap_weekend(), m15.index)

    # (1) preço da diagonal no espaço-X: exato no índice de barra
    d = [z for z in src.zones_at(176) if z.kind == "diagonal"]
    assert d, "diagonal deve estar ativa na barra seg 12:00"
    assert d[0].price_at(176) == pytest.approx(3800.0, abs=0.01)
    assert abs(d[0].price_at(176) - 3826.72) > 10.0  # ≠ wall-clock
    assert d[0].price_at(80) == pytest.approx(4000.0, abs=0.01)

    # (2) recorte t0/t1 por índice (x=0 → bar 68 = 18/12 09:00; wall-clock
    #     daria 17/12 16:00 = bar 0)
    assert abs(src.t0.value - pd.Timestamp("2026-12-18 09:00").value) <= 60 * 10**9
    assert src.range_lo >= 68
    assert not src.in_range(0) and src.in_range(68)

    # (3) domínio do desenho: em range mas antes do segmento (bar 70,
    #     x(70)=16.7 < 100) não há diagonal; a horizontal continua lá.
    #     Fora do recorte (bar 0 < t0) nenhuma zona.
    assert src.in_range(70)
    assert not any(z.kind == "diagonal" for z in src.zones_at(70))
    assert any(z.kind == "horizontal" for z in src.zones_at(70))
    assert src.zones_at(0) == []


def test_without_time_anchors_keeps_wall_clock_fallback():
    """Mapa sem `time_anchors` → comportamento wall-clock anterior intacto."""
    m15 = _bars_weekend()
    zm = _zonemap_weekend(with_anchors=False)
    src = ZoneMapSource(zm, m15.index)

    assert src.t0 == pd.Timestamp("2026-12-17 16:00")
    assert src.range_lo == 0
    assert src.in_range(0)
    d = [z for z in src.zones_at(176) if z.kind == "diagonal"]
    assert d
    # wall-clock: 3826.7 (≠ 3800 do índice de barra)
    assert d[0].price_at(176) == pytest.approx(3826.72, abs=0.5)


def test_time_anchors_bar_shift_desloca_o_fit():
    """S3.4: `time_anchors_bar_shift` soma na posição das âncoras.

    x_imagem(j) = fit_sem_shift(j − 4): a diagonal é avaliada 4 barras à
    esquerda — barra 176 passa do preço de x=900 (3800.0) para o de
    x=866.67 (3808.33). JSON sem a chave → dispatch (aqui: 0) inalterado.
    """
    m15 = _bars_weekend()
    base = ZoneMapSource(_zonemap_weekend(), m15.index)
    zm = _zonemap_weekend()
    zm["time_anchors_bar_shift"] = 4
    src = ZoneMapSource(zm, m15.index)

    d0 = [z for z in base.zones_at(176) if z.kind == "diagonal"]
    assert d0 and d0[0].price_at(176) == pytest.approx(3800.0, abs=0.01)
    d1 = [z for z in src.zones_at(176) if z.kind == "diagonal"]
    assert d1
    assert d1[0].price_at(176) == pytest.approx(3808.33, abs=0.01)
    # barra âncora do x=100: com shift o preço avaliado no x de j−4 é
    # 4000.0 (x=100 → y=0); sem shift seria 3991.67 (4 barras à direita)
    assert d1[0].price_at(84) == pytest.approx(4000.0, abs=0.01)
    assert d0[0].price_at(84) == pytest.approx(3991.67, abs=0.01)
