"""HTTP endpoints for the activity types catalogue."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from arsis.activity_types.schemas import (
    ActivityTypeCreateRequest,
    ActivityTypeResponse,
    ActivityTypeUpdateRequest,
)
from arsis.activity_types.service import ActivityTypesService
from arsis.auth.dependencies import CurrentUser
from arsis.core.api_models import ERROR_RESPONSES
from arsis.core.database import get_database_session
from arsis.generated.models import ActivityType

router = APIRouter(prefix="/api/v1/activity-types", tags=["activity-types"])
_service = ActivityTypesService()


def _response(activity_type: ActivityType, counts: dict[str, int]) -> ActivityTypeResponse:
    return ActivityTypeResponse.model_validate(activity_type).model_copy(
        update={"activity_count": counts.get(activity_type.code, 0)}
    )


@router.get("", response_model=list[ActivityTypeResponse], responses=ERROR_RESPONSES)
def list_types(
    session: Annotated[Session, Depends(get_database_session)],
    _current_user: CurrentUser,
    include_archived: Annotated[bool, Query()] = False,
) -> list[ActivityTypeResponse]:
    counts = _service.activity_counts(session)
    return [
        _response(item, counts)
        for item in _service.list_types(session, include_archived=include_archived)
    ]


@router.post(
    "",
    response_model=ActivityTypeResponse,
    status_code=status.HTTP_201_CREATED,
    responses=ERROR_RESPONSES,
)
def create_type(
    payload: ActivityTypeCreateRequest,
    session: Annotated[Session, Depends(get_database_session)],
    current_user: CurrentUser,
) -> ActivityTypeResponse:
    created = _service.create_type(session, values=payload.model_dump(), actor_id=current_user.id)
    return _response(created, {})


@router.patch("/{type_id}", response_model=ActivityTypeResponse, responses=ERROR_RESPONSES)
def update_type(
    type_id: int,
    payload: ActivityTypeUpdateRequest,
    session: Annotated[Session, Depends(get_database_session)],
    current_user: CurrentUser,
) -> ActivityTypeResponse:
    updated = _service.update_type(
        session,
        type_id=type_id,
        values=payload.model_dump(exclude={"version"}, exclude_unset=True),
        expected_version=payload.version,
        actor_id=current_user.id,
    )
    return _response(updated, _service.activity_counts(session))


@router.delete("/{type_id}", response_model=ActivityTypeResponse, responses=ERROR_RESPONSES)
def archive_type(
    type_id: int,
    version: Annotated[int, Query(ge=1)],
    session: Annotated[Session, Depends(get_database_session)],
    current_user: CurrentUser,
) -> ActivityTypeResponse:
    archived = _service.archive_type(
        session, type_id=type_id, expected_version=version, actor_id=current_user.id
    )
    return _response(archived, _service.activity_counts(session))
