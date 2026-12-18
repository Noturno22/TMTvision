"""Testes da ponte de arquivos EA <-> API (PythonAI/api/bridge.py)."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

from api.bridge import Bridge


@pytest.fixture()
def bridge(tmp_path: Path) -> Bridge:
    return Bridge(files_dir=tmp_path, status_timeout_sec=5.0)


def _write_status(path: Path, payload: dict, *, age: float = 0.0, bom: bool = False) -> None:
    text = json.dumps(payload, separators=(",", ":"))
    data = ("\ufeff" + text).encode("utf-8") if bom else text.encode("utf-8")
    path.write_bytes(data)
    if age:
        stamp = time.time() - age
        os.utime(path, (stamp, stamp))


# ----------------------------------------------------------------------
# read_status
# ----------------------------------------------------------------------
def test_read_status_missing_file_returns_none(bridge: Bridge) -> None:
    assert bridge.read_status() is None


def test_read_status_parses_and_marks_online(bridge: Bridge) -> None:
    _write_status(bridge.status_path, {"heartbeat": "2026.12.12 10:00:00", "configRevision": 3})
    data = bridge.read_status()

    assert data is not None
    assert data["configRevision"] == 3
    assert data["_online"] is True
    assert data["_ageSec"] < 5.0


def test_read_status_marks_offline_when_stale(bridge: Bridge) -> None:
    _write_status(bridge.status_path, {"heartbeat": "x"}, age=30.0)
    data = bridge.read_status()

    assert data is not None
    assert data["_online"] is False
    assert data["_ageSec"] >= 30.0


def test_read_status_tolerates_utf8_bom(bridge: Bridge) -> None:
    _write_status(bridge.status_path, {"symbol": "XAUUSDc"}, bom=True)
    data = bridge.read_status()

    assert data is not None
    assert data["symbol"] == "XAUUSDc"


def test_read_status_invalid_json_returns_none(bridge: Bridge) -> None:
    bridge.status_path.write_text("{not json", encoding="utf-8")
    assert bridge.read_status() is None


def test_read_status_non_dict_returns_none(bridge: Bridge) -> None:
    bridge.status_path.write_text("[1,2,3]", encoding="utf-8")
    assert bridge.read_status() is None


# ----------------------------------------------------------------------
# write_control
# ----------------------------------------------------------------------
def test_write_control_uses_flat_prefixed_keys(bridge: Bridge) -> None:
    ack = bridge.write_control(
        command="apply",
        flags={"entriesEnabled": False, "managementEnabled": True},
        params={"riskPerTradePct": 1.5, "boomMinRR": 2.0},
    )

    raw = json.loads(bridge.control_path.read_text(encoding="utf-8"))
    assert raw["command"] == "apply"
    assert raw["flag_entriesEnabled"] is False
    assert raw["flag_managementEnabled"] is True
    assert raw["param_riskPerTradePct"] == 1.5
    assert raw["param_boomMinRR"] == 2.0
    # sem aninhamento — o parser do EA é flat
    assert "flags" not in raw and "params" not in raw
    assert raw["commandId"] == ack["commandId"]
    assert raw["revision"] == ack["revision"]


def test_write_control_skips_none_values(bridge: Bridge) -> None:
    bridge.write_control(flags={"entriesEnabled": None}, params={"boomMinRR": None})
    raw = json.loads(bridge.control_path.read_text(encoding="utf-8"))

    assert "flag_entriesEnabled" not in raw
    assert "param_boomMinRR" not in raw


def test_write_control_generates_unique_command_ids(bridge: Bridge) -> None:
    first = bridge.write_control(command="apply")
    second = bridge.write_control(command="apply")

    assert first["commandId"] != second["commandId"]
    assert second["revision"] == first["revision"] + 1
    # formato YYYYMMDD-HHMMSS-N
    assert len(first["commandId"].split("-")) == 3


def test_write_control_leaves_no_temp_file(bridge: Bridge) -> None:
    bridge.write_control(command="closeAll")
    leftovers = list(bridge.files_dir.glob("*.tmp"))
    assert leftovers == []
    assert bridge.control_path.is_file()


# ----------------------------------------------------------------------
# is_applied (ack)
# ----------------------------------------------------------------------
def test_is_applied_true_when_ea_echoes_command(bridge: Bridge) -> None:
    ack = bridge.write_control(command="apply")
    _write_status(bridge.status_path, {"lastCommandId": ack["commandId"]})

    assert bridge.is_applied(ack["commandId"]) is True


def test_is_applied_false_when_ids_differ(bridge: Bridge) -> None:
    ack = bridge.write_control(command="apply")
    _write_status(bridge.status_path, {"lastCommandId": "20260101-000000-99"})

    assert bridge.is_applied(ack["commandId"]) is False


def test_is_applied_false_without_status(bridge: Bridge) -> None:
    ack = bridge.write_control(command="apply")
    assert bridge.is_applied(ack["commandId"]) is False
