"""Control routes: toggles, params, emergency commands."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException

from api.context import ctx
from api.schemas import ControlAck, ControlRequest, ParamsModel

router = APIRouter(prefix="/api", tags=["control"])

ACK_TRIES = 15      # x 0.2s ~= 3s waiting for the EA heartbeat
ACK_INTERVAL = 0.2


def _bridge():
    if ctx.bridge is None:
        raise HTTPException(status_code=503, detail="bridge not initialized")
    return ctx.bridge


def _snapshot_flags(flags: dict[str, Any]) -> dict[str, Any]:
    """Overlay the changed keys on the last flags seen from the EA.

    The control file must always carry the complete run*/conf*/combo* state:
    the EA reseeds its defaults from InpStrategyMode on every restart, so a
    file holding only the last changed flag would drop every other toggle
    ("desmarca tudo" bug). If the EA was never seen (last_flags is None) the
    caller keeps the old behaviour and sends only the subset requested.
    """
    base = ctx.last_flags
    if not isinstance(base, dict) or not base:
        return flags
    return {**base, **flags}


async def _write_and_wait(command: str, flags: dict | None, params: dict | None) -> dict[str, Any]:
    ack = _bridge().write_control(command=command, flags=flags, params=params)
    applied = False
    for _ in range(ACK_TRIES):
        await asyncio.sleep(ACK_INTERVAL)
        if _bridge().is_applied(ack["commandId"]):
            applied = True
            break
    return {**ack, "applied": applied, "command": command}


# ----------------------------------------------------------------------
# current effective state (for UI init)
# ----------------------------------------------------------------------
@router.get("/control")
def get_control() -> dict[str, Any]:
    from api.routes.status import build_status

    status = build_status()
    ea = status.get("ea") or {}
    return {
        "online": status["online"],
        "flags": ea.get("flags") or ctx.last_flags,
        "params": ea.get("params") or ctx.last_params,
        "lastCommandId": ea.get("lastCommandId"),
        "configRevision": ea.get("configRevision"),
        "risk": ea.get("risk"),
    }


# ----------------------------------------------------------------------
# apply flags and/or params
# ----------------------------------------------------------------------
@router.post("/control", response_model=ControlAck)
async def post_control(req: ControlRequest) -> dict[str, Any]:
    flags = req.flags.model_dump(exclude_none=True) if req.flags else None
    params = req.params.model_dump(exclude_none=True) if req.params else None
    # apply -> always a full snapshot; closeAll/resetBlock carry no flags
    if req.command == "apply" and flags is not None:
        flags = _snapshot_flags(flags)
    return await _write_and_wait(req.command, flags, params)


# ----------------------------------------------------------------------
# emergency: close all BOOM positions
# ----------------------------------------------------------------------
@router.post("/emergency/close")
async def emergency_close(via: str = "ea") -> dict[str, Any]:
    """via='ea' -> command file (graceful). via='force' -> MT5 API direct."""
    if via == "force":
        from api.config import load_config
        from api.mt5_client import MT5Client

        cfg = load_config()
        magics = tuple(int(m) for m in cfg.get("magics", []))
        try:
            with MT5Client() as client:
                closed = client.close_all_positions(magics)
            return {"closed": closed, "via": "force", "applied": True}
        except Exception as exc:  # noqa: BLE001 — surface any MT5 failure
            raise HTTPException(status_code=502, detail=f"MT5 force close failed: {exc}") from exc

    if via != "ea":
        raise HTTPException(status_code=400, detail="via must be 'ea' or 'force'")
    return await _write_and_wait("closeAll", None, None)


# ----------------------------------------------------------------------
# emergency: clear risk cooldown / daily block (never the shutdown flag)
# ----------------------------------------------------------------------
@router.post("/emergency/reset-block")
async def emergency_reset_block() -> dict[str, Any]:
    return await _write_and_wait("resetBlock", None, None)


@router.post("/emergency/pause-ai")
async def emergency_pause_ai() -> dict[str, Any]:
    return await _write_and_wait("pauseAI", {"aiPaused": True}, None)


@router.post("/emergency/resume-ai")
async def emergency_resume_ai() -> dict[str, Any]:
    return await _write_and_wait("resumeAI", {"aiPaused": False}, None)
