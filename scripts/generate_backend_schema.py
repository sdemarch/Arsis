"""Generate SQLAlchemy models and Pydantic DTOs from the migrated PostgreSQL schema.

Reads the schema Liquibase applied (database/changelog-pg) through SQLAlchemy
reflection, connecting with MIGRATION_DATABASE_URL from the environment or from the
profile (ARSIS_ENV_FILE, default .env.local). Dates, times, instants and JSON are
mapped to the string-based types of arsis.core.db_types.
"""

from __future__ import annotations

import argparse
import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from sqlalchemy import create_engine, inspect
from sqlalchemy import types as sqltypes
from sqlalchemy.dialects import postgresql

PROJECT_ROOT: Final = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT: Final = PROJECT_ROOT / "backend" / "src" / "arsis" / "generated"
IGNORED_TABLES: Final = {"databasechangelog", "databasechangeloglock"}
TENANT_COLUMN: Final = "association_id"
# Scheduled instants: exchanged with the offset of the association's time zone.
LOCAL_INSTANTS: Final = {"starts_at", "ends_at"}


@dataclass(frozen=True)
class Column:
    name: str
    python_type: str
    sqlalchemy_type: str
    nullable: bool
    default: str | None
    primary_key: bool


@dataclass(frozen=True)
class ForeignKeyDefinition:
    columns: tuple[str, ...]
    target_table: str
    target_columns: tuple[str, ...]
    on_delete: str | None


@dataclass(frozen=True)
class TableDefinition:
    name: str
    columns: tuple[Column, ...]
    foreign_keys: tuple[ForeignKeyDefinition, ...]

    def single_foreign_key(self, column: str) -> ForeignKeyDefinition | None:
        for foreign_key in self.foreign_keys:
            if foreign_key.columns == (column,):
                return foreign_key
        return None

    @property
    def composite_foreign_keys(self) -> tuple[ForeignKeyDefinition, ...]:
        return tuple(fk for fk in self.foreign_keys if len(fk.columns) > 1)


def class_name(table_name: str) -> str:
    # Irregular plurals; "series" is the same in the singular.
    exceptions = {"people": "person", "series": "series"}
    words = table_name.split("_")
    last = words[-1]
    if last in exceptions:
        last = exceptions[last]
    elif last.endswith("ies"):
        last = last[:-3] + "y"
    elif last.endswith("sses"):
        last = last[:-2]
    elif last.endswith("s") and not last.endswith("ss"):
        last = last[:-1]
    words[-1] = last
    return "".join(word.capitalize() for word in words)


def map_type(column_name: str, column_type: sqltypes.TypeEngine[object]) -> tuple[str, str]:
    if isinstance(column_type, postgresql.JSONB):
        return "str", "JsonText"
    if isinstance(column_type, sqltypes.DateTime):
        return "str", "LocalTimestamp" if column_name in LOCAL_INSTANTS else "UtcTimestamp"
    if isinstance(column_type, sqltypes.Date):
        return "str", "IsoDate"
    if isinstance(column_type, sqltypes.Time):
        return "str", "IsoTime"
    if isinstance(column_type, sqltypes.Boolean):
        return "bool", "Boolean"
    if isinstance(column_type, sqltypes.BigInteger):
        return "int", "BigInteger"
    if isinstance(column_type, sqltypes.Integer):
        return "int", "Integer"
    if isinstance(column_type, sqltypes.Numeric):
        precision, scale = column_type.precision, column_type.scale
        if precision is not None:
            return "Decimal", f"Numeric({precision}, {scale or 0})"
        return "Decimal", "Numeric"
    if isinstance(column_type, sqltypes.Float):
        return "float", "Float"
    if isinstance(column_type, sqltypes.LargeBinary):
        return "bytes", "LargeBinary"
    if isinstance(column_type, sqltypes.String):
        return "str", "Text"
    raise ValueError(f"Tipo non gestito per {column_name}: {column_type!r}")


def read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def database_url(explicit: str | None) -> str:
    profile = PROJECT_ROOT / os.environ.get("ARSIS_ENV_FILE", ".env.local")
    url = (
        explicit
        or os.environ.get("MIGRATION_DATABASE_URL")
        or read_env(profile).get("MIGRATION_DATABASE_URL")
    )
    if not url:
        raise SystemExit(f"MIGRATION_DATABASE_URL non impostato (ambiente o {profile.name}).")
    for scheme in ("postgresql://", "postgres://"):
        if url.startswith(scheme):
            return "postgresql+psycopg://" + url[len(scheme) :]
    return url


