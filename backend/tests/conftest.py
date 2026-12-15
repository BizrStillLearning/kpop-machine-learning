"""Shared fixtures. DB tests run against TEST_DATABASE_URL (a dedicated, disposable database)."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.models import ACTIVE_TABLES

DEFAULT_TEST_DB = "postgresql+psycopg://kpop:kpop_local_password@localhost:5433/kpop_test"
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_DB)

if "kpop_test" not in TEST_DATABASE_URL and os.environ.get("ALLOW_ANY_TEST_DB") != "1":
    raise RuntimeError("Refusing to run tests against a database not named *kpop_test*")


def make_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "app_env": "test",
        "database_url": TEST_DATABASE_URL,
        "musicbrainz_user_agent": "KpopMLTests/0.0 ( tests@example.invalid )",
        "spotify_client_id": "test-client-id",
        "spotify_client_secret": "test-client-secret",
        "youtube_api_key": "",
        "youtube_compliance_approved": False,
        "http_max_retries": 2,
        "rate_limit_per_minute": 0,
        "scheduler_enabled_jobs": "",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)  # type: ignore[call-arg]


@pytest.fixture
def settings() -> Settings:
    return make_settings()


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    eng = create_engine(TEST_DATABASE_URL, future=True)
    try:
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:  # pragma: no cover - environment dependent
        pytest.skip(f"test database unavailable ({TEST_DATABASE_URL}): {type(exc).__name__}")

    from alembic import command
    from alembic.config import Config

    with eng.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    cfg = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    cfg.attributes["db_url"] = TEST_DATABASE_URL
    cfg.attributes["configure_logger"] = False
    command.upgrade(cfg, "head")
    yield eng
    eng.dispose()


@pytest.fixture
def factory(engine: Engine) -> Iterator[sessionmaker[Session]]:
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {', '.join(ACTIVE_TABLES)} RESTART IDENTITY CASCADE"))
    yield sessionmaker(bind=engine, expire_on_commit=False, future=True)


@pytest.fixture
def session(factory: sessionmaker[Session]) -> Iterator[Session]:
    with factory() as s:
        yield s


@pytest.fixture
def key_pair(tmp_path: Path) -> tuple[Path, Any]:
    """SYNTHETIC EC P-256 key (.p8) for Apple Music developer-token tests."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    key = ec.generate_private_key(ec.SECP256R1())
    path = tmp_path / "AuthKey_TEST.p8"
    path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    return path, key.public_key()
