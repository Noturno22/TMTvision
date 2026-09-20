import run_boom_validation as rbv


def test_load_datasets_falls_back_to_synthetic(tmp_path):
    datasets, source = rbv.load_datasets(tmp_path, synthetic_bars=500)
    assert source == "SYNTHETIC"
    for key in ("M5", "M15", "H1"):
        assert key in datasets
        assert len(datasets[key]) > 0


def test_run_chunks_produces_trades_on_synthetic(tmp_path):
    datasets, _ = rbv.load_datasets(tmp_path, synthetic_bars=8000)
    from strategies.aurum.clock import default_clock_path, load_marks
    from strategies.boom.clock import server_marks_from_clock
    marks = server_marks_from_clock(load_marks(default_clock_path()))
    positions, rows, chunks = rbv.run_chunks(
        datasets["H1"], datasets["M15"], datasets["M5"], marks,
        chunk_days=2, warmup_days=1, ema_cross=False,
    )
    assert len(chunks) > 0
    assert len(rows) > 0, "H1/M15 windows truncated at seg start must not starve the engine"


def test_validate_runs_end_to_end_on_synthetic(tmp_path):
    result = rbv.validate(
        data_dir=tmp_path,
        chunk_days=2,
        warmup_days=1,
        synthetic_bars=3000,
        report_path=tmp_path / "boom-validation.md",
        scores_dir=tmp_path,
        verdicts_path=tmp_path / "verdicts.csv",
    )

    assert result["source"] == "SYNTHETIC"
    assert result["decision"] in ("APPROVED", "REJECTED")

    report = tmp_path / "boom-validation.md"
    assert report.exists()
    assert (tmp_path / "technique_scores.json").exists()
    assert (tmp_path / "technique_scores.csv").exists()
    assert (tmp_path / "verdicts.csv").exists()

    text = report.read_text(encoding="utf-8")
    assert "PENDENTE-DADOS" in text
    assert "45-min hypothesis" in text


def test_replicate_confluence_signals_writes_csv(tmp_path):
    datasets, _ = rbv.load_datasets(tmp_path, synthetic_bars=3000)
    from strategies.aurum.clock import default_clock_path, load_marks
    from strategies.boom.clock import server_marks_from_clock
    marks = server_marks_from_clock(load_marks(default_clock_path()))
    rows = rbv.replicate_confluence_signals(datasets["M5"], datasets["M15"], marks)
    assert isinstance(rows, list)
    assert all("close" in r and "signals" in r and "n" in r for r in rows)
    assert all(r["side"] in ("long", "short", None) for r in rows)
    assert all(0 <= r["n"] <= 4 for r in rows)


def test_validate_confluence_writes_signals_csv(tmp_path):
    out = tmp_path / "signals.csv"
    result = rbv.validate(
        data_dir=tmp_path, chunk_days=2, warmup_days=1, synthetic_bars=3000,
        report_path=tmp_path / "boom-validation.md",
        scores_dir=tmp_path, verdicts_path=tmp_path / "verdicts.csv",
        confluence=True, signals_path=out,
    )
    assert result["source"] == "SYNTHETIC"
    assert out.exists()
    text = out.read_text(encoding="utf-8")
    assert "close,side,signals,n" in text
