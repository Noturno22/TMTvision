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


def test_future_spike_does_not_change_liq_sweep_gate():
    """HANDOFF-HEUR-GATES §7: spike futuro não muda o gate na barra i.

    Espelho do contrato de features: anomalia em I_ANOMALY (50 barras à
    frente de I_REF) não altera o veredito de `liq_sweep` em nenhum
    i <= I_REF (pivôs, eventos e ATR anteriores são causais).
    """
    from VisionMap.python.heur_gates import build_gate_contexts
    from VisionMap.python.market_data import atr as atr_series

    m15 = _make_m15()
    spiked = _spike_future(m15)
    ctx_a = build_gate_contexts(
        m15, atr_series(m15, 14).to_numpy(float), ("liq_sweep",))
    ctx_b = build_gate_contexts(
        spiked, atr_series(spiked, 14).to_numpy(float), ("liq_sweep",))
    ga, gb = ctx_a["liq_sweep"], ctx_b["liq_sweep"]
    checked = 0
    for i in range(0, I_REF + 1):
        for d in (1, -1, 0):
            assert ga.ok(i, d) == gb.ok(i, d), f"gate mudou na barra {i}"
            checked += 1
    assert checked > 0


def test_future_spike_does_not_change_ote_gate():
    """HANDOFF-HEUR-GATES §7 (gate 3 `ote`): spike futuro não muda o gate.

    Pernas/ATR de i <= I_REF só dependem de dados <= i (pivôs 2-2 com
    pos+2 <= i); anomalia em I_ANOMALY não altera o veredito do `ote`
    em nenhuma barra até I_REF, para nenhum nível testado.
    """
    from VisionMap.python.heur_gates import build_gate_contexts
    from VisionMap.python.market_data import atr as atr_series

    m15 = _make_m15()
    spiked = _spike_future(m15)
    atr_a = atr_series(m15, 14).to_numpy(float)
    atr_b = atr_series(spiked, 14).to_numpy(float)
    ga = build_gate_contexts(m15, atr_a, ("ote",))["ote"]
    gb = build_gate_contexts(spiked, atr_b, ("ote",))["ote"]
    levels = (3600.0, 3580.0, 3650.0)   # níveis fixos p/ comparar veredito
    checked = 0
    for i in range(0, I_REF + 1):
        for d in (1, -1, 0):
            for lv in levels:
                assert ga.ok(i, d, None, lv) == gb.ok(i, d, None, lv), \
                    f"gate ote mudou na barra {i} (d={d}, level={lv})"
                checked += 1
    assert checked > 0


def test_future_spike_does_not_change_ob_fvg_gate():
    """HANDOFF-HEUR-GATES §7 (gate 4 `ob_fvg`): spike futuro não muda o gate.

    FVGs (3ª barra `k+2 <= i` + idade ≤ 48), pivôs OB (`pos+2 <= i`),
    close e ATR de i <= I_REF só dependem de dados <= i; anomalia em
    I_ANOMALY não altera o veredito do `ob_fvg` em nenhuma barra até
    I_REF, para nenhum nível testado.
    """
    from VisionMap.python.heur_gates import build_gate_contexts
    from VisionMap.python.market_data import atr as atr_series

    m15 = _make_m15()
    spiked = _spike_future(m15)
    atr_a = atr_series(m15, 14).to_numpy(float)
    atr_b = atr_series(spiked, 14).to_numpy(float)
    ga = build_gate_contexts(m15, atr_a, ("ob_fvg",))["ob_fvg"]
    gb = build_gate_contexts(spiked, atr_b, ("ob_fvg",))["ob_fvg"]
    levels = (3600.0, 3580.0, 3650.0)   # níveis fixos p/ comparar veredito
    checked = 0
    for i in range(0, I_REF + 1):
        for d in (1, -1, 0):
            for lv in levels:
                assert ga.ok(i, d, None, lv) == gb.ok(i, d, None, lv), \
                    f"gate ob_fvg mudou na barra {i} (d={d}, level={lv})"
                checked += 1
    assert checked > 0


