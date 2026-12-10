"""Management of the configurable discount rules."""

from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from arsis.audit.service import record_audit_event
from arsis.core.database import transaction
from arsis.core.errors import DomainError, ResourceNotFoundError
from arsis.core.time import utc_now_iso
from arsis.core.versioning import update_versioned
from arsis.discounts.pricing import EnrollmentPricingService
from arsis.generated.models import Course, DiscountRule


class InvalidDiscountRuleError(DomainError):
    def __init__(self, message: str) -> None:
        super().__init__(code="INVALID_DISCOUNT_RULE", message=message, status_code=422)


class DiscountRulesService:
    def __init__(self, pricing: EnrollmentPricingService | None = None) -> None:
        self._pricing = pricing or EnrollmentPricingService()

    def list_rules(
        self, session: Session, *, include_archived: bool = False
    ) -> Sequence[DiscountRule]:
        statement = select(DiscountRule)
        if not include_archived:
            statement = statement.where(DiscountRule.archived_at.is_(None))
        return session.scalars(
            statement.order_by(func.lower(DiscountRule.name), DiscountRule.id)
        ).all()

    def get_rule(self, session: Session, rule_id: int) -> DiscountRule:
        rule = session.get(DiscountRule, rule_id)
        if rule is None:
            raise ResourceNotFoundError("Regola di agevolazione", rule_id)
        return rule

    def create_rule(
        self, session: Session, *, values: dict[str, Any], actor_id: int
    ) -> DiscountRule:
        values = self._normalized(values)
        with transaction(session):
            self._validate(session, values)
            rule = DiscountRule(**values, created_by=actor_id, updated_by=actor_id)
            session.add(rule)
            session.flush()
            record_audit_event(
                session,
                action="discount_rule.created",
                entity_type="discount_rule",
                entity_id=rule.id,
                user_id=actor_id,
            )
        return rule

    def update_rule(
        self,
        session: Session,
        *,
        rule_id: int,
        values: dict[str, Any],
        expected_version: int,
        actor_id: int,
    ) -> DiscountRule:
        for required in ("name", "condition_type", "discount_type", "value"):
            if required in values and values[required] is None:
                values.pop(required)
        with transaction(session):
            rule = self._get_active(session, rule_id)
            merged = {
                field: values.get(field, getattr(rule, field))
                for field in (
                    "name",
                    "condition_type",
                    "max_age",
                    "discount_type",
                    "value",
                    "course_id",
                )
            }
            if merged["condition_type"] == "sibling":
                values["max_age"] = merged["max_age"] = None
            merged = self._normalized(merged)
            self._validate(session, merged)
            if "name" in values:
                values["name"] = merged["name"]
            self._update(session, rule_id, values, expected_version, actor_id, action="updated")
            return self.get_rule(session, rule_id)

    def archive_rule(
        self, session: Session, *, rule_id: int, expected_version: int, actor_id: int
    ) -> DiscountRule:
        with transaction(session):
            self._get_active(session, rule_id)
            self._update(
                session,
                rule_id,
                {"archived_at": utc_now_iso(), "archived_by": actor_id},
                expected_version,
                actor_id,
                action="archived",
            )
            return self.get_rule(session, rule_id)

    def apply_to_active_enrollments(self, session: Session, *, actor_id: int) -> int:
        with transaction(session):
            return self._pricing.apply_to_all(session, actor_id=actor_id)

    @staticmethod
    def _normalized(values: dict[str, Any]) -> dict[str, Any]:
        values = dict(values)
        if isinstance(values.get("name"), str):
            values["name"] = values["name"].strip()
        if values.get("condition_type") == "sibling":
            values["max_age"] = None
        return values

    @staticmethod
    def _validate(session: Session, values: dict[str, Any]) -> None:
        if values["condition_type"] == "age_under" and values.get("max_age") is None:
            raise InvalidDiscountRuleError("Indicare l'età massima per la regola sull'età")
        if values["discount_type"] == "percentage" and Decimal(values["value"]) > 100:
            raise InvalidDiscountRuleError("La percentuale non può superare 100")
        course_id = values.get("course_id")
        if course_id is not None and session.get(Course, course_id) is None:
            raise InvalidDiscountRuleError("Il corso indicato non esiste")

    def _get_active(self, session: Session, rule_id: int) -> DiscountRule:
        rule = self.get_rule(session, rule_id)
        if rule.archived_at is not None:
            raise ResourceNotFoundError("Regola di agevolazione", rule_id)
        return rule

    @staticmethod
    def _update(
        session: Session,
        rule_id: int,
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
            DiscountRule.__table__,
            resource_name="Regola di agevolazione",
            resource_id=rule_id,
            expected_version=expected_version,
            values=values,
        )
        record_audit_event(
            session,
            action=f"discount_rule.{action}",
            entity_type="discount_rule",
            entity_id=rule_id,
            user_id=actor_id,
            details={"fields": sorted(values)},
        )
        session.flush()
        session.expire_all()
