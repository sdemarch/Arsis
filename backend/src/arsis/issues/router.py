"""Authenticated endpoint for opening GitHub issues."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from arsis.auth.dependencies import CurrentUser
from arsis.core.api_models import ERROR_RESPONSES
from arsis.core.config import Settings, get_settings
from arsis.issues.schemas import IssueCreateRequest, IssueResponse
from arsis.issues.service import GitHubIssuesService

router = APIRouter(prefix="/api/v1/issues", tags=["issues"])
_service = GitHubIssuesService()


@router.post(
    "",
    response_model=IssueResponse,
    status_code=status.HTTP_201_CREATED,
    responses=ERROR_RESPONSES,
)
def create_issue(
    payload: IssueCreateRequest,
    _current_user: CurrentUser,
    settings: Annotated[Settings, Depends(get_settings)],
) -> IssueResponse:
    return _service.create(payload, settings)
