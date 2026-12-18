from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import Field, field_validator

from arsis.auth.schemas import normalize_email
from arsis.core.api_models import ApiModel


class GeneralSettingsResponse(ApiModel):
    organization_name: str
    organization_name_version: int
    archive_google_drive_url: str
    archive_google_drive_url_version: int
    default_theme: Literal["light", "dark"]
    default_theme_version: int


class GeneralSettingsUpdateRequest(ApiModel):
    organization_name: str = Field(min_length=1, max_length=200)
    organization_name_version: int = Field(ge=1)
    archive_google_drive_url: str = Field(max_length=2_000)
    archive_google_drive_url_version: int = Field(ge=1)
    default_theme: Literal["light", "dark"]
    default_theme_version: int = Field(ge=1)

    @field_validator("organization_name")
    @classmethod
    def validate_organization_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Il nome dell'organizzazione è obbligatorio")
        return normalized


_Amount = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]


class MileageRules(ApiModel):
    """Fuel reimbursement for drivers: round-trip km of the place × rate, plus a bonus."""

    enabled_types: list[str] = Field(
        default_factory=list, description="Codici delle tipologie con rimborso chilometrico."
    )
    rate_per_km: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=8, decimal_places=2)
    passenger_bonus_pct: int = Field(default=0, ge=0, le=1_000)
    max_bonus_passengers: int = Field(default=4, ge=0, le=50)

    @field_validator("enabled_types")
    @classmethod
    def deduplicate_types(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys(value))


class RefundRulesResponse(ApiModel):
    amounts: dict[str, _Amount] = Field(
        description="Quota per presenza per codice di tipologia; ogni tipologia attiva è presente."
    )
    mileage: MileageRules = Field(default_factory=MileageRules)
    version: int


class RefundRulesUpdateRequest(ApiModel):
    amounts: dict[str, _Amount] = Field(
        description="Quota per presenza per codice di tipologia; le tipologie omesse valgono 0."
    )
    mileage: MileageRules | None = None
    version: int = Field(ge=1)


class ResponsibleUserResponse(ApiModel):
    id: int
    email: str
    display_name: str
    is_active: bool
    last_login_at: datetime | None
    version: int


class ResponsibleUserCreateRequest(ApiModel):
    email: str = Field(min_length=3, max_length=320)
    display_name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=12, max_length=256)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return normalize_email(value)

    @field_validator("display_name")
    @classmethod
    def validate_display_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Il nome visualizzato è obbligatorio")
        return normalized


class ResponsibleUserUpdateRequest(ApiModel):
    is_active: bool
    version: int = Field(ge=1)
