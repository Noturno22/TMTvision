"""Wyckoff gates (VisionMap) - fase de mercado como gate causal.

Usa `wyckoff.precompute_phases` (port do StructureContext MQL5/PythonAI).
Gate fail-closed: sem M5/fase conhecida nao bloqueia por acumulacao, mas o
contexto reporta UNKNOWN. `wyckoff_accum` bloqueia ACCUMULATION; usar junto com
`wyckoff_dist` para bloquear DISTRIBUTION tambem.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from VisionMap.python.wyckoff import (
    RANGE_ATR_MULT,
    SLOPE_FLAT_ATR_MULT,
    TOUCH_TOL_ATR_MULT,
    WyckoffPhase,
    precompute_phases,
)


class WyckoffPhaseCtx:
    """Contexto pre-computado: fase Wyckoff por barra M15."""

    def __init__(self, m15: pd.DataFrame, m5: pd.DataFrame | None, *,
                 min_touches: int = 2,
                 range_atr_mult: float = RANGE_ATR_MULT,
                 flat_atr_mult: float = SLOPE_FLAT_ATR_MULT,
                 tol_atr_mult: float = TOUCH_TOL_ATR_MULT):
        # thresholds do detector expostos p/ calibracao via sweep (D45-style)
        self.phases = precompute_phases(m15, m5,
                                        min_touches=min_touches,
                                        range_atr_mult=range_atr_mult,
                                        flat_atr_mult=flat_atr_mult,
                                        tol_atr_mult=tol_atr_mult)
        self.n = len(self.phases)

    def phase_at(self, i: int) -> str:
        if 0 <= i < self.n:
            return str(self.phases[i])
        return WyckoffPhase.UNKNOWN.value

    def is_accumulation(self, i: int) -> bool:
        return self.phase_at(i) == WyckoffPhase.ACCUMULATION.value

    def is_distribution(self, i: int) -> bool:
        return self.phase_at(i) == WyckoffPhase.DISTRIBUTION.value


def _gate_wyckoff_not_accum(ctx: WyckoffPhaseCtx, i: int, direction: int,
                            zone, level) -> bool:
    # Bloqueia operar DENTRO de acumulacao (regime de range/churn).
    return not ctx.is_accumulation(i)


def _gate_wyckoff_not_dist(ctx: WyckoffPhaseCtx, i: int, direction: int,
                           zone, level) -> bool:
    return not ctx.is_distribution(i)


def _gate_wyckoff_range(ctx: WyckoffPhaseCtx, i: int, direction: int,
                        zone, level) -> bool:
    # Bloqueia acumulacao E distribuicao (zona de range Wyckoff).
    ph = ctx.phase_at(i)
    return ph not in (WyckoffPhase.ACCUMULATION.value,
                      WyckoffPhase.DISTRIBUTION.value)


WYCKOFF_GATES = {
    "wyckoff_accum": _gate_wyckoff_not_accum,   # bloqueia ACCUMULATION
    "wyckoff_dist": _gate_wyckoff_not_dist,      # bloqueia DISTRIBUTION
    "wyckoff_range": _gate_wyckoff_range,        # bloqueia ACCUM/DIST
}
