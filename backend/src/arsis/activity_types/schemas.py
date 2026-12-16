"""Public HTTP contracts for the activity types catalogue."""

from pydantic import Field, field_validator

from arsis.core.api_models import ApiModel

_COLOR_PATTERN = r"^#[0-9A-Fa-f]{6}$"


class ActivityTypeCreateRequest(ApiModel):
    name: str = Field(min_length=1, max_length=100)
    plural_name: str = Field(min_length=1, max_length=100)
    color: str = Field(pattern=_COLOR_PATTERN, description="Colore esadecimale, es. #378ADD.")

    @field_validator("color")
    @classmethod
    def normalize_color(cls, value: str) -> str:
        return value.upper()


class ActivityTypeUpdateRequest(ApiModel):
    """Omitted fields stay unchanged. The code never changes: activities refer to it."""

    version: int = Field(ge=1)
    name: str | None = Field(default=None, min_length=1, max_length=100)
    plural_name: str | None = Field(default=None, min_length=1, max_length=100)
    color: str | None = Field(default=None, pattern=_COLOR_PATTERN)
    display_order: int | None = Field(default=None, ge=0)

    @field_validator("color")
    @classmethod
    def normalize_color(cls, value: str | None) -> str | None:
        return None if value is None else value.upper()


class ActivityTypeResponse(ApiModel):
    id: int
    code: str
    name: str
    plural_name: str
    color: str
    display_order: int
    activity_count: int = Field(default=0, description="Attività non archiviate di questo tipo.")
    archived_at: str | None
    version: int
