"""Public HTTP contracts for the activity roles catalogue."""

from decimal import Decimal
from typing import Literal

from pydantic import Field, model_validator

from arsis.core.api_models import ApiModel, Money

BonusType = Literal["fixed", "percentage"]
MAX_BONUS_PCT = Decimal("1000")


def _check_bonus(bonus_type: BonusType | None, bonus_value: Decimal | None) -> None:
    if (bonus_type is None) != (bonus_value is None):
        raise ValueError("Indicare tipo e valore della maggiorazione, o nessuno dei due")
    if bonus_type == "percentage" and bonus_value is not None and bonus_value > MAX_BONUS_PCT:
        raise ValueError("La maggiorazione percentuale non può superare il 1000%")


class ActivityRoleCreateRequest(ApiModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    bonus_type: BonusType | None = None
    bonus_value: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    default_person_id: int | None = Field(
        default=None, ge=1, description="Persona proposta nel registro presenze."
    )

    @model_validator(mode="after")
    def validate_bonus(self) -> ActivityRoleCreateRequest:
        _check_bonus(self.bonus_type, self.bonus_value)
        return self


class ActivityRoleUpdateRequest(ApiModel):
    """Omitted fields stay unchanged; send both bonus fields as null to remove the bonus."""

    version: int = Field(ge=1)
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    bonus_type: BonusType | None = None
    bonus_value: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    default_person_id: int | None = Field(default=None, ge=1, description="Null: nessuna.")

    @model_validator(mode="after")
    def validate_bonus(self) -> ActivityRoleUpdateRequest:
        sent = self.model_fields_set
        if ("bonus_type" in sent) != ("bonus_value" in sent):
            raise ValueError("Tipo e valore della maggiorazione si modificano insieme")
        _check_bonus(self.bonus_type, self.bonus_value)
        return self


class ActivityRoleResponse(ApiModel):
    id: int
    name: str
    description: str | None
    bonus_type: BonusType | None
    bonus_value: Money | None
    default_person_id: int | None = None
    default_person_name: str | None = None
    display_order: int
    archived_at: str | None
    version: int
