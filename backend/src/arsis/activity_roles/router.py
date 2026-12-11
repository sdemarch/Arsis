"""HTTP endpoints for the activity roles catalogue."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from arsis.activity_roles.schemas import (
    ActivityRoleCreateRequest,
    ActivityRoleResponse,
    ActivityRoleUpdateRequest,
)
from arsis.activity_roles.service import ActivityRolesService
from arsis.auth.dependencies import CurrentUser
from arsis.core.api_models import ERROR_RESPONSES
from arsis.core.database import get_database_session

router = APIRouter(prefix="/api/v1/activity-roles", tags=["activity-roles"])
_service = ActivityRolesService()


def _response(session: Session, role: Any) -> ActivityRoleResponse:
    return ActivityRoleResponse.model_validate(role).model_copy(
        update={"default_person_name": _service.default_person_name(session, role)}
    )


@router.get("", response_model=list[ActivityRoleResponse], responses=ERROR_RESPONSES)
def list_roles(
    session: Annotated[Session, Depends(get_database_session)],
    _current_user: CurrentUser,
    include_archived: Annotated[bool, Query()] = False,
) -> list[ActivityRoleResponse]:
    return [
        _response(session, role)
        for role in _service.list_roles(session, include_archived=include_archived)
    ]


@router.post(
    "",
    response_model=ActivityRoleResponse,
    status_code=status.HTTP_201_CREATED,
    responses=ERROR_RESPONSES,
)
def create_role(
    payload: ActivityRoleCreateRequest,
    session: Annotated[Session, Depends(get_database_session)],
    current_user: CurrentUser,
) -> ActivityRoleResponse:
    return _response(
        session,
        _service.create_role(session, values=payload.model_dump(), actor_id=current_user.id),
    )


@router.patch("/{role_id}", response_model=ActivityRoleResponse, responses=ERROR_RESPONSES)
def update_role(
    role_id: int,
    payload: ActivityRoleUpdateRequest,
    session: Annotated[Session, Depends(get_database_session)],
    current_user: CurrentUser,
) -> ActivityRoleResponse:
    return _response(
        session,
        _service.update_role(
            session,
            role_id=role_id,
            values=payload.model_dump(exclude={"version"}, exclude_unset=True),
            expected_version=payload.version,
            actor_id=current_user.id,
        ),
    )


@router.delete("/{role_id}", response_model=ActivityRoleResponse, responses=ERROR_RESPONSES)
def archive_role(
    role_id: int,
    version: Annotated[int, Query(ge=1)],
    session: Annotated[Session, Depends(get_database_session)],
    current_user: CurrentUser,
) -> ActivityRoleResponse:
    return _response(
        session,
        _service.archive_role(
            session, role_id=role_id, expected_version=version, actor_id=current_user.id
        ),
    )
