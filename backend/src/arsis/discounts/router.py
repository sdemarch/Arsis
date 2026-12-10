"""HTTP endpoints for the discount rules."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from arsis.auth.dependencies import CurrentUser
from arsis.core.api_models import ERROR_RESPONSES
from arsis.core.database import get_database_session
from arsis.discounts.schemas import (
    DiscountApplyResponse,
    DiscountRuleCreateRequest,
    DiscountRuleResponse,
    DiscountRuleUpdateRequest,
)
from arsis.discounts.service import DiscountRulesService

router = APIRouter(prefix="/api/v1/discount-rules", tags=["discounts"])
_service = DiscountRulesService()


def _response(rule: Any) -> DiscountRuleResponse:
    return DiscountRuleResponse.model_validate(rule)


@router.get("", response_model=list[DiscountRuleResponse], responses=ERROR_RESPONSES)
def list_rules(
    session: Annotated[Session, Depends(get_database_session)],
    _current_user: CurrentUser,
    include_archived: Annotated[bool, Query()] = False,
) -> list[DiscountRuleResponse]:
    return [
        _response(rule) for rule in _service.list_rules(session, include_archived=include_archived)
    ]


@router.post(
    "",
    response_model=DiscountRuleResponse,
    status_code=status.HTTP_201_CREATED,
    responses=ERROR_RESPONSES,
)
def create_rule(
    payload: DiscountRuleCreateRequest,
    session: Annotated[Session, Depends(get_database_session)],
    current_user: CurrentUser,
) -> DiscountRuleResponse:
    return _response(
        _service.create_rule(session, values=payload.model_dump(), actor_id=current_user.id)
    )


@router.post("/apply", response_model=DiscountApplyResponse, responses=ERROR_RESPONSES)
def apply_rules(
    session: Annotated[Session, Depends(get_database_session)],
    current_user: CurrentUser,
) -> DiscountApplyResponse:
    """Re-apply the current rules to every active enrollment without a manual discount."""
    return DiscountApplyResponse(
        updated_enrollments=_service.apply_to_active_enrollments(session, actor_id=current_user.id)
    )


@router.patch("/{rule_id}", response_model=DiscountRuleResponse, responses=ERROR_RESPONSES)
def update_rule(
    rule_id: int,
    payload: DiscountRuleUpdateRequest,
    session: Annotated[Session, Depends(get_database_session)],
    current_user: CurrentUser,
) -> DiscountRuleResponse:
    return _response(
        _service.update_rule(
            session,
            rule_id=rule_id,
            values=payload.model_dump(exclude={"version"}, exclude_unset=True),
            expected_version=payload.version,
            actor_id=current_user.id,
        )
    )


@router.delete("/{rule_id}", response_model=DiscountRuleResponse, responses=ERROR_RESPONSES)
def archive_rule(
    rule_id: int,
    version: Annotated[int, Query(ge=1)],
    session: Annotated[Session, Depends(get_database_session)],
    current_user: CurrentUser,
) -> DiscountRuleResponse:
    return _response(
        _service.archive_rule(
            session, rule_id=rule_id, expected_version=version, actor_id=current_user.id
        )
    )
