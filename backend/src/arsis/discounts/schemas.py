"""Public HTTP contracts for discount rules and enrollment discounts."""

from decimal import Decimal
from typing import Literal

from pydantic import Field

from arsis.core.api_models import ApiModel, Money

ConditionType = Literal["sibling", "age_under"]
DiscountType = Literal["fixed", "percentage"]


class DiscountRuleCreateRequest(ApiModel):
    name: str = Field(min_length=1, max_length=200)
    condition_type: ConditionType
    max_age: int | None = Field(default=None, ge=1, le=120)
    discount_type: DiscountType
    value: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    course_id: int | None = Field(default=None, ge=1)
    notes: str | None = None


class DiscountRuleUpdateRequest(ApiModel):
    version: int = Field(ge=1)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    condition_type: ConditionType | None = None
    max_age: int | None = Field(default=None, ge=1, le=120)
    discount_type: DiscountType | None = None
    value: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    course_id: int | None = Field(default=None, ge=1)
    notes: str | None = None


class DiscountRuleResponse(ApiModel):
    id: int
    name: str
    condition_type: ConditionType
    max_age: int | None
    discount_type: DiscountType
    value: Money
    course_id: int | None
    notes: str | None
    archived_at: str | None
    version: int


class DiscountApplyResponse(ApiModel):
    updated_enrollments: int


class ManualDiscountRequest(ApiModel):
    discount_type: DiscountType
    value: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    reason: str | None = Field(default=None, max_length=500)


class EnrollmentDiscountResponse(ApiModel):
    manual: bool
    rule_id: int | None
    rule_name: str | None
    discount_type: DiscountType
    value: Money
    amount: Money
    reason: str | None