def read_schema(url: str) -> tuple[tuple[TableDefinition, ...], str]:
    engine = create_engine(url)
    try:
        inspector = inspect(engine)
        definitions: list[TableDefinition] = []
        for table_name in sorted(inspector.get_table_names()):
            if table_name.casefold() in IGNORED_TABLES:
                continue
            primary_key = tuple(inspector.get_pk_constraint(table_name)["constrained_columns"])
            # The ORM identifies tenant rows by their own key: RLS already scopes every
            # session to one association, so association_id stays out of the mapper key.
            mapper_key = tuple(c for c in primary_key if c != TENANT_COLUMN) or primary_key
            columns = []
            for column in inspector.get_columns(table_name):
                python_type, sqlalchemy_type = map_type(column["name"], column["type"])
                columns.append(
                    Column(
                        name=column["name"],
                        python_type=python_type,
                        sqlalchemy_type=sqlalchemy_type,
                        nullable=bool(column["nullable"]),
                        default=column["default"],
                        primary_key=column["name"] in mapper_key,
                    )
                )
            foreign_keys = tuple(
                sorted(
                    (
                        ForeignKeyDefinition(
                            columns=tuple(fk["constrained_columns"]),
                            target_table=fk["referred_table"],
                            target_columns=tuple(fk["referred_columns"]),
                            on_delete=(fk.get("options") or {}).get("ondelete"),
                        )
                        for fk in inspector.get_foreign_keys(table_name)
                    ),
                    key=lambda fk: (fk.columns, fk.target_table),
                )
            )
            definitions.append(TableDefinition(table_name, tuple(columns), foreign_keys))
    finally:
        engine.dispose()

    fingerprint = hashlib.sha256(repr(definitions).encode("utf-8")).hexdigest()[:16]
    return tuple(definitions), fingerprint


def python_and_sqlalchemy_types(column: Column) -> tuple[str, str]:
    return column.python_type, column.sqlalchemy_type


def column_annotation(column: Column, *, force_optional: bool = False) -> str:
    python_type, _ = python_and_sqlalchemy_types(column)
    if column.nullable or force_optional:
        return f"{python_type} | None"
    return python_type


def render_model_column(table: TableDefinition, column: Column) -> str:
    annotation = f"{column.python_type} | None" if column.nullable else column.python_type
    arguments = [column.sqlalchemy_type]
    foreign_key = table.single_foreign_key(column.name)
    if foreign_key:
        options = ""
        if foreign_key.on_delete:
            options = f", ondelete={foreign_key.on_delete!r}"
        target = f"{foreign_key.target_table}.{foreign_key.target_columns[0]}"
        arguments.append(f"ForeignKey({target!r}{options})")

    options = [f"primary_key={column.primary_key!r}", f"nullable={column.nullable!r}"]
    if column.default is not None:
        options.append(f"server_default=text({column.default!r})")
    call_arguments = ", ".join([*arguments, *options])
    return f"    {column.name}: Mapped[{annotation}] = mapped_column({call_arguments})"


def render_table_args(table: TableDefinition) -> list[str]:
    composite = table.composite_foreign_keys
    if not composite:
        return []
    lines = ["    __table_args__ = ("]
    for foreign_key in composite:
        targets = [f"{foreign_key.target_table}.{name}" for name in foreign_key.target_columns]
        options = f", ondelete={foreign_key.on_delete!r}" if foreign_key.on_delete else ""
        lines.append(
            f"        ForeignKeyConstraint({list(foreign_key.columns)!r}, {targets!r}{options}),"
        )
    lines.extend(["    )", ""])
    return lines


def render_models(tables: tuple[TableDefinition, ...], fingerprint: str) -> str:
    used_types = {
        column.sqlalchemy_type.split("(")[0] for table in tables for column in table.columns
    }
    custom_types = sorted(used_types & CUSTOM_TYPES)
    imports = used_types - CUSTOM_TYPES
    if any(table.single_foreign_key(c.name) for table in tables for c in table.columns):
        imports.add("ForeignKey")
    if any(table.composite_foreign_keys for table in tables):
        imports.add("ForeignKeyConstraint")
    if any(column.default is not None for table in tables for column in table.columns):
        imports.add("text")
    sqlalchemy_imports = ", ".join(sorted(imports))
    needs_decimal = any(
        python_and_sqlalchemy_types(column)[0] == "Decimal"
        for table in tables
        for column in table.columns
    )

    lines = [
        '"""Generated SQLAlchemy models. Do not edit by hand."""',
        "# ruff: noqa",
        "",
        "from __future__ import annotations",
        "",
    ]
    if needs_decimal:
        lines.extend(["from decimal import Decimal", ""])
    lines.extend(
        [
            f"from sqlalchemy import {sqlalchemy_imports}",
            "from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column",
            "",
            f"from arsis.core.db_types import {', '.join(custom_types)}",
            "",
            f'SCHEMA_FINGERPRINT = "{fingerprint}"',
            "",
            "",
            "class Base(DeclarativeBase):",
            "    pass",
        ]
    )

    exported_names = ["Base", "SCHEMA_FINGERPRINT"]
    for table in tables:
        model_name = class_name(table.name)
        exported_names.append(model_name)
        lines.extend(["", "", f"class {model_name}(Base):", f'    __tablename__ = "{table.name}"', ""])
        lines.extend(render_table_args(table))
        lines.extend(render_model_column(table, column) for column in table.columns)

    lines.extend(["", "", f"__all__ = {exported_names!r}"])
    return "\n".join(lines) + "\n"


