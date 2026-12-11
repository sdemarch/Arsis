"""Catalogue of the special roles of an activity and who holds them."""

from collections.abc import Sequence
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from arsis.audit.service import record_audit_event
from arsis.core.database import transaction
from arsis.core.errors import ConflictError, ImportValidationError, ResourceNotFoundError
from arsis.core.time import utc_now_iso
from arsis.core.versioning import update_versioned
from arsis.generated.models import ActivityRole, ActivityRoleAssignment, Person

_RESOURCE = "Ruolo di attività"


class ActivityRolesService:
    def list_roles(
        self, session: Session, *, include_archived: bool = False
    ) -> Sequence[ActivityRole]:
        statement = select(ActivityRole)
        if not include_archived:
            statement = statement.where(ActivityRole.archived_at.is_(None))
        return session.scalars(
            statement.order_by(
                ActivityRole.display_order, func.lower(ActivityRole.name), ActivityRole.id
            )
        ).all()

    def get_role(self, session: Session, role_id: int) -> ActivityRole:
        role = session.get(ActivityRole, role_id)
        if role is None:
            raise ResourceNotFoundError(_RESOURCE, role_id)
        return role

    def create_role(
        self, session: Session, *, values: dict[str, Any], actor_id: int
    ) -> ActivityRole:
        values = _normalized(values)
        with transaction(session):
            self._check_unique_name(session, values["name"])
            self._check_default_person(session, values.get("default_person_id"))
            last = session.scalar(select(func.max(ActivityRole.display_order))) or 0
            role = ActivityRole(
                **values, display_order=last + 10, created_by=actor_id, updated_by=actor_id
            )
            session.add(role)
            session.flush()
            record_audit_event(
                session,
                action="activity_role.created",
                entity_type="activity_role",
                entity_id=role.id,
                user_id=actor_id,
            )
        return role

    def update_role(
        self,
        session: Session,
        *,
        role_id: int,
        values: dict[str, Any],
        expected_version: int,
        actor_id: int,
    ) -> ActivityRole:
        if values.get("name") is None:
            values.pop("name", None)
        values = _normalized(values)
        with transaction(session):
            self._get_active(session, role_id)
            if "name" in values:
                self._check_unique_name(session, values["name"], exclude_id=role_id)
            if "default_person_id" in values:
                self._check_default_person(session, values["default_person_id"])
            self._update(session, role_id, values, expected_version, actor_id, action="updated")
            return self.get_role(session, role_id)

    def archive_role(
        self, session: Session, *, role_id: int, expected_version: int, actor_id: int
    ) -> ActivityRole:
        """Past assignments keep the role and the bonus recorded with it."""
        with transaction(session):
            self._get_active(session, role_id)
            self._update(
                session,
                role_id,
                {"archived_at": utc_now_iso(), "archived_by": actor_id},
                expected_version,
                actor_id,
                action="archived",
            )
            return self.get_role(session, role_id)

    # Assignments -------------------------------------------------------------------

    def assignments(
        self, session: Session, *, activity_id: int
    ) -> Sequence[ActivityRoleAssignment]:
        return session.scalars(
            select(ActivityRoleAssignment).where(ActivityRoleAssignment.activity_id == activity_id)
        ).all()

    def roles_by_person(
        self, session: Session, *, activity_id: int
    ) -> dict[int, list[ActivityRole]]:
        """The roles each person holds in the activity, in catalogue order."""
        rows = session.execute(
            select(ActivityRoleAssignment.person_id, ActivityRole)
            .join(ActivityRole, ActivityRole.id == ActivityRoleAssignment.role_id)
            .where(ActivityRoleAssignment.activity_id == activity_id)
            .order_by(ActivityRole.display_order, func.lower(ActivityRole.name), ActivityRole.id)
        ).all()
        held: dict[int, list[ActivityRole]] = {}
        for person_id, role in rows:
            held.setdefault(person_id, []).append(role)
        return held

    def role_names_of_person(self, session: Session, *, person_id: int) -> dict[int, list[str]]:
        """Names of the roles a person held, by activity."""
        rows = session.execute(
            select(ActivityRoleAssignment.activity_id, ActivityRole.name)
            .join(ActivityRole, ActivityRole.id == ActivityRoleAssignment.role_id)
            .where(ActivityRoleAssignment.person_id == person_id)
            .order_by(ActivityRole.display_order, func.lower(ActivityRole.name), ActivityRole.id)
        ).all()
        held: dict[int, list[str]] = {}
        for activity_id, name in rows:
            held.setdefault(activity_id, []).append(name)
        return held

    @staticmethod
    def default_person_name(session: Session, role: ActivityRole) -> str | None:
        if role.default_person_id is None:
            return None
        person = session.get(Person, role.default_person_id)
        return None if person is None else f"{person.first_name} {person.last_name}"

    @staticmethod
    def _check_default_person(session: Session, person_id: int | None) -> None:
        if person_id is None:
            return
        person = session.get(Person, person_id)
        if person is None or person.archived_at is not None:
            raise ImportValidationError(
                "La persona predefinita non è attiva in anagrafica",
                details={"default_person_id": person_id},
            )

    def _check_unique_name(
        self, session: Session, name: str, *, exclude_id: int | None = None
    ) -> None:
        statement = select(ActivityRole.id).where(
            func.lower(ActivityRole.name) == name.lower(), ActivityRole.archived_at.is_(None)
        )
        if exclude_id is not None:
            statement = statement.where(ActivityRole.id != exclude_id)
        if session.scalar(statement) is not None:
            raise ConflictError(
                "Esiste già un ruolo di attività con questo nome", code="ACTIVITY_ROLE_NAME_EXISTS"
            )

    def _get_active(self, session: Session, role_id: int) -> ActivityRole:
        role = self.get_role(session, role_id)
        if role.archived_at is not None:
            raise ResourceNotFoundError(_RESOURCE, role_id)
        return role

    @staticmethod
    def _update(
        session: Session,
        role_id: int,
        values: dict[str, Any],
        expected_version: int,
        actor_id: int,
        *,
        action: str,
    ) -> None:
        if not values:
            return
        values["updated_by"] = actor_id
        update_versioned(
            session,
            ActivityRole.__table__,
            resource_name=_RESOURCE,
            resource_id=role_id,
            expected_version=expected_version,
            values=values,
        )
        record_audit_event(
            session,
            action=f"activity_role.{action}",
            entity_type="activity_role",
            entity_id=role_id,
            user_id=actor_id,
            details={"fields": sorted(values)},
        )
        session.flush()
        session.expire_all()


def _normalized(values: dict[str, Any]) -> dict[str, Any]:
    values = dict(values)
    if isinstance(values.get("name"), str):
        values["name"] = values["name"].strip()
    if "description" in values:
        values["description"] = (values["description"] or "").strip() or None
    return values
