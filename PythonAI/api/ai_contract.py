"""AI decision contract (AURUM brain) - API-facing.

Fail-safe: any invalid/incomplete context returns HOLD.
The MQL5 Risk Engine remains the absolute authority to veto execution.
"""

from __future__ import annotations

import json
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
    bar_time_m5: datetime | None = None
    bar_time_m15: datetime | None = None
    bar_time_h1: datetime | None = None
    run_id: str = ""
    signal_id: str = ""
    source: str = "aurum"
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
    context: dict[str, Any] = Field(default_factory=dict)

    @field_validator("bar_time", "bar_time_m5", "bar_time_m15", "bar_time_h1", mode="before")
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
    bar_time_m5: str | None = None
    bar_time_m15: str | None = None
    bar_time_h1: str | None = None
    run_id: str = ""
    decision_id: str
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
    features_hash: str = ""
    context_complete: bool = False
    missing_fields: list[str] = Field(default_factory=list)
    gates: dict[str, Any] = Field(default_factory=dict)
    context: dict[str, Any] = Field(default_factory=dict)
    provenance: str = "captured"
    execution: dict[str, Any] = Field(default_factory=dict)


def _iso(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _iso_opt(dt: datetime | None) -> str | None:
    return _iso(dt) if dt is not None else None


def _missing_fields(req: AurumDecisionRequest) -> list[str]:
    missing: list[str] = []
    for name in ("run_id", "bar_time_m5", "bar_time_m15", "bar_time_h1"):
        value = getattr(req, name)
        if value is None or (isinstance(value, str) and not value.strip()):
            missing.append(name)
    # Execution/market-cost fields are not available in PythonAI C3 capture.
    missing.extend([
        "spread_points",
        "slippage_entry_points",
        "slippage_exit_points",
        "mae_mfe",
    ])
    return missing


def _gates(req: AurumDecisionRequest) -> dict[str, Any]:
    return {
        "clock_ok": bool(req.clock_ok),
        "in_session": bool(req.in_session),
        "h1_bias_known": req.h1_bias in ("bull", "bear"),
        "direction_aligned": (req.h1_bias == "bull" and req.direction == "long")
        or (req.h1_bias == "bear" and req.direction == "short"),
    }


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
    payload = dict(d.as_dict())
    missing = _missing_fields(req)
    gates = _gates(req)
    features_hash = str(payload.pop("features_hash", ""))
    response = AurumDecisionResponse(
        symbol=req.symbol,
        timeframe=req.timeframe,
        bar_time=_iso(bar_time),
        bar_time_m5=_iso_opt(req.bar_time_m5),
        bar_time_m15=_iso_opt(req.bar_time_m15),
        bar_time_h1=_iso_opt(req.bar_time_h1),
        run_id=req.run_id,
        decision_id=str(payload["idempotency_key"]),
        features_hash=features_hash,
        context_complete=not any(m in missing for m in ("run_id", "bar_time_m5", "bar_time_m15", "bar_time_h1")),
        missing_fields=missing,
        gates=gates,
        context={
            "source": req.source,
            "signal_id": req.signal_id,
            "bar_time_m5": _iso_opt(req.bar_time_m5),
            "bar_time_m15": _iso_opt(req.bar_time_m15),
            "bar_time_h1": _iso_opt(req.bar_time_h1),
            **req.context,
        },
        execution={
            "decision_id": str(payload["idempotency_key"]),
            "signal_id": req.signal_id or None,
            "execution_id": None,
            "spread_points": None,
            "slippage_entry_points": None,
            "slippage_exit_points": None,
            "mae_mfe": None,
            "provenance": "unavailable",
        },
        **payload,
    )
    return response


def persist_decision_best_effort(req: AurumDecisionRequest, resp: AurumDecisionResponse) -> str | None:
    """Persist decision when QUAN5_DB_URL is configured. Never breaks decision flow."""
    try:
        from db.repository import DecisionRepository
        from db.session import session_scope
    except Exception:
        return "db_import_error"
    try:
        with session_scope() as session:
            if session is None:
                return None
            repo = DecisionRepository(session)
            repo.save_decision(
                {
                    "decision_id": resp.decision_id,
                    "run_id": resp.run_id,
                    "symbol": resp.symbol,
                    "timeframe": resp.timeframe,
                    "bar_time": resp.bar_time,
                    "bar_time_m5": resp.bar_time_m5,
                    "bar_time_m15": resp.bar_time_m15,
                    "bar_time_h1": resp.bar_time_h1,
                    "action": resp.action,
                    "confidence": float(resp.confidence),
                    "entry_price": resp.entry_price,
                    "sl": resp.sl,
                    "tp": resp.tp,
                    "rr": resp.rr,
                    "ttl_sec": resp.ttl_sec,
                    "model_version": resp.model_version,
                    "reason": resp.reason,
                    "idempotency_key": resp.idempotency_key,
                    "risk_vetoed": False,
                    "source": req.source,
                    "features_hash": resp.features_hash,
                    "gates_json": json.dumps(resp.gates, ensure_ascii=False, sort_keys=True),
                    "context_json": json.dumps(resp.context, ensure_ascii=False, sort_keys=True),
                    "context_complete": bool(resp.context_complete),
                    "missing_fields_json": json.dumps(resp.missing_fields, ensure_ascii=False),
                    "provenance": resp.provenance,
                    "signal_id": req.signal_id or None,
                    "execution_id": None,
                }
            )
        return None
    except Exception as exc:
        return f"db_persist_error:{type(exc).__name__}"