def test_future_spike_does_not_change_rsi_div_gate():
    """HANDOFF-HEUR-GATES §7 (gate 5 `rsi_div`): spike futuro não muda o gate.

    RSI Wilder (incremental, só closes <= t), pares de pivôs 2-2 com
    `pos+2 <= i` e comparações nas barras dos pivôs de i <= I_REF só
    dependem de dados <= i; anomalia em I_ANOMALY não altera o veredito
    do `rsi_div` em nenhuma barra até I_REF (`level` é ignorado pelo
    gate — comparação é só (i, direção)).
    """
    from VisionMap.python.heur_gates import build_gate_contexts
    from VisionMap.python.market_data import atr as atr_series

    m15 = _make_m15()
    spiked = _spike_future(m15)
    ctx_a = build_gate_contexts(
        m15, atr_series(m15, 14).to_numpy(float), ("rsi_div",))
    ctx_b = build_gate_contexts(
        spiked, atr_series(spiked, 14).to_numpy(float), ("rsi_div",))
    ga, gb = ctx_a["rsi_div"], ctx_b["rsi_div"]
    checked = 0
    for i in range(0, I_REF + 1):
        for d in (1, -1, 0):
            assert ga.ok(i, d) == gb.ok(i, d), \
                f"gate rsi_div mudou na barra {i} (d={d})"
            checked += 1
    assert checked > 0


def test_future_spike_does_not_change_ma_cross_gate():
    """HANDOFF-HEUR-GATES §7 (gate 6 `ma_cross`): spike futuro não muda o gate.

    `ema9_21_state` (EMA recursiva, só closes <= t), `h1_bias` (último
    H1 fechado <= fecho da M15) e a última mudança de estado de i <= I_REF
    só dependem de dados <= i; anomalia em I_ANOMALY não altera o
    veredito do `ma_cross` em nenhuma barra até I_REF (`level` é
    ignorado pelo gate — comparação é só (i, direção)).
    """
    from VisionMap.python.feature_builder import FeatureBuilder
    from VisionMap.python.heur_gates import build_gate_contexts
    from VisionMap.python.market_data import atr as atr_series

    m15 = _make_m15()
    h1 = _make_h1()
    spiked = _spike_future(m15)
    atr_a = atr_series(m15, 14).to_numpy(float)
    atr_b = atr_series(spiked, 14).to_numpy(float)
    b_a = FeatureBuilder(m15, h1)
    b_b = FeatureBuilder(spiked, h1)
    ga = build_gate_contexts(m15, atr_a, ("ma_cross",),
                             builder=b_a)["ma_cross"]
    gb = build_gate_contexts(spiked, atr_b, ("ma_cross",),
                             builder=b_b)["ma_cross"]
    checked = 0
    for i in range(0, I_REF + 1):
        for d in (1, -1, 0):
            assert ga.ok(i, d) == gb.ok(i, d), \
                f"gate ma_cross mudou na barra {i} (d={d})"
            checked += 1
    assert checked > 0


def _make_m5(n=1800, seed=13) -> pd.DataFrame:
    """M5 sintético alinhado ao _make_m15: mesma data de início, 3 barras
    por M15 (barra M15 i fecha no fecho do M5 de índice 3i+2)."""
    rng = np.random.default_rng(seed)
    close = 3600.0 + np.cumsum(rng.normal(0.0, 0.5, n))
    open_ = np.roll(close, 1)
    open_[0] = close[0]
    high = np.maximum(open_, close) + rng.uniform(0.1, 1.0, n)
    low = np.minimum(open_, close) - rng.uniform(0.1, 1.0, n)
    idx = pd.date_range("2026-06-01", periods=n, freq="5min")
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close,
         "volume": rng.integers(200, 1500, n).astype(float)},
        index=idx,
    )


