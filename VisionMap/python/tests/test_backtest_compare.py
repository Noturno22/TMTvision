from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from VisionMap.python.backtest_compare import (
    MODE_B_HEUR,
    MODE_C_MODEL,
    Signal,
    _make_signal,
    filter_source,
    gen_mode_model,
    render_report,
    select_model_signals,
    simulate,
)
from VisionMap.python.feature_builder import FEATURE_COLUMNS


class _FakeBooster:
    def __init__(self, scores_by_dist):
        self.scores_by_dist = scores_by_dist

    def predict(self, X):
        # lote (modo C real) ou 1 linha — mesmo mapeamento dist -> score
        return [self.scores_by_dist.get(round(float(d), 3), 0.0)
                for d in X["dist_atr"]]


class _FakeSource:
    def __init__(self, zones):
        self._zones = zones

    def zones_at(self, i):
        return self._zones

    def step_at(self, i):
        return 10.0


class _Zone:
    def __init__(self, zid, price, kind="horizontal", source="zonemap"):
        self.id = zid
        self.kind = kind
        self.source = source
        self._price = float(price)
        self.ratio = None

    def price_at(self, i):
        return self._price


def _make_m15(n=120, start=2000.0):
    idx = pd.date_range("2025-01-01", periods=n, freq="15min")
    base = np.full(n, start)
    df = pd.DataFrame(
        {
            "open": base,
            "high": base + 2.0,
            "low": base - 2.0,
            "close": base,
            "volume": np.ones(n) * 100,
        },
        index=idx,
    )
    return df


def test_gen_mode_model_respects_score_threshold():
    m15 = _make_m15(120, start=2000.0)
    atr = np.ones(len(m15)) * 10.0
    builder = type("B", (), {})()
    builder.close = m15["close"].to_numpy(float)

    def fake_build_row(i, z, lines, step, cache, bar_feats=None, confluence=None):
        row = {c: 0 for c in FEATURE_COLUMNS}
        row["dist_atr"] = (builder.close[i] - z.price_at(i)) / atr[i]
        row["session"] = "london"
        return row

    builder.build_row = fake_build_row
    builder.bar_features = lambda i: {}
    builder.confluence_features = lambda i, lines: {}

    # z1 near below with low score, z2 farther below with high score; z3 above provides TP line
    zones = [_Zone("z1", 1999.0), _Zone("z2", 1995.0), _Zone("z3", 2035.0)]
    src = _FakeSource(zones)
    booster = _FakeBooster({0.1: 0.2, 0.5: 0.9})
    meta = {"feature_columns": FEATURE_COLUMNS, "version": 2, "task": "binary_reject_vs_none"}

    sigs = gen_mode_model(m15, None, src, atr, builder, min_score=0.5, model_bundle=(booster, meta), warmup=10)
    assert sigs
    assert all(s.zone_id == "z2" for s in sigs)
    assert all(s.direction == 1 for s in sigs)


def test_gen_mode_model_no_signal_when_below_threshold():
    m15 = _make_m15(120, start=2000.0)
    atr = np.ones(len(m15)) * 10.0
    builder = type("B", (), {})()
    builder.close = m15["close"].to_numpy(float)

    def fake_build_row(i, z, lines, step, cache, bar_feats=None, confluence=None):
        row = {c: 0 for c in FEATURE_COLUMNS}
        row["dist_atr"] = (builder.close[i] - z.price_at(i)) / atr[i]
        row["session"] = "london"
        return row

    builder.build_row = fake_build_row
    builder.bar_features = lambda i: {}
    builder.confluence_features = lambda i, lines: {}
    src = _FakeSource([_Zone("z1", 1995.0), _Zone("z3", 2035.0)])
    booster = _FakeBooster({0.5: 0.1})
    meta = {"feature_columns": FEATURE_COLUMNS, "version": 2, "task": "binary_reject_vs_none"}
    sigs = gen_mode_model(m15, None, src, atr, builder, min_score=0.5, model_bundle=(booster, meta), warmup=10)
    assert sigs == []


def test_make_signal_and_simulate_smoke():
    m15 = _make_m15(120, start=2000.0)
    atr_i = 10.0
    lines = [1990.0, 2010.0, 2030.0]
    sig = _make_signal(60, 1, 1990.0, float(m15["close"].iloc[60]), atr_i, lines, "z1")
    assert sig is not None
    res = simulate(MODE_C_MODEL, [sig], m15)
    assert res.n_trades == 1


