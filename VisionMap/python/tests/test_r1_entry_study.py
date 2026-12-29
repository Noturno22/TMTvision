"""Fase 1.4 — populacao real de entradas R1 (r1_entry_study).

Positivo: fixture com toques periodicos gera >= 1 linha com todas as colunas
causais (incl. geometria da proxima linha e desfecho first-touch 96).
Negativo: piso D50 corta tudo; fonte sem zonas nao gera linha.
"""
from __future__ import annotations

import csv
import json

import numpy as np
import pandas as pd
import pytest

from VisionMap.python import heur_gates
from VisionMap.python.backtest_compare import DEFAULT_WARMUP
from VisionMap.python.feature_builder import FEATURE_COLUMNS, FeatureBuilder
from VisionMap.python.heur_gates import DEFAULT_HEUR_GATES, build_gate_contexts
from VisionMap.python.market_data import atr as atr_series
from VisionMap.python.r1_entry_study import (
    CANDIDATE_COLUMNS,
    COLUMNS,
    _lines_ahead,
    _zlabel,
    candidate_rows,
    entry_rows,
    main as r1_main,
)
from VisionMap.python.tests.test_signal_r1 import (
    _Zone,
    _h1_rising,
    _m15_touch,
    _m5_series,
    _Source,
    _zonemap,
)
from VisionMap.python.zone_sources import build_source


def _key_rows(rows: list[dict]) -> list[tuple]:
    return sorted(
        (int(r["bar_index"]), str(r["zone_id"]), str(r["direcao"]),
         float(r["entry"]), float(r["sl"]), float(r["tp"]))
        for r in rows
    )


def _assert_parity(cands: list[dict], winners: list[dict]) -> None:
    chosen = [r for r in cands if r["rule_pick"] and r["eligible"]]
    assert _key_rows(chosen) == _key_rows(winners)
    if winners:
        a = pd.DataFrame(chosen)[COLUMNS].sort_values(
            ["bar_index", "zone_id"]).reset_index(drop=True)
        b = pd.DataFrame(winners)[COLUMNS].sort_values(
            ["bar_index", "zone_id"]).reset_index(drop=True)
        pd.testing.assert_frame_equal(a, b)


def _m15_two_sided(n: int = 980) -> pd.DataFrame:
    """Dojis de mecha larga em torno de 3605: tocam suporte E resistencia na
    mesma barra (o=c dentro de [lv_sup, lv_res], tol=0) → 2 lados na R1."""
    rng = np.random.default_rng(23)
    close = 3605.0 + rng.normal(0.0, 0.35, n)
    open_ = close + rng.normal(0.0, 0.25, n)
    high = np.maximum(open_, close) + rng.uniform(0.3, 0.8, n)
    low = np.minimum(open_, close) - rng.uniform(0.3, 0.8, n)
    for i in range(DEFAULT_WARMUP + 5, n - 1, 7):
        open_[i] = close[i] = 3605.0
        low[i] = 3603.4
        high[i] = 3606.6
    idx = pd.date_range("2026-01-01", periods=n, freq="15min")
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close,
         "volume": np.ones(n) * 1000.0},
        index=idx,
    )


def _two_sided_source():
    zones = [
        _Zone("HS", 3604.7, "horizontal"),
        _Zone("HR", 3605.3, "horizontal"),
        _Zone("HT", 3620.0, "horizontal"),
        _Zone("HB", 3590.0, "horizontal"),
    ]
    return _Source(zones)


def _source(tmp_path, m15):
    path = tmp_path / "zonemap_ref.json"
    path.write_text(json.dumps(_zonemap(len(m15))), encoding="utf-8")
    return build_source(str(path), m15)


def test_entry_rows_positivo_com_colunas_causais(tmp_path):
    """R1 pura (sem gates) sobre fixture de toques: linhas completas.

    Checa contrato das colunas + geometria causal (H0 na entrada/atrás,
    H1 = próxima horizontal à frente do long) + desfecho first-touch 96.
    """
    m15 = _m15_touch()
    source = _source(tmp_path, m15)
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, _h1_rising(m15))
    rows = entry_rows(m15, source, zonemap="ref", atr=atr, builder=builder,
                      gates=(), gate_ctxs=None, min_risk_usd=0.0)
    assert rows, "fixture sem sinal — teste fraco"
    for r in rows:
        assert list(r.keys()) == COLUMNS
        assert r["direcao"] == "buy"
        assert r["zonemap"] == "ref"
        assert r["outcome_96"] in {"target", "stop", "both_bar", "timeout"}
        assert r["next_horiz_id"] == "H1"
        assert "H1" in r["lines_ahead"]
        assert float(r["stp_linha_atr"]) > 0
        assert float(r["atr14"]) > 0
        assert float(r["dist_entry_atr"]) != 0.0


