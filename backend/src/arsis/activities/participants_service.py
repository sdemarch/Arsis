"""Attendance register of activities: every active person can be marked present."""

from collections.abc import Iterable, Mapping, Sequence
from decimal import Decimal
from typing import TypedDict, cast

from sqlalchemy.orm import Session

from arsis.activities.participants_repository import ParticipantsRepository
from arsis.activities.reimbursements import (
    ZERO,
    ReimbursementBreakdown,
    ReimbursementCalculator,
    apply_role_bonus,
    money,
)
from arsis.activities.repository import ActivitiesRepository
from arsis.activities.schemas import ActivityStatus, ActivityType, AttendanceStatus
from arsis.activity_roles.service import ActivityRolesService
from arsis.audit.service import record_audit_event
from arsis.core.database import transaction
from arsis.core.errors import ImportValidationError, ResourceNotFoundError
from arsis.core.time import utc_now_iso
from arsis.generated.models import (
    Activity,
    ActivityParticipant,
    ActivityRole,
    ActivityRoleAssignment,
    Person,
    Place,
)
from arsis.milestones.service import MilestonesService
from arsis.places.repository import PlacesRepository
from arsis.settings.service import SettingsService

# person_id, attendance, is_driver (None: unchanged), passenger_count
AttendanceRow = tuple[int, str | None, bool | None, int | None]
# role_id, person_id (None: nobody holds the role)
RoleAssignmentRow = tuple[int, int | None]


class ActivityTotals(TypedDict):
    breakdown: ReimbursementBreakdown
    driver_count: int
    passenger_count: int


class ParticipationRow(TypedDict):
    activity_id: int
    title: str
    type: ActivityType
    starts_at: str
    status: ActivityStatus
    attendance: AttendanceStatus | None
    is_driver: bool
    passenger_count: int | None
    distance_km: int | None
    reimbursement_flat: Decimal
    reimbursement_mileage: Decimal
    reimbursement_highway: Decimal
    reimbursement_role_bonus: Decimal
    reimbursement_amount: Decimal
    roles: list[str]


class RefundSummaryRow(TypedDict):
    person_id: int
    person_name: str
    rehearsal: Decimal
    concert: Decimal
    event: Decimal
    mileage: Decimal
    highway: Decimal
    distance_km: int
    total: Decimal


def _serialize(
    participant: ActivityParticipant | None, person: Person, roles: Sequence[ActivityRole] = ()
) -> dict[str, object]:
    """A register row; people with nothing recorded yet have no participant row."""
    role_names = [role.name for role in roles]
    if participant is None:
        return {
            "person_id": person.id,
            "person_name": f"{person.first_name} {person.last_name}",
            "attendance": None,
            "attendance_recorded_at": None,
            "roles": role_names,
            "version": 0,
        }
    breakdown = ReimbursementBreakdown.of(participant)
    return {
        "person_id": person.id,
        "person_name": f"{person.first_name} {person.last_name}",
        "attendance": participant.attendance,
        "attendance_recorded_at": participant.attendance_recorded_at,
        "is_driver": bool(participant.is_driver),
        "passenger_count": participant.passenger_count,
        "refund_flat_amount": breakdown.flat,
        "refund_distance_km": participant.refund_distance_km,
        "refund_bonus_pct": participant.refund_bonus_pct,
        "refund_mileage_amount": breakdown.mileage,
        "refund_highway_amount": breakdown.highway,
        "refund_role_bonus_amount": breakdown.role_bonus,
        "refund_total": breakdown.total,
        "roles": role_names,
        "version": participant.version,
    }


