"""HTTP endpoints for the people registry."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from arsis.auth.dependencies import CurrentUser
from arsis.core.api_models import ERROR_RESPONSES, Page, PaginationParams, build_page, parse_sort
from arsis.core.database import get_database_session
from arsis.generated.schemas import (
    PersonCreateDTO,
    PersonRoleCreateDTO,
    PersonRoleUpdateDTO,
    PersonUpdateDTO,
)
from arsis.people.family_service import FamilyService
from arsis.people.register import build_register, register_pdf
from arsis.people.schemas import (
    FamilyLinkRequest,
    FamilyMemberResponse,
    PeopleImportResponse,
    PersonCreateRequest,
    PersonResponse,
    PersonRoleCreateRequest,
    PersonRoleResponse,
    PersonRoleUpdateRequest,
    PersonUpdateRequest,
)
from arsis.people.service import PeopleService

router = APIRouter(prefix="/api/v1/people", tags=["people"])
_service = PeopleService()
_family = FamilyService()
_PERSON_SORT_FIELDS = {"first_name", "last_name", "email", "created_at", "updated_at"}


def _person_response(person: Any) -> PersonResponse:
    return PersonResponse.model_validate(person)


def _role_response(role: Any) -> PersonRoleResponse:
    return PersonRoleResponse.model_validate(role)


@router.get("", response_model=Page[PersonResponse], responses=ERROR_RESPONSES)
def list_people(
    session: Annotated[Session, Depends(get_database_session)],
    _current_user: CurrentUser,
    pagination: Annotated[PaginationParams, Depends()],
    q: Annotated[str | None, Query(max_length=200)] = None,
    sort: str | None = None,
    include_archived: bool = False,
    role: Annotated[
        str | None, Query(max_length=50, description="Solo chi ha il ruolo attivo")
    ] = None,
) -> Page[PersonResponse]:
    sort_spec = parse_sort(sort, allowed_fields=_PERSON_SORT_FIELDS, default_field="last_name")
    people = list(
        _service.list_people(session, search=q, include_archived=include_archived, role=role)
    )
    people.sort(
        key=lambda person: (
            getattr(person, sort_spec.field) is None,
            str(getattr(person, sort_spec.field) or "").casefold(),
            person.id,
        ),
        reverse=sort_spec.direction == "desc",
    )
    offset = pagination.offset
    return build_page(
        [_person_response(person) for person in people[offset : offset + pagination.page_size]],
        total_items=len(people),
        params=pagination,
    )


@router.post(
    "",
    response_model=PersonResponse,
    status_code=status.HTTP_201_CREATED,
    responses=ERROR_RESPONSES,
)
def create_person(
    payload: PersonCreateRequest,
    session: Annotated[Session, Depends(get_database_session)],
    current_user: CurrentUser,
) -> PersonResponse:
    person = _service.create_person(
        session,
        data=PersonCreateDTO(**payload.model_dump(exclude={"roles"})),
        actor_id=current_user.id,
        roles=payload.roles,
    )
    return _person_response(person)


@router.get("/import/template", responses=ERROR_RESPONSES)
def download_people_import_template(
    session: Annotated[Session, Depends(get_database_session)],
    _current_user: CurrentUser,
) -> Response:
    return Response(
        content=_service.build_import_template(session),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="modello-anagrafiche.xlsx"'},
    )


@router.get(
    "/register.pdf",
    response_class=Response,
    responses={
        **ERROR_RESPONSES,
        200: {"content": {"application/pdf": {}}, "description": "Libro soci in PDF"},
    },
)
def download_member_register(
    session: Annotated[Session, Depends(get_database_session)],
    _current_user: CurrentUser,
) -> Response:
    """Libro soci: current and former soci with all personal and registry fields."""
    return Response(
        content=register_pdf(build_register(session)),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="libro-soci.pdf"'},
    )


@router.post("/import", response_model=PeopleImportResponse, responses=ERROR_RESPONSES)
async def import_people(
    file: Annotated[UploadFile, File(description="File Excel .xlsx delle anagrafiche")],
    session: Annotated[Session, Depends(get_database_session)],
    current_user: CurrentUser,
) -> PeopleImportResponse:
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        from arsis.core.errors import ImportValidationError

        raise ImportValidationError("Caricare un file con estensione .xlsx")
    return PeopleImportResponse(
        processed_rows=_service.import_excel(
            session, content=await file.read(), actor_id=current_user.id
        )
    )


@router.get("/{person_id}", response_model=PersonResponse, responses=ERROR_RESPONSES)
def get_person(
    person_id: int,
    session: Annotated[Session, Depends(get_database_session)],
    _current_user: CurrentUser,
) -> PersonResponse:
    return _person_response(_service.get_person(session, person_id))


@router.patch("/{person_id}", response_model=PersonResponse, responses=ERROR_RESPONSES)
def update_person(
    person_id: int,
    payload: PersonUpdateRequest,
    session: Annotated[Session, Depends(get_database_session)],
    current_user: CurrentUser,
) -> PersonResponse:
    values = payload.model_dump(exclude={"version"}, exclude_unset=True)
    person = _service.update_person(
        session,
        person_id=person_id,
        data=PersonUpdateDTO(**values),
        expected_version=payload.version,
        actor_id=current_user.id,
    )
    return _person_response(person)


@router.delete("/{person_id}", response_model=PersonResponse, responses=ERROR_RESPONSES)
def archive_person(
    person_id: int,
    version: Annotated[int, Query(ge=1)],
    session: Annotated[Session, Depends(get_database_session)],
    current_user: CurrentUser,
) -> PersonResponse:
    return _person_response(
        _service.archive_person(
            session,
            person_id=person_id,
            expected_version=version,
            actor_id=current_user.id,
        )
    )


@router.get(
    "/{person_id}/roles",
    response_model=list[PersonRoleResponse],
    responses=ERROR_RESPONSES,
)
def list_roles(
    person_id: int,
    session: Annotated[Session, Depends(get_database_session)],
    _current_user: CurrentUser,
    include_archived: bool = False,
) -> list[PersonRoleResponse]:
    return [
        _role_response(role)
        for role in _service.list_roles(
            session, person_id=person_id, include_archived=include_archived
        )
    ]


@router.post(
    "/{person_id}/roles",
    response_model=PersonRoleResponse,
    status_code=status.HTTP_201_CREATED,
    responses=ERROR_RESPONSES,
)
def create_role(
    person_id: int,
    payload: PersonRoleCreateRequest,
    session: Annotated[Session, Depends(get_database_session)],
    current_user: CurrentUser,
) -> PersonRoleResponse:
    role = _service.create_role(
        session,
        data=PersonRoleCreateDTO(person_id=person_id, **payload.model_dump()),
        actor_id=current_user.id,
    )
    return _role_response(role)


@router.patch("/roles/{role_id}", response_model=PersonRoleResponse, responses=ERROR_RESPONSES)
def update_role(
    role_id: int,
    payload: PersonRoleUpdateRequest,
    session: Annotated[Session, Depends(get_database_session)],
    current_user: CurrentUser,
) -> PersonRoleResponse:
    values = payload.model_dump(exclude={"version"}, exclude_unset=True)
    role = _service.update_role(
        session,
        role_id=role_id,
        data=PersonRoleUpdateDTO(**values),
        expected_version=payload.version,
        actor_id=current_user.id,
    )
    return _role_response(role)


@router.delete("/roles/{role_id}", response_model=PersonRoleResponse, responses=ERROR_RESPONSES)
def archive_role(
    role_id: int,
    version: Annotated[int, Query(ge=1)],
    session: Annotated[Session, Depends(get_database_session)],
    current_user: CurrentUser,
) -> PersonRoleResponse:
    return _role_response(
        _service.archive_role(
            session,
            role_id=role_id,
            expected_version=version,
            actor_id=current_user.id,
        )
    )


@router.get(
    "/{person_id}/family", response_model=list[FamilyMemberResponse], responses=ERROR_RESPONSES
)
def list_family(
    person_id: int,
    session: Annotated[Session, Depends(get_database_session)],
    _current_user: CurrentUser,
) -> list[FamilyMemberResponse]:
    """The other members of the person's family (siblings)."""
    return [
        FamilyMemberResponse.model_validate(member)
        for member in _family.members(session, person_id)
    ]


@router.post(
    "/{person_id}/family", response_model=list[FamilyMemberResponse], responses=ERROR_RESPONSES
)
def link_family_member(
    person_id: int,
    payload: FamilyLinkRequest,
    session: Annotated[Session, Depends(get_database_session)],
    current_user: CurrentUser,
) -> list[FamilyMemberResponse]:
    """Put another person in the same family, merging families when needed."""
    _family.link(session, person_id=person_id, other_id=payload.person_id, actor_id=current_user.id)
    return list_family(person_id, session, current_user)


@router.delete(
    "/{person_id}/family", status_code=status.HTTP_204_NO_CONTENT, responses=ERROR_RESPONSES
)
def leave_family(
    person_id: int,
    session: Annotated[Session, Depends(get_database_session)],
    current_user: CurrentUser,
) -> Response:
    _family.unlink(session, person_id=person_id, actor_id=current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
