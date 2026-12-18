"""Testes do schema do modo off por horário (FlagsModel/ParamsModel)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from api.bridge import Bridge
from api.schemas import FlagsModel, ParamsModel


def test_flags_accepts_off_schedule_enabled() -> None:
    flags = FlagsModel(offScheduleEnabled=False)
    assert flags.offScheduleEnabled is False


def test_params_accepts_off_window_bounds() -> None:
    params = ParamsModel(offStartMin=1320, offEndMin=360)
    assert params.offStartMin == 1320
    assert params.offEndMin == 360


@pytest.mark.parametrize("bad", [-1, 1441])
def test_params_rejects_off_minutes_out_of_range(bad: int) -> None:
    with pytest.raises(ValidationError):
        ParamsModel(offStartMin=bad)


def test_off_fields_roundtrip_as_flat_control_keys(tmp_path: Path) -> None:
    bridge = Bridge(files_dir=tmp_path, status_timeout_sec=5.0)
    flags = FlagsModel(offScheduleEnabled=True).model_dump(exclude_none=True)
    params = ParamsModel(offStartMin=1320, offEndMin=360).model_dump(exclude_none=True)
    bridge.write_control(command="apply", flags=flags, params=params)

    raw = json.loads(bridge.control_path.read_text(encoding="utf-8"))
    assert raw["flag_offScheduleEnabled"] is True
    assert raw["param_offStartMin"] == 1320
    assert raw["param_offEndMin"] == 360
