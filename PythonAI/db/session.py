"""DB session/engine (C3 capture)."""

from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

_ENGINE: Engine | None = None
_SESSION_FACTORY: sessionmaker[Session] | None = None


def get_database_url() -> str | None:
    url = (os.getenv("QUAN5_DB_URL") or "").strip()
    return url or None


def get_engine(url: str | None = None) -> Engine | None:
    global _ENGINE, _SESSION_FACTORY
    resolved = (url or get_database_url() or "").strip()
    if not resolved:
        return None
    if _ENGINE is None or str(_ENGINE.url) != resolved:
        kwargs = {"pool_pre_ping": True, "future": True}
        if resolved.startswith("sqlite"):
            kwargs["connect_args"] = {"check_same_thread": False}
        else:
            kwargs["pool_timeout"] = float(os.getenv("QUAN5_DB_POOL_TIMEOUT", "5"))
        _ENGINE = create_engine(resolved, **kwargs)
        _SESSION_FACTORY = sessionmaker(bind=_ENGINE, autoflush=False, autocommit=False, expire_on_commit=False)
    return _ENGINE


def get_session_factory(url: str | None = None) -> sessionmaker[Session] | None:
    engine = get_engine(url)
    if engine is None:
        return None
    return _SESSION_FACTORY


@contextmanager
def session_scope(url: str | None = None) -> Iterator[Session | None]:
    factory = get_session_factory(url)
    if factory is None:
        yield None
        return
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def reset_engine_for_tests() -> None:
    global _ENGINE, _SESSION_FACTORY
    if _ENGINE is not None:
        _ENGINE.dispose()
    _ENGINE = None
    _SESSION_FACTORY = None
