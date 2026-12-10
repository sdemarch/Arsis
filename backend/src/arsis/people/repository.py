"""Persistence operations for the people registry."""

from collections.abc import Sequence

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from arsis.generated.models import Person, PersonRole


class PeopleRepository:
    """Thin SQLAlchemy repository; transaction ownership stays in the service."""

    def get_person(
        self, session: Session, person_id: int, *, include_archived: bool = False
    ) -> Person | None:
        statement = select(Person).where(Person.id == person_id)
        if not include_archived:
            statement = statement.where(Person.archived_at.is_(None))
        return session.scalar(statement)

    def list_people(
        self,
        session: Session,
        *,
        search: str | None = None,
        include_archived: bool = False,
        role: str | None = None,
    ) -> Sequence[Person]:
        statement: Select[tuple[Person]] = select(Person)
        if role:
            # People who currently hold the role (active, not ended).
            statement = statement.where(
                select(PersonRole.id)
                .where(
                    PersonRole.person_id == Person.id,
                    PersonRole.role_type == role,
                    PersonRole.status == "active",
                    PersonRole.end_date.is_(None),
                    PersonRole.archived_at.is_(None),
                )
                .exists()
            )
        if not include_archived:
            statement = statement.where(Person.archived_at.is_(None))
        # Every word must match some field, so "Anna Neri" finds Anna Neri.
        for term in (search or "").casefold().split():
            pattern = f"%{term}%"
            statement = statement.where(
                or_(
                    func.lower(Person.first_name).like(pattern),
                    func.lower(Person.last_name).like(pattern),
                    func.lower(Person.email).like(pattern),
                    func.lower(Person.tax_code).like(pattern),
                )
            )
        statement = statement.order_by(
            func.lower(Person.last_name), func.lower(Person.first_name), Person.id
        )
        return session.scalars(statement).all()

    def next_progressive_number(self, session: Session) -> int:
        """Highest number in use plus one; people are archived, never deleted."""
        current = session.scalar(select(func.max(Person.progressive_number)))
        return (current or 0) + 1

    def add_person(self, session: Session, person: Person) -> Person:
        session.add(person)
        return person

    def get_role(
        self, session: Session, role_id: int, *, include_archived: bool = False
    ) -> PersonRole | None:
        statement = select(PersonRole).where(PersonRole.id == role_id)
        if not include_archived:
            statement = statement.where(PersonRole.archived_at.is_(None))
        return session.scalar(statement)

    def list_roles(
        self,
        session: Session,
        *,
        person_id: int,
        include_archived: bool = False,
    ) -> Sequence[PersonRole]:
        statement = select(PersonRole).where(PersonRole.person_id == person_id)
        if not include_archived:
            statement = statement.where(PersonRole.archived_at.is_(None))
        return session.scalars(statement.order_by(PersonRole.start_date, PersonRole.id)).all()

    def has_active_role(
        self,
        session: Session,
        *,
        person_id: int,
        role_type: str,
        exclude_role_id: int | None = None,
    ) -> bool:
        statement = select(PersonRole.id).where(
            PersonRole.person_id == person_id,
            PersonRole.role_type == role_type,
            PersonRole.status == "active",
            PersonRole.end_date.is_(None),
            PersonRole.archived_at.is_(None),
        )
        if exclude_role_id is not None:
            statement = statement.where(PersonRole.id != exclude_role_id)
        return session.scalar(statement) is not None

    def add_role(self, session: Session, role: PersonRole) -> PersonRole:
        session.add(role)
        return role
