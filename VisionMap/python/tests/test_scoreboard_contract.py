import csv
import json
from datetime import datetime
from pathlib import Path

from VisionMap.python import scoreboard
from VisionMap.python.feature_builder import FEATURE_COLUMNS
from VisionMap.python.scoreboard import DECISION_FIELDS, score_rows


def _row(**overrides):
    row = {field: "" for field in DECISION_FIELDS}
    row.update({
        "timestamp": "2026-12-17T00:00:00+00:00",
        "symbol": "XAUUSD",
        "timeframe": "M15",
        "zone_id": "H12",
        "zone_kind": "horizontal",
        "zone_price": "3696.3",
        "model_version": "2",
        "features_hash": "abc123",
        "features_json": json.dumps({column: 0 for column in FEATURE_COLUMNS}),
        "pred_reject": "0.71",
        "pred_none": "0.29",
        "score_setup": "0.71",
        "approve": "True",
        "action": "REJECT",
    })
    row.update(overrides)
    return row


def test_decision_fields_cover_zone_scores_contract():
    required = {
        "zone_id", "zone_price", "timestamp", "model_version", "features_hash",
        "pred_reject", "pred_none", "action", "outcome", "correct",
    }
    assert required.issubset(DECISION_FIELDS)
    assert "features_json" in DECISION_FIELDS


def test_append_decision_preserves_full_input_and_score(tmp_path: Path):
    path = tmp_path / "zone_decisions.csv"
    scoreboard.append_decision(_row(), path)
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 1
    assert json.loads(rows[0]["features_json"])["bars_since_touch"] == 0
    assert rows[0]["pred_reject"] == "0.71"
    assert rows[0]["action"] == "REJECT"


def test_update_scoreboard_reads_extended_decisions(tmp_path: Path):
    decisions = tmp_path / "zone_decisions.csv"
    scoreboard.append_decision(_row(outcome="REJECT", correct="True"), decisions)
    scores = scoreboard.update_scoreboard(decisions, tmp_path / "out")
    assert scores[0]["zone_id"] == "H12"
    assert (tmp_path / "out" / "zone_scores.csv").is_file()
    assert score_rows([_row()], last_updated="2026-12-17T00:00:00")[0]["n_total"] == 1


def test_append_decision_migrates_old_header(tmp_path: Path):
    """CSV antigo (sem bar_time) ganha a coluna antes do append (A1/A3)."""
    import csv as _csv

    path = tmp_path / "zone_decisions.csv"
    old_fields = [f for f in DECISION_FIELDS if f != "bar_time"]
    legacy = {f: "" for f in old_fields}
    legacy.update({"timestamp": "2026-12-17T00:00:00+00:00", "zone_id": "H9",
                   "action": "NONE", "outcome": "", "correct": ""})
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = _csv.DictWriter(fh, fieldnames=old_fields)
        writer.writeheader()
        writer.writerow(legacy)

    scoreboard.append_decision(_row(), path)
    with path.open(newline="", encoding="utf-8") as fh:
        rows = list(_csv.DictReader(fh))
    assert list(rows[0].keys()) == list(DECISION_FIELDS)
    assert len(rows) == 2
    assert rows[0]["zone_id"] == "H9"       # linha antiga preservada
    assert rows[0]["bar_time"] == ""        # ...com bar_time vazio
    assert rows[1]["zone_id"] == "H12"      # novo append completo


def test_ensure_columns_reads_only_header_when_current(tmp_path: Path,
                                                        monkeypatch):
    """CSV já migrado: ensure_columns não varre as linhas (append ~O(1))."""
    path = tmp_path / "zone_decisions.csv"
    scoreboard.append_decision(_row(), path)
    scoreboard.append_decision(_row(zone_id="H13"), path)

    consumed = []
    real_reader = scoreboard.csv.reader

    def counting_reader(fh, *args, **kwargs):
        for row in real_reader(fh, *args, **kwargs):
            consumed.append(row)
            yield row

    monkeypatch.setattr(scoreboard.csv, "reader", counting_reader)
    scoreboard.ensure_columns(path)
    assert len(consumed) == 1


def test_decisions_path_for_routes_tester_separately(tmp_path: Path):
    base = tmp_path / "zone_decisions.csv"
    assert scoreboard.decisions_path_for("tester", base) == (
        tmp_path / "zone_decisions_tester.csv"
    )
    for source in ("live", "", None, "terminal"):
        assert scoreboard.decisions_path_for(source, base) == base


