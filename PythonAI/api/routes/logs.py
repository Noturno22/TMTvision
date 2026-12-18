"""Logs: live TCP events from the EA + FileLogger CSV files."""

from __future__ import annotations

import csv
import io
import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException

from api.config import load_config, resolve_path
from api.context import ctx

router = APIRouter(prefix="/api", tags=["logs"])


def _files_dir() -> Path:
    cfg = load_config()
    return resolve_path(cfg.get("filesDir", ""))


def _log_files() -> list[dict[str, Any]]:
    files = []
    try:
        candidates = list(_files_dir().glob("MT5Robot_*.csv")) + list(
            _files_dir().glob("MT5Robot_*-csv")
        )
        seen: set[str] = set()
        rows: list[tuple[float, Path]] = []
        for path in candidates:
            if path.name in seen or not path.is_file():
                continue
            try:
                mtime = path.stat().st_mtime
            except OSError:
                continue
            seen.add(path.name)
            rows.append((mtime, path))
        for mtime, path in sorted(rows, key=lambda item: item[0], reverse=True):
            try:
                stat = path.stat()
            except OSError:
                continue
            files.append({"name": path.name, "size": stat.st_size, "mtime": stat.st_mtime})
    except OSError:
        pass
    return files


@router.get("/logs")
def get_logs(limit: int = 200, type: str | None = None) -> dict[str, Any]:
    events = ctx.events.recent(limit=limit, event_type=type)
    return {"events": events, "files": _log_files()}


@router.get("/logs/file")
def get_log_file(name: str, limit: int = 500) -> dict[str, Any]:
    # prevent traversal: only plain names matching our own files
    if "/" in name or "\\" in name or ".." in name:
        raise HTTPException(status_code=400, detail="invalid file name")
    path = _files_dir() / name
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="file not found")

    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    reader = csv.reader(io.StringIO(text))
    rows = list(reader)
    header = rows[0] if rows else []
    data = rows[1:]
    return {
        "name": name,
        "header": header,
        "rows": data[-limit:],
        "total": max(0, len(rows) - 1),
    }
