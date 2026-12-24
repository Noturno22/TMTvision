"""AURUM decision contract - pure, fail-safe.

Produces a BUY/SELL/HOLD intention from pre-computed AURUM context.
The MQL5 Risk Engine remains the final authority to block execution.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
from typing import Any

from strategies.aurum.order import build_exit


@dataclass(frozen=True)
class Decision:
    action: str  # BUY | SELL | HOLD
    confidence: float
    entry_price: float | None
    sl: float | None
    tp: float | None
    rr: float | None
    ttl_sec: int
    valid_until: str
    model_version: str
    reason: str
    idempotency_key: str
    features_hash: str
    risk_veto_allowed: bool = True

    def as_dict(self) -> dict[str, Any]:
        return {
            "action": self.action,
            "confidence": round(self.confidence, 6),
            "entry_price": self.entry_price,
            "sl": self.sl,
            "tp": self.tp,
            "rr": self.rr,
            "ttl_sec": self.ttl_sec,
            "valid_until": self.valid_until,
            "model_version": self.model_version,
            "reason": self.reason,
            "idempotency_key": self.idempotency_key,
            "features_hash": self.features_hash,
            "risk_veto_allowed": self.risk_veto_allowed,
        }


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _hash_payload(payload: dict[str, Any]) -> str:
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:24]


def _hold(*, now: datetime, ttl_sec: int, model_version: str, reason: str, key_src: dict[str, Any]) -> Decision:
    valid_until = _iso(now + timedelta(seconds=max(0, ttl_sec)))
    idem = _hash_payload(key_src)
    return Decision(
        action="HOLD",
        confidence=0.0,
        entry_price=None,
        sl=None,
        tp=None,
        rr=None,
        ttl_sec=ttl_sec,
        valid_until=valid_until,
        model_version=model_version,
        reason=reason,
        idempotency_key=idem,
        features_hash=idem,
        risk_veto_allowed=True,
    )


def decide_from_context(
    *,
    symbol: str,
    bar_time: datetime,
    h1_bias: str,
    clock_ok: bool,
    in_session: bool,
    direction: str,  # long|short
    entry_price: float,
    zone_top: float,
    zone_bottom: float,
    sl_level: float,
    atr5: float,
    target_swings: list[float],
    min_rr: float = 1.5,
    ttl_sec: int = 300,
    model_version: str = "aurum-r1",
    now: datetime | None = None,
) -> Decision:
    now = now or datetime.now(timezone.utc)
    key_src = {
        "symbol": symbol,
        "bar_time": _iso(bar_time),
        "direction": direction,
        "entry_price": entry_price,
        "model_version": model_version,
    }
    base = dict(now=now, ttl_sec=ttl_sec, model_version=model_version, key_src=key_src)

    if not clock_ok:
        return _hold(reason="clock_not_aligned", **base)
    if not in_session:
        return _hold(reason="outside_session", **base)
    if atr5 <= 0:
        return _hold(reason="invalid_atr", **base)
    if h1_bias not in ("bull", "bear"):
        return _hold(reason="h1_neutral", **base)

    want = "long" if h1_bias == "bull" else "short"
    if direction != want:
        return _hold(reason="direction_conflicts_h1", **base)

    exit_model = build_exit(
        direction=direction,
        entry=entry_price,
        zone_top=zone_top,
        zone_bottom=zone_bottom,
        sl_level=sl_level,
        atr5=atr5,
        target_swings=target_swings,
        min_rr=min_rr,
    )
    if not exit_model.accept:
        return _hold(reason="exit_model_rejected", **base)

    action = "BUY" if direction == "long" else "SELL"
    # Confidence is conservative: based on RR margin above minimum (capped).
    rr_margin = max(0.0, exit_model.rr - min_rr)
    confidence = min(0.95, 0.55 + rr_margin / 5.0)
    valid_until = _iso(now + timedelta(seconds=max(0, ttl_sec)))
    idem = _hash_payload(key_src)
    return Decision(
        action=action,
        confidence=confidence,
        entry_price=exit_model.entry,
        sl=exit_model.sl,
        tp=exit_model.tp,
        rr=exit_model.rr,
        ttl_sec=ttl_sec,
        valid_until=valid_until,
        model_version=model_version,
        reason="aurum_confluence_ok",
        idempotency_key=idem,
        features_hash=idem,
        risk_veto_allowed=True,
    )
