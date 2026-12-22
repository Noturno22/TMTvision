"""Sinal R1 ao vivo — paridade com o backtest + contrato do campo `signal`."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from VisionMap.python.backtest_compare import (
    DEFAULT_EXIT_MODE,
    DEFAULT_EXIT_VARIANT,
    filter_min_risk,
    gen_mode_heuristic,
)
from VisionMap.python.feature_builder import FeatureBuilder
from VisionMap.python.heur_gates import (
    DEFAULT_HEUR_GATES,
    build_gate_contexts,
)
from VisionMap.python.live_features import (
    LiveFeatureService,
    StaticBarsProvider,
)
from VisionMap.python.market_data import atr as atr_series
from VisionMap.python.schemas import ScoreResponse, TradeSignal
from VisionMap.python.signal_r1 import heuristic_signal_at, signal_payload
from VisionMap.python.zone_walker import DEFAULT_WARMUP

LEVEL = 3605.0        # suporte (lado da entrada)
TARGET = 3635.0       # resistência (alvo do TP)


class _Zone:
    def __init__(self, zid: str, price: float, kind: str = "horizontal",
                 source: str = "zonemap"):
        self.id = zid
        self.kind = kind
        self.source = source
        self._price = float(price)
        self.ratio = None

    def price_at(self, i: int) -> float:
        return self._price

    def prices_at(self, idx) -> np.ndarray:
        return np.full(len(np.atleast_1d(idx)), self._price, dtype=float)


class _Source:
    def __init__(self, zones):
        self._zones = zones

    def zones_at(self, i):
        return self._zones

    def step_at(self, i):
        return 10.0

    def active(self, i):
        return True


def _touch_bar(open_, high, low, close, i: int, level: float = LEVEL) -> None:
    """Barra i: piercing no suporte + fecho acima (reacao de alta da R1)."""
    low[i] = level - 0.4
    close[i] = level + 1.0
    open_[i] = close[i] - 0.4
    high[i] = max(high[i], close[i] + 0.3)


def _m15_touch(n: int = 950) -> pd.DataFrame:
    """Serie com toques periodicos no suporte (warmup do builder incluido)."""
    assert n > DEFAULT_WARMUP + 5
    rng = np.random.default_rng(11)
    close = LEVEL + 8.0 + np.cumsum(rng.normal(0.0, 0.35, n))
    open_ = np.roll(close, 1)
    open_[0] = close[0]
    high = np.maximum(open_, close) + rng.uniform(0.5, 1.8, n)
    low = np.minimum(open_, close) - rng.uniform(0.5, 1.8, n)

    for i in range(DEFAULT_WARMUP + 5, n - 1, 11):
        _touch_bar(open_, high, low, close, i)
    _touch_bar(open_, high, low, close, n - 1)   # ultima barra tambem

    idx = pd.date_range("2026-01-01", periods=n, freq="15min")
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close,
         "volume": np.ones(n) * 1000.0},
        index=idx,
    )


def _key(sig) -> tuple:
    return (sig.entry_bar, sig.direction, sig.entry, sig.sl, sig.tp,
            sig.zone_id, sig.source)


def _h1_rising(m15: pd.DataFrame) -> pd.DataFrame:
    """H1 em alta (>= 210 barras) -> h1_bias +1 nas barras recentes (D28)."""
    span_h = int((m15.index[-1] - m15.index[0]).total_seconds() // 3600) + 3
    n = max(span_h, 240)
    close = 3600.0 + np.arange(n) * 1.0
    return pd.DataFrame(
        {"open": close - 1.0, "high": close + 0.5, "low": close - 1.5,
         "close": close, "volume": np.full(n, 5000.0)},
        index=pd.date_range(m15.index[0], periods=n, freq="h"),
    )


def _m5_series(m15: pd.DataFrame, kind: str) -> pd.DataFrame:
    """M5 sintetico na escala 100 (longe de LEVEL/3605 -> o ramo B do
    ltf nunca dispara; so o ramo A decide — D29).

    kind: "up" passa long (close > ema9), "down" bloqueia long,
    "sine" alterna (filtra parte dos sinais na paridade).
    """
    n = len(m15) * 3
    idx = pd.date_range(m15.index[0], periods=n, freq="5min")
    t = np.arange(n)
    if kind == "up":
        close = 100.0 + t * 0.05
    elif kind == "down":
        close = 200.0 - t * 0.05
    elif kind == "sine":
        close = 100.0 + 2.0 * np.sin(t * 0.35 / 3.0)
    else:
        raise ValueError(kind)
    open_ = np.roll(close, 1)
    open_[0] = close[0]
    return pd.DataFrame(
        {"open": open_, "high": np.maximum(open_, close) + 1.0,
         "low": np.minimum(open_, close) - 1.0, "close": close,
         "volume": np.full(n, 100.0)},
        index=idx,
    )


#-- paridade ------------------------------------------------------------------
@pytest.mark.parametrize("gates", [(), DEFAULT_HEUR_GATES])
def test_parity_with_backtest(gates):
    """heuristic_signal_at barra a barra == gen_mode_heuristic.

    Parametrizado puro (R1 sem gates) e com os gates padrao D36 — os DOIS
    lados recebem os MESMOS `gates`/`gate_ctxs`; sem isso o vivo
    dessincroniza do backtest.
    """
    m15 = _m15_touch()
    h1 = _h1_rising(m15)
    source = _Source([_Zone("H0", LEVEL), _Zone("H1", TARGET)])
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, h1)
    ctxs = build_gate_contexts(m15, atr, gates, builder=builder,
                               m5=_m5_series(m15, "sine"))

    expected = gen_mode_heuristic(m15, source, atr, builder,
                                  gates=gates, gate_ctxs=ctxs)
    assert expected, "cenario sem sinal — teste fraco"

    got = []
    for i in range(DEFAULT_WARMUP, len(m15)):
        sig = heuristic_signal_at(builder, source, atr, i,
                                  gates=gates, gate_ctxs=ctxs)
        if sig is not None:
            got.append(sig)

    assert [_key(s) for s in got] == [_key(s) for s in expected]
    if gates:
        # gating de fato filtra algo neste cenario (senao o teste e cego)
        pure = gen_mode_heuristic(m15, source, atr, builder)
        assert len(got) < len(pure)


def test_min_risk_parity_with_backtest():
    """D50: piso causal `min_risk_usd` filtra igual no vivo e no backtest."""
    m15 = _m15_touch()
    h1 = _h1_rising(m15)
    source = _Source([_Zone("H0", LEVEL), _Zone("H1", TARGET)])
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, h1)
    baseline = gen_mode_heuristic(m15, source, atr, builder)
    assert baseline, "cenario sem sinal — teste fraco"

    for floor in (0.0, 5.0, 20.0):
        expected = filter_min_risk(baseline, floor)
        got = []
        for i in range(DEFAULT_WARMUP, len(m15)):
            sig = heuristic_signal_at(builder, source, atr, i,
                                      min_risk_usd=floor)
            if sig is not None:
                got.append(sig)
        assert [_key(s) for s in got] == [_key(s) for s in expected]
    assert len(filter_min_risk(baseline, 20.0)) < len(baseline)


@pytest.mark.parametrize("gates", [(), DEFAULT_HEUR_GATES])
@pytest.mark.parametrize("variant", ["p50", "tgt75", "p75"])
def test_parity_with_backtest_dist_exit(gates, variant):
    """Paridade com `exit_variant` (D37): mesma saida dist nos dois lados.

    Cenario com zona DIAGONAL (a unica que a tabela alcanca) + horizontal;
    ao menos um sinal deve sair com geometria D37 (senao o teste nao
    exercita o caminho novo).
    """
    m15 = _m15_touch()
    h1 = _h1_rising(m15)
    source = _Source([_Zone("D0", LEVEL, kind="diagonal"),
                      _Zone("H1", TARGET)])
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, h1)
    ctxs = build_gate_contexts(m15, atr, gates, builder=builder,
                               m5=_m5_series(m15, "sine"))

    expected = gen_mode_heuristic(m15, source, atr, builder,
                                  gates=gates, gate_ctxs=ctxs,
                                  exit_variant=variant, exit_mode="dist")
    assert expected, "cenario sem sinal — teste fraco"

    got = []
    for i in range(DEFAULT_WARMUP, len(m15)):
        sig = heuristic_signal_at(builder, source, atr, i,
                                  gates=gates, gate_ctxs=ctxs,
                                  exit_variant=variant, exit_mode="dist")
        if sig is not None:
            got.append(sig)
    assert [_key(s) for s in got] == [_key(s) for s in expected]

    # a saida D37 difere da de linha em ao menos um sinal
    line = gen_mode_heuristic(m15, source, atr, builder,
                              gates=gates, gate_ctxs=ctxs,
                              exit_mode="linha", exit_variant=None)
    line_by_bar = {s.entry_bar: s for s in line}
    assert any(s.entry_bar in line_by_bar
               and abs(s.sl - line_by_bar[s.entry_bar].sl) > 1e-9
               for s in expected), "nenhuma saida dist aplicada"


@pytest.mark.parametrize("gates", [(), DEFAULT_HEUR_GATES])
@pytest.mark.parametrize("mode", ["hmin", "hdist"])
@pytest.mark.parametrize("variant", ["p50", "p75"])
def test_parity_with_backtest_hybrid_exit(gates, mode, variant):
    """Paridade dos hibridos D38: 2 modos x p50/p75 x puro/gated.

    Populacao = linha (mesmas entradas barra a barra), SL = linha em
    todos os sinais e TP hibrido difere do de linha em ao menos um sinal
    (spec aplicado); sem isso o teste nao exercita o caminho novo.
    """
    m15 = _m15_touch()
    h1 = _h1_rising(m15)
    source = _Source([_Zone("D0", LEVEL, kind="diagonal"),
                      _Zone("H1", TARGET)])
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, h1)
    ctxs = build_gate_contexts(m15, atr, gates, builder=builder,
                               m5=_m5_series(m15, "sine"))

    expected = gen_mode_heuristic(m15, source, atr, builder,
                                  gates=gates, gate_ctxs=ctxs,
                                  exit_variant=variant, exit_mode=mode)
    assert expected, "cenario sem sinal — teste fraco"

    got = []
    for i in range(DEFAULT_WARMUP, len(m15)):
        sig = heuristic_signal_at(builder, source, atr, i,
                                  gates=gates, gate_ctxs=ctxs,
                                  exit_variant=variant, exit_mode=mode)
        if sig is not None:
            got.append(sig)
    assert [_key(s) for s in got] == [_key(s) for s in expected]

    line = gen_mode_heuristic(m15, source, atr, builder,
                              gates=gates, gate_ctxs=ctxs,
                              exit_mode="linha", exit_variant=None)
    # populacao identica a de linha (n de entradas preservado por constr.)
    assert [s.entry_bar for s in expected] == [s.entry_bar for s in line]
    line_by_bar = {s.entry_bar: s for s in line}
    # SL hibrido e SEMPRE o de linha
    assert all(abs(s.sl - line_by_bar[s.entry_bar].sl) < 1e-9
               for s in expected)
    # ao menos um TP hibrido difere do de linha (spec aplicado)
    assert any(abs(s.tp - line_by_bar[s.entry_bar].tp) > 1e-9
               for s in expected), "nenhum TP hibrido aplicado"


def test_default_exit_promoted_to_hmin_p50():
    """D38: default promovido — sem kwargs = hmin/p50 nos DOIS lados.

    Cena DIAGONAL (unica em que o spec alcanca): a chamada com os defaults
    tem que ser identica a `exit_mode="hmin", exit_variant="p50"`
    explicito, popular igual a linha e aplicar o TP hibrido em ao menos
    um sinal — se algum lado regredir para `linha`, o teste quebra.
    """
    assert DEFAULT_EXIT_MODE == "hmin" and DEFAULT_EXIT_VARIANT == "p50"
    m15 = _m15_touch()
    h1 = _h1_rising(m15)
    source = _Source([_Zone("D0", LEVEL, kind="diagonal"),
                      _Zone("H1", TARGET)])
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, h1)

    dflt = gen_mode_heuristic(m15, source, atr, builder)
    expl = gen_mode_heuristic(m15, source, atr, builder,
                              exit_mode=DEFAULT_EXIT_MODE,
                              exit_variant=DEFAULT_EXIT_VARIANT)
    line = gen_mode_heuristic(m15, source, atr, builder,
                              exit_mode="linha", exit_variant=None)
    assert dflt, "cenario sem sinal — teste fraco"
    assert [_key(s) for s in dflt] == [_key(s) for s in expl]

    got = []
    for i in range(DEFAULT_WARMUP, len(m15)):
        sig = heuristic_signal_at(builder, source, atr, i)   # defaults
        if sig is not None:
            got.append(sig)
    assert [_key(s) for s in got] == [_key(s) for s in dflt]

    # populacao = linha; SL = linha; TP hibrido aplicado em >= 1 sinal
    assert [s.entry_bar for s in dflt] == [s.entry_bar for s in line]
    line_by_bar = {s.entry_bar: s for s in line}
    assert all(abs(s.sl - line_by_bar[s.entry_bar].sl) < 1e-9 for s in dflt)
    assert any(abs(s.tp - line_by_bar[s.entry_bar].tp) > 1e-9
               for s in dflt), "default nao aplicou o TP hibrido"


class _StubCtx:
    """Ctx de teste: força o veredito do gate (sem depender dos dados)."""

    def __init__(self, result: bool):
        self._r = result

    def ok(self, i, direction, *args):
        return self._r


def test_signal_at_gates_require_precomputed_ctxs():
    """gates sem gate_ctxs = erro do chamador (pre-computo 1x, D36)."""
    m15 = _m15_touch()
    source = _Source([_Zone("H0", LEVEL), _Zone("H1", TARGET)])
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, None)
    with pytest.raises(ValueError):
        heuristic_signal_at(builder, source, atr, len(m15) - 1,
                            gates=DEFAULT_HEUR_GATES)


def test_signal_at_gate_blocks_or_passes():
    """D36: AND dos gates no sinal vivo — ctx False zera, True mantem."""
    m15 = _m15_touch()
    source = _Source([_Zone("H0", LEVEL), _Zone("H1", TARGET)])
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, None)
    i = len(m15) - 1
    # sem gates: R1 pura continua ativa
    assert heuristic_signal_at(builder, source, atr, i) is not None

    blocked = heuristic_signal_at(
        builder, source, atr, i, gates=("ma_cross", "ltf"),
        gate_ctxs={"ma_cross": _StubCtx(True), "ltf": _StubCtx(False)})
    assert blocked is None

    passed = heuristic_signal_at(
        builder, source, atr, i, gates=("ma_cross", "ltf"),
        gate_ctxs={"ma_cross": _StubCtx(True), "ltf": _StubCtx(True)})
    assert passed is not None


def test_signal_at_returns_none_without_setup():
    m15 = _m15_touch()
    source = _Source([])                      # mapa sem zonas
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, None)
    assert heuristic_signal_at(builder, source, atr, len(m15) - 1) is None

    source = _Source([_Zone("H0", LEVEL), _Zone("H1", TARGET)])
    atr_zero = np.zeros_like(atr)
    assert heuristic_signal_at(builder, source, atr_zero, len(m15) - 1) is None


#-- contrato ------------------------------------------------------------------
def test_signal_payload_contract():
    m15 = _m15_touch()
    source = _Source([_Zone("H0", LEVEL), _Zone("H1", TARGET)])
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, None)
    sig = heuristic_signal_at(builder, source, atr, len(m15) - 1)
    assert sig is not None

    payload = signal_payload(sig)
    assert payload["side"] == "buy"
    assert payload["direction"] == 1
    assert payload["zone_id"] == "H0"
    assert payload["tp"] > payload["entry"] > payload["sl"]
    assert payload["rr"] > 0

    model = TradeSignal(**payload)            # validacao pydantic
    assert model.side == "buy"
    assert signal_payload(None) is None


def test_trade_signal_rejects_inverted_geometry():
    with pytest.raises(Exception):
        TradeSignal(side="buy", direction=1, entry=100.0, sl=90.0,
                    tp=95.0, rr=1.0, level=90.0, zone_id="H0")
    with pytest.raises(Exception):
        TradeSignal(side="buy", direction=-1, entry=100.0, sl=90.0,
                    tp=110.0, rr=1.0, level=90.0, zone_id="H0")


def test_score_response_carries_signal_field():
    resp = ScoreResponse(signal=None)
    assert resp.signal is None
    payload = {
        "side": "sell", "direction": -1, "entry": 100.0, "sl": 105.0,
        "tp": 90.0, "rr": 2.0, "level": 105.0, "zone_id": "H1",
    }
    resp2 = ScoreResponse(signal=payload)
    assert resp2.signal is not None and resp2.signal.side == "sell"
    # serializa de volta no contrato (o EA le o JSON)
    dumped = json.loads(resp2.model_dump_json(by_alias=True))
    assert dumped["signal"]["zone_id"] == "H1"


#-- servico vivo --------------------------------------------------------------
def _zonemap(n: int) -> dict:
    idx = pd.date_range("2026-01-01", periods=n, freq="15min")
    t0, t1 = idx[0], idx[-1]
    return {
        "$schema": "visionmap.zonemap.v1",
        "version": 1,
        "source": "test",
        "created_at": "2026-01-01T00:00:00Z",
        "image_size": {"w": 100, "h": 100},
        "roi": {"x0": 0, "y0": 0, "x1": 100, "y1": 100},
        "chart_center": {"pixel_x": 50.0, "left": "a", "right": "b",
                         "vertical": None},
        "price_scale": {"min": LEVEL - 50, "max": TARGET + 50, "step": 10.0,
                        "y_top": 0, "y_bottom": 100, "a": -1.0,
                        "b": TARGET + 50.0},
        "time_range": {"start": t0.isoformat(),
                       "end": (t1 + pd.Timedelta(minutes=15)).isoformat()},
        "time_scale": {"start": t0.isoformat(), "end": t1.isoformat(),
                       "x_left": 0, "x_right": 1000, "step_px": 10.0,
                       "step_bars": 10.0},
        "horizontals": [
            {"id": "H0", "price": LEVEL, "pixel_y": 60, "support_px": 80,
             "confidence": 0.9},
            {"id": "H1", "price": TARGET, "pixel_y": 40, "support_px": 80,
             "confidence": 0.9},
        ],
        "verticals": [],
        "diagonals": [],
        "zones": [],
        "validation": {"ref_levels_matched": 2, "ref_levels_total": 2,
                       "match_rate": 1.0, "passed": True},
    }


def _service(tmp_path: Path, m15: pd.DataFrame, *,
             m5_kind: str = "up") -> LiveFeatureService:
    path = tmp_path / "zonemap_ref.json"
    path.write_text(json.dumps(_zonemap(len(m15))), encoding="utf-8")
    # h1 em alta + m5 em alta: os gates padrao D36 passam para o long da R1
    provider = StaticBarsProvider(m15, h1=_h1_rising(m15),
                                  m5=_m5_series(m15, m5_kind))
    return LiveFeatureService(path, provider, max_dist_atr=6.0)


def test_live_service_r1_signal_on_closed_bar(tmp_path: Path):
    m15 = _m15_touch()
    service = _service(tmp_path, m15)

    # bar_time = open da barra em formação (após a última fechada)
    # -> resolve a última barra fechada (a que tem o sinal)
    payload = service.r1_signal(
        symbol="XAUUSD", bar_time=m15.index[-1] + pd.Timedelta(minutes=15))
    assert payload, "sem sinal na última barra fechada"
    assert payload["side"] == "buy"
    assert payload["zone_id"] == "H0"
    assert payload["entry_bar"] == len(m15) - 1
    assert payload["entry"] == pytest.approx(float(m15["close"].iloc[-1]))
    TradeSignal(**payload)


def test_live_service_r1_signal_none_cases(tmp_path: Path):
    m15 = _m15_touch()
    service = _service(tmp_path, m15)

    # barra em formacao (bar_time > ultima barra): resolve como a FECHADA
    # anterior, mesma semantica de score_rows/resolve_closed_index
    forming = service.r1_signal(
        symbol="XAUUSD", bar_time=m15.index[-1] + pd.Timedelta(minutes=15))
    assert forming is not None and forming["entry_bar"] == len(m15) - 1

    # fora do range do mapa
    before = m15.index[0] - pd.Timedelta(days=30)
    assert service.r1_signal(symbol="XAUUSD", bar_time=before) is None

    # servico sem mapa
    broken = LiveFeatureService(tmp_path / "nao_existe.json",
                                StaticBarsProvider(m15))
    assert broken.r1_signal(symbol="XAUUSD", bar_time=m15.index[-1]) is None


def test_live_service_r1_signal_gated_by_default_gates(tmp_path: Path):
    """D36 no vivo: m5 que bloqueia ltf -> None; m5 que passa -> sinal."""
    m15 = _m15_touch()
    bt = m15.index[-1] + pd.Timedelta(minutes=15)

    blocked = _service(tmp_path, m15, m5_kind="down")
    assert blocked.r1_signal(symbol="XAUUSD", bar_time=bt) is None

    passing = _service(tmp_path, m15, m5_kind="up")
    payload = passing.r1_signal(symbol="XAUUSD", bar_time=bt)
    assert payload and payload["zone_id"] == "H0"
    TradeSignal(**payload)


def test_live_service_r1_signal_exit_variant_passthrough(tmp_path: Path):
    """D37: `exit_variant` chega ao sinal vivo e mantem o contrato."""
    m15 = _m15_touch()
    service = _service(tmp_path, m15)
    bt = m15.index[-1] + pd.Timedelta(minutes=15)

    payload = service.r1_signal(symbol="XAUUSD", bar_time=bt,
                                exit_variant="p50", exit_mode="dist")
    assert payload
    TradeSignal(**payload)                  # geometria valida (pydantic)

    # variante invalida: ValueError dentro do sinal -> servico devolve None
    # (mesmo tratamento de "gate indisponivel = sem sinal")
    assert service.r1_signal(symbol="XAUUSD", bar_time=bt,
                             exit_variant="xxx") is None


def test_live_service_r1_signal_exit_mode_passthrough(tmp_path: Path):
    """D38: `exit_mode` hibrido chega ao sinal vivo e mantem o contrato."""
    m15 = _m15_touch()
    service = _service(tmp_path, m15)
    bt = m15.index[-1] + pd.Timedelta(minutes=15)

    payload = service.r1_signal(symbol="XAUUSD", bar_time=bt,
                                exit_mode="hmin", exit_variant="p50")
    assert payload
    TradeSignal(**payload)                  # geometria valida (pydantic)

    # modo invalido: ValueError dentro do sinal -> servico devolve None
    assert service.r1_signal(symbol="XAUUSD", bar_time=bt,
                             exit_mode="xxx") is None


def test_live_service_r1_signal_defaults_are_promoted():
    """D38: `r1_signal` tambem nasce com os defaults hmin/p50 (paridade)."""
    import inspect

    params = inspect.signature(LiveFeatureService.r1_signal).parameters
    assert params["exit_mode"].default == DEFAULT_EXIT_MODE
    assert params["exit_variant"].default == DEFAULT_EXIT_VARIANT


def test_live_service_gate_contexts_cached_per_bar(tmp_path: Path):
    """Contextos incrementais: 1 fetch de m5 por barra nova, nao por request."""
    m15 = _m15_touch()
    path = tmp_path / "zonemap_ref.json"
    path.write_text(json.dumps(_zonemap(len(m15))), encoding="utf-8")
    provider = StaticBarsProvider(m15, h1=_h1_rising(m15),
                                  m5=_m5_series(m15, "up"))
    service = LiveFeatureService(path, provider, max_dist_atr=6.0)
    bt = m15.index[-1] + pd.Timedelta(minutes=15)

    assert service.r1_signal(symbol="XAUUSD", bar_time=bt) is not None
    assert provider.m5_calls == 1
    assert service.r1_signal(symbol="XAUUSD", bar_time=bt) is not None
    assert provider.m5_calls == 1        # mesma barra -> cache dos ctxs


def test_diagonal_activates_without_recent_touch():
    """D33: diagonal sem toque recente entra como confluencia ativavel."""
    m15 = _m15_touch()
    # distancia exata de 1 ATR, sem toque nos ultimos 50: horizontal cairia
    i = len(m15) - 1
    atr = atr_series(m15, 14).to_numpy(float)
    level = float(m15["close"].iloc[i]) + float(atr[i]) * 0.5
    for j in range(i - 60, i):
        m15.iloc[j, m15.columns.get_loc("high")] = level - 10.0
    # TP: linha abaixo do preco para o short (MIN_RR * SL_ATR_MULT ~= 3 ATR)
    tp_level = level - 4.0 * float(atr[i])
    src = _Source([_Zone("D0", tp_level, kind="horizontal"),
                   _Zone("D0", level, kind="diagonal")])
    # barra i: reacao de venda na resistencia (piercing + fecho abaixo)
    m15.iloc[i, m15.columns.get_loc("high")] = level + 0.4
    m15.iloc[i, m15.columns.get_loc("close")] = level - 1.0
    m15.iloc[i, m15.columns.get_loc("open")] = level - 0.4
    m15.iloc[i, m15.columns.get_loc("low")] = level - 1.2
    builder = FeatureBuilder(m15, None)
    sig = heuristic_signal_at(builder, src, atr_series(m15, 14).to_numpy(float), i)
    assert sig is not None and sig.direction == -1


def test_horizontal_requires_recent_touch():
    """Regra H inalterada: sem toque recente, horizontal nao ativa."""
    m15 = _m15_touch()
    i = len(m15) - 1
    atr = atr_series(m15, 14).to_numpy(float)
    level = float(m15["close"].iloc[i]) - float(atr[i]) * 0.5
    for j in range(i - 60, i):
        m15.iloc[j, m15.columns.get_loc("low")] = level + 10.0
    m15.iloc[i, m15.columns.get_loc("low")] = level + 10.0
    src = _Source([_Zone("H0", level, kind="horizontal")])
    builder = FeatureBuilder(m15, None)
    sig = heuristic_signal_at(builder, src, atr_series(m15, 14).to_numpy(float), i)
    assert sig is None
