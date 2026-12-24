import pytest
sqlalchemy = pytest.importorskip("sqlalchemy")

from db.models import AIDecision, Base
from db.repository import DecisionRepository
from db.session import get_engine, reset_engine_for_tests, session_scope


def test_ai_decision_persist_and_idempotent(tmp_path, monkeypatch):
    db_url = f"sqlite:///{(tmp_path / 'c3.db').as_posix()}"
    monkeypatch.setenv("QUAN5_DB_URL", db_url)
    reset_engine_for_tests()
    engine = get_engine(db_url)
    assert engine is not None
    Base.metadata.create_all(engine)

    payload = {
        "decision_id": "dec-1",
        "run_id": "run-1",
        "symbol": "XAUUSD",
        "timeframe": "M5",
        "bar_time": "2026-01-02T12:00:00Z",
        "action": "HOLD",
        "confidence": 0.0,
        "ttl_sec": 300,
        "model_version": "aurum-decision-v1",
        "reason": "clock_not_aligned",
        "idempotency_key": "idem-1",
        "source": "aurum",
        "features_hash": "hash-1",
        "context_complete": False,
        "missing_fields_json": "[]",
        "provenance": "captured",
    }

    with session_scope(db_url) as session:
        repo = DecisionRepository(session)
        row, created = repo.save_decision(payload)
        assert created is True
        assert row.id is not None

    with session_scope(db_url) as session:
        repo = DecisionRepository(session)
        row2, created2 = repo.save_decision(payload)
        assert created2 is False
        assert row2.id == row.id

    with session_scope(db_url) as session:
        count = session.query(AIDecision).count()
        assert count == 1
    reset_engine_for_tests()