def test_simulate_applies_spread_and_commission():
    m15 = _make_m15(200, start=2000.0)
    lines = [1990.0, 2010.0, 2030.0]
    sig = _make_signal(60, 1, 1990.0, float(m15["close"].iloc[60]), 10.0,
                       lines, "z1")
    gross = simulate(MODE_C_MODEL, [sig], m15)
    net = simulate(MODE_C_MODEL, [sig], m15, spread=1.5, commission_r=0.1)
    risk = sig.entry - sig.sl
    cost = 1.5 / risk + 0.1
    assert gross.cost_total_r == 0.0
    assert net.trades[0].cost_r == pytest.approx(cost)
    assert net.trades[0].r_net == pytest.approx(net.trades[0].r - cost)
    assert net.total_r_gross == pytest.approx(gross.total_r_gross)
    assert net.cost_total_r == pytest.approx(cost)
    assert net.total_r == pytest.approx(gross.total_r - cost)


def test_select_model_signals_reselects_at_higher_threshold():
    """Varredura: no limiar alto o melhor candidato NAO e so o mesmo
    sinal filtrado - a re-selecao acha o proximo que passa."""
    cand_by_bar = {
        60: {
            "close": 2000.0, "atr": 10.0,
            "lines": [1990.0, 1995.0, 2035.0],
            "cands": [
                (0.5, 0.55, 1, 1995.0, "z_near", "zonemap2"),
                (1.0, 0.85, 1, 1990.0, "z_far", "zonemap"),
            ],
        }
    }
    low = select_model_signals(cand_by_bar, min_score=0.5)
    assert len(low) == 1
    assert low[0].zone_id == "z_near"
    assert low[0].score == pytest.approx(0.55)
    assert low[0].source == "zonemap2"

    high = select_model_signals(cand_by_bar, min_score=0.8)
    assert len(high) == 1
    assert high[0].zone_id == "z_far"
    assert high[0].score == pytest.approx(0.85)
    assert high[0].source == "zonemap"


def test_select_model_signals_require_reaction():
    """Diagnostico C+reacao: sem wick de toque na linha, nao entra."""
    base = {
        "close": 2000.0, "atr": 10.0,
        "lines": [1990.0, 1995.0, 2035.0],
        "open": 2000.0, "high": 2002.0, "low": 1998.0,
        "cands": [(0.5, 0.9, 1, 1995.0, "z1", "zonemap2")],
    }
    cand_by_bar = {60: dict(base)}

    # sem exigir reacao: entra (regra original do modo C)
    assert len(select_model_signals(cand_by_bar, min_score=0.5)) == 1
    # exige reacao e a vela nao tocou a linha: nada
    assert select_model_signals(
        cand_by_bar, min_score=0.5, require_reaction=True) == []
    # wick alcanca a linha + fecho de volta: entra
    cand_by_bar[60]["low"] = 1994.0
    sigs = select_model_signals(cand_by_bar, min_score=0.5,
                                require_reaction=True)
    assert len(sigs) == 1
    assert sigs[0].zone_id == "z1"


def test_render_report_sweep_costs_and_source_sections():
    from VisionMap.python.backtest_compare import ModeResult, Trade

    def _result(mode, source, r):
        tr = Trade(mode=mode, direction=1, entry_bar=0, entry=0.0, sl=0.0,
                   tp=0.0, zone_id="H0", exit_bar=1, exit_price=0.0,
                   r=r, reason="tp", source=source, cost_r=0.0, r_net=r)
        res = ModeResult(mode=mode, n_trades=1, wins=1, win_rate=1.0,
                         profit_factor=float("inf"), total_r=r,
                         total_r_gross=r, trades=[tr])
        return res

    results = [_result(MODE_B_HEUR, "zonemap", 1.5)]
    meta = {
        "created_at": "2026-12-17T00:00:00Z", "period_start": "a",
        "period_end": "b", "bars": 100, "warmup": 850,
        "min_confluence": 0, "model_min_score": 0.5, "signals": {},
        "source_counts": {}, "spread": 0.2, "commission_r": 0.0,
    }
    sweep = [(0.5, _result(MODE_C_MODEL, "zonemap2", 0.2))]
    text = render_report(results, meta, sweep=sweep)
    assert "metricas LIQUIDAS" in text
    assert "Curva de threshold" in text
    assert "Contribuicao por fonte de zonas" in text
    assert "Total R bruto" in text
    assert "| 0.50 | 1 |" in text


