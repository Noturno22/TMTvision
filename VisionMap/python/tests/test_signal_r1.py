"""Sinal R1 ao vivo — paridade com o backtest + contrato do campo `signal`."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from VisionMap.python.backtest_compare import gen_mode_heuristic
from VisionMap.python.feature_builder import FeatureBuilder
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


#-- paridade ------------------------------------------------------------------
def test_parity_with_backtest():
    """heuristic_signal_at barra a barra == gen_mode_heuristic (sem gates)."""
    m15 = _m15_touch()
    source = _Source([_Zone("H0", LEVEL), _Zone("H1", TARGET)])
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, None)

    expected = gen_mode_heuristic(m15, source, atr, builder)
    assert expected, "cenario sem sinal — teste fraco"

    got = []
    for i in range(DEFAULT_WARMUP, len(m15)):
        sig = heuristic_signal_at(builder, source, atr, i)
        if sig is not None:
            got.append(sig)

    assert [_key(s) for s in got] == [_key(s) for s in expected]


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


def _service(tmp_path: Path, m15: pd.DataFrame) -> LiveFeatureService:
    path = tmp_path / "zonemap_ref.json"
    path.write_text(json.dumps(_zonemap(len(m15))), encoding="utf-8")
    return LiveFeatureService(path, StaticBarsProvider(m15),
                              max_dist_atr=6.0)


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