def test_entry_rows_gates_d36_filtram(tmp_path):
    """D36: com ma_cross ∧ ltf o conjunto e subconjunto da R1 pura."""
    m15 = _m15_touch()
    source = _source(tmp_path, m15)
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, _h1_rising(m15))
    ctxs = build_gate_contexts(m15, atr, DEFAULT_HEUR_GATES, builder=builder,
                               m5=_m5_series(m15, "sine"))
    gated = entry_rows(m15, source, zonemap="ref", atr=atr, builder=builder,
                       gates=DEFAULT_HEUR_GATES, gate_ctxs=ctxs,
                       min_risk_usd=0.0)
    assert gated, "fixture sem sinal pos-gates — teste fraco"
    pure = entry_rows(m15, source, zonemap="ref", atr=atr, builder=builder,
                      gates=(), gate_ctxs=None, min_risk_usd=0.0)
    assert len(gated) < len(pure)


def test_entry_rows_min_risk_corta_tudo(tmp_path):
    """D50: piso |entry-sl| > risco do fixture elimina as entradas."""
    m15 = _m15_touch()
    source = _source(tmp_path, m15)
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, _h1_rising(m15))
    rows = entry_rows(m15, source, zonemap="ref", atr=atr, builder=builder,
                      gates=(), gate_ctxs=None, min_risk_usd=1e9)
    assert rows == []


def test_entry_rows_fonte_sem_zonas():
    """Fonte sem zonas ativas nao gera nenhuma linha."""
    m15 = _m15_touch()
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, None)
    rows = entry_rows(m15, _Source([]), zonemap="vazio", atr=atr,
                      builder=builder, gates=(), gate_ctxs=None,
                      min_risk_usd=0.0)
    assert rows == []


def test_zlabel_remove_prefixo_zonemap():
    assert _zlabel("x/zonemap_ref.json") == "ref"
    assert _zlabel("x/zonemap_auto_20260515.json") == "auto_20260515"
    assert _zlabel("x/outro.json") == "outro"


def test_lines_ahead_so_a_frente_ordenado():
    class _Z:
        def __init__(self, zid, price, kind):
            self.id, self.kind, self._p = zid, kind, float(price)

        def price_at(self, i):
            return self._p

    zones = [_Z("A", 10.0, "horizontal"), _Z("B", 12.0, "diagonal"),
             _Z("C", 8.0, "horizontal")]
    long_s = _lines_ahead(zones, 0, entry=9.0, direction=+1, atr_i=1.0)
    assert long_s == ("horizontal:A:1.00000:10.00000|"
                      "diagonal:B:3.00000:12.00000")
    short_s = _lines_ahead(zones, 0, entry=9.0, direction=-1, atr_i=1.0)
    assert short_s == "horizontal:C:1.00000:8.00000"


def test_candidate_rows_colunas_e_flags(tmp_path):
    m15 = _m15_touch()
    source = _source(tmp_path, m15)
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, _h1_rising(m15))
    rows = candidate_rows(m15, source, zonemap="ref", atr=atr, builder=builder,
                          gates=(), gate_ctxs=None, min_risk_usd=0.0)
    assert rows, "fixture sem candidatos — teste fraco"
    v2_cols = {f"v2_{c}" for c in FEATURE_COLUMNS}
    for r in rows:
        assert list(r.keys()) == CANDIDATE_COLUMNS
        assert set(r.keys()) >= v2_cols
        assert r["eligible"] == (r["gates_ok"] and r["min_risk_ok"])
        assert bool(r["gates_ok"]) is True  # gates=()
        assert r["min_risk_ok"] is True     # min_risk_usd=0
        la = r["lines_ahead"]
        assert r["n_lines_ahead"] == (len(la.split("|")) if la else 0)
        v_h1 = float(r["v2_h1_bias"])
        assert np.isfinite(v_h1)
    by_bar: dict[int, int] = {}
    for r in rows:
        by_bar[int(r["bar_index"])] = by_bar.get(int(r["bar_index"]), 0) + int(
            r["rule_pick"])
    assert by_bar and all(v == 1 for v in by_bar.values())

    floored = candidate_rows(m15, source, zonemap="ref", atr=atr,
                             builder=builder, gates=(), gate_ctxs=None,
                             min_risk_usd=1e9)
    assert len(floored) == len(rows)
    assert all((not r["min_risk_ok"]) and (not r["eligible"]) for r in floored)
    assert [r["gates_ok"] for r in floored] == [r["gates_ok"] for r in rows]


def test_candidate_rows_v2_sem_h1_neutro(tmp_path):
    """Sem H1, FeatureBuilder._map_h1_bias devolve 0 (neutro) — nao NaN."""
    m15 = _m15_touch()
    source = _source(tmp_path, m15)
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, None)
    rows = candidate_rows(m15, source, zonemap="ref", atr=atr, builder=builder,
                          gates=(), gate_ctxs=None, min_risk_usd=0.0)
    assert rows
    assert all(int(r["v2_h1_bias"]) == 0 for r in rows)


