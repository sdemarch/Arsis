from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, Engine, make_url
from sqlalchemy.orm import Session, sessionmaker

from arsis.core.config import get_settings
from arsis.core.tenant import install_tenant_context


def postgresql_url(url: str) -> URL:
    """Use psycopg 3 whatever scheme the URL was written with."""

    parsed = make_url(url)
    if parsed.get_backend_name() != "postgresql":
        raise ValueError(f"URL di database non PostgreSQL: {parsed.drivername}")
    return parsed.set(drivername="postgresql+psycopg")


def create_database_engine(url: str | None = None) -> Engine:
    settings = get_settings()
    install_tenant_context()
    return create_engine(
        postgresql_url(url or settings.database_url),
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_pool_size,
        # Neon suspends idle computes: check connections before reuse.
        pool_pre_ping=True,
        pool_recycle=300,
        # The Neon pooler runs PgBouncer in transaction mode: no server-side
        # prepared statements, which would outlive the transaction.
        connect_args={"prepare_threshold": None},
    )


@lru_cache
def get_database_engine() -> Engine:
    """Return the process-wide SQLAlchemy engine."""

    return create_database_engine()


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(
        bind=get_database_engine(),
        class_=Session,
        autoflush=False,
        expire_on_commit=False,
    )


def get_database_session() -> Iterator[Session]:
    """Yield a request session without committing service transactions implicitly."""

    with get_session_factory()() as session:
        try:
            yield session
        except Exception:
            session.rollback()
            raise
        finally:
            if session.in_transaction():
                session.rollback()


@contextmanager
def transaction(session: Session) -> Iterator[Session]:
    """Delimit a service transaction; nested implicit transactions are rejected."""

    if session.in_transaction():
        raise RuntimeError("La sessione ha già una transazione attiva")
    with session.begin():
        yield session


def dispose_database_engine() -> None:
    """Close pooled connections."""

    if get_database_engine.cache_info().currsize:
        get_database_engine().dispose()
    get_session_factory.cache_clear()
    get_database_engine.cache_clear()


def database_is_ready(engine: Engine) -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:  # pragma: no cover - driver errors vary
        return False