def test_filter_source_applies_to_signals():
    sigs = [
        Signal(entry_bar=10, direction=1, level=1990.0, zone_id="z1",
               source="zonemap"),
        Signal(entry_bar=20, direction=-1, level=2010.0, zone_id="z2",
               source="other"),
    ]
    assert [s.zone_id for s in filter_source(sigs, "zonemap")] == ["z1"]
    assert [s.zone_id for s in filter_source(sigs, "other")] == ["z2"]
    assert len(filter_source(sigs, "all")) == 2
    assert filter_source(sigs, "") == sigs


def test_report_single_source_when_filter_applies():
    """--source zonemap: trades e relatorio so com a fonte pedida."""
    m15 = _make_m15(200, start=2000.0)
    lines = [1990.0, 2010.0, 2035.0]
    close = float(m15["close"].iloc[60])
    sig_zm = _make_signal(60, 1, 1990.0, close, 10.0, lines, "z1")
    sig_zm.source = "zonemap"
    sig_ga = _make_signal(61, 1, 1991.0, close, 10.0, lines, "z2")
    sig_ga.source = "zonemap2"

    filtered = filter_source([sig_zm, sig_ga], "zonemap")
    res = simulate(MODE_C_MODEL, filtered, m15)
    assert res.n_trades == 1
    assert all(t.source == "zonemap" for t in res.trades)

    meta = {
        "created_at": "2026-12-17T00:00:00Z", "period_start": "a",
        "period_end": "b", "bars": 200, "warmup": 850,
        "min_confluence": 0, "model_min_score": 0.5, "signals": {},
        "source_counts": {"zonemap": 1, "zonemap2": 2},
        "source_filter": "zonemap", "spread": 0.2, "commission_r": 0.0,
    }
    text = render_report([res], meta)
    assert "Filtro de fonte: zonemap" in text
    assert "| zonemap2 |" not in text
    assert "| zonemap |" in text


def test_portfolio_max_open_allows_multiple_positions():
    m15 = _make_m15(200, start=2000.0)
    lines = [1980.0, 1990.0, 2020.0, 2040.0]
    close = float(m15["close"].iloc[60])  # 2000
    # duas zonas abaixo (longs) em zonas diferentes, mesma barra
    s1 = _make_signal(60, 1, 1990.0, close, 10.0, lines, "z1")
    s2 = _make_signal(60, 1, 1980.0, close, 10.0, lines, "z2")
    assert s1 is not None and s2 is not None
    one = simulate(MODE_C_MODEL, [s1, s2], m15, max_open=1)
    many = simulate(MODE_C_MODEL, [s1, s2], m15, max_open=3)
    assert one.n_trades == 1
    assert many.n_trades == 2


def test_portfolio_blocks_same_zone_direction():
    m15 = _make_m15(200, start=2000.0)
    lines = [1980.0, 1990.0, 2020.0, 2040.0]
    close = float(m15["close"].iloc[60])
    s1 = _make_signal(60, 1, 1990.0, close, 10.0, lines, "z1")
    s2 = _make_signal(60, 1, 1990.0, close, 10.0, lines, "z1")  # same zone+dir
    assert s1 is not None and s2 is not None
    res = simulate(MODE_C_MODEL, [s1, s2], m15, max_open=3)
    assert res.n_trades == 1


def test_simulate_blocks_zone_dir_and_respects_daily_loss_limit():
    m15 = _make_m15(200, start=2000.0)
    lines = [1990.0, 2010.0, 2030.0]
    close = float(m15["close"].iloc[60])
    s1 = _make_signal(60, 1, 1990.0, close, 10.0, lines, "z1")
    s2 = _make_signal(70, 1, 1990.0, close, 10.0, lines, "z2")
    assert s1 is not None and s2 is not None
    blocked = simulate(MODE_C_MODEL, [s1, s2], m15, block_zone_dirs={("z1", 1)})
    assert [t.zone_id for t in blocked.trades] == ["z2"]

    day_ids = [str(ts.date()) for ts in m15.index]
    # first trade loses (SL) on same day; second same day must be blocked by stop-day
    m15b = _make_m15(200, start=2000.0)
    # force s1 to lose quickly by making price drop after entry
    arr = m15b["low"].to_numpy(float).copy(); arr[61] = 1980.0
    m15b["low"] = arr
    s3 = _make_signal(60, 1, 1990.0, float(m15b["close"].iloc[60]), 10.0, lines, "z1")
    s4 = _make_signal(62, 1, 1990.0, float(m15b["close"].iloc[62]), 10.0, lines, "z2")
    limited = simulate(MODE_C_MODEL, [s3, s4], m15b, day_ids=day_ids, daily_loss_limit_r=0.5)
    assert len(limited.trades) == 1
    assert limited.trades[0].zone_id == "z1"