def test_candidate_rows_paridade_com_entry_rows(tmp_path, monkeypatch):
    """Paridade rule_pick ∧ eligible ≡ entry_rows (D36, piso e gate assimétrico)."""
    m15 = _m15_touch()
    source = _source(tmp_path, m15)
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, _h1_rising(m15))
    ctxs = build_gate_contexts(m15, atr, DEFAULT_HEUR_GATES, builder=builder,
                               m5=_m5_series(m15, "sine"))
    pure = entry_rows(m15, source, zonemap="ref", atr=atr, builder=builder,
                      gates=(), gate_ctxs=None, min_risk_usd=0.0)
    risks = sorted(float(r["entry"]) - float(r["sl"]) for r in pure)
    mid_floor = risks[len(risks) // 2]

    monkeypatch.setitem(heur_gates.GATES, "test_sell_side",
                        lambda ctx, i, d, z, lv: d < 0)
    cases = [
        dict(gates=(), gate_ctxs=None, min_risk_usd=0.0),
        dict(gates=DEFAULT_HEUR_GATES, gate_ctxs=ctxs, min_risk_usd=0.0),
        dict(gates=DEFAULT_HEUR_GATES, gate_ctxs=ctxs,
             min_risk_usd=mid_floor),
        dict(gates=("test_sell_side",), gate_ctxs={"test_sell_side": None},
             min_risk_usd=0.0),
    ]
    for kw in cases:
        cands = candidate_rows(m15, source, zonemap="ref", atr=atr,
                               builder=builder, **kw)
        winners = entry_rows(m15, source, zonemap="ref", atr=atr,
                             builder=builder, **kw)
        _assert_parity(cands, winners)


def test_candidate_rows_dois_lados_e_rule_pick_pre_gates(monkeypatch):
    """Fixture 2 lados: contrafactual emitido, rule_pick below-first pre-gates
    e paridade quando buy reprova no gate e sell passa."""
    m15 = _m15_two_sided()
    source = _two_sided_source()
    atr = atr_series(m15, 14).to_numpy(float)
    builder = FeatureBuilder(m15, None)

    cands = candidate_rows(m15, source, zonemap="two", atr=atr,
                           builder=builder, gates=(), gate_ctxs=None,
                           min_risk_usd=0.0)
    by_bar: dict[int, list[dict]] = {}
    for r in cands:
        by_bar.setdefault(int(r["bar_index"]), []).append(r)
    contested = [g for g in by_bar.values() if len(g) == 2]
    assert len(contested) >= 5, "fixture sem barras contestadas — teste fraco"
    for g in by_bar.values():
        picks = [r for r in g if r["rule_pick"]]
        assert len(picks) == 1
        sides = {r["direcao"] for r in g}
        if "buy" in sides:
            assert picks[0]["direcao"] == "buy"
        else:
            assert picks[0]["direcao"] == "sell"

    # gate só aceita sell: lado da regra (buy nas contestadas) reprova,
    # contrafactual sell passa; nem por isso a regra troca de lado
    monkeypatch.setitem(heur_gates.GATES, "test_only_sell",
                        lambda ctx, i, d, z, lv: d < 0)
    kw = dict(gates=("test_only_sell",),
              gate_ctxs={"test_only_sell": None}, min_risk_usd=0.0)
    gcands = candidate_rows(m15, source, zonemap="two", atr=atr,
                            builder=builder, **kw)
    gwin = entry_rows(m15, source, zonemap="two", atr=atr, builder=builder,
                      **kw)
    _assert_parity(gcands, gwin)

    g_by_bar: dict[int, list[dict]] = {}
    for r in gcands:
        g_by_bar.setdefault(int(r["bar_index"]), []).append(r)
    checked_contested = 0
    for i, g in g_by_bar.items():
        if len(g) != 2:
            continue
        buy = next(r for r in g if r["direcao"] == "buy")
        sell = next(r for r in g if r["direcao"] == "sell")
        assert buy["rule_pick"] and not buy["gates_ok"] and not buy["eligible"]
        assert not sell["rule_pick"] and sell["gates_ok"] and sell["eligible"]
        checked_contested += 1
    assert checked_contested >= 5
    assert all(r["direcao"] == "sell" for r in gwin)


def test_cli_candidates_colunas_e_nome_default(tmp_path, monkeypatch):
    """CLI --candidates: grava CANDIDATE_COLUMNS e renomeia out default."""
    m15 = _m15_touch()
    m15_path = tmp_path / "m15.csv"
    m15_out = m15.copy()
    m15_out["time"] = m15.index.strftime("%Y-%m-%d %H:%M:%S")
    m15_out = m15_out[["time", "open", "high", "low", "close", "volume"]]
    m15_out.to_csv(m15_path, index=False)
    zm_path = tmp_path / "zonemap_ref.json"
    zm_path.write_text(json.dumps(_zonemap(len(m15))), encoding="utf-8")
    out_arg = tmp_path / "r1_entries.csv"

    r1_main([
        "--m15", str(m15_path), "--m5", str(m15_path),
        "--zonemaps", str(zm_path), "--heur-gate", "",
        "--min-risk-usd", "0", "--candidates", "--out", str(out_arg),
    ])
    out_csv = tmp_path / "r1_candidates.csv"
    assert out_csv.exists() and not out_arg.exists()
    with out_csv.open(encoding="utf-8", newline="") as f:
        rdr = csv.reader(f)
        header = next(rdr)
        body = list(rdr)
    assert header == CANDIDATE_COLUMNS
    assert body, "CSV de candidatos vazio"
