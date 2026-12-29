"""Fase 4 — testes de `diag_exit` condicional (`EXIT_COND_TABLE` / L0-L3 / backoff)."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from VisionMap.python import diag_exit
from VisionMap.python.diag_exit import (
    COND_K_PRIOR,
    COND_VARIANTS,
    MIN_N,
    VALID_EXIT_VARIANTS,
    VARIANT_SPEC,
    build_cond_table,
    cond_band_of,
    cond_exit_for,
    exit_for,
    format_cond_table_literal,
    kind_alvo_of,
    parse_lines_ahead,
    angle_band_of,
)
from VisionMap.python.exit_study import _angle_band


def _lbl_rows(n: int, *, mfe=2.0, mae=1.0, direcao="buy", conf_score=1,
              angle_deg=20.0, kind_alvo="horizontal", censored=False) -> list[dict]:
    return [
        {"direcao": direcao, "conf_score": conf_score, "angle_deg": angle_deg,
         "kind_alvo": kind_alvo, "mfe_pre_stop_atr": mfe, "mae_pre_tgt_atr": mae,
         "censored": censored}
        for _ in range(n)
    ]


# ---------------------------------------------------------------------------
# Bandas e parse
# ---------------------------------------------------------------------------
def test_cond_band_of_fronteiras():
    assert cond_band_of(0) == "low"
    assert cond_band_of(1) == "low"
    assert cond_band_of(2) == "mid"
    assert cond_band_of(3) == "high"
    assert cond_band_of(6) == "high"
    assert cond_band_of(None) is None
    assert cond_band_of(float("nan")) is None
    assert cond_band_of("abc") is None


def test_angle_band_of_fronteiras_e_n_a():
    assert angle_band_of(0) == "<30"
    assert angle_band_of(29.999) == "<30"
    assert angle_band_of(30) == "30-45"
    assert angle_band_of(44.999) == "30-45"
    assert angle_band_of(45) == "45+"
    assert angle_band_of(-29.999) == "<30"
    assert angle_band_of(-30) == "30-45"
    assert angle_band_of(-45) == "45+"
    assert angle_band_of(None) == "n/a"
    assert angle_band_of(float("nan")) == "n/a"
    assert angle_band_of("") == "n/a"
    assert angle_band_of("abc") == "n/a"
    for v in (0, 29.9, 30, 44.9, 45, -31.2, None, float("nan")):
        assert angle_band_of(v) == _angle_band(v)


def test_parse_lines_ahead():
    s = "horizontal:H19:0.65:3537.15800|diagonal:D2:2.1:3550.5"
    assert parse_lines_ahead(s) == [("horizontal", 3537.158), ("diagonal", 3550.5)]
    assert parse_lines_ahead(None) == []
    assert parse_lines_ahead("") == []
    assert parse_lines_ahead("nan") == []
    assert parse_lines_ahead("lixo|sem:3|horizontal:H1:abc:bad|diagonal:D:1:10") == [
        ("diagonal", 10.0)]


# ---------------------------------------------------------------------------
# kind_alvo_of
# ---------------------------------------------------------------------------
def test_kind_alvo_of_independente_da_ordem_buy_sell():
    buy_lines = [("diagonal", 118.0), ("horizontal", 110.0), ("diagonal", 112.0),
                 ("horizontal", 108.0)]
    # entry 100, risk 2 -> need 3.0 => pz >= 103; mais proximo e 110
    expected = "horizontal"
    for perm in (buy_lines, list(reversed(buy_lines)), [buy_lines[i] for i in (2, 0, 3, 1)]):
        assert kind_alvo_of(perm, 100.0, 1, 2.0, min_rr=1.5) == expected

    sell_lines = [("diagonal", 90.0), ("horizontal", 92.0), ("horizontal", 95.0)]
    # entry 100, risk 2 -> need 3.0 => pz <= 97; mais proximo (maior pz) e 95
    assert kind_alvo_of(sell_lines, 100.0, -1, 2.0, min_rr=1.5) == "horizontal"
    assert kind_alvo_of(list(reversed(sell_lines)), 100.0, -1, 2.0, min_rr=1.5) == "horizontal"


def test_kind_alvo_of_fronteira_min_rr_e_sem_linha():
    # exatamente 1.5*risk entra
    assert kind_alvo_of([("diagonal", 103.0)], 100.0, 1, 2.0, min_rr=1.5) == "diagonal"
    assert kind_alvo_of([("diagonal", 102.9999)], 100.0, 1, 2.0, min_rr=1.5) == "sem_linha"
    assert kind_alvo_of([("diagonal", 97.0)], 100.0, -1, 2.0, min_rr=1.5) == "diagonal"
    assert kind_alvo_of([("diagonal", 97.0001)], 100.0, -1, 2.0, min_rr=1.5) == "sem_linha"
    assert kind_alvo_of([], 100.0, 1, 2.0) == "sem_linha"
    assert kind_alvo_of([("horizontal", 110.0)], 100.0, 0, 2.0) == "sem_linha"
    assert kind_alvo_of([("horizontal", 110.0)], 100.0, 1, 0.0) == "sem_linha"
    assert kind_alvo_of([("horizontal", 110.0)], 100.0, 1, float("nan")) == "sem_linha"


# ---------------------------------------------------------------------------
# build_cond_table: MIN_N, raiz, shrinkage float64, backoff, chaves
# ---------------------------------------------------------------------------
def test_build_cond_table_raiz_e_min_n_em_todo_nivel():
    assert build_cond_table(pd.DataFrame(_lbl_rows(29)), min_n=30) == {}
    # raiz com 30 (3 grupos L1 de 10 < min_n): so L0 entra na tabela
    t30 = build_cond_table(pd.DataFrame(
        _lbl_rows(10, conf_score=1) + _lbl_rows(10, conf_score=2)
        + _lbl_rows(10, conf_score=3)), min_n=30)
    assert set(t30.keys()) == {()}
    assert t30[()]["n"] == 30

    # 40 no L1 ('buy', 'low'), divididos em dois L2/L3 de 20 -> L1 entra, L2/L3 nao
    rows = _lbl_rows(20, conf_score=1, angle_deg=20, kind_alvo="horizontal") + _lbl_rows(
        20, conf_score=1, angle_deg=50, kind_alvo="diagonal")
    t = build_cond_table(pd.DataFrame(rows), min_n=30)
    assert "n" in t[()]
    assert ("buy", "low") in t and t[("buy", "low")]["n"] == 40
    assert ("buy", "low", "<30") not in t
    assert ("buy", "low", "45+") not in t
    assert ("buy", "low", "45+", "diagonal") not in t
    for k in t:
        assert len(k) in (0, 2, 3, 4)


def test_build_cond_table_shrinkage_usa_pai_float64_nao_arredondado():
    # mediana da raiz com mais de 4 casas (nao redonda): 0.12345678
    vals_root = [0.12345678] * 40
    # L1 ('buy','low') com n=30 mfe 0.5, k_prior=1000 -> diferenca visivel entre
    # usar pai nao arredondado (0.12345678) e arredondado (0.1235)
    rows = _lbl_rows(40, mfe=0.12345678, mae=0.22345678, conf_score=5)
    rows += _lbl_rows(30, mfe=0.5, mae=0.4, conf_score=1)
    t = build_cond_table(pd.DataFrame(rows), min_n=30, k_prior=1000.0)
    root_pub = t[()]["mfe_p50"]
    assert root_pub == 0.1235

    n = 30
    q = 0.5
    esperado_mfe = round((n * q + 1000.0 * 0.12345678) / (n + 1000.0), 4)
    com_pai_arred = round((n * q + 1000.0 * root_pub) / (n + 1000.0), 4)
    assert t[("buy", "low")]["mfe_p50"] == esperado_mfe
    assert esperado_mfe != com_pai_arred

    # L3 filho do L2 usa L2 float64 nao arredondado
    # L2 ('buy','low','<30') com 25 diag (mfe 0.5) + 25 horiz (mfe 0.80000012):
    # mediana bruta L2 = (0.5 + 0.80000012)/2 = 0.65000006 (>4 casas), ambos L3 com n=25 >= min_n=25
    l2_rows = (
        _lbl_rows(25, mfe=0.5, mae=0.4, conf_score=1, angle_deg=20, kind_alvo="diagonal")
        + _lbl_rows(25, mfe=0.80000012, mae=0.4, conf_score=1, angle_deg=20,
                    kind_alvo="horizontal")
    )
    t3 = build_cond_table(pd.DataFrame(l2_rows), min_n=25, k_prior=1000.0)
    l2_mfe_raw = (0.5 + 0.80000012) / 2.0
    l2_root_mfe = float(pd.Series([r["mfe_pre_stop_atr"] for r in l2_rows]).quantile(0.5))
    l2_mfe_unrounded = (50 * l2_mfe_raw + 1000.0 * l2_root_mfe) / (50 + 1000.0)
    esp_l3 = round((25 * 0.80000012 + 1000.0 * l2_mfe_unrounded) / (25 + 1000.0), 4)
    assert t3[("buy", "low", "<30", "horizontal")]["mfe_p50"] == esp_l3


def test_build_cond_table_filtra_censurados_nans_e_negativos():
    base = _lbl_rows(30)
    extra = _lbl_rows(50, mfe=99.0, mae=99.0, censored=True)
    extra += _lbl_rows(10, mfe=float("nan"))
    extra += _lbl_rows(10, mae=-0.5)
    extra += _lbl_rows(10, direcao="hold")
    df = pd.DataFrame(base + extra)
    t = build_cond_table(df, min_n=30)
    assert t[()]["n"] == 30
    assert t[()]["mfe_p50"] == 2.0
    assert t[("buy", "low")]["n"] == 30


def test_build_cond_table_determinismo_e_ordem_das_linhas():
    rng = np.random.default_rng(7)
    rows = []
    for k in range(200):
        rows.append({
            "direcao": "buy" if rng.random() > 0.4 else "sell",
            "conf_score": int(rng.integers(0, 5)),
            "angle_deg": float(rng.choice([np.nan, 15.0, 35.0, 55.0])),
            "kind_alvo": str(rng.choice(["horizontal", "diagonal", "sem_linha"])),
            "mfe_pre_stop_atr": float(rng.uniform(0, 5)),
            "mae_pre_tgt_atr": float(rng.uniform(0, 3)),
            "censored": False,
        })
    df = pd.DataFrame(rows)
    t1 = build_cond_table(df, min_n=20)
    t2 = build_cond_table(df, min_n=20)
    t3 = build_cond_table(df.sample(frac=1.0, random_state=123), min_n=20)
    assert t1 == t2 == t3
    assert all(len(k) in (0, 2, 3, 4) for k in t1)


def test_cond_table_nao_toca_exit_table_legado():
    snap = {k: dict(v) for k, v in diag_exit.EXIT_TABLE.items()}
    df = pd.DataFrame(_lbl_rows(60))
    build_cond_table(df)
    cond_exit_for("buy", 1, 20, "horizontal", stp_linha_atr=1.0,
                  table=build_cond_table(df))
    assert diag_exit.EXIT_TABLE == snap
    assert set(VARIANT_SPEC) == {"p50", "tgt75", "p75"}
    assert VARIANT_SPEC
    assert set(COND_VARIANTS).issubset(VALID_EXIT_VARIANTS)
    assert exit_for("buy", 1, "p50") == exit_for("buy", 1, "p50")
    assert exit_for("buy", 3, "p50") is None


# ---------------------------------------------------------------------------
# cond_exit_for: backoff, variantes, table={} vs None, guards
# ---------------------------------------------------------------------------
def _hand_table():
    return {
        (): {"n": 100, "mfe_p50": 2.0, "mae_p50": 1.2},
        ("buy", "low"): {"n": 60, "mfe_p50": 2.5, "mae_p50": 0.8},
        ("buy", "low", "<30"): {"n": 45, "mfe_p50": 3.0, "mae_p50": 0.6},
        ("buy", "low", "<30", "horizontal"): {"n": 35, "mfe_p50": 3.5, "mae_p50": 0.4},
    }


def test_cond_exit_for_backoff_levels_str_e_variantes():
    t = _hand_table()
    s3 = cond_exit_for("buy", 1, 20.0, "horizontal", "cond", stp_linha_atr=1.5, table=t)
    assert s3 is not None
    assert s3.level == "L3" and s3.key_used == ("buy", "low", "<30", "horizontal")
    assert s3.target_atr == 3.5 and s3.stop_atr == 0.4 and s3.n == 35
    assert math.isclose(s3.rr, 3.5 / 0.4)

    s2 = cond_exit_for("buy", 1, 20.0, "diagonal", "cond_line", stp_linha_atr=1.5, table=t)
    assert s2.level == "L2" and s2.stop_atr == 1.5 and s2.target_atr == 3.0

    s1 = cond_exit_for("buy", 1, 35.0, "horizontal", "cond", stp_linha_atr=2.0, table=t)
    assert s1.level == "L1" and s1.stop_atr == min(2.0, 0.8) == 0.8

    s0 = cond_exit_for("sell", 1, 20.0, "horizontal", "cond", stp_linha_atr=2.0, table=t)
    assert s0.level == "L0" and s0.key_used == () and s0.target_atr == 2.0


def test_cond_exit_for_min_mae_zero_e_guards():
    t = {(): {"n": 50, "mfe_p50": 3.0, "mae_p50": 0.0}}
    assert cond_exit_for("buy", 1, 20, "x", "cond", stp_linha_atr=1.0, table=t) is None
    cl = cond_exit_for("buy", 1, 20, "x", "cond_line", stp_linha_atr=1.0, table=t)
    assert cl is not None and cl.stop_atr == 1.0 and cl.target_atr == 3.0

    t_bad_target = {(): {"n": 50, "mfe_p50": 0.0, "mae_p50": 0.5}}
    assert cond_exit_for("buy", 1, 20, "x", "cond", stp_linha_atr=1.0, table=t_bad_target) is None

    with pytest.raises(ValueError):
        cond_exit_for("buy", 1, 20, "x", "p50", stp_linha_atr=1.0, table=t)
    assert cond_exit_for("flat", 1, 20, "x", "cond", stp_linha_atr=1.0, table=t) is None
    assert cond_exit_for("buy", None, 20, "x", "cond", stp_linha_atr=1.0, table=t) is None
    assert cond_exit_for("buy", float("nan"), 20, "x", "cond", stp_linha_atr=1.0, table=t) is None
    assert cond_exit_for("buy", 1, 20, "x", "cond", stp_linha_atr=0.0, table=t) is None


def test_cond_exit_for_table_vazia_nunca_cai_na_embutida(monkeypatch):
    monkeypatch.setattr(diag_exit, "EXIT_COND_TABLE", _hand_table())
    assert cond_exit_for("buy", 1, 20.0, "horizontal", "cond", stp_linha_atr=1.5,
                         table={}) is None
    got = cond_exit_for("buy", 1, 20.0, "horizontal", "cond", stp_linha_atr=1.5,
                        table=None)
    assert got is not None and got.level == "L3"


def test_cond_exit_for_backoff_em_tabela_de_build_real_sem_intermediario():
    # L2 ('buy','low','<30') tem n=35 >= 30, mas L3 quebrado em 2 kinds de ~17 < 30
    rows = (_lbl_rows(17, conf_score=1, angle_deg=20, kind_alvo="horizontal", mfe=1.2)
            + _lbl_rows(18, conf_score=1, angle_deg=20, kind_alvo="diagonal", mfe=1.2))
    t = build_cond_table(pd.DataFrame(rows), min_n=30)
    assert ("buy", "low", "<30") in t
    assert ("buy", "low", "<30", "horizontal") not in t
    got = cond_exit_for("buy", 1, 20.0, "horizontal", "cond", stp_linha_atr=1.0, table=t)
    assert got is not None and got.level == "L2" and got.key_used == ("buy", "low", "<30")


# ---------------------------------------------------------------------------
# Literal + CLI --check / --check-cond
# ---------------------------------------------------------------------------
def test_format_cond_table_literal_roundtrip():
    t = _hand_table()
    lit = format_cond_table_literal(t)
    ns: dict = {}
    exec(lit, ns)
    assert ns["EXIT_COND_TABLE"] == t
    assert format_cond_table_literal({}) == (
        "EXIT_COND_TABLE: dict[tuple, dict[str, float | int]] = {}\n")


def _write_ohlcv_csv(path: Path, df: pd.DataFrame) -> None:
    out = pd.DataFrame({
        "date": df.index.strftime("%Y.%m.%d"),
        "time": df.index.strftime("%H:%M"),
        "open": df["open"], "high": df["high"], "low": df["low"],
        "close": df["close"], "volume": df["volume"],
    })
    out.to_csv(path, index=False)


def _small_entries_and_m15(tmp_path: Path) -> tuple[Path, Path, pd.DataFrame]:
    from VisionMap.python.exit_table_model import attach_exit_labels
    from VisionMap.python.zone_walker import _load_ohlcv

    idx = pd.date_range("2025-01-01", periods=160, freq="15min")
    rng = np.random.default_rng(5)
    close = 100.0 + np.cumsum(rng.normal(0, 0.3, len(idx)))
    m15 = pd.DataFrame({
        "open": close, "high": close + 1.5, "low": close - 1.5,
        "close": close, "volume": np.full(len(idx), 100.0),
    }, index=idx)
    m15_path = tmp_path / "m15.csv"
    _write_ohlcv_csv(m15_path, m15)
    m15_loaded = _load_ohlcv(str(m15_path))

    bars = list(range(10, 80))
    rows = []
    for i in bars:
        lv = float(m15_loaded["close"].iloc[i]) - 1.0
        atr = 2.0
        entry = float(m15_loaded["close"].iloc[i])
        rows.append({
            "bar_index": i, "timestamp": m15_loaded.index[i], "direcao": "buy",
            "level": lv, "entry": entry, "tp": entry + 5.0, "atr14": atr,
            "conf_score": 1, "angle_deg": 20.0,
            "lines_ahead": "horizontal:H1:2.0:105.0",
        })
    df = pd.DataFrame(rows)
    labeled = attach_exit_labels(df, m15_loaded)
    table = build_cond_table(labeled)
    entries_path = tmp_path / "entries.csv"
    df.to_csv(entries_path, index=False)
    return entries_path, m15_path, table


def test_cli_check_cond_positivo_negativo_e_args(tmp_path, monkeypatch, capsys):
    entries_path, m15_path, table = _small_entries_and_m15(tmp_path)
    assert table, "fixture precisa gerar tabela nao vazia"

    monkeypatch.setattr(diag_exit, "EXIT_COND_TABLE", table)
    rc = diag_exit._main([
        "--check-cond", "--entries", str(entries_path), "--m15", str(m15_path)])
    assert rc == 0
    assert "OK:" in capsys.readouterr().out

    bad = dict(table)
    bad[()] = {"n": 999, "mfe_p50": 9.9, "mae_p50": 9.9}
    monkeypatch.setattr(diag_exit, "EXIT_COND_TABLE", bad)
    rc_bad = diag_exit._main([
        "--check-cond", "--entries", str(entries_path), "--m15", str(m15_path)])
    assert rc_bad == 1

    with pytest.raises(SystemExit):
        diag_exit._main([])
    with pytest.raises(SystemExit):
        diag_exit._main(["--check-cond", "--entries", str(entries_path)])


def test_cli_check_legado_ainda_funciona(capsys):
    base = Path(__file__).resolve().parents[3] / "VisionMap" / "output" / "escala"
    p1 = base / "bigmap" / "diag_leg_study.csv"
    p2 = base / "big_view" / "diag_leg_study.csv"
    if not (p1.exists() and p2.exists()):
        pytest.skip("CSVs do diag_leg_study nao presentes")
    rc = diag_exit._main(["--check", str(p1), str(p2)])
    assert rc == 0
    assert "OK:" in capsys.readouterr().out
