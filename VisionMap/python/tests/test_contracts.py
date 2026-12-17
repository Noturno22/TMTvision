"""Testes dos exemplos canônicos de data-contracts.md."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from VisionMap.python.schemas import ScoreEvent, ScoreRequest, ScoreResponse, ZoneMap

DOC = Path(__file__).resolve().parents[2] / "architecture" / "data-contracts.md"


def _json_blocks() -> list[dict]:
    text = DOC.read_text(encoding="utf-8")
    return [json.loads(block) for block in re.findall(r"```json\n(.*?)\n```", text, re.S)]


def test_score_request_example_contract():
    example = next(
        block for block in _json_blocks()
        if block.get("$schema") == "visionmap.score_request.v1"
    )
    request = ScoreRequest.model_validate(example)
    assert request.model_dump(by_alias=True)["$schema"] == "visionmap.score_request.v1"
    assert request.symbol == "XAUUSD"


def test_score_response_example_contract_is_binary_v2():
    example = next(
        block for block in _json_blocks()
        if block.get("$schema") == "visionmap.score_response.v2"
    )
    response = ScoreResponse.model_validate(example)
    assert response.decisions[0].p_break is None
    assert response.decisions[0].pred in {"REJECT", "NONE"}
    assert response.global_decision.approve is True


def test_unknown_response_version_is_rejected():
    example = next(
        block for block in _json_blocks()
        if block.get("$schema") == "visionmap.score_response.v2"
    )
    example = dict(example)
    example["$schema"] = "visionmap.score_response.v3"
    with pytest.raises(ValidationError):
        ScoreResponse.model_validate(example)


def test_zone_kind_requires_price_fields():
    example = next(
        block for block in _json_blocks()
        if block.get("$schema") == "visionmap.score_request.v1"
    )
    example = dict(example)
    example["zones"] = [{"id": "H12", "kind": "horizontal"}]
    with pytest.raises(ValidationError):
        ScoreRequest.model_validate(example)


def test_zone_map_example_contract():
    example = next(
        block for block in _json_blocks()
        if block.get("$schema") == "visionmap.zonemap.v1"
    )
    zm = ZoneMap.model_validate(example)
    assert zm.chart_center["pixel_x"] == pytest.approx(520.0)
    assert zm.chart_center["left"] == "passado"
    assert zm.chart_center["right"] == "futuro"
    assert zm.chart_center["vertical"] == "V8"


def test_zonemap_ref_json_contract():
    ref = Path(__file__).resolve().parents[1] / "zones" / "zonemap_ref.json"
    zm = ZoneMap.model_validate(json.loads(ref.read_text(encoding="utf-8")))
    cc = zm.chart_center
    assert zm.roi["x0"] <= cc["pixel_x"] <= zm.roi["x1"]
    assert cc["left"] == "passado"
    assert cc["right"] == "futuro"
    if cc["vertical"] is not None:
        assert any(v["id"] == cc["vertical"] for v in zm.verticals)
        assert cc["pixel_x"] == pytest.approx(
            next(v["pixel_x"] for v in zm.verticals
                 if v["id"] == cc["vertical"]))


def test_score_event_contract():
    event = ScoreEvent.model_validate({
        "ts": "2026-12-16T12:00:05Z",
        "symbol": "XAUUSD",
        "bar_time": "2026-12-16T12:00:00Z",
        "zone_id": "H12",
        "zone_kind": "horizontal",
        "zone_price": 3641.01,
        "model_version": "2",
        "features_hash": "abc123",
        "p_reject": 0.71,
        "p_none": 0.29,
        "p_break": None,
        "action": "REJECT",
        "score_setup": 0.71,
        "approve": True,
        "latency_ms": 12.0,
        "fail_mode": "block",
    })
    assert event.outcome is None
    assert event.correct is None
