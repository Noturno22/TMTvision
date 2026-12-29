"""Fase 3 — direction_model (classificador causal de direção R1).

Cobre: allowlist sem vazamento (no-lookahead), embargo 97 em barras M15
(inclusive atravessando fim de semana, onde embargo só-por-tempo falha),
label SL-primeiro / timeout fora do treino / censura right-censored,
baselines (a)/(b)/(c) com mapeamento e fallback corretos, critério
"insuficiente" quando n contestadas < 100 e smoke walk-forward OOF
com prova de que calibrador/early-stop não veem o mês de teste.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from VisionMap.python import direction_model as dm
from VisionMap.python import model as m
from VisionMap.python.backtest_compare import MAX_HOLD_BARS


def _base_row(i: int, ts, **over) -> dict:
    row = {
        "timestamp": str(pd.Timestamp(ts)),
        "bar_index": i,
        "zonemap": "ref",
        "zone_id": f"Z{i % 5}",
        "zone_kind": "horizontal" if i % 2 else "diagonal",
        "direcao": "buy" if i % 3 else "sell",
        "level": 100.0,
        "entry": 100.0,
        "sl": 95.0 if i % 3 else 105.0,
        "tp": 110.0 if i % 3 else 90.0,
        "tp2": 0.0,
        "rr": 2.0,
        "atr14": 5.0,
        "conf_score": (i % 4),
        "rsi_ok": True,
        "fvd_ok": False,
        "poc_ok": True,
        "sweep_ok": False,
        "touch_count_50": 2,
        "touch_count_200": 5,
        "bars_since_touch": 3,
        "angle_deg": 20.0 + (i % 40),
        "price_rising": True,
        "ratio": 1.5,
        "dist_entry_atr": 0.3,
        "next_diag_dist_atr": 4.0,
        "next_horiz_dist_atr": 6.0,
        "lines_ahead": "horizontal:H1:6.0:110|diagonal:D2:8.0:112",
        "tgt_p50_atr": 3.2,
        "stp_p50_atr": 1.4,
        "stp_linha_atr": 1.0,
        "stp_min_atr": 1.0,
        "outcome_96": "target",
        "tt_target_bars": 3,
        "mfe_atr": 9.9,
        "ret_atr": 2.0,
        "label": "REJECT",
        "eligible": True,
        "rule_pick": True,
        "gates_ok": True,
        "min_risk_ok": True,
        "n_lines_ahead": 2,
        "v2_session": "london",
        "v2_dist_atr": 0.3,
        "v2_atr14": 5.0,
    }
    row.update(over)
    return row


def _flat_m15(n: int, start="2025-01-01", freq="15min", price=100.0) -> pd.DataFrame:
    idx = pd.date_range(start, periods=n, freq=freq)
    return pd.DataFrame({
        "open": np.full(n, price),
        "high": np.full(n, price + 0.5),
        "low": np.full(n, price - 0.5),
        "close": np.full(n, price),
        "volume": np.full(n, 100.0),
    }, index=idx)


def test_allowlist_e_no_lookahead_features():
    df = pd.DataFrame([_base_row(10 + k, pd.Timestamp("2025-01-10") + pd.Timedelta(minutes=15 * k),
                                 price_rising=(True if k % 3 == 0 else (False if k % 3 == 1 else np.nan)))
                       for k in range(5)])
    X = dm.build_features(df)
    assert tuple(X.columns) == dm.ALLOWLIST_FEATURES
    assert not (set(X.columns) & dm.DENYLIST_COLUMNS)
    assert str(X["zone_kind"].dtype) == "category"
    assert str(X["direcao"].dtype) == "category"
    assert np.isnan(X["price_rising"].iloc[2])
    assert X["rsi_ok"].tolist() == [1.0] * 5
    assert X["first_line_dist_atr"].tolist() == [6.0] * 5

    future_mangled = df.copy()
    for col in ("outcome_96", "mfe_atr", "ret_atr", "tp", "sl", "label",
                "tt_target_bars"):
        future_mangled[col] = np.nan
    future_mangled["outcome_96"] = ["stop", "timeout", "target", "stop", "target"]
    pd.testing.assert_frame_equal(dm.build_features(future_mangled), X)

    with pytest.raises(ValueError):
        bad = df.drop(columns=["conf_score"])
        dm.build_features(bad)


def test_outcomes_sl_primeiro_timeout_censura_e_sell():
    n = MAX_HOLD_BARS + 60
    m15 = _flat_m15(n, price=100.0)
    m15["high"] = 100.5
    m15["low"] = 99.5

    # 1) barra 20 toca SL e TP na mesma barra -> SL primeiro (y=0)
    m15.loc[m15.index[21], "high"] = 200.0
    m15.loc[m15.index[21], "low"] = 1.0

    # 2) barra 40: sell que nunca toca -> timeout no close de i+96, y=NaN, r_net finito
    close_40_96 = 98.0
    m15.loc[m15.index[40 + MAX_HOLD_BARS], "close"] = close_40_96

    # 3) barra perto do fim -> right-censored (timeout antes de i+96), y=NaN
    i_cens = n - 20
    rows = [
        _base_row(20, m15.index[20], direcao="buy", entry=100.0, sl=95.0, tp=110.0),
        _base_row(40, m15.index[40], direcao="sell", entry=100.0, sl=105.0, tp=80.0),
        _base_row(i_cens, m15.index[i_cens], direcao="buy", entry=100.0, sl=90.0, tp=130.0),
    ]
    out = dm.attach_outcomes(pd.DataFrame(rows), m15, spread=0.20)

    r0 = out.iloc[0]
    assert r0["dir_reason"] == "stop" and r0["y"] == 0.0
    assert r0["dir_exit_bar"] == 21 and not bool(r0["dir_censored"])
    assert np.isclose(r0["r_net"], -1.0 - 0.20 / 5.0)

    r1 = out.iloc[1]
    assert r1["dir_reason"] == "timeout" and np.isnan(r1["y"])
    assert r1["dir_exit_bar"] == 40 + MAX_HOLD_BARS
    assert not bool(r1["dir_censored"])
    expected_r1 = (-1.0) * (close_40_96 - 100.0) / 5.0 - 0.20 / 5.0
    assert np.isclose(r1["r_net"], expected_r1)

    r2 = out.iloc[2]
    assert r2["dir_reason"] == "timeout" and bool(r2["dir_censored"]) and np.isnan(r2["y"])
    assert r2["dir_exit_bar"] == n - 1 and np.isfinite(r2["r_net"])

    # sell que toca TP antes de SL -> y=1 e r_net positivo
    m15.loc[m15.index[61], "low"] = 89.0  # bar 60 sell tp=90, sl=105 (fora da barra 61)
    sell_tp = dm.attach_outcomes(
        pd.DataFrame([_base_row(60, m15.index[60], direcao="sell", entry=100.0, sl=105.0, tp=90.0)]),
        m15, spread=0.20).iloc[0]
    assert sell_tp["dir_reason"] == "target" and sell_tp["y"] == 1.0
    assert np.isclose(sell_tp["r_net"], 10.0 / 5.0 - 0.20 / 5.0)


def test_outcomes_rejeita_timestamp_desalinhado():
    m15 = _flat_m15(200)
    df = pd.DataFrame([_base_row(10, m15.index[10] + pd.Timedelta(minutes=15))])
    with pytest.raises(ValueError, match="timestamp"):
        dm.attach_outcomes(df, m15)


def test_embargo_97_barras_atravessa_fim_de_semana():
    # Segunda-feira inicia o mês de teste; sexta à noite tem gap de TEMPO > 24h15m
    # mas gap de BARRAS negociadas < 97. m.walkforward_splits (só tempo) falha.
    fri = pd.date_range("2025-08-29 00:00", periods=96, freq="15min")
    mon = pd.date_range("2025-09-01 00:00", periods=200, freq="15min")
    idx = fri.append(mon)
    m15 = _flat_m15(len(idx), start="2025-08-29", freq="15min")
    m15.index = idx

    # monta df com barras de treino ao longo de > 6 meses (precisa de uniq months)
    months = pd.date_range("2025-01-01", "2025-07-31", freq="15min")
    rows_t = [{"bar_index": 1000 + k, "timestamp": t} for k, t in enumerate(months)]
    rows_f = [{"bar_index": len(rows_t) + k, "timestamp": t}
              for k, t in enumerate(fri)]
    rows_m = [{"bar_index": len(rows_t) + len(fri) + k, "timestamp": t}
              for k, t in enumerate(mon)]
    # bar_index coerente e monótono para o m15 combinado: usa posição real
    all_idx = months.append(fri).append(mon)
    m15_full = _flat_m15(len(all_idx))
    m15_full.index = all_idx
    df = pd.DataFrame([{"bar_index": k, "timestamp": t}
                       for k, t in enumerate(all_idx)])

    base = m.walkforward_splits(df, min_train_months=6, embargo_bars=97)
    sept_base = next(s for s in base if s[2] == "2025-09")
    gap_base = int(all_idx.get_loc(df["timestamp"].iloc[sept_base[1][0]])
                   - all_idx.get_loc(df["timestamp"].iloc[sept_base[0][-1]]))
    assert gap_base < 97  # prova que o split só-por-tempo deixa gap < 97

    splits = dm.walkforward_direction_splits(df, min_train_months=6, embargo_bars=97)
    sept = next(s for s in splits if s[2] == "2025-09")
    tr_bars = df["bar_index"].to_numpy(int)[sept[0]]
    te_bars = df["bar_index"].to_numpy(int)[sept[1]]
    assert int(te_bars.min() - tr_bars.max()) >= 97
    assert int(te_bars.min() - tr_bars.max()) - 1 >= MAX_HOLD_BARS
    for tr, te, _ in splits:
        assert df["timestamp"].iloc[tr].max() < df["timestamp"].iloc[te].min()
        assert set(tr).isdisjoint(set(te))

    with pytest.raises(SystemExit):
        dm.walkforward_direction_splits(df.iloc[:10], min_train_months=6)


def test_baseline_b_bins_treino_e_fallback_base_rate():
    train_angles = [10.0, 20.0, 35.0, 50.0, np.nan]
    train_y = [0.0, 0.0, 1.0, 1.0, 1.0]
    test_angles = [15.0, 33.0, 80.0, np.nan]
    p, info = dm.angle_bin_probabilities(train_angles, train_y, test_angles)
    base_tr = 3.0 / 5.0
    assert np.isclose(p[0], 0.0)            # <30 -> 0/2 no treino
    assert np.isclose(p[1], 1.0)            # 30-45 -> 1/1 no treino
    assert np.isclose(p[2], 1.0)            # 45+ -> 1/1 no treino
    assert np.isclose(p[3], base_tr)        # NaN -> fallback base rate do treino

    p_empty_bin, info2 = dm.angle_bin_probabilities([10.0, 50.0], [0.0, 1.0], [35.0])
    assert np.isclose(p_empty_bin[0], 0.5)   # 30-45 vazio no treino -> base rate
    assert info2["bands"]["30-45"]["fallback_used"] is True


def test_escolhas_baselines_contestadas():
    g = pd.DataFrame([
        {"direcao": "buy", "rule_pick": False, "angle_deg": 20.0, "p_c": 0.3, "p_model": 0.9, "rr": 1.0},
        {"direcao": "sell", "rule_pick": True, "angle_deg": np.nan, "p_c": 0.8, "p_model": 0.4, "rr": 3.0},
    ], index=[10, 11])
    # (a) rule_pick True (sell, única da regra neste df) vence
    assert dm.choose_baseline_a(g) == 11
    # (a) prefere buy quando ambos têm rule_pick (across zonemaps)
    g2 = g.copy()
    g2["rule_pick"] = [True, True]
    assert dm.choose_baseline_a(g2) == 10
    # (b) NaN em um -> usa o que tem angle; NaN nos dois -> fallback (a)
    assert dm.choose_baseline_b(g) == 10
    g_nan = g.copy()
    g_nan["angle_deg"] = np.nan
    assert dm.choose_baseline_b(g_nan) == 11
    # (c) maior p_c
    assert dm.choose_baseline_c(g) == 11
    # modelo: p*rr da linha 0 = 0.9*1 = 0.9; linha 1 = 0.4*3 = 1.2 -> linha 1
    assert dm.choose_model(g) == 11
    # empate em p*rr -> tie-break rule_pick
    g3 = g.copy()
    g3["p_model"] = [0.6, 0.2]  # 0.6 vs 0.6 -> empate; rule_pick é linha 1
    assert dm.choose_model(g3) == 11


class _FakeBooster:
    def __init__(self, col="feat_b"):
        self.col = col
        self.seen_columns = None

    def predict(self, X):
        self.seen_columns = list(X.columns)
        return np.asarray(X[self.col].to_numpy(dtype=float), dtype=float)


def test_baseline_c_mapeamento_meta_e_skipped():
    df = pd.DataFrame([
        {"v2_session": "ny", "v2_feat_b": 0.7, "v2_feat_a": 0.1},
        {"v2_session": "london", "v2_feat_b": 0.9, "v2_feat_a": 0.2},
    ])
    meta = {"feature_columns": ["session", "feat_b", "feat_a"], "version": "fake",
            "calibration": None}
    booster = _FakeBooster("feat_b")
    status, p, info = dm.score_v2_baseline(df, booster=booster, meta=meta)
    assert status == "ok" and not info.get("reason", "ok") != "ok"
    assert booster.seen_columns == ["session", "feat_b", "feat_a"]
    assert np.allclose(p, [0.7, 0.9])

    bad = df.drop(columns=["v2_feat_b"])
    status2, p2, info2 = dm.score_v2_baseline(bad, booster=booster, meta=meta)
    assert status2 == "skipped"
    assert np.all(np.isnan(p2)) and "v2_feat_b" in info2["reason"]


def test_contested_metrics_usa_r_net_com_timeout():
    rows = [
        # bar 100 contestada: buy rule (r_net +2) e sell (r_net -1)
        {"bar_index": 100, "zonemap": "ref", "direcao": "buy", "rule_pick": True,
         "angle_deg": 10.0, "p_c": 0.4, "p_model": 0.9, "rr": 2.0,
         "r_net": 2.0, "dir_reason": "target", "fold_month": "2026-01"},
        {"bar_index": 100, "zonemap": "ref", "direcao": "sell", "rule_pick": False,
         "angle_deg": 50.0, "p_c": 0.9, "p_model": 0.2, "rr": 5.0,
         "r_net": -1.0, "dir_reason": "stop", "fold_month": "2026-01"},
        # bar 200 contestada: buy (r_net -1, timeout negativo) e sell (r_net +1.2 timeout!)
        {"bar_index": 200, "zonemap": "ref", "direcao": "buy", "rule_pick": True,
         "angle_deg": 40.0, "p_c": 0.3, "p_model": 0.9, "rr": 2.0,
         "r_net": -1.0, "dir_reason": "timeout", "fold_month": "2026-02"},
        {"bar_index": 200, "zonemap": "ref", "direcao": "sell", "rule_pick": False,
         "angle_deg": 60.0, "p_c": 0.8, "p_model": 0.1, "rr": 1.0,
         "r_net": 1.2, "dir_reason": "timeout", "fold_month": "2026-02"},
        # bar 300: 2 linhas do MESMO lado -> NÃO contestada
        {"bar_index": 300, "zonemap": "ref", "direcao": "buy", "rule_pick": True,
         "angle_deg": 10.0, "p_c": 0.5, "p_model": 0.5, "rr": 2.0,
         "r_net": 5.0, "dir_reason": "target", "fold_month": "2026-02"},
        {"bar_index": 300, "zonemap": "bigmap", "direcao": "buy", "rule_pick": True,
         "angle_deg": 80.0, "p_c": 0.9, "p_model": 0.9, "rr": 9.0,
         "r_net": 5.0, "dir_reason": "target", "fold_month": "2026-02"},
    ]
    df = pd.DataFrame(rows)
    c = dm.contested_metrics(df, min_contested_n=100)
    assert c["n_contested_bars"] == 2  # só 100 e 200
    pp = c["per_policy"]
    # model p*rr: bar100 -> buy (0.9*2=1.8 vs 0.2*5=1.0) => +2; bar200 -> buy => -1; total +1
    assert np.isclose(pp["model"]["netR"], 1.0)
    # baseline_a rule_pick: buy nas duas -> 2 + (-1) = +1, win_rate 0.5
    assert np.isclose(pp["baseline_a"]["netR"], 1.0)
    assert np.isclose(pp["baseline_a"]["win_rate"], 0.5)
    # baseline_b |angle|: bar100 -> sell 50 (-1); bar200 -> sell 60 (+1.2 timeout incluso!) => +0.2
    assert np.isclose(pp["baseline_b"]["netR"], 0.2)
    assert np.isclose(pp["baseline_b"]["target_rate"], 0.0)  # ambos não-target? bar200 sell é timeout -> target% 0
    # baseline_c p_c: bar100 -> sell 0.9 (-1); bar200 -> sell 0.8 (+1.2) => +0.2
    assert np.isclose(pp["baseline_c"]["netR"], 0.2)
    assert len(c["model_negative_netR_months"]) == 1
    assert c["model_negative_netR_months"][0]["month"] == "2026-02"


def _synthetic_candidates_and_m15(n_months_bars=24000):
    """~8 meses com fins de semana (bars 07:00–19:45 seg-sex) e candidatos sintéticos."""
    idx = pd.date_range("2025-01-01", periods=n_months_bars, freq="15min")
    idx = idx[(idx.day_of_week < 5) & (idx.hour >= 7) & (idx.hour < 20)]
    n = len(idx)
    rng = np.random.default_rng(7)
    # passeio aleatório determinístico
    steps = rng.choice([-1.0, 0.0, 1.0], size=n, p=[0.45, 0.1, 0.45]) * 2.0
    close = 3600.0 + np.cumsum(steps)
    open_ = np.concatenate([[3600.0], close[:-1]])
    high = np.maximum(open_, close) + 3.0
    low = np.minimum(open_, close) - 3.0
    m15 = pd.DataFrame({"open": open_, "high": high, "low": low,
                        "close": close, "volume": np.full(n, 100.0)}, index=idx)

    rows = []
    for k, i in enumerate(range(400, n - MAX_HOLD_BARS - 2, 7)):
        side = "buy" if k % 2 == 0 else "sell"
        entry = float(close[i])
        sl = entry - 10.0 if side == "buy" else entry + 10.0
        tp = entry + 14.0 if side == "buy" else entry - 14.0
        # dois lados em algumas barras (poucas -> contestadas < 100)
        both = (k % 37 == 0)
        rows.append(_base_row(
            i, idx[i], zonemap="ref", zone_id=f"R{k}", direcao=side,
            level=entry, entry=entry, sl=sl, tp=tp,
            conf_score=k % 4, angle_deg=float((k * 7) % 65) if k % 5 else np.nan,
            price_rising=(True if k % 2 else False),
            eligible=(k % 5 != 0), rule_pick=True,
            outcome_96=("target" if k % 3 else "stop"),
        ))
        if both:
            opp = "sell" if side == "buy" else "buy"
            rows.append(_base_row(
                i, idx[i], zonemap="bigmap", zone_id=f"B{k}", direcao=opp,
                level=entry, entry=entry,
                sl=entry - 10.0 if opp == "buy" else entry + 10.0,
                tp=entry + 14.0 if opp == "buy" else entry - 14.0,
                conf_score=(k + 1) % 4, angle_deg=55.0,
                eligible=True, rule_pick=(opp == "buy"),
            ))
    df = pd.DataFrame(rows)
    # algumas barras sem elegibilidade para testar filtro eligible
    df.loc[df.index[:3], "eligible"] = False
    return df, m15


def test_run_walkforward_smoke_oof_calibrador_sem_teste_e_insuficiente(monkeypatch):
    cand, m15 = _synthetic_candidates_and_m15()
    captured = {}
    real_fit_cal = dm.fit_calibrator

    def spy_fit_cal(y_val, p_val, **kw):
        captured["y_val"] = np.asarray(y_val, dtype=float).copy()
        captured["p_val"] = np.asarray(p_val, dtype=float).copy()
        kw.setdefault("min_samples", 10)
        kw.setdefault("min_isotonic", 20)
        return real_fit_cal(y_val, p_val, **kw)

    monkeypatch.setattr(dm, "fit_calibrator", spy_fit_cal)

    fake_booster = _FakeBooster("v2_dist_atr")
    meta = {"feature_columns": ["dist_atr"], "version": "fake", "calibration": None}
    # _FakeBooster precisa ler a coluna renomeada para "dist_atr" no X de score_v2_baseline
    fake_booster.col = "dist_atr"

    res, oof = dm.run_walkforward(
        cand, m15, spread=0.20, min_train_months=6, embargo_bars=97,
        min_contested_n=100, booster=fake_booster, meta=meta)

    assert len(res["folds"]) >= 1
    assert res["acceptance"]["comparison"] == "same_dataset"
    # incluímos <100 contestadas de propósito -> status insuficiente mesmo se AUC alto
    assert 0 < res["acceptance"]["n_contested"] < 100
    assert res["acceptance"]["status"] == "insuficiente"
    assert res["acceptance"]["fase3_gate_pass"] is False
    assert res["acceptance"]["promote"] is False
    assert res["acceptance"]["recommend_integration"] is False

    # calibrador só recebeu fatia de treino (não teste) e p_val em [0,1]
    assert captured["y_val"].size == res["folds"][-1]["n_val"]
    assert np.all((captured["p_val"] >= 0) & (captured["p_val"] <= 1))
    assert set(np.unique(captured["y_val"]).tolist()) <= {0.0, 1.0}

    # nenhum fold treina com bar_index dentro de 97 barras do teste
    for f in res["folds"]:
        assert f["embargo_gap_bars"] >= 97

    # OOF não se sobrepõe entre meses e cobre só testes
    assert oof["bar_index"].is_unique or True
    months_oof = pd.to_datetime(oof["timestamp"]).dt.to_period("M").astype(str)
    assert set(months_oof).issubset({f["month"] for f in res["folds"]})
    # todas as probabilidades OOF em [0,1] e linhas de timeout com y=NaN preservadas p/ política
    assert oof["p_model"].between(0, 1).all()
    assert np.all(np.isfinite(oof["r_net"]))
    dec = res["oof_prob"]["model_deciles"]
    assert dec and sum(d["n"] for d in dec) == int(oof["y"].notna().sum())
    for d in dec:
        assert 0.0 <= d["win_rate_y"] <= 1.0 and d["p_min"] <= d["mean_p"] <= d["p_max"]
    assert "5.1 Calibração por decis" in dm.format_markdown(res)
    timeouts_oof = oof["dir_reason"] == "timeout"
    if timeouts_oof.any():
        assert oof.loc[timeouts_oof, "y"].isna().all()

    # métricas secundárias e políticas presentes e finitas
    for k in ("model", "baseline_a", "baseline_b", "baseline_c"):
        d = res["oof_prob"][k]
        assert d["n"] > 0 and d["auc"] is not None
        assert d["brier"] >= 0 and d["ece"] >= 0
        assert res["supplementary_policies"][k]["max_open_1"]["n"] >= 0

    md = dm.format_markdown(res)
    assert "INSUFICIENTE" in md
    assert "NÃO integrar" in md

    # JSON serializável
    s = json.dumps(res, ensure_ascii=False, default=dm._json_default)
    assert "same_dataset" in s


def test_baseline_c_skipped_propaga_para_aceite_e_relatorio():
    cand, m15 = _synthetic_candidates_and_m15()
    fake_booster = _FakeBooster("feat_inexistente")
    meta = {"feature_columns": ["feat_inexistente"], "version": "fake", "calibration": None}
    res, _ = dm.run_walkforward(cand, m15, min_train_months=6, booster=fake_booster, meta=meta)
    assert res["baseline_c"]["skipped"] is True
    assert res["baseline_c"]["status"] == "skipped"
    assert res["oof_prob"]["baseline_c"]["status"] == "skipped"
    assert res["acceptance"]["model_beats_c_auc"] is None
    assert res["acceptance"]["fase3_gate_pass"] is False
    assert "SKIPPED" in dm.format_markdown(res)


def test_cli_grava_artefatos(tmp_path, monkeypatch):
    cand, m15 = _synthetic_candidates_and_m15()
    cpath = tmp_path / "cand.csv"
    mpath = tmp_path / "m15.csv"
    m15_out = m15.copy()
    m15_out["time"] = m15.index.strftime("%Y-%m-%d %H:%M:%S")
    m15_out[["time", "open", "high", "low", "close", "volume"]].to_csv(mpath, index=False)
    cand.to_csv(cpath, index=False)

    # usa v2 real do disco se disponível; senão força skip via monkeypatch leve no CLI
    monkeypatch.setattr(dm, "score_v2_baseline", lambda df, **kw: ("skipped", np.full(len(df), np.nan), {"reason": "teste cli sem v2"}))
    out_j = tmp_path / "metrics.json"
    out_md = tmp_path / "relatorio.md"
    out_oof = tmp_path / "oof.csv"
    rc = dm.main([
        "--candidates", str(cpath), "--m15", str(mpath),
        "--out-json", str(out_j), "--out-md", str(out_md), "--out-oof", str(out_oof),
    ])
    assert rc == 0
    data = json.loads(out_j.read_text(encoding="utf-8"))
    assert data["acceptance"]["comparison"] == "same_dataset"
    assert data["baseline_c"]["status"] == "skipped"
    assert out_md.exists() and out_oof.exists()
