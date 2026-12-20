"""AI decision contract (AURUM brain) - API-facing.

Fail-safe: any invalid/incomplete context returns HOLD.
The MQL5 Risk Engine remains the absolute authority to veto execution.
"""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from strategies.aurum.decision import decide_from_context

MODEL_VERSION = "aurum-decision-v1"
DEFAULT_TTL_SEC = 300


class AurumDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["aurum.decision_request.v1"] = "aurum.decision_request.v1"
    symbol: str = "XAUUSD"
    timeframe: str = "M5"
    bar_time: datetime
    h1_bias: Literal["bull", "bear", "neutral"]
    clock_ok: bool
    in_session: bool
    direction: Literal["long", "short"]
    entry_price: float
    zone_top: float
    zone_bottom: float
    sl_level: float
    atr5: float
    target_swings: list[float] = Field(default_factory=list)
    min_rr: float = Field(default=1.5, gt=0, le=10)
    ttl_sec: int = Field(default=DEFAULT_TTL_SEC, ge=30, le=3600)
    model_version: str = MODEL_VERSION

    @field_validator("bar_time", mode="before")
    @classmethod
    def _parse_bt(cls, v: Any) -> Any:
        if isinstance(v, str):
            s = v.strip().replace(".", "-", 2)
            if " " in s and "T" not in s:
                s = s.replace(" ", "T", 1)
            return s
        return v


class AurumDecisionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["aurum.decision_response.v1"] = "aurum.decision_response.v1"
    symbol: str
    timeframe: str
    bar_time: str
    action: Literal["BUY", "SELL", "HOLD"]
    confidence: float = Field(ge=0.0, le=1.0)
    entry_price: float | None = None
    sl: float | None = None
    tp: float | None = None
    rr: float | None = None
    ttl_sec: int
    valid_until: str
    model_version: str
    reason: str
    idempotency_key: str
    risk_veto_allowed: bool = True


def make_decision(req: AurumDecisionRequest, now: datetime | None = None) -> AurumDecisionResponse:
    now = now or datetime.now(timezone.utc)
    bar_time = req.bar_time
    if bar_time.tzinfo is None:
        bar_time = bar_time.replace(tzinfo=timezone.utc)
    d = decide_from_context(
        symbol=req.symbol,
        bar_time=bar_time,
        h1_bias=req.h1_bias,
        clock_ok=req.clock_ok,
        in_session=req.in_session,
        direction=req.direction,
        entry_price=req.entry_price,
        zone_top=req.zone_top,
        zone_bottom=req.zone_bottom,
        sl_level=req.sl_level,
        atr5=req.atr5,
        target_swings=list(req.target_swings),
        min_rr=req.min_rr,
        ttl_sec=req.ttl_sec,
        model_version=req.model_version,
        now=now,
    )
    payload = d.as_dict()
    return AurumDecisionResponse(
        symbol=req.symbol,
        timeframe=req.timeframe,
        bar_time=bar_time.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
        **payload,
    )
