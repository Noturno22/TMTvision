"""Dashboard configuration loader (Config/dashboard_config.json)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

# api/config.py -> api -> PythonAI -> repo root
REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = REPO_ROOT / "Config" / "dashboard_config.json"

_DEFAULTS: dict[str, Any] = {
    "host": "127.0.0.1",
    "port": 8000,
    "activeSource": "terminal",
    "sources": {
        "terminal": {
            "label": "Conta real",
            "filesDir": "C:\\Users\\Noturno\\AppData\\Roaming\\MetaQuotes\\Terminal\\53785E099C927DB68A545C249CDBCE06\\MQL5\\Files",
        },
        "tester": {
            "label": "Strategy Tester",
            "filesDir": "C:\\Users\\Noturno\\AppData\\Roaming\\MetaQuotes\\Tester\\53785E099C927DB68A545C249CDBCE06\\Agent-127.0.0.1-3000\\MQL5\\Files",
        },
    },
    "filesDir": "",
    "controlFile": "quan5_control.json",
    "statusFile": "quan5_status.json",
    "statusTimeoutSec": 5,
    "dbSocketPort": 9876,
    "magics": [123456, 123457, 123458, 123459],
    "frontendDist": "Dashboard/dist",
    "terminalLogDir": "",
}


def load_config() -> dict[str, Any]:
    cfg = dict(_DEFAULTS)
    if CONFIG_PATH.exists():
        try:
            loaded = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
            # merge sources shallowly
            sources = dict(_DEFAULTS["sources"])
            for k, v in (loaded.get("sources") or {}).items():
                if isinstance(v, dict):
                    sources[k] = {**sources.get(k, {}), **v}
            cfg.update(loaded)
            cfg["sources"] = sources
        except (OSError, json.JSONDecodeError) as exc:
            print(f"[config] WARN: cannot read {CONFIG_PATH}: {exc}")

    sources = cfg.get("sources") or {}
    active = cfg.get("activeSource") or "terminal"
    if active not in sources:
        active = next(iter(sources.keys()), "terminal")
    cfg["activeSource"] = active

    # filesDir: prefer explicit source filesDir, fallback legacy filesDir
    src = sources.get(active) or {}
    files_dir = src.get("filesDir") or cfg.get("filesDir") or _DEFAULTS["sources"]["terminal"]["filesDir"]

    # For real account mode, auto-detect the terminal that is actually writing status.
    if active == "terminal":
        auto = (cfg.get("terminalAutoDetect", True))
        detected = detect_terminal_files_dir(str(cfg.get("statusFile", "quan5_status.json"))) if auto else None
        if detected is not None:
            files_dir = str(detected)
            src = dict(src)
            src["filesDir"] = str(detected)
            sources[active] = src
            cfg["sources"] = sources

    cfg["filesDir"] = files_dir
    return cfg


def save_active_source(source: str) -> dict[str, Any]:
    cfg: dict[str, Any] = {}
    if CONFIG_PATH.exists():
        try:
            cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            cfg = {}
    sources = cfg.get("sources") or _DEFAULTS["sources"]
    if source not in sources:
        raise ValueError(f"unknown source: {source}")
    cfg["activeSource"] = source
    # keep legacy filesDir in sync
    src = sources.get(source) or {}
    if isinstance(src, dict) and src.get("filesDir"):
        cfg["filesDir"] = src["filesDir"]
    cfg.setdefault("sources", sources)
    CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return load_config()


def _terminal_roots() -> list[Path]:
    appdata = os.environ.get("APPDATA")
    if not appdata:
        return []
    root = Path(appdata) / "MetaQuotes" / "Terminal"
    if not root.is_dir():
        return []
    return [p for p in root.iterdir() if p.is_dir() and p.name.lower() not in {"common", "community"}]


def _status_mtime(files_dir: Path, status_name: str) -> float:
    try:
        return (files_dir / status_name).stat().st_mtime
    except OSError:
        return 0.0


def detect_terminal_files_dir(status_name: str = "quan5_status.json") -> Path | None:
    candidates: list[tuple[float, Path]] = []
    for terminal in _terminal_roots():
        files_dir = terminal / "MQL5" / "Files"
        if not files_dir.is_dir():
            continue
        mtime = _status_mtime(files_dir, status_name)
        # prefer dirs that actually have status; keep others as fallback
        candidates.append((mtime, files_dir))
    if not candidates:
        return None
    # freshest status wins; if none have status, keep first existing
    candidates.sort(key=lambda item: (item[0] > 0, item[0]), reverse=True)
    return candidates[0][1]


def resolve_path(value: str) -> Path:
    p = Path(value)
    if not p.is_absolute():
        p = REPO_ROOT / p
    return p

