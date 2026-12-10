"""Family groups: siblings share a family, which drives the sibling discount.

A family has no data of its own. Linking two people puts them in the same family,
merging two families when both already have one; a family left with a single
member is dissolved. Every change re-applies the discount rules to the active
enrollments of everyone involved.
"""

from collections.abc import Sequence

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from arsis.audit.service import record_audit_event
from arsis.core.database import transaction
from arsis.core.errors import ConflictError, ResourceNotFoundError
from arsis.discounts.pricing import EnrollmentPricingService
from arsis.generated.models import Family, Person


class FamilyService:
    def __init__(self, pricing: EnrollmentPricingService | None = None) -> None:
        self._pricing = pricing or EnrollmentPricingService()

    def members(self, session: Session, person_id: int) -> Sequence[Person]:
        """The other people in this person's family."""
        person = self._person(session, person_id)
        if person.family_id is None:
            return []
        return session.scalars(
            select(Person)
            .where(Person.family_id == person.family_id, Person.id != person.id)
            .order_by(Person.last_name, Person.first_name, Person.id)
        ).all()

    def link(self, session: Session, *, person_id: int, other_id: int, actor_id: int) -> None:
        if person_id == other_id:
            raise ConflictError(
                "Una persona non può essere familiare di se stessa", code="INVALID_FAMILY_LINK"
            )
        with transaction(session):
            person = self._person(session, person_id)
            other = self._person(session, other_id)
            if other.archived_at is not None:
                raise ConflictError(
                    "La persona selezionata è archiviata", code="INVALID_FAMILY_LINK"
                )
            if person.family_id is not None and person.family_id == other.family_id:
                return
            if person.family_id is None and other.family_id is None:
                family = Family(created_by=actor_id)
                session.add(family)
                session.flush()
                family_id = family.id
                person.family_id = other.family_id = family_id
                affected = {person.id, other.id}
            elif other.family_id is None:
                assert person.family_id is not None
                family_id = other.family_id = person.family_id
                affected = {person.id, other.id}
            elif person.family_id is None:
                family_id = person.family_id = other.family_id
                affected = {person.id, other.id}
            else:
                family_id = person.family_id
                merged_from = other.family_id
                affected = set(
                    session.scalars(select(Person.id).where(Person.family_id == merged_from))
                ) | {person.id}
                session.execute(
                    update(Person)
                    .where(Person.family_id == merged_from)
                    .values(family_id=family_id)
                )
                session.expire_all()
            session.flush()
            record_audit_event(
                session,
                action="person.family_linked",
                entity_type="person",
                entity_id=person_id,
                user_id=actor_id,
                details={"family_id": family_id, "person_id": other_id},
            )
            self._pricing.refresh_people(session, affected, actor_id=actor_id)

    def unlink(self, session: Session, *, person_id: int, actor_id: int) -> None:
        with transaction(session):
            person = self._person(session, person_id)
            family_id = person.family_id
            if family_id is None:
                return
            remaining = list(
                session.scalars(
                    select(Person).where(Person.family_id == family_id, Person.id != person.id)
                )
            )
            person.family_id = None
            if len(remaining) == 1:
                remaining[0].family_id = None  # a single member is no longer a family
            session.flush()
            record_audit_event(
                session,
                action="person.family_unlinked",
                entity_type="person",
                entity_id=person_id,
                user_id=actor_id,
                details={"family_id": family_id},
            )
            self._pricing.refresh_people(
                session, {person.id, *(member.id for member in remaining)}, actor_id=actor_id
            )

    @staticmethod
    def _person(session: Session, person_id: int) -> Person:
        person = session.get(Person, person_id)
        if person is None:
            raise ResourceNotFoundError("Persona", person_id)
        return person