#-- saida condicionada D37 (diag_exit) ---------------------------------------
def test_make_signal_exit_atr_geometry():
    """`exit_mode="dist"`: SL/TP pelo close em ATR (D37), sem MIN_RR."""
    # buy: entry 3600, atr 10, alvo 4,0397 ATR / stop 1,2675 ATR
    sig = _make_signal(60, +1, 3599.0, 3600.0, 10.0, [3635.0], "z1",
                       exit_atr=(4.0397, 1.2675), exit_mode="dist")
    assert sig is not None
    assert sig.sl == pytest.approx(3600.0 - 1.2675 * 10.0)
    assert sig.tp == pytest.approx(3600.0 + 4.0397 * 10.0)
    assert sig.rr == pytest.approx(4.0397 / 1.2675)

    # sell: geometria espelhada
    sig2 = _make_signal(60, -1, 3601.0, 3600.0, 10.0, [3570.0], "z1",
                        exit_atr=(4.0, 1.3), exit_mode="dist")
    assert sig2 is not None
    assert sig2.sl == pytest.approx(3600.0 + 1.3 * 10.0)
    assert sig2.tp == pytest.approx(3600.0 - 4.0 * 10.0)

    # invalido: sem risco positivo -> None
    assert _make_signal(60, +1, 3599.0, 3600.0, 10.0, [3635.0], "z1",
                        exit_atr=(0.0, 1.2675),
                        exit_mode="dist") is None

    # dist sem spec (None) = fallback linha (D37)
    linha = _make_signal(60, +1, 3599.0, 3600.0, 10.0, [3635.0], "z1")
    fb = _make_signal(60, +1, 3599.0, 3600.0, 10.0, [3635.0], "z1",
                      exit_mode="dist")
    assert (fb.sl, fb.tp) == (linha.sl, linha.tp)


def test_make_signal_default_still_line_rule():
    """Sem `exit_atr`, a regra de linha (SL da zona + MIN_RR) nao muda."""
    m15 = _make_m15(120, start=2000.0)
    close = float(m15["close"].iloc[60])
    sig = _make_signal(60, 1, 1990.0, close, 10.0, [2030.0], "z1")
    assert sig is not None
    assert sig.sl == pytest.approx(1990.0 - 0.5 * 10.0)   # SL_ATR_MULT
    assert sig.tp == pytest.approx(2030.0)                 # 1a linha alem


#-- hibridos D38 (hmin/hdist) ------------------------------------------------
def test_make_signal_hmin_takes_nearer_target():
    """hmin: SL de linha + TP = o mais proximo entre linha e dist."""
    # buy: linha 3700 (longe) x dist 4,0397 ATR = 3640,397 (mais perto)
    sig = _make_signal(60, +1, 3599.0, 3600.0, 10.0, [3700.0], "z1",
                       exit_atr=(4.0397, 1.2675), exit_mode="hmin")
    assert sig is not None
    assert sig.sl == pytest.approx(3599.0 - 0.5 * 10.0)     # SL de linha
    assert sig.tp == pytest.approx(3600.0 + 4.0397 * 10.0)  # dist mais perto
    assert sig.rr == pytest.approx(40.397 / 6.0)             # risk de linha

    # linha (3635) mais perto que o dist (3640,397) -> TP de linha
    sig2 = _make_signal(60, +1, 3599.0, 3600.0, 10.0, [3635.0], "z1",
                        exit_atr=(4.0397, 1.2675), exit_mode="hmin")
    assert sig2 is not None
    assert sig2.tp == pytest.approx(3635.0)

    # sell espelhado: dist 3559,603 mais perto que a linha 3500
    sig3 = _make_signal(60, -1, 3601.0, 3600.0, 10.0, [3500.0], "z1",
                        exit_atr=(4.0397, 1.2675), exit_mode="hmin")
    assert sig3 is not None
    assert sig3.sl == pytest.approx(3601.0 + 0.5 * 10.0)
    assert sig3.tp == pytest.approx(3600.0 - 4.0397 * 10.0)


