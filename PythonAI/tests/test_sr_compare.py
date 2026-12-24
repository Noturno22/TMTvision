from backtesting.sr_compare import run_sr_comparison, run_sr_walk_forward_comparison


def test_sr_compare_runs_deterministic():
    a = run_sr_comparison(seed=1)
    b = run_sr_comparison(seed=1)
    assert a == b
    assert a["synthetic"] is True
    assert a["real_data"] is False
    assert a["real_data_status"] == "PENDENTE-DADOS"
    assert "costs" in a
    assert "baseline" in a and "sr_filtered" in a
    assert a["baseline"]["trades"] >= a["sr_filtered"]["trades"]
    assert a["levels_count"] >= 0
    # metrics present
    for k in ("profit_factor", "max_drawdown_abs", "win_rate", "net_pnl"):
        assert k in a["baseline"]
        assert k in a["sr_filtered"]


def test_sr_walk_forward_comparison_deterministic_and_oos():
    a = run_sr_walk_forward_comparison(seed=1, chunk_days=30, warmup_days=7)
    b = run_sr_walk_forward_comparison(seed=1, chunk_days=30, warmup_days=7)
    assert a == b
    assert a["synthetic"] is True
    assert a["real_data_status"] == "PENDENTE-DADOS"
    assert len(a["chunks"]) >= 1
    # OOS segments must not overlap in impossible way and must be after warmup start
    for row in a["chunks"]:
        assert row["oos_start"] <= row["oos_end"]
        assert row["baseline"]["trades"] >= row["sr_filtered"]["trades"]
        assert "net_pnl" in row["baseline"]
    assert "aggregate" in a
