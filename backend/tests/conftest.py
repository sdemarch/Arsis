"""Tests run on PostgreSQL: the arsis_test database, migrated by Liquibase.

TEST_DATABASE_URL (arsis_app, subject to RLS like the API) and
TEST_MIGRATION_DATABASE_URL (arsis_owner, used to reset the data) come from the
environment or from the profile (.env.local by default, see .env.example). Every test
using ``database`` starts from empty tables plus the configured association with its
default catalogues, as a fresh deploy would have.
"""

import os
from collections.abc import Iterator

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from arsis.core.config import environment_files


class _TestDatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=environment_files(), env_file_encoding="utf-8", extra="ignore"
    )

    test_database_url: str
    test_migration_database_url: str


_TEST_SETTINGS = _TestDatabaseSettings()  # type: ignore[call-arg]
# The application itself (health checks, CLI helpers) must never reach another database.
os.environ["DATABASE_URL"] = _TEST_SETTINGS.test_database_url

from arsis.associations.provisioning import provision_association  # noqa: E402
from arsis.auth.rate_limit import login_rate_limiter  # noqa: E402
from arsis.core.config import get_settings  # noqa: E402
from arsis.core.database import create_database_engine  # noqa: E402
from arsis.generated.models import Base  # noqa: E402
from arsis.main import app  # noqa: E402

get_settings.cache_clear()


@pytest.fixture(autouse=True)
def reset_login_rate_limiter():
    """Failed logins of one test must not throttle the next."""
    login_rate_limiter.reset()
    yield
    login_rate_limiter.reset()


@pytest.fixture(scope="session")
def owner_engine() -> Iterator[Engine]:
    engine = create_database_engine(_TEST_SETTINGS.test_migration_database_url)
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def app_engine() -> Iterator[Engine]:
    engine = create_database_engine(_TEST_SETTINGS.test_database_url)
    yield engine
    engine.dispose()


@pytest.fixture
def database(owner_engine: Engine, app_engine: Engine) -> sessionmaker[Session]:
    """Empty tables plus the configured association; sessions connect as arsis_app."""
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with owner_engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    with Session(owner_engine, autoflush=False, expire_on_commit=False) as session:
        settings = get_settings()
        provision_association(
            session,
            slug=settings.association_slug,
            name="Associazione di test",
            # Tests build their own sections, instruments and categories.
            starter_catalogues=False,
        )
    return sessionmaker(bind=app_engine, expire_on_commit=False)


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
