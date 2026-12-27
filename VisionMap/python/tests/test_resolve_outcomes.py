"""resolve_outcomes — preenche outcome/correct das decisões (P0.3 passo 3).

Cobre: regra de correct (positivo e negativo), janela aberta, sem bar_time,
histórico incompleto, idempotência, dry-run, migração de header antigo e
geração do zone_scores.json.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from VisionMap.python import resolve_outcomes, scoreboard
from VisionMap.python.scoreboard import DECISION_FIELDS

NOW = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
# âncora na barra 30 de _history (abre 2026-01-01T07:30)
BAR_TIME = "2026-01-01T07:30:00+00:00"


def _history(n: int = 120, start: str = "2026-01-01") -> pd.DataFrame:
    """M15 plano em 100.0 (range 0.8 → ATR≈0.8); a partir da barra 40 o
    close sobe para 100.6 (≥ 0.5*ATR de afastamento) → REJECT para zona
    em 100.0 ancorada na barra 30. Zona longe (200.0) → NONE."""
    idx = pd.date_range(start, periods=n, freq="15min")
    close = [100.0] * n
    for j in range(40, n):
        close[j] = 100.6
    return pd.DataFrame(
        {
            "open": [100.0] * n,
            "high": [100.4] * n,
            "low": [99.6] * n,
            "close": close,
            "volume": [10.0] * n,
        },
        index=idx,
    )


def _row(bar_time: str = BAR_TIME, *, action: str = "REJECT",
         zone_price: float = 100.0, outcome: str = "",
         correct: str = "", symbol: str = "XAUUSD") -> dict:
    row = {field: "" for field in DECISION_FIELDS}
    row.update({
        "timestamp": "2026-05-31T12:00:00+00:00",
        "bar_time": bar_time,
        "symbol": symbol,
        "timeframe": "M15",
        "zone_id": "H1",
        "zone_kind": "horizontal",
        "zone_price": str(zone_price),
        "model_version": "2",
        "features_hash": "h1",
        "features_json": "{}",
        "pred_reject": "0.7",
        "pred_none": "0.3",
        "score_setup": "0.7",
        "approve": "True",
        "action": action,
        "outcome": outcome,
        "correct": correct,
    })
    return row


def _write(rows: list[dict], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        import csv

        writer = csv.DictWriter(fh, fieldnames=list(DECISION_FIELDS))
        writer.writeheader()
        writer.writerows(rows)


def _fetch(hist: pd.DataFrame):
    def fetch(_symbol, since=None):
        return hist
    return fetch


def test_resolve_reject_and_correct_true(tmp_path: Path):
    path = tmp_path / "zone_decisions.csv"
    _write([_row(action="REJECT")], path)
    stats = resolve_outcomes.resolve_file(
        path, fetch=_fetch(_history()), now=NOW, output_dir=tmp_path / "out",
    )
    assert stats["resolvidas"] == 1
    row = scoreboard.load_rows(path)[0]
    assert row["outcome"] == "REJECT"
    assert row["correct"] == "True"


def test_correct_false_when_action_none_but_outcome_reject(tmp_path: Path):
    path = tmp_path / "zone_decisions.csv"
    _write([_row(action="NONE")], path)
    stats = resolve_outcomes.resolve_file(
        path, fetch=_fetch(_history()), now=NOW, output_dir=tmp_path / "out",
    )
    assert stats["resolvidas"] == 1
    row = scoreboard.load_rows(path)[0]
    assert row["outcome"] == "REJECT"   # evento aconteceu…
    assert row["correct"] == "False"    # …mas a ação NONE não o capturou


def test_zone_far_resolves_none_and_correct_true(tmp_path: Path):
    path = tmp_path / "zone_decisions.csv"
    _write([_row(action="NONE", zone_price=200.0)], path)
    stats = resolve_outcomes.resolve_file(
        path, fetch=_fetch(_history()), now=NOW, output_dir=tmp_path / "out",
    )
    assert stats["resolvidas"] == 1
    row = scoreboard.load_rows(path)[0]
    assert row["outcome"] == "NONE"
    assert row["correct"] == "True"


def test_young_row_not_touched(tmp_path: Path):
    path = tmp_path / "zone_decisions.csv"
    young = (NOW - timedelta(hours=1)).isoformat()
    _write([_row(bar_time=young)], path)
    stats = resolve_outcomes.resolve_file(
        path, fetch=_fetch(_history()), now=NOW, output_dir=tmp_path / "out",
    )
    assert stats["resolvidas"] == 0
    assert stats["janela_aberta"] == 1
    assert scoreboard.load_rows(path)[0]["outcome"] == ""


def test_row_without_bar_time_skipped(tmp_path: Path):
    path = tmp_path / "zone_decisions.csv"
    _write([_row(bar_time="")], path)
    stats = resolve_outcomes.resolve_file(
        path, fetch=_fetch(_history()), now=NOW, output_dir=tmp_path / "out",
    )
    assert stats["resolvidas"] == 0
    assert stats["sem_bar_time"] == 1
    assert scoreboard.load_rows(path)[0]["outcome"] == ""


def test_incomplete_label_window_waits(tmp_path: Path):
    path = tmp_path / "zone_decisions.csv"
    _write([_row()], path)
    # hist�rico termina na barra 50: �ncora 30 + 40 > 49 → n� resolve
    stats = resolve_outcomes.resolve_file(
        path, fetch=_fetch(_history(n=50)), now=NOW,
        output_dir=tmp_path / "out",
    )
    assert stats["resolvidas"] == 0
    assert stats["janela_incompleta"] == 1


def test_idempotent_second_run_changes_nothing(tmp_path: Path):
    path = tmp_path / "zone_decisions.csv"
    _write([_row(action="REJECT")], path)
    kwargs = dict(fetch=_fetch(_history()), now=NOW,
                  output_dir=tmp_path / "out")
    first = resolve_outcomes.resolve_file(path, **kwargs)
    assert first["resolvidas"] == 1
    before = path.read_bytes()
    second = resolve_outcomes.resolve_file(path, **kwargs)
    assert second["resolvidas"] == 0
    assert second["janela_aberta"] == 0
    assert path.read_bytes() == before


def test_dry_run_never_writes(tmp_path: Path):
    path = tmp_path / "zone_decisions.csv"
    _write([_row(action="REJECT")], path)
    before = path.read_bytes()
    stats = resolve_outcomes.resolve_file(
        path, fetch=_fetch(_history()), now=NOW, dry_run=True,
        output_dir=tmp_path / "out",
    )
    assert stats["resolvidas"] == 1          # avaliou…
    assert path.read_bytes() == before       # …mas n�o gravou
    assert not (tmp_path / "out").exists()


def test_migrates_old_header_without_bar_time(tmp_path: Path):
    import csv

    path = tmp_path / "zone_decisions.csv"
    old_fields = [f for f in DECISION_FIELDS if f != "bar_time"]
    row = {f: "" for f in old_fields}
    row.update({
        "timestamp": "2026-05-31T12:00:00+00:00",
        "symbol": "XAUUSD", "timeframe": "M15", "zone_id": "H1",
        "zone_kind": "horizontal", "zone_price": "100.0",
        "model_version": "2", "features_hash": "h", "features_json": "{}",
        "pred_reject": "0.7", "pred_none": "0.3", "score_setup": "0.7",
        "approve": "True", "action": "REJECT", "outcome": "", "correct": "",
    })
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=old_fields)
        writer.writeheader()
        writer.writerow(row)

    stats = resolve_outcomes.resolve_file(
        path, fetch=_fetch(_history()), now=NOW, output_dir=tmp_path / "out",
    )
    with path.open(newline="", encoding="utf-8") as fh:
        header = next(csv.reader(fh))
    assert header == list(DECISION_FIELDS)
    rows = scoreboard.load_rows(path)
    assert rows[0]["bar_time"] == ""          # linha antiga: inelegível
    assert stats["sem_bar_time"] == 1
    assert stats["resolvidas"] == 0


def test_update_scoreboard_after_resolve(tmp_path: Path):
    path = tmp_path / "zone_decisions.csv"
    out = tmp_path / "out"
    _write([_row(action="REJECT")], path)
    resolve_outcomes.resolve_file(
        path, fetch=_fetch(_history()), now=NOW, output_dir=out,
    )
    scores = json.loads((out / "zone_scores.json").read_text(encoding="utf-8"))
    assert scores[0]["zone_id"] == "H1"
    assert scores[0]["n"] == 1
    assert scores[0]["hit_rate"] == 1.0
    assert (out / "zone_scores.csv").is_file()


def test_overdue_and_horizon_helpers():
    bt = datetime(2026, 1, 1, 7, 30, tzinfo=timezone.utc)
    horizon = resolve_outcomes.outcome_horizon()
    assert horizon == timedelta(minutes=15 * (40 + 2))
    assert not resolve_outcomes.is_overdue(bt, bt + horizon - timedelta(minutes=1))
    assert resolve_outcomes.is_overdue(bt, bt + horizon)
    assert resolve_outcomes.parse_bar_time("") is None
    assert resolve_outcomes.parse_bar_time("2026.01.01 07:30:00") is None
    naive = resolve_outcomes.parse_bar_time("2026-01-01T07:30:00")
    assert naive is not None and naive.tzinfo is not None


def test_resolve_fetches_canonical_symbol(tmp_path: Path):
    """Linha XAUUSDc busca histórico como XAUUSDm (§8.14)."""
    path = tmp_path / "zone_decisions.csv"
    _write([_row(action="REJECT", symbol="XAUUSDc")], path)
    seen: list[str] = []

    def fetch(symbol, since=None):
        seen.append(symbol)
        return _history()

    stats = resolve_outcomes.resolve_file(
        path, fetch=fetch, now=NOW, output_dir=tmp_path / "out",
    )
    assert stats["resolvidas"] == 1
    assert seen == ["XAUUSDm"]
    assert scoreboard.load_rows(path)[0]["symbol"] == "XAUUSDc"  # não reescreve


def test_default_fetch_warmup_completes_with_csv(monkeypatch):
    """Frame curto do terminal (XAUUSDm a partir de 07/12) ganha warmup
    do ATR(14) via CSV canônico — sem isto o resolver trava em sem_atr."""
    import VisionMap.python.live_features as live_features
    import VisionMap.python.market_data as market_data

    since = datetime(2026, 12, 7, 1, 30, tzinfo=timezone.utc)
    since_naive = pd.Timestamp("2026-12-07 00:00:00")
    short = pd.DataFrame(
        {
            "open": [100.0] * 10, "high": [100.4] * 10,
            "low": [99.6] * 10, "close": [100.0] * 10,
            "volume": [1.0] * 10,
        },
        index=pd.date_range(since_naive, periods=10, freq="15min"),
    )

    class _ShortProvider:
        def __init__(self, csv_m15=None):
            pass

        def m15(self, symbol, count):
            return short.copy()

    calls: list[str] = []
    real_csv = market_data.load_mt5_csv

    def counting_csv(path):
        calls.append(str(path))
        return real_csv(path)

    monkeypatch.setattr(live_features, "Mt5BarsProvider", _ShortProvider)
    monkeypatch.setattr(market_data, "load_mt5_csv", counting_csv)

    df = resolve_outcomes.default_fetch("XAUUSDm", since=since)
    assert calls, "CSV canônico não foi usado p/ completar o warmup"
    lo = pd.Timestamp(df.index.min())
    if lo.tzinfo is not None:
        lo = lo.tz_convert(None)
    assert lo <= pd.Timestamp(since).tz_convert(None) - pd.Timedelta(
        minutes=15 * 14)


def test_default_fetch_skips_csv_when_frame_is_warm(monkeypatch):
    """Frame já com warmup completo: CSV não é lido (negativo do §8.14)."""
    import VisionMap.python.live_features as live_features
    import VisionMap.python.market_data as market_data

    since = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    warm = _history(n=120, start="2026-01-01")

    class _WarmProvider:
        def __init__(self, csv_m15=None):
            pass

        def m15(self, symbol, count):
            return warm.copy()

    calls: list[str] = []

    def counting_csv(path):
        calls.append(str(path))
        raise AssertionError("não deveria ler o CSV")

    monkeypatch.setattr(live_features, "Mt5BarsProvider", _WarmProvider)
    monkeypatch.setattr(market_data, "load_mt5_csv", counting_csv)

    df = resolve_outcomes.default_fetch("XAUUSDm", since=since)
    assert calls == []
    assert len(df) == len(warm)