class ParticipantsService:
    def __init__(
        self,
        repository: ParticipantsRepository | None = None,
        activities: ActivitiesRepository | None = None,
        places: PlacesRepository | None = None,
        settings: SettingsService | None = None,
        milestones: MilestonesService | None = None,
        roles: ActivityRolesService | None = None,
    ) -> None:
        self._repository = repository or ParticipantsRepository()
        self._activities = activities or ActivitiesRepository()
        self._places = places or PlacesRepository()
        self._settings = settings or SettingsService()
        self._milestones = milestones or MilestonesService()
        self._roles = roles or ActivityRolesService()

    def list_participants(self, session: Session, *, activity_id: int) -> list[dict[str, object]]:
        activity = self._get_activity(session, activity_id)
        held = self._roles.roles_by_person(session, activity_id=activity.id)
        return [
            _serialize(participant, person, held.get(person.id, ()))
            for person, participant in self._repository.register(session, activity_id=activity.id)
        ]

    def role_slots(self, session: Session, *, activity_id: int) -> list[dict[str, object]]:
        """Every active role, plus archived ones still assigned here, with their holder."""
        activity = self._get_activity(session, activity_id)
        assigned = {
            item.role_id: item.person_id
            for item in self._roles.assignments(session, activity_id=activity.id)
        }
        slots: list[dict[str, object]] = []
        for role in self._roles.list_roles(session, include_archived=True):
            person_id = assigned.get(role.id)
            if role.archived_at is not None and person_id is None:
                continue
            person = None if person_id is None else session.get(Person, person_id)
            slots.append(
                {
                    "role_id": role.id,
                    "name": role.name,
                    "description": role.description,
                    "bonus_type": role.bonus_type,
                    "bonus_value": role.bonus_value,
                    "archived": role.archived_at is not None,
                    "person_id": person_id,
                    "person_name": None
                    if person is None
                    else f"{person.first_name} {person.last_name}",
                    "default_person_id": role.default_person_id,
                }
            )
        return slots

    def counts(
        self, session: Session, *, activity_ids: Sequence[int]
    ) -> dict[int, tuple[int, int, int]]:
        return self._repository.counts(session, activity_ids=activity_ids)

    def totals(self, session: Session, *, activity_ids: Sequence[int]) -> dict[int, ActivityTotals]:
        """Recorded reimbursements, drivers and passengers per activity."""
        totals: dict[int, ActivityTotals] = {}
        for participant in self._repository.present_on_activities(
            session, activity_ids=activity_ids
        ):
            row = totals.setdefault(
                participant.activity_id,
                {"breakdown": ReimbursementBreakdown(), "driver_count": 0, "passenger_count": 0},
            )
            row["breakdown"] = row["breakdown"] + ReimbursementBreakdown.of(participant)
            if participant.is_driver:
                row["driver_count"] += 1
                row["passenger_count"] += participant.passenger_count or 0
        return totals

    def save_attendance(
        self,
        session: Session,
        *,
        activity_id: int,
        rows: Iterable[AttendanceRow],
        actor_id: int,
        roles: Iterable[RoleAssignmentRow] = (),
    ) -> int:
        with transaction(session):
            activity = self._get_activity(session, activity_id)
            register = {
                person.id: participant
                for person, participant in self._repository.register(
                    session, activity_id=activity.id
                )
            }
            participants = {
                person_id: participant
                for person_id, participant in register.items()
                if participant is not None
            }
            normalized: list[AttendanceRow] = []
            seen: set[int] = set()
            for person_id, attendance, is_driver, passenger_count in rows:
                if person_id in seen:
                    raise ImportValidationError(
                        "La stessa persona è presente più volte nel registro",
                        details={"person_id": person_id},
                    )
                if person_id not in register:
                    raise ImportValidationError(
                        "La persona non è attiva in anagrafica",
                        details={"person_id": person_id},
                    )
                seen.add(person_id)
                normalized.append((person_id, attendance, is_driver, passenger_count))
            role_changes = list(roles)
            affected = self._assign_roles(
                session, activity=activity, register=register, rows=role_changes, actor_id=actor_id
            )
            held = self._roles.roles_by_person(session, activity_id=activity.id)
            calculator = ReimbursementCalculator(self._settings.get_refund_rules(session))
            place = self._place_of(session, activity)
            now = utc_now_iso()
            for person_id, attendance, is_driver, passenger_count in normalized:
                existing = participants.get(person_id)
                if existing is None:
                    if attendance is None:
                        continue
                    existing = self._open_row(
                        session, activity_id=activity.id, person_id=person_id, actor_id=actor_id
                    )
                    participants[person_id] = existing
                participant = existing
                driver = bool(participant.is_driver) if is_driver is None else is_driver
                if attendance != "present":
                    driver = False
                if not driver:
                    passengers = None
                elif is_driver is None and passenger_count is None:
                    passengers = participant.passenger_count
                else:
                    passengers = passenger_count or 0
                if (
                    participant.attendance == attendance
                    and bool(participant.is_driver) == driver
                    and participant.passenger_count == passengers
                ):
                    # Unchanged rows keep the reimbursement recorded at the time.
                    continue
                if participant.attendance != attendance:
                    participant.attendance = attendance
                    participant.attendance_recorded_at = now if attendance is not None else None
                    participant.attendance_recorded_by = (
                        actor_id if attendance is not None else None
                    )
                participant.is_driver = driver
                participant.passenger_count = passengers
                calculator.apply(participant, activity, place, held.get(person_id, ()))
                participant.updated_by = actor_id
                participant.version += 1
            # A role given or taken away changes only the bonus, on the flat amount recorded.
            for person_id in affected:
                existing = participants.get(person_id)
                if existing is not None and apply_role_bonus(existing, held.get(person_id, ())):
                    existing.updated_by = actor_id
                    existing.version += 1
            self._check_passengers(participants.values())
            session.flush()
            self.sync_milestones(session, actor_id=actor_id)
            record_audit_event(
                session,
                action="activity_attendance.recorded",
                entity_type="activity",
                entity_id=activity.id,
                user_id=actor_id,
                details={"rows": len(normalized), "roles": len(role_changes)},
            )
        return len(normalized)

    def _assign_roles(
        self,
        session: Session,
        *,
        activity: Activity,
        register: Mapping[int, ActivityParticipant | None],
        rows: Sequence[RoleAssignmentRow],
        actor_id: int,
    ) -> set[int]:
        """Set who holds each listed role; returns the people whose roles changed."""
        if not rows:
            return set()
        current = {
            item.role_id: item for item in self._roles.assignments(session, activity_id=activity.id)
        }
        affected: set[int] = set()
        for role_id, person_id in rows:
            role = session.get(ActivityRole, role_id)
            if role is None:
                raise ImportValidationError(
                    "Il ruolo indicato non esiste", details={"role_id": role_id}
                )
            assignment = current.get(role_id)
            if assignment is not None and assignment.person_id == person_id:
                continue
            if person_id is None:
                if assignment is not None:
                    affected.add(assignment.person_id)
                    session.delete(assignment)
                continue
            if role.archived_at is not None:
                raise ImportValidationError(
                    "Il ruolo è archiviato e non può essere assegnato",
                    details={"role_id": role_id},
                )
            if person_id not in register:
                raise ImportValidationError(
                    "La persona non è attiva in anagrafica", details={"person_id": person_id}
                )
            if assignment is None:
                session.add(
                    ActivityRoleAssignment(
                        activity_id=activity.id,
                        role_id=role_id,
                        person_id=person_id,
                        created_by=actor_id,
                        updated_by=actor_id,
                    )
                )
            else:
                affected.add(assignment.person_id)
                assignment.person_id = person_id
                assignment.updated_at = utc_now_iso()
                assignment.updated_by = actor_id
            affected.add(person_id)
        session.flush()
        return affected

    def _open_row(
        self, session: Session, *, activity_id: int, person_id: int, actor_id: int
    ) -> ActivityParticipant:
        """The row holding a person's attendance, created on first recording."""
        participant = self._repository.get_by_person(
            session, activity_id=activity_id, person_id=person_id
        )
        if participant is None:
            participant = ActivityParticipant(
                activity_id=activity_id,
                person_id=person_id,
                source="manual",
                created_by=actor_id,
                updated_by=actor_id,
                # Bumped to 1 by the attendance write that follows (a new row always changes).
                version=0,
            )
            session.add(participant)
        else:
            # A row removed under the former convocation flow: start again from blank.
            participant.archived_at = None
            participant.archived_by = None
        participant.attendance = None
        participant.attendance_recorded_at = None
        participant.attendance_recorded_by = None
        participant.is_driver = False
        participant.passenger_count = None
        return participant

    def has_recorded_attendance(self, session: Session, *, activity_id: int) -> bool:
        return bool(self._repository.present_on_activities(session, activity_ids=[activity_id]))

    def recalculate(self, session: Session, *, activity: Activity, actor_id: int) -> int:
        """Re-snapshot present participants with the current rules (caller's transaction)."""
        calculator = ReimbursementCalculator(self._settings.get_refund_rules(session))
        place = self._place_of(session, activity)
        held = self._roles.roles_by_person(session, activity_id=activity.id)
        updated = 0
        for participant in self._repository.present_on_activities(
            session, activity_ids=[activity.id]
        ):
            calculator.apply(participant, activity, place, held.get(participant.person_id, ()))
            participant.updated_by = actor_id
            participant.version += 1
            updated += 1
        session.flush()
        self.sync_milestones(session, actor_id=actor_id)
        return updated

    def sync_milestones(self, session: Session, *, actor_id: int) -> None:
        """Log milestones reached or lost after attendance changes (RB-20, caller's transaction)."""
        self._milestones.sync_achievements(session, actor_id=actor_id)

    def _place_of(self, session: Session, activity: Activity) -> Place | None:
        if activity.place_id is None:
            return None
        return self._places.get_place(session, activity.place_id, active_only=False)

    @staticmethod
    def _check_passengers(participants: Iterable[ActivityParticipant]) -> None:
        present = [p for p in participants if p.attendance == "present"]
        drivers = [p for p in present if p.is_driver]
        passengers = sum(p.passenger_count or 0 for p in drivers)
        available = len(present) - len(drivers)
        if passengers > available:
            raise ImportValidationError(
                "I passeggeri indicati superano i presenti che non guidano",
                details={"passengers": passengers, "available": available},
            )

    def participations(self, session: Session, *, person_id: int) -> list[ParticipationRow]:
        held = self._roles.role_names_of_person(session, person_id=person_id)
        return [
            self._participation(participant, activity, held.get(activity.id, []))
            for participant, activity in self._repository.participations(
                session, person_id=person_id
            )
        ]

    @staticmethod
    def _participation(
        participant: ActivityParticipant, activity: Activity, roles: list[str]
    ) -> ParticipationRow:
        breakdown = ReimbursementBreakdown.of(participant)
        return {
            "activity_id": activity.id,
            "title": activity.title,
            "type": cast(ActivityType, activity.type),
            "starts_at": activity.starts_at,
            "status": cast(ActivityStatus, activity.status),
            "attendance": cast(AttendanceStatus | None, participant.attendance),
            "is_driver": bool(participant.is_driver),
            "passenger_count": participant.passenger_count,
            "distance_km": participant.refund_distance_km,
            "reimbursement_flat": breakdown.flat,
            "reimbursement_mileage": breakdown.mileage,
            "reimbursement_highway": breakdown.highway,
            "reimbursement_role_bonus": breakdown.role_bonus,
            "reimbursement_amount": breakdown.total,
            "roles": roles,
        }

    def refund_summary(self, session: Session) -> list[RefundSummaryRow]:
        rows: dict[int, RefundSummaryRow] = {}
        for participant, activity, person in self._repository.present_participations(session):
            row = rows.setdefault(
                person.id,
                {
                    "person_id": person.id,
                    "person_name": f"{person.first_name} {person.last_name}",
                    "rehearsal": ZERO,
                    "concert": ZERO,
                    "event": ZERO,
                    "mileage": ZERO,
                    "highway": ZERO,
                    "distance_km": 0,
                    "total": ZERO,
                },
            )
            breakdown = ReimbursementBreakdown.of(participant)
            activity_type = cast(ActivityType, activity.type)
            # A role bonus belongs to its activity, so it adds to that type's column.
            row[activity_type] = money(row[activity_type] + breakdown.flat + breakdown.role_bonus)
            row["mileage"] = money(row["mileage"] + breakdown.mileage)
            row["highway"] = money(row["highway"] + breakdown.highway)
            row["distance_km"] += participant.refund_distance_km or 0
            row["total"] = money(row["total"] + breakdown.total)
        return list(rows.values())

    def _get_activity(self, session: Session, activity_id: int) -> Activity:
        activity = self._activities.get_activity(session, activity_id)
        if activity is None:
            raise ResourceNotFoundError("Attività", activity_id)
        return activity
