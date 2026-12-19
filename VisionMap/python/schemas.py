"""Contratos Pydantic do VisionMap (fonte de verdade executável)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator, field_validator


class Zone(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    id: str
    kind: Literal["horizontal", "diagonal", "signal", "zone"] = "signal"
    price: float | None = None
    price_at_bar: float | None = None
    ratio: float | None = None

    @model_validator(mode="after")
    def _required_fields_by_kind(self) -> "Zone":
        if self.kind == "horizontal" and self.price is None:
            raise ValueError("zona horizontal exige price")
        if self.kind == "diagonal" and (self.price_at_bar is None or self.ratio is None):
            raise ValueError("zona diagonal exige price_at_bar e ratio")
        return self


def coerce_bar_time(value):
    """Aceita ISO e o formato do MQL5 `TimeToString` (YYYY.MM.DD HH:MM:SS)."""
    if isinstance(value, str):
        s = value.strip()
        if len(s) >= 10 and s[4] == ".":
            s = s.replace(".", "-", 2)
        if " " in s and "T" not in s:
            s = s.replace(" ", "T", 1)
        return s
    return value


class ScoreRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    schema_version: Literal["visionmap.score_request.v1"] = Field(
        default="visionmap.score_request.v1", alias="$schema"
    )
    symbol: str = "XAUUSD"
    timeframe: str = "M15"
    bar_time: datetime | None = None
    price: float | None = None
    atr14: float | None = None
    source: str = "live"
    zones: list[Zone] = Field(default_factory=list)
    features: dict[str, Any] = Field(default_factory=dict)
    model: str = "latest"
    model_pin: str = ""
    min_score: float = Field(default=0.5, ge=0.0, le=1.0)

    @field_validator("bar_time", mode="before")
    @classmethod
    def _parse_bar_time(cls, value):
        return coerce_bar_time(value)


class Decision(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    zone_id: str
    zone_kind: str = ""
    pred: Literal["REJECT", "NONE"]
    p_reject: float = Field(ge=0.0, le=1.0)
    p_none: float = Field(ge=0.0, le=1.0)
    p_break: None = None
    score_setup: float = Field(ge=0.0, le=1.0)
    approve: bool
    action: Literal["REJECT", "NONE"] | None = None
    model_version: str = ""
    task: str | None = None
    features_hash: str | None = None
    latency_ms: float = Field(default=0.0, ge=0.0)

    @model_validator(mode="after")
    def _binary_probabilities(self) -> "Decision":
        if abs(self.p_reject + self.p_none - 1.0) > 1e-6:
            raise ValueError("p_reject + p_none deve ser 1")
        return self


class ZoneDecision(Decision):
    pass


class GlobalDecision(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    approve: bool
    best_score: float = Field(ge=0.0, le=1.0)


class TradeSignal(BaseModel):
    """Entrada gerada pelo VisionMap (regra R1) — Fase 3.

    Nulo quando não há setup na barra. `approve`/`p_reject` continuam sendo
    o gate de qualidade; este campo é o GERADOR (entrada, lado, SL, TP).
    """

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    side: Literal["buy", "sell"]
    direction: Literal[-1, 1]
    entry: float
    sl: float
    tp: float
    rr: float = Field(gt=0.0)
    level: float
    zone_id: str
    source: str = ""
    entry_bar: int = -1

    @model_validator(mode="after")
    def _side_matches_direction(self) -> "TradeSignal":
        if (self.side == "buy") != (self.direction > 0):
            raise ValueError("side e direction divergem")
        if self.direction > 0 and not (self.tp > self.entry > self.sl):
            raise ValueError("long exige tp > entry > sl")
        if self.direction < 0 and not (self.tp < self.entry < self.sl):
            raise ValueError("short exige tp < entry < sl")
        return self


class ScoreResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    schema_version: Literal["visionmap.score_response.v2"] = Field(
        default="visionmap.score_response.v2", alias="$schema"
    )
    symbol: str = "XAUUSD"
    timeframe: str = "M15"
    bar_time: datetime | None = None
    model_version: str = ""
    latency_ms: float = Field(default=0.0, ge=0.0)
    decisions: list[Decision] = Field(default_factory=list)
    global_decision: GlobalDecision | None = Field(default=None, alias="global")
    global_approve: bool = False
    best_score: float = Field(default=0.0, ge=0.0, le=1.0)
    pred: Literal["REJECT", "NONE"] | None = None
    p_reject: float | None = Field(default=None, ge=0.0, le=1.0)
    p_none: float | None = Field(default=None, ge=0.0, le=1.0)
    score_setup: float | None = Field(default=None, ge=0.0, le=1.0)
    approve: bool = False
    signal: TradeSignal | None = None


class ScoreEvent(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    ts: datetime
    symbol: str
    bar_time: datetime
    zone_id: str
    zone_kind: str
    zone_price: float | None = None
    model_version: str
    features_hash: str
    p_reject: float = Field(ge=0.0, le=1.0)
    p_none: float = Field(ge=0.0, le=1.0)
    p_break: None = None
    action: Literal["REJECT", "NONE"]
    score_setup: float = Field(ge=0.0, le=1.0)
    approve: bool
    latency_ms: float = Field(ge=0.0)
    fail_mode: Literal["stub", "block"]
    outcome: Literal["REJECT", "BREAK", "NONE"] | None = None
    outcome_bar: int | None = None
    correct: bool | None = None

    @model_validator(mode="after")
    def _binary_probabilities(self) -> "ScoreEvent":
        if abs(self.p_reject + self.p_none - 1.0) > 1e-6:
            raise ValueError("p_reject + p_none deve ser 1")
        return self


class ZoneMap(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="allow")

    schema_version: Literal["visionmap.zonemap.v1"] = Field(alias="$schema")
    version: int
    source: str
    created_at: datetime
    image_size: dict[str, float]
    roi: dict[str, float]
    chart_center: dict[str, Any]
    price_scale: dict[str, Any]
    time_range: dict[str, datetime]
    time_scale: dict[str, Any]
    horizontals: list[dict[str, Any]] = Field(default_factory=list)
    verticals: list[dict[str, Any]] = Field(default_factory=list)
    diagonals: list[dict[str, Any]] = Field(default_factory=list)
    zones: list[dict[str, Any]] = Field(default_factory=list)
    nodes: list[dict[str, Any]] = Field(default_factory=list)
    validation: dict[str, Any]
