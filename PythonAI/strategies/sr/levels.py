"""Horizontal S/R level clustering (SR-P3).

Deterministic: same pivots + same params => same levels/order.
No lookahead: consumes only confirmed StructurePoints (caller controls as_of).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Iterable, Sequence

from .contracts import StructureKind, StructurePoint, StructureStatus


@dataclass(frozen=True)
class SRLevel:
    id: str
    symbol: str
    timeframe: str
    price: float          # representative (weighted/mean) price
    lower: float
    upper: float
    kind: str = "horizontal"  # horizontal level/zone band anchor
    side: str = "both"        # support/resistance/both
    touches: int = 0
    score: float = 0.0
    first_touch_time: datetime | None = None
    last_touch_time: datetime | None = None
    last_confirmed_index: int | None = None
    source: str = "pivot_cluster"
    status: str = "active"
    metadata: dict[str, Any] = field(default_factory=dict)

    def contains(self, price: float) -> bool:
        return self.lower <= float(price) <= self.upper

    def distance(self, price: float) -> float:
        p = float(price)
        if p < self.lower:
            return self.lower - p
        if p > self.upper:
            return p - self.upper
        return 0.0


def _side_from_kind(kind: StructureKind) -> str:
    if kind == StructureKind.SWING_HIGH:
        return "resistance"
    if kind == StructureKind.SWING_LOW:
        return "support"
    return "both"


def cluster_pivot_levels(
    pivots: Sequence[StructurePoint],
    *,
    tolerance: float,
    symbol: str | None = None,
    timeframe: str | None = None,
    max_levels: int | None = None,
    min_touches: int = 1,
    source: str = "pivot_cluster",
) -> list[SRLevel]:
    """Cluster confirmed pivots into horizontal SR levels.

    - `tolerance` is absolute price distance (e.g. ATR*k or points). Must be > 0.
    - Greedy deterministic clustering over pivots sorted by (origin_index, id):
      a pivot joins an existing cluster when abs(price - cluster_mean) <= tolerance.
    - Representative price = mean of member prices.
    - Score = touches + recency bonus (newer last_confirmed_index ranks higher).
    - Stable ordering for ties: (-score, -touches, -last_confirmed_index, price).
    """
    if not isinstance(tolerance, (int, float)) or isinstance(tolerance, bool) or float(tolerance) <= 0:
        raise ValueError("invalid_tolerance")
    tol = float(tolerance)
    if max_levels is not None and (not isinstance(max_levels, int) or isinstance(max_levels, bool) or max_levels < 1):
        raise ValueError("invalid_max_levels")
    if not isinstance(min_touches, int) or isinstance(min_touches, bool) or min_touches < 1:
        raise ValueError("invalid_min_touches")

    # only confirmed pivots with price; stable input order
    items = [p for p in pivots if p.status == StructureStatus.CONFIRMED]
    items = [p for p in items if p.kind in (StructureKind.SWING_HIGH, StructureKind.SWING_LOW)]
    if symbol is not None:
        items = [p for p in items if p.symbol == symbol]
    if timeframe is not None:
        items = [p for p in items if p.timeframe == timeframe]
    items.sort(key=lambda p: (p.origin_index, p.confirmed_index, p.id))

    clusters: list[dict[str, Any]] = []
    for p in items:
        placed = False
        for c in clusters:
            if abs(float(p.price) - c["mean"]) <= tol:
                c["members"].append(p)
                c["mean"] = sum(float(x.price) for x in c["members"]) / len(c["members"])
                # expand bounds
                c["lower"] = min(c["lower"], float(p.price))
                c["upper"] = max(c["upper"], float(p.price))
                placed = True
                break
        if not placed:
            clusters.append({
                "members": [p],
                "mean": float(p.price),
                "lower": float(p.price),
                "upper": float(p.price),
            })

    # compute recency normalization
    max_confirmed = max((max(int(m.confirmed_index) for m in c["members"]) for c in clusters), default=0)
    levels: list[SRLevel] = []
    for c in clusters:
        members: list[StructurePoint] = c["members"]
        touches = len(members)
        if touches < min_touches:
            continue
        last = max(members, key=lambda m: (m.confirmed_index, m.origin_index))
        first = min(members, key=lambda m: (m.origin_index, m.confirmed_index))
        highs = sum(1 for m in members if m.kind == StructureKind.SWING_HIGH)
        lows = sum(1 for m in members if m.kind == StructureKind.SWING_LOW)
        if highs and lows:
            side = "both"
        elif highs:
            side = "resistance"
        else:
            side = "support"
        recency = (last.confirmed_index / max_confirmed) if max_confirmed else 1.0
        score = float(touches) + 0.5 * recency
        mean = c["mean"]
        lvl_symbol = symbol or members[0].symbol
        lvl_tf = timeframe or members[0].timeframe
        lid = f"{lvl_symbol}|{lvl_tf}|level|{mean:.10g}|{touches}"
        levels.append(
            SRLevel(
                id=lid,
                symbol=lvl_symbol,
                timeframe=lvl_tf,
                price=mean,
                lower=min(c["lower"], mean - 0.0),
                upper=max(c["upper"], mean + 0.0),
                kind="horizontal",
                side=side,
                touches=touches,
                score=round(score, 6),
                first_touch_time=first.origin_time,
                last_touch_time=last.origin_time,
                last_confirmed_index=last.confirmed_index,
                source=source,
                status="active",
                metadata={
                    "tolerance": tol,
                    "member_origin_indices": [m.origin_index for m in members],
                    "member_kinds": [m.kind.value for m in members],
                },
            )
        )

    levels.sort(key=lambda lv: (-lv.score, -lv.touches, -(lv.last_confirmed_index or -1), lv.price))
    if max_levels is not None:
        levels = levels[:max_levels]
    return levels
