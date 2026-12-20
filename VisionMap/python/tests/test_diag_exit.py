"""Testes de diag_exit (tabela de saída condicionada da R1, D37)."""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
for _p in (_ROOT, _ROOT / "PythonAI"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import pytest

from VisionMap.python.diag_exit import (
    EXIT_TABLE,
    MIN_N,
    VARIANT_SPEC,
    band_of,
    exit_for,
)


def test_sell_low_p50_values():
    spec = exit_for("sell", 0, "p50")
    assert spec is not None
    assert spec.target_atr == pytest.approx(4.0397)
    assert spec.stop_atr == pytest.approx(1.2675)
    assert spec.n == 222
    assert spec.rr == pytest.approx(4.0397 / 1.2675)


def test_variants_pick_different_quantiles():
    a = exit_for("buy", 1, "p50")
    b = exit_for("buy", 1, "tgt75")
    c = exit_for("buy", 1, "p75")
    assert a is not None and b is not None and c is not None
    assert a.target_atr < b.target_atr                    # tgt75 > p50
    assert b.stop_atr == a.stop_atr < c.stop_atr          # stop igual p50


def test_band_mapping_and_high_excluded():
    assert band_of(0) == "low" and band_of(1) == "low"
    assert band_of(2) == "mid"
    assert band_of(3) is None and band_of(4) is None
    assert exit_for("sell", 3, "p50") is None   # high: n=7 < MIN_N
    assert exit_for("buy", 4, "p75") is None


def test_unknown_direction_and_variant():
    assert exit_for("none", 1, "p50") is None
    assert exit_for("", 1, "p50") is None
    with pytest.raises(ValueError):
        exit_for("buy", 1, "p90")


def test_table_cells_respect_min_n_and_positive_quantiles():
    assert len(EXIT_TABLE) == 4
    for (direcao, band), row in EXIT_TABLE.items():
        assert row["n"] >= MIN_N, (direcao, band)
        for col in ("mfe_p50", "mfe_p75", "mae_p50", "mae_p75"):
            assert row[col] > 0, (direcao, band, col)
        # alvo p75 >= p50 e stop p75 >= p50 (consistência de quantis)
        assert row["mfe_p75"] >= row["mfe_p50"]
        assert row["mae_p75"] >= row["mae_p50"]
    assert set(VARIANT_SPEC) == {"p50", "tgt75", "p75"}
