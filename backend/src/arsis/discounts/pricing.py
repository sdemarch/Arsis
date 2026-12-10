"""Applies the discount rules to enrollments and reads back their price.

Each enrollment keeps the annual fee agreed when it was created and at most one
discount row. A row with ``rule_id`` is automatic: it is recalculated whenever
the family situation of the student changes. A row without ``rule_id`` is a
manual override and is never changed by the rules.

When several rules match, only the one giving the largest discount applies.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from arsis.audit.service import record_audit_event
from arsis.core.time import utc_now_iso
from arsis.discounts.calculation import age_on, discount_amount
from arsis.generated.models import DiscountRule, Enrollment, EnrollmentDiscount, Person

_OPEN_END = "9999-12-31"


@dataclass(frozen=True, slots=True)
class EnrollmentPricing:
    annual_fee: Decimal | None
    discount: EnrollmentDiscount | None
    rule_name: str | None
    final_fee: Decimal | None


class EnrollmentPricingService:
    def pricing(
        self, session: Session, enrollments: Sequence[Enrollment]
    ) -> dict[int, EnrollmentPricing]:
        """Price of each enrollment, read in two queries whatever the list size."""
        ids = [enrollment.id for enrollment in enrollments]
        discounts = (
            {
                row.enrollment_id: row
                for row in session.scalars(
                    select(EnrollmentDiscount).where(
                        EnrollmentDiscount.enrollment_id.in_(ids),
                        EnrollmentDiscount.archived_at.is_(None),
                    )
                )
            }
            if ids
            else {}
        )
        rule_ids = {row.rule_id for row in discounts.values() if row.rule_id is not None}
        rule_names = (
            dict(
                session.execute(
                    select(DiscountRule.id, DiscountRule.name).where(DiscountRule.id.in_(rule_ids))
                )
                .tuples()
                .all()
            )
            if rule_ids
            else {}
        )
        result: dict[int, EnrollmentPricing] = {}
        for enrollment in enrollments:
            discount = discounts.get(enrollment.id)
            fee = enrollment.annual_fee
            reduction = (discount.amount or Decimal(0)) if discount else Decimal(0)
            final = None if fee is None else max(fee - reduction, Decimal(0))
            result[enrollment.id] = EnrollmentPricing(
                annual_fee=fee,
                discount=discount,
                rule_name=rule_names.get(discount.rule_id)
                if discount and discount.rule_id
                else None,
                final_fee=final,
            )
        return result

    def refresh_people(self, session: Session, person_ids: Iterable[int], *, actor_id: int) -> None:
        """Re-apply the rules to the active enrollments of these people and their families."""
        people = set(person_ids)
        if not people:
            return
        families = set(
            session.scalars(
                select(Person.family_id).where(Person.id.in_(people), Person.family_id.is_not(None))
            )
        )
        if families:
            people |= set(session.scalars(select(Person.id).where(Person.family_id.in_(families))))
        for enrollment in session.scalars(
            select(Enrollment).where(
                Enrollment.student_person_id.in_(people),
                Enrollment.status == "active",
                Enrollment.archived_at.is_(None),
            )
        ).all():
            self.apply_rules(session, enrollment, actor_id=actor_id)

    def apply_to_all(self, session: Session, *, actor_id: int) -> int:
        """Re-apply the current rules to every active enrollment; returns how many changed."""
        enrollments = session.scalars(
            select(Enrollment).where(
                Enrollment.status == "active", Enrollment.archived_at.is_(None)
            )
        ).all()
        return sum(
            self.apply_rules(session, enrollment, actor_id=actor_id) for enrollment in enrollments
        )

    def apply_rules(self, session: Session, enrollment: Enrollment, *, actor_id: int) -> bool:
        """Set the automatic discount of one enrollment; returns whether it changed."""
        row = self._discount_row(session, enrollment.id)
        if row is not None and row.archived_at is None and row.rule_id is None:
            return False  # manual override
        best = self._best_rule(session, enrollment)
        now = utc_now_iso()
        if best is None:
            if row is None or row.archived_at is not None:
                return False
            row.archived_at, row.archived_by = now, actor_id
            self._touch(row, actor_id, now)
            self._audit(session, enrollment.id, actor_id, None)
            return True
        rule, amount = best
        values = {
            "rule_id": rule.id,
            "type": rule.discount_type,
            "value": rule.value,
            "amount": amount,
            "reason": rule.name,
        }
        if row is None:
            session.add(
                EnrollmentDiscount(
                    enrollment_id=enrollment.id, created_by=actor_id, updated_by=actor_id, **values
                )
            )
        else:
            unchanged = row.archived_at is None and all(
                getattr(row, field) == value for field, value in values.items()
            )
            if unchanged:
                return False
            for field, value in values.items():
                setattr(row, field, value)
            row.archived_at = row.archived_by = None
            self._touch(row, actor_id, now)
        session.flush()
        self._audit(session, enrollment.id, actor_id, rule.id)
        return True

    def set_manual(
        self,
        session: Session,
        enrollment: Enrollment,
        *,
        discount_type: str,
        value: Decimal,
        reason: str | None,
        actor_id: int,
    ) -> None:
        fee = enrollment.annual_fee or Decimal(0)
        values = {
            "rule_id": None,
            "type": discount_type,
            "value": value,
            "amount": discount_amount(fee, discount_type, value),
            "reason": reason,
        }
        row = self._discount_row(session, enrollment.id)
        if row is None:
            session.add(
                EnrollmentDiscount(
                    enrollment_id=enrollment.id, created_by=actor_id, updated_by=actor_id, **values
                )
            )
        else:
            for field, field_value in values.items():
                setattr(row, field, field_value)
            row.archived_at = row.archived_by = None
            self._touch(row, actor_id, utc_now_iso())
        session.flush()
        record_audit_event(
            session,
            action="enrollment.discount_set",
            entity_type="enrollment",
            entity_id=enrollment.id,
            user_id=actor_id,
            details={"type": discount_type, "value": str(value)},
        )

    def clear_manual(self, session: Session, enrollment: Enrollment, *, actor_id: int) -> None:
        """Drop a manual override and go back to the rules."""
        row = self._discount_row(session, enrollment.id)
        if row is not None and row.archived_at is None and row.rule_id is None:
            now = utc_now_iso()
            row.archived_at, row.archived_by = now, actor_id
            self._touch(row, actor_id, now)
            session.flush()
        self.apply_rules(session, enrollment, actor_id=actor_id)

    def _best_rule(
        self, session: Session, enrollment: Enrollment
    ) -> tuple[DiscountRule, Decimal] | None:
        fee = enrollment.annual_fee
        if fee is None or fee <= 0:
            return None
        student = session.get(Person, enrollment.student_person_id)
        if student is None:
            return None
        rules = session.scalars(
            select(DiscountRule)
            .where(
                DiscountRule.archived_at.is_(None),
                or_(
                    DiscountRule.course_id.is_(None), DiscountRule.course_id == enrollment.course_id
                ),
            )
            .order_by(DiscountRule.id)
        ).all()
        best: tuple[DiscountRule, Decimal] | None = None
        for rule in rules:
            if not self._matches(session, rule, enrollment, student):
                continue
            amount = discount_amount(fee, rule.discount_type, rule.value)
            if best is None or amount > best[1]:
                best = (rule, amount)
        return best

    @staticmethod
    def _matches(
        session: Session, rule: DiscountRule, enrollment: Enrollment, student: Person
    ) -> bool:
        if rule.condition_type == "age_under":
            if not student.birth_date or rule.max_age is None:
                return False
            try:
                return age_on(student.birth_date, enrollment.starts_on) < rule.max_age
            except ValueError:
                return False
        if rule.condition_type == "sibling":
            if student.family_id is None:
                return False
            ends_on = enrollment.ends_on or _OPEN_END
            sibling_enrollment = session.scalar(
                select(Enrollment.id)
                .join(Person, Person.id == Enrollment.student_person_id)
                .where(
                    Person.family_id == student.family_id,
                    Person.id != student.id,
                    Person.archived_at.is_(None),
                    Enrollment.status == "active",
                    Enrollment.archived_at.is_(None),
                    Enrollment.starts_on <= ends_on,
                    or_(Enrollment.ends_on.is_(None), Enrollment.ends_on >= enrollment.starts_on),
                )
                .limit(1)
            )
            return sibling_enrollment is not None
        return False

    @staticmethod
    def _discount_row(session: Session, enrollment_id: int) -> EnrollmentDiscount | None:
        return session.scalar(
            select(EnrollmentDiscount).where(EnrollmentDiscount.enrollment_id == enrollment_id)
        )

    @staticmethod
    def _touch(row: EnrollmentDiscount, actor_id: int, now: str) -> None:
        row.updated_at, row.updated_by = now, actor_id
        row.version += 1

    @staticmethod
    def _audit(session: Session, enrollment_id: int, actor_id: int, rule_id: int | None) -> None:
        record_audit_event(
            session,
            action="enrollment.discount_applied" if rule_id else "enrollment.discount_removed",
            entity_type="enrollment",
            entity_id=enrollment_id,
            user_id=actor_id,
            details={"rule_id": rule_id} if rule_id else None,
        )
