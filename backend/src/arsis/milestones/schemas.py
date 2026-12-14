"""Public HTTP contracts for milestones (RB-19)."""

from decimal import Decimal
from typing import Literal

from pydantic import Field

from arsis.core.api_models import ApiModel

MilestoneMetric = Literal["attendance_count", "reimbursement_total"]
COUNT_METRICS: frozenset[str] = frozenset({"attendance_count"})
_TYPES_DESCRIPTION = (
    "Solo per attendance_count: codici delle tipologie di attività conteggiate. "
    "Vuoto: tutte le tipologie."
)


class MilestoneCreateRequest(ApiModel):
    name: str = Field(min_length=1, max_length=200)
    metric: MilestoneMetric
    activity_types: list[str] = Field(default_factory=list, description=_TYPES_DESCRIPTION)
    threshold: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    notes: str | None = None


class MilestoneUpdateRequest(ApiModel):
    version: int = Field(ge=1)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    metric: MilestoneMetric | None = None
    activity_types: list[str] | None = Field(default=None, description=_TYPES_DESCRIPTION)
    threshold: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    notes: str | None = None


class MilestoneResponse(ApiModel):
    id: int
    name: str
    metric: MilestoneMetric
    activity_types: list[str] = Field(default_factory=list, description=_TYPES_DESCRIPTION)
    threshold: Decimal
    notes: str | None
    archived_at: str | None
    version: int


class MilestoneProgressResponse(ApiModel):
    person_id: int
    person_name: str
    progress: Decimal
    remaining: Decimal
    times_reached: int
    reached_at: str | None
    last_reset_id: int | None
    last_reset_at: str | None


AchievementStatus = Literal["open", "reset", "revoked"]


class MilestoneAchievementResponse(ApiModel):
    id: int
    milestone_id: int
    milestone_name: str
    metric: MilestoneMetric
    threshold: Decimal
    person_id: int
    person_name: str
    reached_at: str
    progress: Decimal
    status: AchievementStatus
    closed_at: str | None
    reset_id: int | None


class MilestoneBoardResponse(ApiModel):
    milestone: MilestoneResponse
    reached: list[MilestoneProgressResponse]
    in_progress: list[MilestoneProgressResponse]


class MilestoneResetRequest(ApiModel):
    person_ids: list[int] = Field(min_length=1, max_length=500)
