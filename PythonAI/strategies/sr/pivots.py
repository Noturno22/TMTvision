"""Deterministic confirmed pivot detection (no-lookahead).

Rules (explicit, tested):
- Pivot is evaluated at origin index i using only bars in [i-left, i+right].
- A pivot is CONFIRMED only at index i+right (confirmation bar known).
- No data after i+right is used. Caller may pass a growing dataframe; result for
  already-confirmed pivots is stable.
- Tie rule (explicit): the origin must be STRICTLY greater than all other highs in
  the window for a swing high, and STRICTLY lower than all other lows for a swing
  low. Equal extrema inside the window => no pivot (no ambiguous repaint).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from .contracts import StructureKind, StructurePoint, StructureStatus


@dataclass(frozen=True)
class PivotConfig:
    left: int = 2
    right: int = 2
    symbol: str = "UNKNOWN"
    timeframe: str = "UNKNOWN"

    def __post_init__(self) -> None:
        for name in ("left", "right"):
            v = getattr(self, name)
            if not isinstance(v, int) or isinstance(v, bool) or v < 1:
                raise ValueError(f"invalid_{name}")
        if not isinstance(self.symbol, str) or not self.symbol:
            raise ValueError("invalid_symbol")
        if not isinstance(self.timeframe, str) or not self.timeframe:
            raise ValueError("invalid_timeframe")


def _pivot_id(kind: StructureKind, symbol: str, timeframe: str, origin_index: int, price: float) -> str:
    # Stable identity from immutable origin facts (not from confirmation timing).
    p = f"{price:.10g}"
    return f"{symbol}|{timeframe}|{kind.value}|{origin_index}|{p}"


def _ts_at(df: pd.DataFrame, i: int) -> pd.Timestamp:
    ts = df.index[i]
    if isinstance(ts, pd.Timestamp):
        return ts
    return pd.Timestamp(ts)


def detect_confirmed_pivots(
    df: pd.DataFrame,
    *,
    left: int = 2,
    right: int = 2,
    symbol: str = "UNKNOWN",
    timeframe: str = "UNKNOWN",
    source: str = "price_pivot",
) -> list[StructurePoint]:
    """Return pivots whose confirmation bar exists in df (i+right < len(df)).

    Deterministic and side-effect free. Only reads df.high/low/index.
    """
    cfg = PivotConfig(left=left, right=right, symbol=symbol, timeframe=timeframe)
    n = len(df)
    if n < (cfg.left + cfg.right + 1):
        return []
    highs = df["high"].to_numpy()
    lows = df["low"].to_numpy()

    out: list[StructurePoint] = []
    for i in range(cfg.left, n - cfg.right):
        window_hi = highs[i - cfg.left : i + cfg.right + 1]
        window_lo = lows[i - cfg.left : i + cfg.right + 1]
        hi = float(highs[i])
        lo = float(lows[i])
        confirmed_index = i + cfg.right
        confirmed_time = _ts_at(df, confirmed_index).to_pydatetime()
        origin_time = _ts_at(df, i).to_pydatetime()

        # Strict dominance => tie inside window rejects pivot (explicit no-ambiguity).
        if hi > float(np.max(np.delete(window_hi, cfg.left))):
            kind = StructureKind.SWING_HIGH
            out.append(
                StructurePoint(
                    id=_pivot_id(kind, cfg.symbol, cfg.timeframe, i, hi),
                    kind=kind,
                    symbol=cfg.symbol,
                    timeframe=cfg.timeframe,
                    origin_index=i,
                    origin_time=origin_time,
                    price=hi,
                    confirmed_index=confirmed_index,
                    confirmed_time=confirmed_time,
                    status=StructureStatus.CONFIRMED,
                    usable_from_index=confirmed_index,
                    usable_from_time=confirmed_time,
                    source=source,
                    metadata={"left": cfg.left, "right": cfg.right},
                )
            )

        if lo < float(np.min(np.delete(window_lo, cfg.left))):
            kind = StructureKind.SWING_LOW
            out.append(
                StructurePoint(
                    id=_pivot_id(kind, cfg.symbol, cfg.timeframe, i, lo),
                    kind=kind,
                    symbol=cfg.symbol,
                    timeframe=cfg.timeframe,
                    origin_index=i,
                    origin_time=origin_time,
                    price=lo,
                    confirmed_index=confirmed_index,
                    confirmed_time=confirmed_time,
                    status=StructureStatus.CONFIRMED,
                    usable_from_index=confirmed_index,
                    usable_from_time=confirmed_time,
                    source=source,
                    metadata={"left": cfg.left, "right": cfg.right},
                )
            )

    # stable ordering by confirmation then origin then kind
    out.sort(key=lambda p: (p.confirmed_index, p.origin_index, p.kind.value))
    return out


def pivots_as_of(df: pd.DataFrame, as_of_index: int, **kwargs: Any) -> list[StructurePoint]:
    """Pivots usable at/after confirmation, visible only when as_of_index includes confirmation bar."""
    pivots = detect_confirmed_pivots(df, **kwargs)
    return [p for p in pivots if p.confirmed_index <= as_of_index]
