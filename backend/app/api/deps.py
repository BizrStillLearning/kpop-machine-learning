"""FastAPI dependencies."""

from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import make_session_factory


def get_session() -> Iterator[Session]:
    session = make_session_factory()()
    try:
        yield session
    finally:
        session.close()


def settings_dep() -> Settings:
    return get_settings()
