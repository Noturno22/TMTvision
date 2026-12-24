"""Minimal persistence repository for C3 decision capture."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from db.models import AIDecision


class DecisionRepository:
    def __init__(self, session: Session):
        self.session = session

    def save_decision(self, payload: dict[str, Any]) -> tuple[AIDecision, bool]:
        key = str(payload.get("idempotency_key") or "").strip()
        if key:
            existing = self.session.execute(
                select(AIDecision).where(AIDecision.idempotency_key == key)
            ).scalar_one_or_none()
            if existing is not None:
                return existing, False
        row = AIDecision(**payload)
        self.session.add(row)
        try:
            self.session.flush()
            return row, True
        except IntegrityError:
            self.session.rollback()
            if not key:
                raise
            existing = self.session.execute(
                select(AIDecision).where(AIDecision.idempotency_key == key)
            ).scalar_one_or_none()
            if existing is None:
                raise
            return existing, False

    def get_by_idempotency_key(self, key: str) -> AIDecision | None:
        return self.session.execute(
            select(AIDecision).where(AIDecision.idempotency_key == key)
        ).scalar_one_or_none()
