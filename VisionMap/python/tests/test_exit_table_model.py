"""Fase 4 — testes de `exit_table_model` (labels, OOF/embargo, veredito, concentração)."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from VisionMap.python import diag_exit
from VisionMap.python.backtest_compare import MAX_HOLD_BARS, SL_ATR_MULT
from VisionMap.python.diag_exit import build_cond_table
from VisionMap.python.direction_model import EMBARGO_BARS
from VisionMap.python.exit_study import _walk
from VisionMap.python.exit_table_model import (
    apta_fase5,
    attach_exit_labels,
    compute_full_sample_table,
    concentration_report,
    filter_window,
    fit_walkforward_tables,
    main as et_main,
    phase4_verdict,
    portfolio_metrics,
    resolver_from_folds,
    slice_improvement,
    window_bounds,
)


def _m15_flat(n: int = 400, start="2025-09-01", price: float = 100.0) -> pd.DataFrame:
    idx = pd.date_range(start, periods=n, freq="15min")
    p = np.full(n, price, dtype=float)
    return pd.DataFrame({
        "open": p, "high": p + 0.5, "low": p - 0.5, "close": p,
        "volume": np.full(n, 10.0),
    }, index=idx)


def _entry_row(i: int, m15: pd.DataFrame, *, direcao="buy", level=99.0, entry=100.0,
               tp=105.0, atr14=2.0, conf_score=1, angle_deg=20.0,
               lines_ahead="horizontal:H1:2.5:105.0") -> dict:
    return {
        "bar_index": i, "timestamp": m15.index[i], "direcao": direcao,
        "level": level, "entry": entry, "tp": tp, "atr14": atr14,
        "conf_score": conf_score, "angle_deg": angle_deg, "lines_ahead": lines_ahead,
    }


# ---------------------------------------------------------------------------
# Labels
# ---------------------------------------------------------------------------
def test_label_sl_primeiro_mesma_barra_e_barra_do_evento_excluida():
    m15 = _m15_flat(200)
    i = 10
    # sl_ref = 99 - 1 = 98; tp_ref = 105; entry = 100; atr = 2
    # barra i+1: sem toque, high 103, low 99 -> acumula MFE 1.5 ATR, MAE 0.5 ATR
    m15.loc[m15.index[i + 1], ["high", "low"]] = [103.0, 99.0]
    # barra i+2: toca SL e TP ao mesmo tempo, com high gigante (999) que NAO pode entrar no MFE
    m15.loc[m15.index[i + 2], ["high", "low"]] = [999.0, 97.0]
    lab = attach_exit_labels(pd.DataFrame([_entry_row(i, m15)]), m15).iloc[0]
    assert lab["label_reason"] == "sl_ref"
    assert lab["censored"] == False  # noqa: E712
    assert int(lab["label_exit_bar"]) == i + 2
    assert int(lab["label_bars"]) == 1
    assert math.isclose(float(lab["mfe_pre_stop_atr"]), 1.5)
    assert math.isclose(float(lab["mae_pre_tgt_atr"]), 0.5)


def test_label_stop_na_primeira_barra_mfe_mae_zero():
    m15 = _m15_flat(200)
    i = 20
    m15.loc[m15.index[i + 1], ["high", "low"]] = [104.0, 97.0]
    lab = attach_exit_labels(pd.DataFrame([_entry_row(i, m15)]), m15).iloc[0]
    assert lab["label_reason"] == "sl_ref"
    assert float(lab["mfe_pre_stop_atr"]) == 0.0
    assert float(lab["mae_pre_tgt_atr"]) == 0.0
    assert int(lab["label_bars"]) == 0


def test_label_tp_ref_para_antes_de_acumular_e_simetria_sell():
    m15_buy = _m15_flat(200, price=100.0)
    i = 30
    m15_buy.loc[m15_buy.index[i + 1], ["high", "low"]] = [103.0, 99.0]
    # barra i+2 toca TP (105) sem tocar SL (98); high vai a 120 mas NAO entra no MFE
    m15_buy.loc[m15_buy.index[i + 2], ["high", "low"]] = [120.0, 101.0]
    lb = attach_exit_labels(pd.DataFrame([_entry_row(i, m15_buy, tp=105.0)]), m15_buy).iloc[0]
    assert lb["label_reason"] == "tp_ref"
    assert math.isclose(float(lb["mfe_pre_stop_atr"]), 1.5)   # so barra i+1 (103 - 100)/2
    assert math.isclose(float(lb["mae_pre_tgt_atr"]), 0.5)   # (100 - 99)/2

    # Sell espelhado em torno de 100: sl_ref = 101 + 1 = 102? level 101 -> sl = 101+1 = 102
    m15_sell = _m15_flat(200, price=100.0)
    m15_sell["high"] = 100.0 + (100.0 - m15_buy["low"])
    m15_sell["low"] = 100.0 + (100.0 - m15_buy["high"])
    m15_sell["close"] = 100.0
    row_s = _entry_row(i, m15_sell, direcao="sell", level=101.0, entry=100.0, tp=95.0)
    ls = attach_exit_labels(pd.DataFrame([row_s]), m15_sell).iloc[0]
    assert ls["label_reason"] == "tp_ref"
    assert math.isclose(float(ls["mfe_pre_stop_atr"]), float(lb["mfe_pre_stop_atr"]))
    assert math.isclose(float(ls["mae_pre_tgt_atr"]), float(lb["mae_pre_tgt_atr"]))


def test_label_horizonte_96_nao_censurado_vs_censura_direita():
    m15 = _m15_flat(300)
    # caso 1: i=10, i+96=106 <= 299 -> horizonte, nao censurado (m15 flat +-0.5 nao toca sl=98 nem tp=105)
    l1 = attach_exit_labels(pd.DataFrame([_entry_row(10, m15)]), m15).iloc[0]
    assert l1["label_reason"] == "horizon"
    assert l1["censored"] == False  # noqa: E712
    assert int(l1["label_bars"]) == 96
    assert int(l1["label_exit_bar"]) == 10 + 96

    # caso 2: i = n - 20 -> 96 barras nao cabem -> censored=True, excluido do fit
    i2 = len(m15) - 20
    l2 = attach_exit_labels(pd.DataFrame([_entry_row(i2, m15)]), m15).iloc[0]
    assert l2["label_reason"] == "censored"
    assert bool(l2["censored"]) is True
    assert int(l2["label_exit_bar"]) == len(m15) - 1
    df2 = pd.DataFrame([_entry_row(i2, m15)])
    lab2 = attach_exit_labels(df2, m15)
    assert build_cond_table(lab2) == {}

    # caso 3: i+walk > n-1 MAS SL toca antes do fim dos dados -> NAO censurado (bate _walk)
    i3 = len(m15) - 30
    m15.loc[m15.index[-1], "low"] = 50.0
    l3 = attach_exit_labels(pd.DataFrame([_entry_row(i3, m15)]), m15).iloc[0]
    assert l3["label_reason"] == "sl_ref" and bool(l3["censored"]) is False


def test_label_invalidos_e_validacao_de_timestamp_bar_index():
    m15 = _m15_flat(200)
    rows = [
        _entry_row(199, m15),                         # i == n-1 sem barra futura
        _entry_row(10, m15, atr14=0.0),               # atr <= 0
        _entry_row(11, m15, direcao="hold"),          # direcao invalida
        _entry_row(12, m15, entry=98.0),              # entry == sl_ref (98) -> risco 0 na ref
    ]
    lab = attach_exit_labels(pd.DataFrame(rows), m15)
    assert lab["censored"].all()
    assert (lab["label_reason"] == "censored").all()
    assert lab["mfe_pre_stop_atr"].isna().all()

    df_ok = pd.DataFrame([_entry_row(5, m15)])
    df_bad_ts = df_ok.copy()
    df_bad_ts.loc[0, "timestamp"] = m15.index[6]
    with pytest.raises(ValueError):
        attach_exit_labels(df_bad_ts, m15)
    with pytest.raises(ValueError):
        attach_exit_labels(pd.DataFrame([_entry_row(-1, m15)]), m15)
    bad_bar = dict(_entry_row(0, m15), bar_index=len(m15))
    with pytest.raises(ValueError):
        attach_exit_labels(pd.DataFrame([bad_bar]), m15)
    with pytest.raises(ValueError):
        attach_exit_labels(df_ok.drop(columns=["tp"]), m15)
    with pytest.raises(ValueError):
        attach_exit_labels(df_ok, m15, walk=0)


def test_crosscheck_100_por_cento_com_exit_study_walk_em_aleatorio():
    rng = np.random.default_rng(99)
    n = 1500
    ret = rng.normal(0, 2.0, n)
    close = 2000.0 + np.cumsum(ret)
    open_ = np.roll(close, 1)
    open_[0] = close[0]
    high = np.maximum(open_, close) + rng.uniform(0, 3.0, n)
    low = np.minimum(open_, close) - rng.uniform(0, 3.0, n)
    m15 = pd.DataFrame({"open": open_, "high": high, "low": low, "close": close,
                        "volume": np.ones(n)}, index=pd.date_range("2025-09-01", periods=n, freq="15min"))
    idxs = list(rng.integers(0, n, 300)) + [n - 1, n - 2, n - 50, n - 97, n - 96]
    rows = []
    for k, i in enumerate(idxs):
        d = 1 if k % 2 == 0 else -1
        lv = float(close[i]) - 1.5 * d
        rows.append(_entry_row(int(i), m15, direcao="buy" if d > 0 else "sell",
                               level=lv, entry=float(close[i]), tp=float(close[i]) + 8 * d,
                               atr14=3.0))
    lab = attach_exit_labels(pd.DataFrame(rows), m15)
    rmap = {"sl_ref": "stop", "tp_ref": "target", "horizon": "timeout", "censored": "timeout"}
    for r in lab.itertuples():
        i = int(r.bar_index)
        d = 1 if r.direcao == "buy" else -1
        reason, _px, bars, cens = _walk(
            high, low, close, i, d, float(r.tp_ref), float(r.sl_ref), MAX_HOLD_BARS)
        assert rmap[r.label_reason] == reason
        assert (int(r.label_exit_bar) - i) == bars, (i, r.label_exit_bar, bars)
        assert bool(r.censored) == bool(cens)
        if not bool(r.censored) and r.label_reason == "horizon":
            assert int(r.label_bars) == bars
        elif not bool(r.censored):
            assert int(r.label_bars) == bars - 1


# ---------------------------------------------------------------------------
# OOF folds, embargo e resolver (nunca full-sample)
# ---------------------------------------------------------------------------
def _synthetic_monthly_entries(months: list[str], per_month: int = 45,
                               bars_per_day_step: int = 40) -> tuple[pd.DataFrame, pd.DataFrame]:
    start = pd.Timestamp(f"{months[0]}-01")
    n_m15 = int(((pd.Timestamp(f"{months[-1]}-01") + pd.offsets.MonthEnd(1)) - start) / pd.Timedelta("15min")) + 100
    m15 = _m15_flat(n_m15, start=start)
    rng = np.random.default_rng(123)
    rows = []
    for m in months:
        m_start = pd.Timestamp(f"{m}-01")
        m_end = pd.Timestamp(f"{m}-01") + pd.offsets.MonthEnd(1)
        first_bar = int((m_start - start) / pd.Timedelta("15min"))
        last_bar = int((m_end - start) / pd.Timedelta("15min")) - 200
        step = max(1, (last_bar - first_bar) // (per_month + 2))
        for k in range(per_month):
            b = first_bar + 100 + k * step
            if b >= last_bar:
                break
            mfe = float(rng.uniform(0.5, 4.0))
            rows.append({
                "bar_index": int(b), "timestamp": m15.index[b],
                "direcao": "buy" if k % 2 == 0 else "sell",
                "conf_score": int(k % 4), "angle_deg": float(20 + (k % 3) * 15),
                "kind_alvo": "horizontal" if k % 2 == 0 else "diagonal",
                "mfe_pre_stop_atr": mfe, "mae_pre_tgt_atr": mfe / 3.0,
                "censored": (k % 17 == 0),
            })
    return pd.DataFrame(rows), m15


def test_fit_walkforward_tables_embargo_97_e_labels_nao_cruzam_teste():
    months = [str(p) for p in pd.period_range("2025-09", "2026-08", freq="M")]
    df, _m15 = _synthetic_monthly_entries(months, per_month=60)
    folds = fit_walkforward_tables(df, min_train_months=6, embargo_bars=EMBARGO_BARS)
    assert len(folds) == 6
    assert [f["month"] for f in folds] == months[6:]
    for f in folds:
        assert f["embargo_gap_bars"] >= EMBARGO_BARS
        # garantia forte: walk maximo de 96 barras do ultimo treino termina ANTES de min_te_bar
        assert f["max_train_bar"] + MAX_HOLD_BARS < f["min_test_bar"]
        assert f["n_train_valid"] <= f["n_train_raw"]

        # reconstrucao independente do fit da tabela com as linhas ate max_train_bar
        sub = df.loc[df["bar_index"] <= f["max_train_bar"]]
        assert f["table"] == build_cond_table(sub)

    # ordem de entrada do dataframe nao muda os folds
    folds_shuf = fit_walkforward_tables(df.sample(frac=1.0, random_state=9),
                                        min_train_months=6, embargo_bars=EMBARGO_BARS)
    assert [f["table"] for f in folds] == [f["table"] for f in folds_shuf]


def test_spike_futuro_em_barras_de_teste_nao_muda_labels_nem_tabela_de_treino():
    months = [str(p) for p in pd.period_range("2025-09", "2026-04", freq="M")]
    # monta entradas com OHLC realista via preco com tendencia e ruido
    start = pd.Timestamp("2025-09-01")
    n_m15 = 8 * 30 * 96
    idx = pd.date_range(start, periods=n_m15, freq="15min")
    rng = np.random.default_rng(7)
    close = 2000 + np.cumsum(rng.normal(0, 1.5, n_m15))
    m15 = pd.DataFrame({
        "open": close, "high": close + 2.0, "low": close - 2.0, "close": close,
        "volume": np.ones(n_m15),
    }, index=idx)
    rows = []
    for m in months:
        ts0 = pd.Timestamp(f"{m}-01")
        b0 = int((ts0 - start) / pd.Timedelta("15min")) + 10
        for k in range(25):
            b = b0 + k * 50
            if b >= len(m15) - 1:
                continue
            c = float(m15["close"].iloc[b])
            rows.append(_entry_row(b, m15, level=c - 1.0, entry=c, tp=c + 4.0, atr14=2.0))
    df = pd.DataFrame(rows)
    lab = attach_exit_labels(df, m15)
    folds1 = fit_walkforward_tables(lab, min_train_months=6, embargo_bars=97)
    f0 = folds1[0]

    m15_spike = m15.copy()
    sp_mask = m15_spike.index >= pd.Timestamp(f"{f0['month']}-01")
    # spike absurdo nas barras de teste do 1o fold (>= min_test_bar)
    min_te_ts = m15.index[int(f0["min_test_bar"])]
    sp_mask = m15_spike.index >= min_te_ts
    m15_spike.loc[sp_mask, ["high", "low", "open", "close"]] = 500000.0

    tr_rows = lab.loc[lab["bar_index"] <= f0["max_train_bar"]].drop(
        columns=["mfe_pre_stop_atr", "mae_pre_tgt_atr", "label_reason", "label_bars",
                 "label_exit_bar", "censored", "sl_ref", "tp_ref", "conf_band",
                 "angle_band", "kind_alvo"], errors="ignore")
    lab_orig_tr = attach_exit_labels(tr_rows, m15)
    lab_spike = attach_exit_labels(tr_rows, m15_spike)
    # barras de treino <= max_train_bar tem labels identicos mesmo com spike em teste
    assert np.allclose(lab_spike["mfe_pre_stop_atr"].to_numpy(float),
                       lab_orig_tr["mfe_pre_stop_atr"].to_numpy(float), equal_nan=True)
    assert np.allclose(lab_spike["mae_pre_tgt_atr"].to_numpy(float),
                       lab_orig_tr["mae_pre_tgt_atr"].to_numpy(float), equal_nan=True)
    assert lab_spike["label_reason"].tolist() == lab_orig_tr["label_reason"].tolist()
    t_before = build_cond_table(lab.loc[lab["bar_index"] <= f0["max_train_bar"]])
    assert build_cond_table(lab_spike) == t_before == f0["table"]


def test_resolver_from_folds_mes_sem_fold_devolve_vazio_nunca_embutida(monkeypatch):
    monkeypatch.setattr(diag_exit, "EXIT_COND_TABLE", {(): {"n": 999, "mfe_p50": 9.0, "mae_p50": 1.0}})
    months = [str(p) for p in pd.period_range("2025-09", "2026-05", freq="M")]
    df, m15 = _synthetic_monthly_entries(months, per_month=50)
    folds = fit_walkforward_tables(df, min_train_months=6, embargo_bars=97)
    assert folds
    resolver = resolver_from_folds(folds, m15.index)

    in_month = pd.Timestamp(f"{folds[0]['month']}-15")
    i_in = int((in_month - m15.index[0]) / pd.Timedelta("15min"))
    assert resolver(i_in) == folds[0]["table"]
    assert resolver(i_in) is folds[0]["table"]

    # mes de treino (fora dos folds de teste) -> {} mesmo com EXIT_COND_TABLE cheia
    pre_month = pd.Timestamp("2025-10-15")
    i_pre = int((pre_month - m15.index[0]) / pd.Timedelta("15min"))
    assert resolver(i_pre) == {}
    # usa mes dentro do range mas nao em fold
    mid_non_fold = pd.Timestamp(f"{months[2]}-15")
    i_nf = int((mid_non_fold - m15.index[0]) / pd.Timedelta("15min"))
    assert resolver(i_nf) == {}


# ---------------------------------------------------------------------------
# Metricas de portfolio, janelas e veredito congelado
# ---------------------------------------------------------------------------
def _tr(et_bar: int, xt_bar: int, r_net: float, *, zm="ref", tp=105.0, sl=98.0,
        reason="sl") -> dict:
    base_ts = pd.Timestamp("2026-03-01")
    et = base_ts + pd.Timedelta(minutes=15 * et_bar)
    xt = base_ts + pd.Timedelta(minutes=15 * xt_bar)
    return {
        "zonemap": zm, "entry_bar": et_bar, "exit_bar": xt_bar,
        "entry_time": str(et), "exit_time": str(xt), "r_net": r_net,
        "tp": tp, "sl": sl, "reason": reason,
    }


def test_portfolio_metrics_pf_inf_dd_e_ordem_deterministica():
    assert portfolio_metrics([])["n_trades"] == 0
    rows = [_tr(10, 12, -2.0), _tr(20, 22, -1.0), _tr(30, 32, 5.0)]
    m = portfolio_metrics(rows)
    # ordenado por exit_bar: [-2, -1, 5] -> curva [0, -2, -3, 2] -> DD = 3
    assert math.isclose(m["maxDD"], 3.0)
    assert math.isclose(m["netR"], 2.0)
    assert math.isclose(m["profit_factor"], 5.0 / 3.0)

    shuffled = list(reversed(rows))
    assert portfolio_metrics(shuffled) == m
    all_win = portfolio_metrics([_tr(1, 2, 1.5), _tr(3, 4, 2.5)])
    assert math.isinf(all_win["profit_factor"])


def test_window_bounds_e_filter_window_por_entry_time_inclusivo():
    fm = [f"2026-{m:02d}" for m in range(3, 13)]
    w = window_bounds(fm)
    assert w["janela_a"][0] == "2026-03-01"
    assert w["janela_b"][0] == "2026-08-01"
    assert pd.Timestamp(w["janela_a"][1]) < pd.Timestamp(w["janela_b"][0])

    # trade abre na janela A e fecha na B -> fica em A (entry_time)
    t = {
        "entry_time": "2026-07-31 23:00:00", "exit_time": "2026-08-01 01:00:00",
        "r_net": 1.0, "entry_bar": 1, "exit_bar": 2,
    }
    assert len(filter_window([t], *w["janela_a"])) == 1
    assert len(filter_window([t], *w["janela_b"])) == 0
    with pytest.raises(ValueError):
        window_bounds(["2026-03"])
    with pytest.raises(ValueError):
        window_bounds([])


def _good_slice(netR=20.0, pf=1.5, dd=4.0, n=60):
    return {"netR": netR, "profit_factor": pf, "maxDD": dd, "n_trades": n}


def test_apta_fase5_positivo_e_cada_subcriterio_em_cada_recorte():
    base = {k: _good_slice() for k in ("oos_full", "janela_a", "janela_b")}
    good = {k: _good_slice(netR=25.0, pf=1.6, dd=3.0, n=65) for k in base}
    assert apta_fase5(good, base) is True

    # falha isolada de cada um dos 4 criterios em cada um dos 3 recortes
    for sl in ("oos_full", "janela_a", "janela_b"):
        for field, bad_val in (("netR", 20.0), ("netR", 19.9),
                               ("profit_factor", 1.49), ("maxDD", 4.01),
                               ("n_trades", 59)):
            cand = {k: dict(v) for k, v in good.items()}
            cand[sl][field] = bad_val
            assert apta_fase5(cand, base) is False, f"{sl}.{field}={bad_val} nao falhou"

    # empate exato de netR nao passa (comparacao estrita)
    eq = {k: _good_slice() for k in base}
    assert slice_improvement(eq["oos_full"], base["oos_full"]) is False

    # piso global n >= 50 em B0 e no braco
    b_low = {k: dict(v) for k, v in base.items()}
    b_low["oos_full"]["n_trades"] = 49
    g_low = {k: dict(v) for k, v in good.items()}
    assert apta_fase5(g_low, b_low) is False
    g_low["oos_full"]["n_trades"] = 49
    assert apta_fase5(g_low, base) is False


def test_phase4_verdict_nao_promover_e_desempates_e_promote_false():
    base = {k: _good_slice() for k in ("oos_full", "janela_a", "janela_b")}
    bad = {k: _good_slice(netR=10.0, pf=1.0, dd=6.0, n=50) for k in base}
    v = phase4_verdict({"B0_hmin": base, "C1_cond": bad, "C2_cond_line": bad})
    assert v["verdict"] == "nao_promover" and v["chosen"] is None
    assert v["promote_default"] is False

    # empate perfeito nos 3 -> ordem fixa C2_cond_line, C3_cond_hmin, C1_cond
    tie = {k: _good_slice(netR=25.0, pf=1.6, dd=3.0, n=65) for k in base}
    v_tie = phase4_verdict({"B0_hmin": base, "C1_cond": tie, "C3_cond_hmin": tie,
                            "C2_cond_line": tie})
    assert v_tie["verdict"] == "candidato_para_fase5"
    assert v_tie["chosen"] == "C2_cond_line"
    assert v_tie["promote_default"] is False

    # C3 com netR maior que C2 vence
    c3_more = {k: _good_slice(netR=26.0, pf=1.5, dd=3.0, n=65) for k in base}
    v_c3 = phase4_verdict({"B0_hmin": base, "C1_cond": tie, "C3_cond_hmin": c3_more,
                           "C2_cond_line": tie})
    assert v_c3["chosen"] == "C3_cond_hmin"

    # mesmo netR, PF maior desempata antes da ordem fixa
    c1_pf = {k: _good_slice(netR=25.0, pf=1.8, dd=3.0, n=65) for k in base}
    v_pf = phase4_verdict({"B0_hmin": base, "C1_cond": c1_pf, "C2_cond_line": tie})
    assert v_pf["chosen"] == "C1_cond"

    with pytest.raises(KeyError):
        phase4_verdict({"C1_cond": tie})


# ---------------------------------------------------------------------------
# Concentracao / fragilidade
# ---------------------------------------------------------------------------
def test_concentration_report_identidade_e_fragilidade():
    base = [_tr(10, 12, -1.0, tp=110.0), _tr(20, 22, 2.0), _tr(30, 32, -1.0)]
    # par 10 melhora +9 (tp alterado), par 20 piora -1.5, trade 99 so na base (-2)
    cand = [_tr(10, 11, 8.0, tp=104.0), _tr(20, 22, 0.5), _tr(30, 32, -1.0)]
    b_all = base + [_tr(50, 52, -2.0)]
    c_all = cand
    rep = concentration_report(c_all, b_all)
    assert rep["n_pares"] == 3 and rep["n_so_base"] == 1 and rep["n_so_cand"] == 0
    assert abs(rep["reconciliacao_erro"]) < 1e-12
    assert math.isclose(rep["delta_total"],
                        rep["delta_pareado"] + rep["r_so_cand"] - rep["r_so_base"])
    assert math.isclose(rep["top1_delta"], 9.0)
    # delta_total = (9 - 1.5) + 0 - (-2) = 9.5 -> top1 = 9 >= 0.5*9.5 (4.75) -> fragil
    assert rep["fragil_1trade"] is True
    assert rep["n_tp_alterado"] == 1

    # distribuido em varios pares -> nao fragil
    b2 = [_tr(10 * k, 10 * k + 1, 0.0) for k in range(1, 11)]
    c2 = [_tr(10 * k, 10 * k + 1, 1.0) for k in range(1, 11)]
    rep2 = concentration_report(c2, b2)
    assert abs(rep2["reconciliacao_erro"]) < 1e-12
    assert rep2["top1_delta"] == 1.0 and rep2["delta_total"] == 10.0
    assert rep2["fragil_1trade"] is False


# ---------------------------------------------------------------------------
# Smoke do CLI `exit_table_model --only-table` (nao toca outputs reais)
# ---------------------------------------------------------------------------
def test_cli_only_table_smoke_em_tmp_path(tmp_path):
    idx = pd.date_range("2025-01-01", periods=400, freq="15min")
    rng = np.random.default_rng(11)
    close = 100.0 + np.cumsum(rng.normal(0, 0.4, len(idx)))
    m15 = pd.DataFrame({
        "open": close, "high": close + 1.2, "low": close - 1.2, "close": close,
        "volume": np.full(len(idx), 100.0),
    }, index=idx)
    m15_csv = tmp_path / "m15.csv"
    out = pd.DataFrame({
        "date": m15.index.strftime("%Y.%m.%d"),
        "time": m15.index.strftime("%H:%M"),
        "open": m15["open"], "high": m15["high"], "low": m15["low"],
        "close": m15["close"], "volume": m15["volume"],
    })
    out.to_csv(m15_csv, index=False)

    from VisionMap.python.zone_walker import _load_ohlcv
    m15_l = _load_ohlcv(str(m15_csv))
    rows = []
    for k, i in enumerate(range(20, 220, 3)):
        c = float(m15_l["close"].iloc[i])
        rows.append(_entry_row(
            i, m15_l, direcao="buy" if k % 2 == 0 else "sell",
            level=c - 1.0 if k % 2 == 0 else c + 1.0, entry=c,
            tp=c + 6.0 if k % 2 == 0 else c - 6.0, atr14=2.0,
            conf_score=k % 3, lines_ahead="horizontal:H1:2.0:105.0"))
    entries_csv = tmp_path / "entries.csv"
    pd.DataFrame(rows).to_csv(entries_csv, index=False)

    table_out = tmp_path / "table_lit.py"
    labels_out = tmp_path / "labels.csv"
    rc = et_main([
        "--only-table", "--entries", str(entries_csv), "--m15", str(m15_csv),
        "--table-out", str(table_out), "--labels-out", str(labels_out),
    ])
    assert rc == 0
    assert table_out.exists() and labels_out.exists()
    ns: dict = {}
    exec(table_out.read_text(encoding="utf-8"), ns)
    t_direct, _lab, info = compute_full_sample_table(entries_csv, m15_csv)
    assert ns["EXIT_COND_TABLE"] == t_direct
    assert info["n_rows_csv"] == len(rows)
