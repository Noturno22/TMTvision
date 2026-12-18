"""GET/POST /api/source - switch dashboard between terminal/tester data source."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from api.config import load_config, save_active_source
from api.context import ctx

router = APIRouter(prefix="/api", tags=["source"])


class SourceRequest(BaseModel):
    source: str


def _payload(cfg: dict[str, Any]) -> dict[str, Any]:
    sources = []
    for key, value in (cfg.get("sources") or {}).items():
        item = value if isinstance(value, dict) else {}
        sources.append(
            {
                "id": key,
                "label": item.get("label") or key,
                "filesDir": item.get("filesDir") or "",
            }
        )
    return {
        "active": cfg.get("activeSource"),
        "sources": sources,
        "filesDir": cfg.get("filesDir"),
    }


@router.get("/source")
def get_source() -> dict[str, Any]:
    return _payload(load_config())


@router.post("/source")
def post_source(req: SourceRequest) -> dict[str, Any]:
    try:
        cfg = save_active_source(req.source)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    ctx.init_from_config(cfg)
    return _payload(cfg)
