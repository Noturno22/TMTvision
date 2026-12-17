"""Fontes de zonas do walker: ZoneMap (Fase 0) e grid automático (fallback D6).

- `ZoneMapSource` consome o JSON da Fase 0 (`visionmap.zonemap.v1`); dentro do
  `time_range` do mapa ele manda, fora dele (ou com `validation.passed=false`)
  cai no fallback `grid_auto` — degradação graciosa (D6).
- `GridAutoSource` espelha o grid do `GannMap.mqh`/`map.py`: âncoras no range
  das últimas 1440 barras M15 (causal: só barras <= i), 25 horizontais
  (n_cells=24) + 10 diagonais (5 razões Gann x 2 lados).

Zonas emitidas como linhas de PREÇO (horizontal/diagonal). Verticais e bandas
de tempo do ZoneMap não têm preço — não geram linhas de dataset (ver D13).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

GANN_ANGLES = (("4x1", 0.25), ("2x1", 0.5), ("1x1", 1.0), ("1x2", 2.0), ("1x4", 4.0))

GRID_LOOKBACK = 1440      # ~15 dias de M15 (GANN_LOOKBACK_BARS)
GRID_TIME_STEP = 192      # 2 dias de M15 por diagonal (GANN_TIME_STEP_BARS)
GRID_N_CELLS = 24         # 25 horizontais (GANN_N_CELLS)
GRID_MIN_BARS = 60        # mínimo p/ âncoras válidas (map.py update)


def _naive_ts(value) -> pd.Timestamp:
    """Timestamp do JSON (com Z/offset) -> naive, casando com o índice das barras.

    Convenção do repo: relógio de parede dos dados MT5 (naive) = dígitos do JSON
    (anclas do tempo são horários de servidor transcritos à mão). Remover o tz
    SEM converter preserva os dígitos e mantém consistência com `_x_to_ns`
    (`.value` de aware UTC == `.value` de naive com os mesmos dígitos).
    """
    ts = pd.Timestamp(value)
    return ts.tz_localize(None) if ts.tzinfo is not None else ts


@dataclass(frozen=True)
class Zone:
    """Zona de preço ativa na barra snapshot (preço congelado nela)."""

    id: str
    kind: str                       # "horizontal" | "diagonal"
    source: str                     # "zonemap" | "grid_auto"
    _price_fn: Callable[[np.ndarray], np.ndarray]
    ratio: float | None = None      # razão Gann (diagonais)

    def prices_at(self, idx) -> np.ndarray:
        idx = np.asarray(idx, dtype=np.int64)
        return np.asarray(self._price_fn(idx), dtype=float)

    def price_at(self, j: int) -> float:
        return float(self.prices_at(np.array([int(j)]))[0])


def _const_zone(zid: str, price: float, source: str, kind: str = "horizontal") -> Zone:
    p = float(price)
    return Zone(id=zid, kind=kind, source=source,
                _price_fn=lambda idx, _p=p: np.full(idx.shape, _p, dtype=float))


class GridAutoSource:
    """Grid 25H+10D ancorado causalmente no range das últimas 1440 barras."""

    def __init__(self, m15: pd.DataFrame, *,
                 lookback: int = GRID_LOOKBACK, time_step: int = GRID_TIME_STEP,
                 n_cells: int = GRID_N_CELLS, min_bars: int = GRID_MIN_BARS):
        self.lookback = max(30, int(lookback))
        self.time_step = max(2, int(time_step))
        self.n_cells = max(4, int(n_cells))
        self.min_bars = max(2, int(min_bars))
        self.source_name = "grid_auto"

        high = m15["high"].to_numpy(dtype=float)
        low = m15["low"].to_numpy(dtype=float)
        n = len(m15)
        self._top_pos = np.full(n, -1, dtype=np.int64)
        self._bot_pos = np.full(n, -1, dtype=np.int64)
        self._top_price = np.full(n, np.nan, dtype=float)
        self._bot_price = np.full(n, np.nan, dtype=float)
        self._step = np.full(n, np.nan, dtype=float)

        for i in range(n):
            if i < self.min_bars:
                continue
            s = max(0, i - self.lookback + 1)
            hp = high[s: i + 1]
            lp = low[s: i + 1]
            toff = int(np.argmax(hp))
            boff = int(np.argmin(lp))
            top_p = float(hp[toff])
            bot_p = float(lp[boff])
            if top_p <= bot_p:
                continue
            self._top_pos[i] = s + toff
            self._bot_pos[i] = s + boff
            self._top_price[i] = top_p
            self._bot_price[i] = bot_p
            self._step[i] = (top_p - bot_p) / self.n_cells

    #-- queries ---------------------------------------------------------------
    def valid_at(self, i: int) -> bool:
        return 0 <= i < len(self._step) and np.isfinite(self._step[i])

    def step_at(self, i: int) -> float:
        return float(self._step[i]) if self.valid_at(i) else float("nan")

    def zones_at(self, i: int) -> list[Zone]:
        if not self.valid_at(i):
            return []
        bot = self._bot_price[i]
        step = self._step[i]
        top_pos = self._top_pos[i]
        bot_pos = self._bot_pos[i]
        top = self._top_price[i]
        out = [
            _const_zone(f"H{k}", bot + k * step, self.source_name)
            for k in range(self.n_cells + 1)
        ]
        # diagonais (espelho de map.py::diagonal_price) no snapshot i:
        # 'top' desce:  p(j) = top  - ratio*step*(j - top_pos)/time_step
        # 'bot' sobe:   p(j) = bot  + ratio*step*(j - bot_pos)/time_step
        for name, ratio in GANN_ANGLES:
            slope_t = -ratio * step / self.time_step
            out.append(Zone(
                id=f"D{name}T", kind="diagonal", source=self.source_name, ratio=ratio,
                _price_fn=lambda idx, m=slope_t, b=top - slope_t * top_pos:
                    m * idx.astype(float) + b,
            ))
            slope_b = ratio * step / self.time_step
            out.append(Zone(
                id=f"D{name}B", kind="diagonal", source=self.source_name, ratio=ratio,
                _price_fn=lambda idx, m=slope_b, b=bot - slope_b * bot_pos:
                    m * idx.astype(float) + b,
            ))
        return out

    def lines_at(self, i: int) -> list[tuple[str, float, str, float | None]]:
        return [(z.id, z.price_at(i), z.kind, z.ratio) for z in self.zones_at(i)]


class ZoneMapSource:
    """ZoneMap da Fase 0 com fallback grid_auto (D6)."""

    def __init__(self, zonemap: dict | str | Path, bar_times: pd.DatetimeIndex,
                 fallback: GridAutoSource | None = None):
        if isinstance(zonemap, (str, Path)):
            zonemap = json.loads(Path(zonemap).read_text(encoding="utf-8"))
        self.zm = zonemap
        self.fallback = fallback
        self.source_name = "zonemap"
        val = zonemap.get("validation") or {}
        self.passed = bool(val.get("passed", False))

        tr = zonemap.get("time_range")
        self.t0 = _naive_ts(tr["start"]) if tr and tr.get("start") else None
        self.t1 = _naive_ts(tr["end"]) if tr and tr.get("end") else None
        self.bar_times = pd.DatetimeIndex(bar_times)
        if self.bar_times.tz is not None:
            self.bar_times = self.bar_times.tz_localize(None)

        ps = zonemap.get("price_scale")
        self.price_step = float(ps["step"]) if ps and ps.get("step") else float("nan")
        self._a = float(ps["a"]) if ps else None
        self._b = float(ps["b"]) if ps else None

        ts = zonemap.get("time_scale")
        if ts and ts.get("start") and ts.get("x_left") is not None:
            self._t_left = pd.Timestamp(ts["start"]).value
            self._t_right = pd.Timestamp(ts["end"]).value
            self._x_left = float(ts["x_left"])
            self._x_right = float(ts["x_right"])
            self._has_time = self._x_right != self._x_left
        else:
            self._has_time = False

        # timestamps em ns por barra p/ interpolação de diagonais
        self._ts_ns = self.bar_times.astype("int64").to_numpy()

        self._horizontals = [
            (h["id"], float(h["price"]))
            for h in zonemap.get("horizontals", [])
            if h.get("price") is not None
        ]
        self._diagonals = self._build_diagonals()

    def _x_to_ns(self, x: float) -> float:
        frac = (float(x) - self._x_left) / (self._x_right - self._x_left)
        return self._t_left + frac * (self._t_right - self._t_left)

    def _y_to_price(self, y: float) -> float:
        return self._a * float(y) + self._b

    def _build_diagonals(self) -> list[tuple[str, float, float, float, float, float | None]]:
        """(id, p_at_t0, t0_ns, p_at_t1, t1_ns, ratio) por diagonal."""
        out = []
        if self._a is None or not self._has_time:
            return out
        for d in self.zm.get("diagonals", []):
            x1, y1 = float(d["from"]["x"]), float(d["from"]["y"])
            x2, y2 = float(d["to"]["x"]), float(d["to"]["y"])
            out.append((
                d["id"],
                self._y_to_price(y1), self._x_to_ns(x1),
                self._y_to_price(y2), self._x_to_ns(x2),
                None if d.get("ratio") is None else float(d["ratio"]),
            ))
        return out

    #-- queries ---------------------------------------------------------------
    def in_range(self, i: int) -> bool:
        if self.t0 is None or self.t1 is None:
            return False
        t = self.bar_times[i]
        return self.t0 <= t <= self.t1

    def active(self, i: int) -> bool:
        return self.passed and self.in_range(i)

    def step_at(self, i: int) -> float:
        if self.active(i):
            return self.price_step
        if self.fallback is not None:
            return self.fallback.step_at(i)
        return float("nan")

    def zones_at(self, i: int) -> list[Zone]:
        if not self.active(i):
            return self.fallback.zones_at(i) if self.fallback else []
        out = [_const_zone(zid, p, self.source_name) for zid, p in self._horizontals]
        for zid, p0, t0, p1, t1, ratio in self._diagonals:
            if abs(t1 - t0) < 1e-9:
                out.append(_const_zone(zid, p0, self.source_name, kind="diagonal"))
                continue
            slope = (p1 - p0) / (t1 - t0)
            intercept = p0 - slope * t0
            out.append(Zone(
                id=zid, kind="diagonal", source=self.source_name, ratio=ratio,
                _price_fn=lambda idx, m=slope, b=intercept, ts=self._ts_ns: m * ts[idx] + b,
            ))
        return out

    def lines_at(self, i: int) -> list[tuple[str, float, str, float | None]]:
        return [(z.id, z.price_at(i), z.kind, z.ratio) for z in self.zones_at(i)]


def build_source(zonemap_path, m15: pd.DataFrame):
    """ZoneMap (se houver) + fallback grid_auto sempre disponível (D6)."""
    grid = GridAutoSource(m15)
    if zonemap_path is None:
        return grid
    return ZoneMapSource(zonemap_path, m15.index, fallback=grid)
