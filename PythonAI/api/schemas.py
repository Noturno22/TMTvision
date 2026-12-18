"""Pydantic schemas for the dashboard API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class FlagsModel(BaseModel):
    """Runtime flag overrides (None = keep current)."""

    entriesEnabled: bool | None = None
    hftEnabled: bool | None = None
    confluenceEnabled: bool | None = None
    structureGateEnabled: bool | None = None
    strictObGate: bool | None = None
    strictMaTouchGate: bool | None = None
    strictMaCrossGate: bool | None = None
    strictM1HhGate: bool | None = None
    managementEnabled: bool | None = None
    offScheduleEnabled: bool | None = None
    maCrossEnabled: bool | None = None
    maCrossAsConfluence: bool | None = None
    runBoom: bool | None = None
    runMaCross: bool | None = None
    runMeanRev: bool | None = None
    runHft: bool | None = None
    runAurum: bool | None = None
    runPullback: bool | None = None
    runGann: bool | None = None
    runVisionMap: bool | None = None
    confBoom: bool | None = None
    confMaCross: bool | None = None
    confMeanRev: bool | None = None
    confHft: bool | None = None
    confAurum: bool | None = None
    confPullback: bool | None = None
    confGann: bool | None = None
    confVisionMap: bool | None = None
    comboMode: int | None = Field(None, ge=0, le=3)
    comboMin: int | None = Field(None, ge=1, le=6)
    paperMode: bool | None = None
    aiPaused: bool | None = None
    aiEnabled: bool | None = None


class ParamsModel(BaseModel):
    """Runtime parameter overrides (None = keep current)."""

    # risk
    riskPerTradePct: float | None = Field(None, gt=0, le=100)
    maxDailyDrawdownPct: float | None = Field(None, gt=0, le=100)
    maxWeeklyDrawdownPct: float | None = Field(None, gt=0, le=100)
    maxConsecLosses: int | None = Field(None, ge=1, le=50)
    cooldownMinutes: int | None = Field(None, ge=0, le=1440)
    stopEquityPct: float | None = Field(None, gt=0, lt=100)
    maxRiskPerLegPct: float | None = Field(None, gt=0, le=15)
    marginBuffer: float | None = Field(None, ge=1, le=100)
    # boom
    boomMinRR: float | None = Field(None, ge=1, le=20)
    boomWindowMin: int | None = Field(None, ge=2, le=240)
    boomWindowMax: int | None = Field(None, ge=2, le=240)
    boomHoldbackMin: int | None = Field(None, ge=0, le=240)
    boomMinSlAtrMult: float | None = Field(None, ge=0, le=10)
    boomSweepMinutes: int | None = Field(None, ge=1, le=240)
    boomVolExpansionMult: float | None = Field(None, ge=1, le=10)
    boomMinConfluence: int | None = Field(None, ge=1, le=4)
    # strict confirmation
    maTouchP1: int | None = Field(None, ge=2, le=1000)
    maTouchP2: int | None = Field(None, ge=2, le=5000)
    maTouchBars: int | None = Field(None, ge=1, le=50)
    m1HhBars: int | None = Field(None, ge=2, le=50)
    # off por horário (minutos desde a meia-noite, horário do servidor)
    offStartMin: int | None = Field(None, ge=0, le=1440)
    offEndMin: int | None = Field(None, ge=0, le=1440)
    # structure
    structMinTouches: int | None = Field(None, ge=1, le=20)
    structRangeAtrMult: float | None = Field(None, gt=0, le=20)
    structBreakoutAtrMult: float | None = Field(None, gt=0, le=10)
    structBreakoutBars: int | None = Field(None, ge=1, le=50)
    # trade management
    beTriggerATR: float | None = Field(None, gt=0, le=10)
    trailingATR: float | None = Field(None, gt=0, le=20)
    trailMinStepATR: float | None = Field(None, ge=0, le=10)
    partialCloseRatio: float | None = Field(None, gt=0, lt=1)


class ControlRequest(BaseModel):
    command: Literal["apply", "closeAll", "resetBlock", "pauseAI", "resumeAI"] = "apply"
    flags: FlagsModel | None = None
    params: ParamsModel | None = None


class ControlAck(BaseModel):
    commandId: str
    revision: int
    applied: bool
    command: str
