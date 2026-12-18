"""Column types that keep the string API of the services on native PostgreSQL types.

The services were written against SQLite, where dates, instants and JSON were text.
These decorators store native ``date``, ``time``, ``timestamptz`` and ``jsonb`` while
the models keep exchanging ISO 8601 strings, so the API contract does not change:

- ``UtcTimestamp``: technical instants, read back as ``...Z`` in UTC;
- ``LocalTimestamp``: scheduled instants (activities, lessons), read back as local
  wall-clock time of the association's time zone without offset
  (``2026-05-10T20:45``), as the forms send them; the first ten characters are the
  local date. A value without offset is interpreted in that time zone.
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, time, tzinfo
from functools import lru_cache
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import ColumnElement, Date, DateTime, Time, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator

from arsis.core.config import get_settings
from arsis.core.time import to_iso8601


@lru_cache
def local_zone() -> tzinfo:
    return ZoneInfo(get_settings().app_timezone)


def parse_instant(value: str | datetime | date, *, naive_zone: tzinfo) -> datetime:
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, date):
        parsed = datetime.combine(value, time.min)
    else:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        parsed = parsed.replace(tzinfo=naive_zone)
    return parsed


class UtcTimestamp(TypeDecorator[str]):
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Dialect) -> datetime | None:
        return None if value is None else parse_instant(value, naive_zone=UTC)

    def process_result_value(self, value: Any, dialect: Dialect) -> str | None:
        return None if value is None else to_iso8601(value)


class LocalTimestamp(TypeDecorator[str]):
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Dialect) -> datetime | None:
        return None if value is None else parse_instant(value, naive_zone=local_zone())

    def process_result_value(self, value: Any, dialect: Dialect) -> str | None:
        if value is None:
            return None
        local = value.astimezone(local_zone()).replace(tzinfo=None)
        return str(local.isoformat(timespec="seconds" if local.second else "minutes"))


class IsoDate(TypeDecorator[str]):
    impl = Date
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Dialect) -> date | None:
        if value is None or isinstance(value, date):
            return value
        return date.fromisoformat(str(value).strip()[:10])

    def process_result_value(self, value: Any, dialect: Dialect) -> str | None:
        return None if value is None else value.isoformat()


class IsoTime(TypeDecorator[str]):
    impl = Time
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Dialect) -> time | None:
        if value is None or isinstance(value, time):
            return value
        return time.fromisoformat(str(value).strip())

    def process_result_value(self, value: Any, dialect: Dialect) -> str | None:
        if value is None:
            return None
        return str(value.isoformat(timespec="seconds" if value.second else "minutes"))


class JsonText(TypeDecorator[str]):
    """jsonb exchanged as serialized JSON text, as the services stored it in SQLite."""

    impl = JSONB
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Dialect) -> Any:
        return None if value is None else json.loads(value) if isinstance(value, str) else value

    def process_result_value(self, value: Any, dialect: Dialect) -> str | None:
        if value is None:
            return None
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def local_text(column: Any, pattern: str) -> ColumnElement[str]:
    """Format a timestamptz in the association's time zone, e.g. 'YYYY-MM-DD'."""

    return func.to_char(func.timezone(get_settings().app_timezone, column), pattern)


def local_date(column: Any) -> ColumnElement[str]:
    """Local calendar day of an instant, comparable with 'YYYY-MM-DD' strings."""

    return local_text(column, "YYYY-MM-DD")


def local_month(column: Any) -> ColumnElement[str]:
    return local_text(column, "YYYY-MM")
