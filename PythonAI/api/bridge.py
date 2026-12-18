"""File bridge with the Quan5 EA (MQL5/Files quan5_control/status.json).

Protocol (mirrors MQL5/Control/ControlChannel.mqh):
  - status.json  : written by the EA every ~1s, read here.
  - control.json : written here (flat JSON, flag_*/param_* keys),
                   read by the EA; every write carries a unique
                   commandId that the EA echoes back as lastCommandId.
"""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Any


class Bridge:
    def __init__(
        self,
        files_dir: Path,
        control_name: str = "quan5_control.json",
        status_name: str = "quan5_status.json",
        status_timeout_sec: float = 5.0,
    ) -> None:
        self.files_dir = Path(files_dir)
        self.control_path = self.files_dir / control_name
        self.status_path = self.files_dir / status_name
        self.status_timeout_sec = status_timeout_sec
        self._lock = threading.Lock()
        self._revision = 0
        self._last_good: dict[str, Any] | None = None
        self._last_mtime: float | None = None

    # ------------------------------------------------------------------
    # status (EA -> us)
    # ------------------------------------------------------------------
    def read_status(self) -> dict[str, Any] | None:
        """Parse the EA status file. Returns last good on transient read errors."""
        try:
            # utf-8-sig tolerates a BOM (PowerShell-written files)
            raw = self.status_path.read_text(encoding="utf-8-sig", errors="replace")
            data = json.loads(raw)
            mtime = self.status_path.stat().st_mtime
        except (OSError, json.JSONDecodeError):
            # transient: EA may be mid-write (truncate/rename) -> avoid UI flicker
            if self._last_good is not None:
                mtime = self._last_mtime
                try:
                    mtime = self.status_path.stat().st_mtime
                except OSError:
                    pass
                if mtime is not None:
                    age = max(0.0, time.time() - mtime)
                else:
                    # file momentarily missing during atomic replace: keep last age
                    last_age = float(self._last_good.get("_ageSec") or 0.0)
                    age = min(last_age, self.status_timeout_sec)
                cached = dict(self._last_good)
                cached["_ageSec"] = round(age, 2)
                cached["_online"] = age <= self.status_timeout_sec
                cached["_staleRead"] = True
                return cached
            return None
        if not isinstance(data, dict):
            return self._last_good
        age = max(0.0, time.time() - mtime)
        data["_ageSec"] = round(age, 2)
        data["_online"] = age <= self.status_timeout_sec
        self._last_good = dict(data)
        self._last_mtime = mtime
        return data

    # ------------------------------------------------------------------
    # control (us -> EA)
    # ------------------------------------------------------------------
    def write_control(
        self,
        command: str = "apply",
        flags: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Atomically write the control file; returns {commandId, revision}."""
        with self._lock:
            self._revision += 1
            command_id = f"{time.strftime('%Y%m%d-%H%M%S')}-{self._revision}"
            payload: dict[str, Any] = {
                "revision": self._revision,
                "commandId": command_id,
                "command": command,
            }
            for key, value in (flags or {}).items():
                if value is not None:
                    payload[f"flag_{key}"] = value
            for key, value in (params or {}).items():
                if value is not None:
                    payload[f"param_{key}"] = value

            self.files_dir.mkdir(parents=True, exist_ok=True)
            tmp = self.control_path.with_name(self.control_path.name + ".tmp")
            tmp.write_text(
                json.dumps(payload, separators=(",", ":")), encoding="utf-8"
            )
            os.replace(tmp, self.control_path)
            return {"commandId": command_id, "revision": self._revision}

    def is_applied(self, command_id: str) -> bool:
        """True when the EA echoed this commandId in its status file."""
        status = self.read_status()
        return bool(status) and status.get("lastCommandId") == command_id
