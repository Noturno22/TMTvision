"""Statistical validation of the CLOCK.md 45-minute hypothesis.

The 32 marks are, in WD-GANN terms, a *time-cycle hypothesis* — not acquired
truth (`William/boom-alinhamento-wdgann.md` section 6). This module measures
whether a real 45-minute periodicity exists in the data before the marks are
trusted as a dominant cycle.

Pure numpy/pandas, no I/O: the caller decides which dataset to scan.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

M5_MINUTES = 5
STRONG_RATIO = 3.0
WEAK_RATIO = 1.5
MIN_BARS = 16


@dataclass
class CycleReport:
    dominant_periods: list        # [(period_minutes, power), ...]
    hypothesis_energy_ratio: float
    verdict: str                  # "strong" | "weak" | "none"
    n_bars: int


def _closes(m5) -> np.ndarray:
    if isinstance(m5, pd.DataFrame):
        return m5["close"].to_numpy(dtype=float)
    return np.asarray(m5, dtype=float)


def detrend(values) -> np.ndarray:
    """Remove the best-fit linear trend (and therefore the DC level)."""
    values = np.asarray(values, dtype=float)
    n = len(values)
    if n < 2:
        return values - (values.mean() if n else 0.0)
    x = np.arange(n, dtype=float)
    coeffs = np.polyfit(x, values, 1)
    return values - np.polyval(coeffs, x)


def _power_spectrum(m5, step_minutes):
    values = detrend(_closes(m5))
    n = len(values)
    if n < MIN_BARS:
        return None, None, n
    freqs = np.fft.rfftfreq(n, d=step_minutes)   # cycles per minute
    power = np.abs(np.fft.rfft(values)) ** 2
    return freqs, power, n


def dominant_periods(m5, top=5, step_minutes=M5_MINUTES,
                     min_period_min=10.0, max_period_min=720.0) -> list:
    """Top spectral periods (in minutes) within [min, max]."""
    freqs, power, _ = _power_spectrum(m5, step_minutes)
    if freqs is None:
        return []
    periods = []
    for freq, pwr in zip(freqs, power):
        if freq <= 0.0:
            continue
        period = 1.0 / freq
        if min_period_min <= period <= max_period_min:
            periods.append((float(period), float(pwr)))
    periods.sort(key=lambda item: item[1], reverse=True)
    return periods[:top]


def hypothesis_energy_ratio(m5, target_min=45.0, step_minutes=M5_MINUTES,
                            harmonics=(1, 2, 3, 4)) -> float:
    """Energy at the target period (and harmonics) over the noise floor."""
    freqs, power, _ = _power_spectrum(m5, step_minutes)
    if freqs is None:
        return 0.0
    positive = power[freqs > 0.0]
    noise_floor = float(np.median(positive))
    if noise_floor <= 0.0:
        return 0.0

    signal = 0.0
    for h in harmonics:
        target_freq = 1.0 / (target_min * h)
        idx = int(np.argmin(np.abs(freqs - target_freq)))
        signal += float(power[idx])
    return signal / (noise_floor * len(harmonics))


def scan_cycles(m5, target_min=45.0, step_minutes=M5_MINUTES) -> CycleReport:
    """Full report: dominant periods + 45-min hypothesis verdict."""
    doms = dominant_periods(m5, step_minutes=step_minutes)
    ratio = hypothesis_energy_ratio(m5, target_min=target_min, step_minutes=step_minutes)
    if ratio >= STRONG_RATIO:
        verdict = "strong"
    elif ratio >= WEAK_RATIO:
        verdict = "weak"
    else:
        verdict = "none"
    return CycleReport(
        dominant_periods=doms,
        hypothesis_energy_ratio=ratio,
        verdict=verdict,
        n_bars=len(_closes(m5)),
    )
