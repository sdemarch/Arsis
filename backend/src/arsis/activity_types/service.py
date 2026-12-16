"""Catalogue of activity types.

Every type can be renamed, recoloured, reordered and archived: no behaviour is tied to a
specific type. Codes never change, because activities, refund rules and milestones refer
to them. Archived types stay on the activities that use them but are no longer offered
for new ones; the last active type cannot be archived.
"""

from collections.abc import Sequence
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from arsis.audit.service import record_audit_event
from arsis.core.database import transaction
from arsis.core.errors import ConflictError, ImportValidationError, ResourceNotFoundError
from arsis.core.time import utc_now_iso
from arsis.core.versioning import update_versioned
from arsis.generated.models import Activity, ActivityType
from arsis.roles.service import slugify

_RESOURCE = "Tipologia di attività"
_MAX_CODE = 50


class ActivityTypesService:
    def list_types(
        self, session: Session, *, include_archived: bool = False
    ) -> Sequence[ActivityType]:
        statement = select(ActivityType)
        if not include_archived:
            statement = statement.where(ActivityType.archived_at.is_(None))
        return session.scalars(
            statement.order_by(
                ActivityType.display_order, func.lower(ActivityType.name), ActivityType.id
            )
        ).all()

    def activity_counts(self, session: Session) -> dict[str, int]:
        """Non-archived activities per type code."""
        return {
            code: count
            for code, count in session.execute(
                select(Activity.type, func.count(Activity.id))
                .where(Activity.archived_at.is_(None))
                .group_by(Activity.type)
            ).all()
        }

    def get_type(self, session: Session, type_id: int) -> ActivityType:
        activity_type = session.get(ActivityType, type_id)
        if activity_type is None:
            raise ResourceNotFoundError(_RESOURCE, type_id)
        return activity_type

    def require_active(self, session: Session, code: str) -> None:
        """For callers that assign a type to an activity."""
        found = session.scalar(
            select(ActivityType.id).where(
                ActivityType.code == code, ActivityType.archived_at.is_(None)
            )
        )
        if found is None:
            raise ConflictError(
                "La tipologia di attività indicata non è attiva",
                code="INVALID_ACTIVITY_TYPE",
                details={"type": code},
            )

    def create_type(
        self, session: Session, *, values: dict[str, Any], actor_id: int
    ) -> ActivityType:
        values = _normalized(values)
        with transaction(session):
            self._check_unique_name(session, values["name"])
            last = session.scalar(select(func.max(ActivityType.display_order))) or 0
            activity_type = ActivityType(
                **values,
                code=self._new_code(session, values["name"]),
                display_order=last + 10,
                created_by=actor_id,
                updated_by=actor_id,
            )
            session.add(activity_type)
            session.flush()
            record_audit_event(
                session,
                action="activity_type.created",
                entity_type="activity_type",
                entity_id=activity_type.id,
                user_id=actor_id,
                details={"code": activity_type.code},
            )
        return activity_type

    def update_type(
        self,
        session: Session,
        *,
        type_id: int,
        values: dict[str, Any],
        expected_version: int,
        actor_id: int,
    ) -> ActivityType:
        values = _normalized({key: value for key, value in values.items() if value is not None})
        with transaction(session):
            self._get_active(session, type_id)
            if "name" in values:
                self._check_unique_name(session, values["name"], exclude_id=type_id)
            self._update(session, type_id, values, expected_version, actor_id, action="updated")
            return self.get_type(session, type_id)

    def archive_type(
        self, session: Session, *, type_id: int, expected_version: int, actor_id: int
    ) -> ActivityType:
        """Activities of this type keep it; new activities can no longer use it."""
        with transaction(session):
            self._get_active(session, type_id)
            others = session.scalar(
                select(func.count(ActivityType.id)).where(
                    ActivityType.archived_at.is_(None), ActivityType.id != type_id
                )
            )
            if not others:
                raise ConflictError(
                    "Deve restare almeno una tipologia di attività attiva",
                    code="ACTIVITY_TYPE_LAST_ACTIVE",
                )
            self._update(
                session,
                type_id,
                {"archived_at": utc_now_iso(), "archived_by": actor_id},
                expected_version,
                actor_id,
                action="archived",
            )
            return self.get_type(session, type_id)

    def _new_code(self, session: Session, name: str) -> str:
        base = slugify(name, prefix="tipo")
        code, suffix = base, 2
        # Codes are unique across archived rows too: activities keep pointing at them.
        while session.scalar(select(ActivityType.id).where(ActivityType.code == code)):
            tail = f"-{suffix}"
            code = f"{base[: _MAX_CODE - len(tail)]}{tail}"
            suffix += 1
        return code

    def _check_unique_name(
        self, session: Session, name: str, *, exclude_id: int | None = None
    ) -> None:
        statement = select(ActivityType.id).where(
            func.lower(ActivityType.name) == name.lower(), ActivityType.archived_at.is_(None)
        )
        if exclude_id is not None:
            statement = statement.where(ActivityType.id != exclude_id)
        if session.scalar(statement) is not None:
            raise ConflictError(
                "Esiste già una tipologia di attività con questo nome",
                code="ACTIVITY_TYPE_NAME_EXISTS",
            )

    def _get_active(self, session: Session, type_id: int) -> ActivityType:
        activity_type = self.get_type(session, type_id)
        if activity_type.archived_at is not None:
            raise ResourceNotFoundError(_RESOURCE, type_id)
        return activity_type

    @staticmethod
    def _update(
        session: Session,
        type_id: int,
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
            ActivityType.__table__,
            resource_name=_RESOURCE,
            resource_id=type_id,
            expected_version=expected_version,
            values=values,
        )
        record_audit_event(
            session,
            action=f"activity_type.{action}",
            entity_type="activity_type",
            entity_id=type_id,
            user_id=actor_id,
            details={"fields": sorted(values)},
        )
        session.flush()
        session.expire_all()


def _normalized(values: dict[str, Any]) -> dict[str, Any]:
    values = dict(values)
    for key in ("name", "plural_name"):
        if isinstance(values.get(key), str):
            values[key] = values[key].strip()
            if not values[key]:
                raise ImportValidationError("Nome e plurale sono obbligatori")
    return values
