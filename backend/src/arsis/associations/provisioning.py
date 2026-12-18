"""Create an association with its default catalogues (idempotent).

Runs as ``arsis_platform`` (PLATFORM_DATABASE_URL), which sees every association, so
every query filters on the association explicitly. Deploys run it after Liquibase:
the configured association (ASSOCIATION_SLUG / ASSOCIATION_NAME) exists before the
API starts, and an existing one is left as it is.
"""

import argparse
import json
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from arsis.associations import defaults
from arsis.core.config import get_settings
from arsis.core.database import create_database_engine, transaction
from arsis.core.tenant import association_context
from arsis.generated.models import (
    AccountingCategory,
    ActivityRole,
    ActivityType,
    AppSetting,
    Association,
    Instrument,
    RoleType,
    Section,
)


@dataclass(frozen=True)
class ProvisioningResult:
    association_id: int
    created: bool
    catalogues_created: bool


def _seed_catalogues(
    session: Session, association_id: int, name: str, *, starter_catalogues: bool
) -> bool:
    has_catalogues = session.scalar(
        select(func.count()).select_from(RoleType).where(RoleType.association_id == association_id)
    )
    if has_catalogues:
        return False

    session.add_all(
        AppSetting(
            association_id=association_id,
            key=key,
            value=json.dumps(value, ensure_ascii=False),
            description=description,
        )
        for key, value, description in defaults.app_settings(name)
    )
    session.add_all(
        RoleType(
            association_id=association_id,
            code=code,
            name=role_name,
            plural_name=plural,
            description=description,
            is_system=True,
            display_order=(index + 1) * 10,
        )
        for index, (code, role_name, plural, description) in enumerate(defaults.ROLE_TYPES)
    )
    session.add_all(
        ActivityType(
            association_id=association_id,
            code=code,
            name=type_name,
            plural_name=plural,
            color=color,
            display_order=(index + 1) * 10,
        )
        for index, (code, type_name, plural, color) in enumerate(defaults.ACTIVITY_TYPES)
    )
    if not starter_catalogues:
        return True
    session.add_all(
        ActivityRole(
            association_id=association_id,
            name=role_name,
            description=description,
            display_order=(index + 1) * 10,
        )
        for index, (role_name, description) in enumerate(defaults.ACTIVITY_ROLES)
    )
    sections = {
        section_name: Section(
            association_id=association_id,
            name=section_name,
            is_active=True,
            display_order=index + 1,
        )
        for index, section_name in enumerate(defaults.SECTIONS)
    }
    session.add_all(sections.values())
    # Role types are referenced by the accounting categories, sections by instruments.
    session.flush()
    session.add_all(
        Instrument(
            association_id=association_id,
            name=instrument_name,
            section_id=sections[section_name].id,
            is_active=True,
            display_order=index + 1,
        )
        for index, (instrument_name, section_name) in enumerate(defaults.INSTRUMENTS)
    )
    session.add_all(
        AccountingCategory(
            association_id=association_id,
            name=category_name,
            direction=direction,
            required_person_role=role,
            course_required=course_required,
            color=color,
            is_active=True,
            display_order=(index + 1) * 10,
        )
        for index, (category_name, direction, role, course_required, color) in enumerate(
            defaults.ACCOUNTING_CATEGORIES
        )
    )
    return True


def provision_association(
    session: Session, *, slug: str, name: str, starter_catalogues: bool = True
) -> ProvisioningResult:
    """Create the association if missing and seed its catalogues if it has none.

    Settings, role types and activity types are always created: the application
    relies on them. ``starter_catalogues`` adds the editable examples (sections,
    instruments, activity roles, accounting categories).
    """

    with transaction(session):
        existing = session.scalar(select(Association.id).where(Association.slug == slug))
        created = existing is None
        if existing is None:
            association = Association(slug=slug, name=name.strip())
            session.add(association)
            session.flush()
            existing = association.id

    # A fresh transaction, so the tenant context of its begin names this association.
    with association_context(existing), transaction(session):
        catalogues_created = _seed_catalogues(
            session, existing, name.strip(), starter_catalogues=starter_catalogues
        )
    return ProvisioningResult(existing, created, catalogues_created)


def _parse_args(arguments: Sequence[str] | None) -> argparse.Namespace:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--slug", default=settings.association_slug)
    parser.add_argument("--name", default=settings.association_name)
    return parser.parse_args(arguments)


def main(arguments: Sequence[str] | None = None) -> None:
    options = _parse_args(arguments)
    url = get_settings().platform_database_url
    if not url:
        raise SystemExit("PLATFORM_DATABASE_URL non impostato")
    engine = create_database_engine(url)
    try:
        with Session(engine, autoflush=False, expire_on_commit=False) as session:
            result = provision_association(session, slug=options.slug, name=options.name)
    finally:
        engine.dispose()
    state = "creata" if result.created else "già presente"
    catalogues = "cataloghi creati" if result.catalogues_created else "cataloghi già presenti"
    print(f"Associazione {options.slug!r} (id {result.association_id}) {state}; {catalogues}.")


if __name__ == "__main__":
    main()