def test_append_decisions_batches_single_ensure(tmp_path: Path, monkeypatch):
    path = tmp_path / "zone_decisions.csv"
    calls = []
    real_ensure = scoreboard.ensure_columns

    def counting(p):
        calls.append(p)
        real_ensure(p)

    monkeypatch.setattr(scoreboard, "ensure_columns", counting)
    scoreboard.append_decisions(
        [_row(zone_id="H1"), _row(zone_id="H2"), _row(zone_id="H3")], path
    )
    assert len(calls) == 1
    with path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert [r["zone_id"] for r in rows] == ["H1", "H2", "H3"]


def test_backfill_source_is_idempotent(tmp_path: Path):
    path = tmp_path / "zone_decisions.csv"
    scoreboard.append_decision(_row(symbol="XAUUSD", source=""), path)
    scoreboard.append_decision(_row(symbol="XAUUSDm", source=""), path)
    scoreboard.append_decision(_row(symbol="XAUUSD", source="live"), path)

    assert scoreboard.backfill_source(path, symbol="XAUUSD",
                                      source="tester") == 1
    assert scoreboard.backfill_source(path, symbol="XAUUSD",
                                      source="tester") == 0
    rows = scoreboard.load_rows(path)
    assert [r["source"] for r in rows] == ["tester", "", "live"]


def test_canonical_symbol_maps_cent_to_micro():
    """XAUUSDc nunca mais existe (pedido do usuário 2026-12-27, §8.14)."""
    assert scoreboard.canonical_symbol("XAUUSDc") == "XAUUSDm"
    assert scoreboard.canonical_symbol("xauusdc") == "XAUUSDm"
    assert scoreboard.canonical_symbol("XAUUSDm") == "XAUUSDm"
    assert scoreboard.canonical_symbol("XAUUSD") == "XAUUSD"
    assert scoreboard.canonical_symbol("EURUSD") == "EURUSD"
    assert scoreboard.canonical_symbol("") == ""


def test_append_decisions_never_writes_xauusdc(tmp_path: Path):
    path = tmp_path / "zone_decisions.csv"
    scoreboard.append_decisions(
        [_row(symbol="XAUUSDc"), _row(symbol="XAUUSDm"),
         _row(symbol="XAUUSD")],
        path,
    )
    rows = scoreboard.load_rows(path)
    assert [r["symbol"] for r in rows] == ["XAUUSDm", "XAUUSDm", "XAUUSD"]


def test_canonicalize_symbols_one_shot(tmp_path: Path):
    """Migração do histórico: só XAUUSDc muda; idempotente (2ª = 0)."""
    path = tmp_path / "zone_decisions.csv"
    legacy = [_row(symbol="XAUUSDc"), _row(symbol="XAUUSDm"),
              _row(symbol="XAUUSD")]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=DECISION_FIELDS)
        writer.writeheader()
        writer.writerows(legacy)

    assert scoreboard.canonicalize_symbols(path) == 1
    rows = scoreboard.load_rows(path)
    assert [r["symbol"] for r in rows] == ["XAUUSDm", "XAUUSDm", "XAUUSD"]
    assert scoreboard.canonicalize_symbols(path) == 0


def test_decisions_include_source():
    assert "source" in DECISION_FIELDS


def test_decisions_include_bar_time():
    assert "bar_time" in DECISION_FIELDS


def test_replace_with_retry_succeeds_after_transient_failures(tmp_path: Path,
                                                             monkeypatch):
    src = tmp_path / "a.tmp"
    dst = tmp_path / "a.csv"
    src.write_text("x", encoding="utf-8")
    real_replace = scoreboard.os.replace
    calls = {"n": 0}

    def flaky(a, b):
        calls["n"] += 1
        if calls["n"] <= 2:
            raise PermissionError(5, "Access is denied", str(b))
        return real_replace(a, b)

    monkeypatch.setattr(scoreboard.os, "replace", flaky)
    scoreboard.replace_with_retry(src, dst, attempts=3, delay=0.0)
    assert calls["n"] == 3
    assert dst.read_text(encoding="utf-8") == "x"
    assert not src.exists()


def test_replace_with_retry_raises_after_exhausting_attempts(tmp_path: Path,
                                                            monkeypatch):
    src = tmp_path / "a.tmp"
    dst = tmp_path / "a.csv"
    src.write_text("x", encoding="utf-8")
    calls = {"n": 0}

    def always_fail(a, b):
        calls["n"] += 1
        raise PermissionError(5, "Access is denied", str(b))

    monkeypatch.setattr(scoreboard.os, "replace", always_fail)
    try:
        scoreboard.replace_with_retry(src, dst, attempts=3, delay=0.0)
    except PermissionError:
        pass
    else:
        raise AssertionError("esperava PermissionError após esgotar tentativas")
    assert calls["n"] == 3