CUSTOM_TYPES: Final = {"IsoDate", "IsoTime", "JsonText", "LocalTimestamp", "UtcTimestamp"}

SERVER_MANAGED_FIELDS: Final = {
    TENANT_COLUMN,
    "created_at",
    "created_by",
    "updated_at",
    "updated_by",
    "archived_at",
    "archived_by",
    "version",
}


def create_columns(table: TableDefinition) -> tuple[Column, ...]:
    return tuple(
        column
        for column in table.columns
        if column.name != "id" and column.name not in SERVER_MANAGED_FIELDS
    )


def render_dto_field(column: Column, *, update: bool = False, read: bool = False) -> str:
    annotation = column_annotation(column, force_optional=update)
    if update:
        return f"    {column.name}: {annotation} = None"
    if read:
        return f"    {column.name}: {annotation}"
    if column.nullable or column.default is not None:
        return f"    {column.name}: {annotation if column.nullable else annotation + ' | None'} = None"
    return f"    {column.name}: {annotation}"


def render_dtos(tables: tuple[TableDefinition, ...], fingerprint: str) -> str:
    needs_decimal = any(
        python_and_sqlalchemy_types(column)[0] == "Decimal"
        for table in tables
        for column in table.columns
    )
    lines = [
        '"""Generated Pydantic persistence DTOs. Do not edit by hand."""',
        "# ruff: noqa",
        "",
        "from __future__ import annotations",
        "",
    ]
    if needs_decimal:
        lines.extend(["from decimal import Decimal", ""])
    lines.extend(
        [
            "from pydantic import BaseModel, ConfigDict",
            "",
            f'SCHEMA_FINGERPRINT = "{fingerprint}"',
            "",
            "",
            "class GeneratedDTO(BaseModel):",
            '    model_config = ConfigDict(extra="forbid", from_attributes=True)',
        ]
    )

    exported_names = ["GeneratedDTO", "SCHEMA_FINGERPRINT"]
    for table in tables:
        prefix = class_name(table.name)
        create_name = f"{prefix}CreateDTO"
        update_name = f"{prefix}UpdateDTO"
        read_name = f"{prefix}ReadDTO"
        exported_names.extend([create_name, update_name, read_name])
        writable_columns = create_columns(table)
        updatable_columns = tuple(
            column for column in writable_columns if not column.primary_key
        )

        lines.extend(["", "", f"class {create_name}(GeneratedDTO):"])
        if writable_columns:
            lines.extend(render_dto_field(column) for column in writable_columns)
        else:
            lines.append("    pass")

        lines.extend(["", "", f"class {update_name}(GeneratedDTO):"])
        if updatable_columns:
            lines.extend(render_dto_field(column, update=True) for column in updatable_columns)
        else:
            lines.append("    pass")

        lines.extend(["", "", f"class {read_name}(GeneratedDTO):"])
        lines.extend(render_dto_field(column, read=True) for column in table.columns)

    lines.extend(["", "", f"__all__ = {exported_names!r}"])
    return "\n".join(lines) + "\n"


def render_init() -> str:
    return '''"""Database code generated from the migrated PostgreSQL schema."""

from .models import SCHEMA_FINGERPRINT, Base

__all__ = ["Base", "SCHEMA_FINGERPRINT"]
'''


def synchronize(output_directory: Path, contents: dict[str, str], *, check: bool) -> bool:
    stale_files = [
        name
        for name, content in contents.items()
        if not (output_directory / name).is_file()
        or (output_directory / name).read_text(encoding="utf-8") != content
    ]
    if check:
        if stale_files:
            print("File generati non allineati: " + ", ".join(stale_files))
            return False
        print("Modelli SQLAlchemy e DTO Pydantic allineati allo schema.")
        return True

    output_directory.mkdir(parents=True, exist_ok=True)
    for name, content in contents.items():
        path = output_directory / name
        if name in stale_files:
            path.write_text(content, encoding="utf-8", newline="\n")
            print(f"Generato: {path.relative_to(PROJECT_ROOT)}")
    if not stale_files:
        print("Nessuna modifica: codice backend già allineato allo schema.")
    return True


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--url", help="URL PostgreSQL (predefinito: MIGRATION_DATABASE_URL del profilo)."
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Non scrive file e termina con errore se il codice generato non è aggiornato.",
    )
    return parser.parse_args()


def main() -> int:
    arguments = parse_arguments()
    output_directory = arguments.output.resolve()
    tables, fingerprint = read_schema(database_url(arguments.url))
    if not tables:
        raise RuntimeError("Nessuna tabella applicativa trovata nel database.")
    contents = {
        "__init__.py": render_init(),
        "models.py": render_models(tables, fingerprint),
        "schemas.py": render_dtos(tables, fingerprint),
    }
    return 0 if synchronize(output_directory, contents, check=arguments.check) else 1


if __name__ == "__main__":
    raise SystemExit(main())
