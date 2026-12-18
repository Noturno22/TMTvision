"""Shared application context (config, bridge, event ring)."""

from __future__ import annotations

from typing import Any

from api.bridge import Bridge
from api.config import load_config, resolve_path
from api.events import EventRing


class Context:
    cfg: dict[str, Any] = {}
    bridge: Bridge | None = None
    events: EventRing = EventRing()
    # last values seen in the EA status (survive EA restarts for form prefill)
    last_flags: dict[str, Any] | None = None
    last_params: dict[str, Any] | None = None

    def init_from_config(self, cfg: dict[str, Any]) -> None:
        self.cfg = cfg
        self.bridge = Bridge(
            files_dir=resolve_path(cfg["filesDir"]),
            control_name=cfg.get("controlFile", "quan5_control.json"),
            status_name=cfg.get("statusFile", "quan5_status.json"),
            status_timeout_sec=float(cfg.get("statusTimeoutSec", 5)),
        )
        # drop stale flags/params when switching source
        self.last_flags = None
        self.last_params = None


ctx = Context()
