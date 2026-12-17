"""Pydantic schemas for VisionMap live scoring."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ZoneInput(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    kind: str = "horizontal"
    price: float
    price_at_bar: float | None = None
    ratio: float | None = None


class ScoreRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    schema_version: str | None = Field(default=None, alias="$schema")
    symbol: str = "XAUUSD"
    timeframe: str = "M15"
    bar_time: datetime | None = None
    price: float | None = None
    atr14: float | None = Field(default=None, ge=0.0)
    zones: list[ZoneInput] = Field(default_factory=list)
    model: str = "latest"
    min_score: float = Field(default=0.5, ge=0.0, le=1.0)
    features: dict[str, Any] = Field(default_factory=dict)


class ZoneDecision(BaseModel):
    zone_id: str
    zone_kind: str
    pred: str
    p_reject: float
    p_none: float
    p_break: float | None = None
    score_setup: float
    approve: bool
    action: str
    model_version: str
    task: str | None = None
    features_hash: str | None = None
    latency_ms: float | None = None


class ScoreResponse(BaseModel):
    schema_version: str = Field(
        default="https://quan5.local/schemas/visionmap.score_response.v1.json",
        alias="$schema",
    )
    symbol: str
    timeframe: str
    bar_time: datetime | None = None
    model_version: str
    latency_ms: float
    decisions: list[ZoneDecision]
    global_approve: bool
    best_score: float
    pred: str = "NONE"
    p_reject: float = 0.0
    p_none: float = 1.0
    score_setup: float = 0.0
    approve: bool = False
    error: str | None = None
