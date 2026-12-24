"""Zone lifecycle (SR-P4).

Minimal, deterministic state model for SR zones/levels. No trading decisions.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any

from .levels import SRLevel


class ZoneStatus(str, Enum):
    ACTIVE = "active"
    MITIGATED = "mitigated"
    INVALIDATED = "invalidated"
    EXPIRED = "expired"


@dataclass
class ZoneState:
    level: SRLevel
    status: ZoneStatus = ZoneStatus.ACTIVE
    touches: int = 0
    mitigations: int = 0
    last_touch_index: int | None = None
    last_touch_time: datetime | None = None
    invalidated_index: int | None = None
    invalidated_time: datetime | None = None
    expired_index: int | None = None
    expired_time: datetime | None = None
    history: list[dict[str, Any]] = field(default_factory=list)

    def _record(self, event: str, **data: Any) -> None:
        self.history.append({"event": event, **data})

    @property
    def is_active(self) -> bool:
        return self.status == ZoneStatus.ACTIVE

    @property
    def is_usable(self) -> bool:
        return self.status in (ZoneStatus.ACTIVE, ZoneStatus.MITIGATED)


def evaluate_zone_lifecycle(
    state: ZoneState,
    *,
    bar_index: int,
    bar_time: datetime,
    high: float,
    low: float,
    close: float,
    max_age_bars: int | None = None,
    invalidate_on_close_through: bool = True,
    invalidate_buffer: float = 0.0,
    expire_after_touches: int | None = None,
) -> ZoneState:
    """Advance zone lifecycle by one bar (deterministic, no lookahead).

    Rules (explicit/minimal):
    - EXPIRED/INVALIDATED are terminal.
    - expire by age: if max_age_bars set and (bar_index - last_confirmed_index) > max_age_bars.
    - touch/mitigation: bar range intersects level band [lower, upper].
    - invalidation (optional): close breaks beyond band + buffer.
      - resistance/both: close > upper + buffer invalidates
      - support/both: close < lower - buffer invalidates
      For side=both, any close-through invalidates (conservative).
    - expire_after_touches: when mitigations reach threshold.
    """
    if state.status in (ZoneStatus.INVALIDATED, ZoneStatus.EXPIRED):
        return state

    # age expiry
    if max_age_bars is not None:
        ref = state.level.last_confirmed_index
        if ref is not None and bar_index - int(ref) > int(max_age_bars):
            state.status = ZoneStatus.EXPIRED
            state.expired_index = bar_index
            state.expired_time = bar_time
            state._record("expired_age", bar_index=bar_index, bar_time=bar_time.isoformat(), age_bars=bar_index - int(ref))
            return state

    level = state.level
    touched = low <= level.upper and high >= level.lower
    if touched:
        state.touches += 1
        state.mitigations += 1
        state.last_touch_index = bar_index
        state.last_touch_time = bar_time
        if state.status == ZoneStatus.ACTIVE:
            state.status = ZoneStatus.MITIGATED
        state._record(
            "touch",
            bar_index=bar_index,
            bar_time=bar_time.isoformat(),
            high=high,
            low=low,
            close=close,
        )
        if expire_after_touches is not None and state.mitigations >= int(expire_after_touches):
            state.status = ZoneStatus.EXPIRED
            state.expired_index = bar_index
            state.expired_time = bar_time
            state._record("expired_touches", bar_index=bar_index, bar_time=bar_time.isoformat(), mitigations=state.mitigations)
            return state

    if invalidate_on_close_through:
        buf = float(invalidate_buffer)
        broke_up = close > level.upper + buf
        broke_down = close < level.lower - buf
        invalid = False
        if level.side == "resistance":
            invalid = broke_up
        elif level.side == "support":
            invalid = broke_down
        else:  # both
            invalid = broke_up or broke_down
        if invalid:
            state.status = ZoneStatus.INVALIDATED
            state.invalidated_index = bar_index
            state.invalidated_time = bar_time
            state._record(
                "invalidated_close_through",
                bar_index=bar_index,
                bar_time=bar_time.isoformat(),
                close=close,
                side=level.side,
            )
            return state

    return state
