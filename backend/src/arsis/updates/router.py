from typing import Annotated

from fastapi import APIRouter, Depends, status

from arsis.auth.dependencies import CurrentUser
from arsis.core.api_models import ERROR_RESPONSES
from arsis.core.config import Settings, get_settings
from arsis.updates.schemas import UpdateStatus
from arsis.updates.service import UpdateService

router = APIRouter(prefix="/api/v1/updates", tags=["updates"])
_service = UpdateService()


@router.get("/status", response_model=UpdateStatus, responses=ERROR_RESPONSES)
def update_status(
    _current_user: CurrentUser, settings: Annotated[Settings, Depends(get_settings)]
) -> UpdateStatus:
    return _service.status(settings)


@router.post("/install", status_code=status.HTTP_202_ACCEPTED, responses=ERROR_RESPONSES)
def install_update(
    _current_user: CurrentUser, settings: Annotated[Settings, Depends(get_settings)]
) -> None:
    _service.install(settings)