def test_make_signal_hybrid_min_rr_guard():
    """Guarda MIN_RR: TP hibrido so aplica se >= entry + MIN_RR*risk."""
    # buy: risk 6 -> need 3609; tp_dist 3605 falha -> mantem TP de linha
    sig = _make_signal(60, +1, 3599.0, 3600.0, 10.0, [3700.0], "z1",
                       exit_atr=(0.5, 1.2675), exit_mode="hmin")
    assert sig is not None
    assert sig.tp == pytest.approx(3700.0)

    # hdist idem: tp_dist 3605 < need -> TP de linha
    sig2 = _make_signal(60, +1, 3599.0, 3600.0, 10.0, [3700.0], "z1",
                        exit_atr=(0.5, 1.2675), exit_mode="hdist")
    assert sig2 is not None
    assert sig2.tp == pytest.approx(3700.0)

    # fronteira exata (tp_dist == need = 3609) -> aplica
    sig3 = _make_signal(60, +1, 3599.0, 3600.0, 10.0, [3700.0], "z1",
                        exit_atr=(0.9, 1.2675), exit_mode="hmin")
    assert sig3 is not None
    assert sig3.tp == pytest.approx(3609.0)


def test_make_signal_hybrid_fallback_and_population():
    """Sem spec = linha; drop identico ao de linha (n de entradas igual)."""
    linha = _make_signal(60, +1, 3599.0, 3600.0, 10.0, [3635.0], "z1")
    hmin = _make_signal(60, +1, 3599.0, 3600.0, 10.0, [3635.0], "z1",
                        exit_mode="hmin")
    hdist = _make_signal(60, +1, 3599.0, 3600.0, 10.0, [3635.0], "z1",
                         exit_mode="hdist")
    assert (hmin.sl, hmin.tp) == (linha.sl, linha.tp)   # fallback sem spec
    assert (hdist.sl, hdist.tp) == (linha.sl, linha.tp)

    # sem linha alem de MIN_RR: linha dropa -> hibrido dropa junto
    # (populacao = linha por construcao, D38)
    assert _make_signal(60, +1, 3599.0, 3600.0, 10.0, [3605.0], "z1") is None
    assert _make_signal(60, +1, 3599.0, 3600.0, 10.0, [3605.0], "z1",
                        exit_atr=(4.0397, 1.2675),
                        exit_mode="hmin") is None
    assert _make_signal(60, +1, 3599.0, 3600.0, 10.0, [3605.0], "z1",
                        exit_atr=(4.0397, 1.2675),
                        exit_mode="hdist") is None


def test_dist_exit_gated_by_zone_kind_and_cell():
    """`_dist_exit`: so diagonal com célula calibrada; resto = linha."""
    from VisionMap.python.backtest_compare import _dist_exit

    diag = _Zone("D0", 3600.0, kind="diagonal")
    horiz = _Zone("H0", 3600.0, kind="horizontal")

    assert _dist_exit(None, +1, diag, 1) is None          # variante desligada
    assert _dist_exit("p50", +1, horiz, 1) is None        # horizontal nao estudada
    assert _dist_exit("p50", +1, diag, 4) is None         # high: n=7 < MIN_N
    assert _dist_exit("p50", +1, diag, None) is None      # cscore desconhecido

    spec = _dist_exit("p50", -1, diag, 1)                 # sell low
    assert spec == (pytest.approx(4.0397), pytest.approx(1.2675))
    spec_buy = _dist_exit("p75", +1, diag, 0)             # buy low p75
    assert spec_buy == (pytest.approx(4.9208), pytest.approx(4.3818))


def test_gen_mode_heuristic_rejects_unknown_exit_variant():
    """Fail-fast: variante/modo invalidos levantam ValueError antes do loop."""
    from VisionMap.python.backtest_compare import gen_mode_heuristic
    from VisionMap.python.feature_builder import FeatureBuilder

    m15 = _make_m15(120, start=2000.0)
    atr = np.full(len(m15), 10.0)
    source = _FakeSource([_Zone("H0", 2000.0)])
    builder = FeatureBuilder(m15, None)
    with pytest.raises(ValueError):
        gen_mode_heuristic(m15, source, atr, builder, exit_variant="xxx")
    with pytest.raises(ValueError):
        gen_mode_heuristic(m15, source, atr, builder, exit_mode="xxx")
    with pytest.raises(ValueError):
        _make_signal(60, +1, 3599.0, 3600.0, 10.0, [3635.0], "z1",
                     exit_mode="xxx")
