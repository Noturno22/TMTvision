"""Testes de _leg_metrics e _first_touch (diag_leg_study)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parents[3]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from VisionMap.python.diag_leg_study import (
    _first_touch,
    _leg_metrics,
    _next_line,
    study_rows,
)


def _arrays():
    # barra 0 = ancora (close 100); barras 1-2 = perna
    close = np.array([100.0, 104.0, 96.0])
    high = np.array([101.0, 106.0, 103.0])
    low = np.array([99.0, 97.0, 95.0])
    atr = np.array([1.0, 1.0, 1.0])
    return close, high, low, atr


def test_buy_uses_high_as_fav_and_low_as_adv():
    close, high, low, atr = _arrays()
    m = _leg_metrics(close, high, low, atr, 0, direction=1, horizon=2)
    assert m["mfe_atr"] == 6.0          # max(high) - close = 106 - 100
    assert m["mfe_bar"] == 1
    assert m["mae_atr"] == 5.0          # max(close - low) = 100 - 95
    assert m["mae_bar"] == 2
    assert m["ret_atr"] == -4.0         # 96 - 100


def test_sell_uses_low_as_fav_and_high_as_adv():
    close, high, low, atr = _arrays()
    m = _leg_metrics(close, high, low, atr, 0, direction=-1, horizon=2)
    # regressao: antes do fix fav usava high (daria -3) e adv usava low
    # (daria -5, sinal errado de MAE para venda)
    assert m["mfe_atr"] == 5.0          # max(close - low) = 100 - 95
    assert m["mae_atr"] == 6.0          # max(high - close) = 106 - 100
    assert m["ret_atr"] == 4.0          # -(96 - 100)


def test_none_direction_returns_nan():
    close, high, low, atr = _arrays()
    m = _leg_metrics(close, high, low, atr, 0, direction=0, horizon=2)
    assert np.isnan(m["mfe_atr"]) and np.isnan(m["mae_atr"])


def _walk_arrays():
    """Ancora em 0 (close 100, ATR 1): alvo buy +2 em 102, stop 98."""
    close = np.array([100.0, 101.0, 103.0, 99.0, 100.0, 100.0])
    high = np.array([100.5, 101.5, 103.5, 100.5, 100.5, 100.5])
    low = np.array([99.5, 100.5, 102.5, 97.5, 99.5, 99.5])
    return close, high, low


def test_first_touch_target_primeiro():
    close, high, low = _walk_arrays()
    ft = _first_touch(close, high, low, 0, direction=1,
                      target_atr=2.0, stop_atr=2.0, atr_i=1.0, walk=96)
    assert ft["outcome_96"] == "target"
    assert ft["tt_target_bars"] == 2      # barra 2 = high 103.5 >= 102
    assert ft["tt_stop_bars"] == ""       # stop 98 nunca tocado


def test_first_touch_stop_primeiro():
    close, high, low = _walk_arrays()
    # sell: alvo 98 (low <= 98 na barra 3), stop 102 (high >= 102 na barra 2)
    ft = _first_touch(close, high, low, 0, direction=-1,
                      target_atr=2.0, stop_atr=2.0, atr_i=1.0, walk=96)
    assert ft["outcome_96"] == "stop"
    assert ft["tt_stop_bars"] == 2
    assert ft["tt_target_bars"] == ""


def test_first_touch_both_bar_e_timeout():
    # barra 1 alcanca alvo (101) e stop (99) no mesmo candle -> both_bar
    close = np.array([100.0, 100.0, 100.0])
    high = np.array([100.5, 102.0, 100.5])
    low = np.array([99.5, 98.0, 99.5])
    ft = _first_touch(close, high, low, 0, direction=1,
                      target_atr=1.0, stop_atr=1.0, atr_i=1.0, walk=96)
    assert ft["outcome_96"] == "both_bar"
    assert ft["tt_target_bars"] == ft["tt_stop_bars"] == 1
    # walk curto: nada acontece em 1 barra -> timeout com pernas vazias
    ft2 = _first_touch(close, high, low, 0, direction=1,
                       target_atr=50.0, stop_atr=50.0, atr_i=1.0, walk=1)
    assert ft2["outcome_96"] == "timeout"
    assert ft2["tt_target_bars"] == "" and ft2["tt_stop_bars"] == ""


def test_first_touch_sem_direcao_ou_spec_fica_vazio():
    close, high, low = _walk_arrays()
    ft = _first_touch(close, high, low, 0, direction=0,
                      target_atr=2.0, stop_atr=2.0, atr_i=1.0)
    assert ft == {"tt_target_bars": "", "tt_stop_bars": "", "outcome_96": ""}
    ft2 = _first_touch(close, high, low, 0, direction=1,
                       target_atr=0.0, stop_atr=2.0, atr_i=1.0)
    assert ft2["outcome_96"] == ""


class _Z:
    def __init__(self, zid, kind, price):
        self.id = zid; self.kind = kind; self._p = float(price)
    def price_at(self, i):
        return self._p


def test_next_line_picks_nearest_ahead_by_direction():
    zones = [_Z("D1", "diagonal", 105.0), _Z("D2", "diagonal", 110.0),
             _Z("H1", "horizontal", 103.0), _Z("D3", "diagonal", 95.0)]
    # buy: nearest diagonal above entry=100 is D1 (dist 5)
    nd = _next_line(zones, i=0, entry=100.0, direction=1, kind="diagonal")
    assert nd == {"id": "D1", "dist": 5.0, "price": 105.0}
    # sell: nearest diagonal below entry=100 is D3 (dist 5)
    nds = _next_line(zones, i=0, entry=100.0, direction=-1, kind="diagonal")
    assert nds == {"id": "D3", "dist": 5.0, "price": 95.0}
    # horizontal buy
    nh = _next_line(zones, i=0, entry=100.0, direction=1, kind="horizontal")
    assert nh["id"] == "H1" and nh["dist"] == 3.0
    # no line ahead -> empty
    none_up = _next_line([_Z("D9","diagonal",90.0)], 0, 100.0, 1, "diagonal")
    assert none_up["id"] == "" and none_up["dist"] == ""


def _bars_hd(n=300, start="2026-11-20") -> pd.DataFrame:
    """Mesma base do test_touch_audit._bars: 2 visitas à zona 3600."""
    idx = pd.date_range(start, periods=n, freq="15min")
    close = np.full(n, 3610.0)
    close[100:103] = 3600.0
    close[103:150] = 3620.0
    close[150:152] = 3600.0
    close[152:] = 3580.0
    return pd.DataFrame(
        {"open": np.roll(close, 1), "high": close + 1.5,
         "low": close - 1.5, "close": close,
         "volume": np.full(n, 1000.0)},
        index=idx,
    )


def _zonemap_hd(tmp_path) -> str:
    """Zonemap sintético H0 (3600) + D0 (3600) — 2 toques em cada kind."""
    zm = {
        "$schema": "visionmap.zonemap.v1",
        "version": 1,
        "source": "<synthetic>",
        "created_at": "2026-01-01T00:00:00Z",
        "price_scale": {"min": 3400.0, "max": 4000.0, "step": 10.0,
                        "y_top": 0, "y_bottom": 600, "a": -1.0, "b": 4000.0},
        "time_range": {"start": "2026-11-20T00:00:00Z",
                       "end": "2026-11-24T00:00:00Z"},
        "time_scale": {"start": "2026-11-20T00:00:00Z",
                       "end": "2026-11-24T00:00:00Z",
                       "x_left": 0, "x_right": 1000,
                       "step_px": 10.0, "step_bars": 4.0},
        "horizontals": [{"id": "H0", "price": 3600.0, "pixel_y": 400.0,
                         "support_px": 900, "confidence": 1.0}],
        "verticals": [],
        "diagonals": [{"id": "D0",
                       "from": {"x": 0.0, "y": 400.0},
                       "to": {"x": 1000.0, "y": 400.0},
                       "ratio": 1.0}],
        "zones": [],
        "validation": {"ref_levels_matched": 1, "ref_levels_total": 1,
                       "match_rate": 1.0, "passed": True,
                       "discarded_candidates": 0},
    }
    p = tmp_path / "zonemap_hd.json"
    p.write_text(json.dumps(zm), encoding="utf-8")
    return str(p)


def test_study_rows_default_so_diagonal(tmp_path):
    """POSITIVO: kinds default devolve só linhas zone_kind=diagonal."""
    m15 = _bars_hd()
    rows = study_rows(m15, _zonemap_hd(tmp_path), 40)
    assert rows
    assert all(r["zone_kind"] == "diagonal" for r in rows)
    assert {r["zone_id"] for r in rows} == {"D0"}


def test_study_rows_kinds_inclui_horizontal(tmp_path):
    """POSITIVO: kinds=("diagonal","horizontal") traz as 2 pernas de H0."""
    m15 = _bars_hd()
    rows = study_rows(m15, _zonemap_hd(tmp_path), 40,
                      kinds=("diagonal", "horizontal"))
    assert {r["zone_kind"] for r in rows} == {"diagonal", "horizontal"}
    assert sum(1 for r in rows if r["zone_kind"] == "horizontal") == 2
    assert sum(1 for r in rows if r["zone_kind"] == "diagonal") == 2
