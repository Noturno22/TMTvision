"""GET /api/status �?" merged EA heartbeat + bot state."""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter

from api.context import ctx

router = APIRouter(prefix="/api", tags=["status"])


def build_status() -> dict[str, Any]:
    """Status payload reused by REST and the WebSocket push loop."""
    bridge = ctx.bridge
    ea = bridge.read_status() if bridge else None
    if ea:
        if isinstance(ea.get("flags"), dict):
            ctx.last_flags = ea["flags"]
        if isinstance(ea.get("params"), dict):
            ctx.last_params = ea["params"]
    cfg = ctx.cfg or {}
    sources = []
    for key, value in (cfg.get("sources") or {}).items():
        item = value if isinstance(value, dict) else {}
        sources.append({"id": key, "label": item.get("label") or key})
    return {
        "online": bool(ea and ea.get("_online")),
        "ageSec": ea.get("_ageSec") if ea else None,
        "ea": ea,
        "serverTime": time.time(),
        "source": cfg.get("activeSource"),
        "sources": sources,
        "filesDir": cfg.get("filesDir"),
    }


@router.get("/status")
def get_status() -> dict[str, Any]:
    return build_status()
