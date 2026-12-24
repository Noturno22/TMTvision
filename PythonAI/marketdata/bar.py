from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class MarketBar:
    """Typed OHLCV market candle.

    `volume` is optional because not every upstream source provides it.
    """

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float | None = None

    @classmethod
    def from_mapping(cls, data: dict[str, Any]) -> "MarketBar":
        """Build from a mapping; raises KeyError/TypeError on missing/bad fields."""
        return cls(
            timestamp=data["timestamp"],
            open=data["open"],
            high=data["high"],
            low=data["low"],
            close=data["close"],
            volume=data.get("volume"),
        )
