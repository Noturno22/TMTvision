import numpy as np
import pandas as pd

from strategies.boom.cycle_scan import (
    CycleReport,
    detrend,
    dominant_periods,
    hypothesis_energy_ratio,
    scan_cycles,
)


def _m5_series(period_min=None, n=2000, noise=0.02, seed=7):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2024-01-01", periods=n, freq="5min")
    t = np.arange(n) * 5.0
    base = np.zeros(n)
    if period_min is not None:
        base = np.sin(2.0 * np.pi * t / period_min)
    close = 2000.0 + base + noise * rng.standard_normal(n)
    return pd.DataFrame({"close": close}, index=idx)


def test_detrend_removes_linear_component():
    values = np.linspace(0.0, 100.0, 50)
    flat = detrend(values)
    assert abs(float(flat.mean())) < 1e-9
    assert abs(float(flat.max())) < 1e-9


def test_dominant_periods_finds_45min_cycle():
    report = dominant_periods(_m5_series(period_min=45), top=5)
    assert report, "expected at least one dominant period"
    steps = [p for p, _ in report]
    assert any(abs(p - 45.0) <= 0.5 for p in steps)


def test_hypothesis_ratio_high_for_45min_cycle():
    ratio = hypothesis_energy_ratio(_m5_series(period_min=45))
    assert ratio > 10.0


def test_hypothesis_ratio_low_for_noise():
    ratio = hypothesis_energy_ratio(_m5_series(period_min=None, noise=1.0))
    assert ratio < 3.0


def test_scan_cycles_strong_on_synthetic_cycle():
    report = scan_cycles(_m5_series(period_min=45))
    assert isinstance(report, CycleReport)
    assert report.verdict == "strong"
    assert report.n_bars == 2000


def test_scan_cycles_not_strong_on_noise():
    report = scan_cycles(_m5_series(period_min=None, noise=1.0))
    assert report.verdict in ("none", "weak")


def test_scan_cycles_short_series_is_none():
    idx = pd.date_range("2024-01-01", periods=5, freq="5min")
    report = scan_cycles(pd.DataFrame({"close": np.arange(5.0)}, index=idx))
    assert report.verdict == "none"
    assert report.dominant_periods == []