def test_future_m5_spike_does_not_change_ltf_gate():
    """HANDOFF-HEUR-GATES §7 (gate 7 `ltf`): spike M5-FUTURO não muda o gate.

    Contrato dedicado do D29/§5: o M5 só entra pelo fecho
    (`time+5min <= m15_close`), então para i <= I_REF o candle mapeado é
    sempre de índice <= 3i+2 <= 3*I_REF+2. Anomalia nos M5 a partir do
    índice 3*(I_REF+1) (primeiro M5 que fecha DEPOIS do fecho da M15
    I_REF) não altera mapeamento, EMA9 nem veredito em nenhuma barra até
    I_REF, para nenhum nível testado.
    """
    from VisionMap.python.heur_gates import build_gate_contexts
    from VisionMap.python.market_data import atr as atr_series

    m15 = _make_m15()
    m5 = _make_m5(n=len(m15) * 3)
    spiked = m5.copy()
    k0 = 3 * (I_REF + 1)                    # 1º M5 fechado após a M15 I_REF
    assert (m5.index[k0] + pd.Timedelta(minutes=5)) > (
        m15.index[I_REF] + pd.Timedelta(minutes=15))
    for col in ("high", "low", "close"):
        spiked.iloc[k0:, spiked.columns.get_loc(col)] *= 100.0
    atr = atr_series(m15, 14).to_numpy(float)
    ga = build_gate_contexts(m15, atr, ("ltf",), m5=m5)["ltf"]
    gb = build_gate_contexts(m15, atr, ("ltf",), m5=spiked)["ltf"]
    levels = (3600.0, 3580.0, 3650.0)       # níveis fixos p/ comparar veredito
    checked = 0
    for i in range(0, I_REF + 1):
        for d in (1, -1, 0):
            for lv in levels:
                assert ga.ok(i, d, None, lv) == gb.ok(i, d, None, lv), \
                    f"gate ltf mudou na barra {i} (d={d}, level={lv})"
                checked += 1
    assert checked > 0


def _make_m15_trend(days=40, seed=5) -> pd.DataFrame:
    """M15 em alta clara (viés D1 = +1) p/ o gate `top_down` (D58)."""
    rng = np.random.default_rng(seed)
    n = days * 96
    close = (3600.0 + 0.3 * np.arange(n)
             + np.cumsum(rng.normal(0.0, 0.4, n)))
    open_ = np.roll(close, 1)
    open_[0] = close[0]
    high = np.maximum(open_, close) + rng.uniform(0.5, 2.0, n)
    low = np.minimum(open_, close) - rng.uniform(0.5, 2.0, n)
    idx = pd.date_range("2026-06-01", periods=n, freq="15min")
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close,
         "volume": rng.integers(800, 4000, n).astype(float)},
        index=idx,
    )


def test_future_spike_does_not_change_top_down_gate():
    """D58 (`top_down`): spike futuro não muda o gate (viés D1 causal).

    O dia da anomalia só fica disponível no fecho da virada (D+1
    00:00, paridade `_map_h1_bias`); para i <= I_REF o mapeamento usa
    só dias FECHADOS <= fecho da barra i, então o veredito não muda em
    nenhuma barra até I_REF. O spike é real (não-vazio): a partir do
    dia seguinte ao da anomalia o ATR D1 estoura e o viés vira 0
    (dead-zone) no frame alterado — só no FUTURO.
    """
    from VisionMap.python.heur_gates import build_gate_contexts
    from VisionMap.python.market_data import atr as atr_series

    m15 = _make_m15_trend()                 # 40 dias, alta
    i_ref = 33 * 96 + 10                    # dia 33 (viés ativo, slow=30)
    spike_bar = 36 * 96                     # dia 36 (5 dias depois de i_ref)
    spiked = m15.copy()
    sl = slice(spike_bar, spike_bar + 3)
    for col in ("high", "low", "close"):
        spiked.iloc[sl, spiked.columns.get_loc(col)] *= 100.0
    atr_a = atr_series(m15, 14).to_numpy(float)
    atr_b = atr_series(spiked, 14).to_numpy(float)
    ga = build_gate_contexts(m15, atr_a, ("top_down",))["top_down"]
    gb = build_gate_contexts(spiked, atr_b, ("top_down",))["top_down"]
    assert ga.bias[i_ref] == 1              # alta -> viés bull (não-vazio)
    checked = 0
    for i in range(0, i_ref + 1):
        for d in (1, -1, 0):
            assert ga.ok(i, d) == gb.ok(i, d), \
                f"gate top_down mudou na barra {i} (d={d})"
            checked += 1
    assert checked > 0
    # o spike PROPAGA no futuro (prova que a perturbação é real):
    # dia 37+ usa o dia 36 (ATR D1 estourado -> neutro) só no alterado
    future = 37 * 96 + 5
    assert ga.bias[future] == 1
    assert gb.bias[future] == 0
