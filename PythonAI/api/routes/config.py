"""GET/POST /api/config — runtime parameter editing (applied by the EA)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from api.context import ctx
from api.routes.control import _write_and_wait
from api.schemas import ParamsModel

router = APIRouter(prefix="/api", tags=["config"])


@router.get("/config")
def get_config() -> dict[str, Any]:
    from api.routes.status import build_status

    status = build_status()
    ea = status.get("ea") or {}
    return {
        "online": status["online"],
        "params": ea.get("params") or ctx.last_params,
        "configRevision": ea.get("configRevision"),
    }


@router.post("/config")
async def post_config(params: ParamsModel) -> dict[str, Any]:
    payload = params.model_dump(exclude_none=True)
    return await _write_and_wait("apply", None, payload)
