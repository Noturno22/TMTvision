"""Fase 2 — exit_study: regras do experimento de saida (positivo/negativo).

Cobre: SL-primeiro no walk (espelho do simulate), `_beyond` (1a linha alem
de MIN_RR*risk), guarda do candidato `min`, parse do `lines_ahead` e o
emissao de combinacoes por entrada (baseline + 4x3 viaveis).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from VisionMap.python.exit_study import (
    _beyond,
    _parse_lines,
    _t_min,
    _walk,
    row_trades,
)


def _walk_arrays():
    n = 10
    closes = np.full(n, 101.0)
    closes[:3] = 100.0
    highs = np.full(n, 101.0)
    highs[3] = 102.5          # atinge 102; nao 103/104
    highs[4] = 103.5          # atinge 103
    highs[5] = 104.5          # atinge 104
    lows = np.full(n, 100.5)  # nunca <= 99
    return highs, lows, closes


def test_walk_target_antes_do_stop():
    highs, lows, closes = _walk_arrays()
    reason, px, bars, cens = _walk(highs, lows, closes, 2, +1, 102.0, 99.0)
    assert (reason, bars, cens) == ("target", 1, False)
    assert px == 102.0
    reason, px, bars, _ = _walk(highs, lows, closes, 2, +1, 104.0, 99.0)
    assert (reason, bars) == ("target", 3)


def test_walk_sl_primeiro_no_empate_intra_barra():
    """SL antes de TP no MESMO intervalo (simulate: hit_sl -> continue)."""
    highs, lows, closes = _walk_arrays()
    lows = lows.copy()
    lows[4] = 98.5            # stop 99 tocado na barra 4; tp 104 so na 5
    reason, px, bars, _ = _walk(highs, lows, closes, 2, +1, 104.0, 99.0)
    assert (reason, bars) == ("stop", 2)
    assert px == 99.0
    # alvo mais perto (102) e atingido ANTES do stop: barra 3 < barra 4
    reason, _, bars, _ = _walk(highs, lows, closes, 2, +1, 102.0, 99.0)
    assert (reason, bars) == ("target", 1)


def test_walk_timeout_e_censoring():
    highs, lows, closes = _walk_arrays()
    reason, px, bars, cens = _walk(highs, lows, closes, 2, +1, 500.0, 99.0)
    assert reason == "timeout"
    assert bars == 7                      # i+96 truncado no fim dos dados
    assert cens is True
    # serie comprida o bastante nao e censored
    long_n = 200
    highs2 = np.full(long_n, 101.0)
    lows2 = np.full(long_n, 100.5)
    closes2 = np.full(long_n, 101.0)
    _, _, _, cens2 = _walk(highs2, lows2, closes2, 2, +1, 500.0, 99.0)
    assert cens2 is False


def test_beyond_qualquer_kind_e_filtrado():
    lines = [("horizontal", 104.0), ("diagonal", 103.0), ("horizontal", 99.0)]
    # long em 100, need 1.5: 99 fica atras; 103 = diag mais perto
    assert _beyond(lines, 100.0, +1, 1.5) == 103.0
    assert _beyond(lines, 100.0, +1, 1.5, kinds=("diagonal",)) == 103.0
    assert _beyond(lines, 100.0, +1, 5.0, kinds=("diagonal",)) is None
    assert _beyond(lines, 100.0, +1, 4.0) == 104.0   # 4 ATR exato passa
    assert _beyond(lines, 100.0, +1, 4.5) is None    # 104 fica short de 4.5
    # short: linha mais baixa a frente
    assert _beyond([("diagonal", 97.0), ("horizontal", 95.0)],
                   100.0, -1, 1.5) == 97.0
    assert _beyond([], 100.0, +1, 1.5) is None


def test_t_min_guarda_min_rr():
    # perto passa a guarda -> perto
    assert _t_min(104.0, 102.0, 100.0, +1, 1.5) == 102.0
    # perto falha (2.0 < need 3.0) -> cai para diag (ja alem de need)
    assert _t_min(104.0, 102.0, 100.0, +1, 3.0) == 104.0
    # nenhum passa -> None
    assert _t_min(101.0, 102.0, 100.0, +1, 3.0) is None
    # so p50 presente e passando
    assert _t_min(None, 105.0, 100.0, +1, 1.5) == 105.0
    # sem candidatos
    assert _t_min(None, None, 100.0, +1, 1.5) is None


def test_parse_lines_aceita_e_rejeita():
    s = "horizontal:H1:4.00000:104.00000|diagonal:D1:3.00000:103.00000"
    assert _parse_lines(s) == [("horizontal", 104.0), ("diagonal", 103.0)]
    assert _parse_lines("") == []
    assert _parse_lines(None) == []
    assert _parse_lines("lixo|a:b:c") == []


def _row() -> pd.Series:
    return pd.Series({
        "bar_index": 2, "timestamp": "2026-01-01 00:30:00",
        "zonemap": "ref", "zone_id": "H0", "zone_kind": "horizontal",
        "direcao": "buy", "conf_score": 1, "angle_deg": np.nan,
        "lines_ahead": ("horizontal:H1:4.00000:104.00000|"
                        "diagonal:D1:3.00000:103.00000"),
        "tgt_p50_atr": 2.0, "stp_linha_atr": 1.0, "stp_p50_atr": 0.8,
        "stp_min_atr": 0.8, "entry": 100.0, "tp": 104.0, "atr14": 1.0,
    })


def test_row_trades_emite_baseline_e_13_combos():
    highs, lows, closes = _walk_arrays()
    rows = row_trades(_row(), highs, lows, closes, spread=0.20)
    # baseline (hmin) + 3 stops x 4 alvos = 13
    assert len(rows) == 13
    base = [r for r in rows if r["target"] == "hmin"]
    assert len(base) == 1
    assert len({(r["stop"], r["target"]) for r in rows}) == 13
    assert base[0]["reason"] == "target" and base[0]["bars"] == 3
    # stop linha / alvo min: t_min = p50 (102, passa guarda 1.5)
    m = next(r for r in rows if r["stop"] == "linha"
             and r["target"] == "min")
    assert m["reason"] == "target" and m["bars"] == 1
    # netR do alvo p50/stop linha: (102-100)/1 - 0.20/1
    assert abs(m["r_net"] - 1.80) < 1e-9


def test_row_trades_sem_p50_e_sem_linha_viavel():
    """conf=3 sem spec p50 + sem linhas alem da guarda -> so baseline/diag."""
    row = _row()
    row["tgt_p50_atr"] = np.nan
    row["lines_ahead"] = "diagonal:D1:1.00000:101.00000"  # need 1.5 falha
    highs, lows, closes = _walk_arrays()
    rows = row_trades(row, highs, lows, closes, spread=0.0)
    names = {(r["stop"], r["target"]) for r in rows}
    assert ("linha", "hmin") in names
    # p50 ausente em todos os stops; linha/diag alem da guarda falham
    assert not any(t == "p50" for _s, t in names)
    assert not any(t in ("linha", "diag", "min") for _s, t in names)
