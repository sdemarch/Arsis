"""Association (tenant) context of database transactions.

Every tenant table is protected by row-level security on
``arsis_current_association()``, which reads the transaction-local setting
``arsis.association_id``. Each session transaction sets it on begin with
``set_config(..., true)``: local to the transaction, so it is safe behind the Neon
pooler (PgBouncer in transaction mode), where a session ``SET`` would leak to other
clients sharing the server connection.

The association comes from ``current_association_id`` when set, otherwise from the
configured ``ASSOCIATION_SLUG``. An unknown slug leaves the setting empty: no tenant
row is visible or writable (fail closed).
"""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from sqlalchemy import event, text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session, SessionTransaction

from arsis.core.config import get_settings

current_association_id: ContextVar[int | None] = ContextVar("current_association_id", default=None)

_SET_BY_ID = text("SELECT set_config('arsis.association_id', :association_id, true)")
_SET_BY_SLUG = text(
    "SELECT set_config('arsis.association_id', "
    "coalesce((SELECT id::text FROM associations WHERE slug = :slug), ''), true)"
)


def _set_transaction_tenant(
    session: Session, _transaction: SessionTransaction, connection: Connection
) -> None:
    if connection.dialect.name != "postgresql":
        return
    association_id = current_association_id.get()
    if association_id is not None:
        connection.execute(_SET_BY_ID, {"association_id": str(association_id)})
    else:
        connection.execute(_SET_BY_SLUG, {"slug": get_settings().association_slug})


def install_tenant_context() -> None:
    if not event.contains(Session, "after_begin", _set_transaction_tenant):
        event.listen(Session, "after_begin", _set_transaction_tenant)


@contextmanager
def association_context(association_id: int) -> Iterator[None]:
    """Work in an explicit association, e.g. while provisioning it."""

    token = current_association_id.set(association_id)
    try:
        yield
    finally:
        current_association_id.reset(token)
