"""Public HTTP contracts for the people registry."""

from typing import Annotated

from pydantic import Field

from arsis.core.api_models import ApiModel

# Registry dates travel as ISO strings, as they are stored.
IsoDate = Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$")]


class PersonCreateRequest(ApiModel):
    first_name: str = Field(min_length=1, max_length=200)
    last_name: str = Field(min_length=1, max_length=200)
    birth_date: str | None = None
    birth_place: str | None = None
    tax_code: str | None = None
    residence_address: str | None = None
    email: str | None = None
    phone: str | None = None
    photo_key: str | None = None
    notes: str | None = None
    membership_number: str | None = Field(default=None, max_length=50)
    admission_date: IsoDate | None = None
    withdrawal_date: IsoDate | None = None
    roles: list[str] = Field(default_factory=list)


class PeopleImportResponse(ApiModel):
    processed_rows: int


class PersonUpdateRequest(ApiModel):
    version: int = Field(ge=1)
    first_name: str | None = Field(default=None, min_length=1, max_length=200)
    last_name: str | None = Field(default=None, min_length=1, max_length=200)
    birth_date: str | None = None
    birth_place: str | None = None
    tax_code: str | None = None
    residence_address: str | None = None
    email: str | None = None
    phone: str | None = None
    photo_key: str | None = None
    notes: str | None = None
    membership_number: str | None = Field(default=None, max_length=50)
    admission_date: IsoDate | None = None
    withdrawal_date: IsoDate | None = None


class PersonResponse(ApiModel):
    id: int
    progressive_number: int | None
    family_id: int | None
    first_name: str
    last_name: str
    birth_date: str | None
    birth_place: str | None
    tax_code: str | None
    residence_address: str | None
    email: str | None
    phone: str | None
    photo_key: str | None
    notes: str | None
    membership_number: str | None
    admission_date: str | None
    withdrawal_date: str | None
    registration_date: str | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class PersonRoleCreateRequest(ApiModel):
    role_type: str = Field(min_length=1, max_length=50)
    start_date: str = Field(min_length=10, max_length=10)
    end_date: str | None = Field(default=None, min_length=10, max_length=10)
    status: str | None = Field(default=None, min_length=1, max_length=20)
    notes: str | None = None


class PersonRoleUpdateRequest(ApiModel):
    version: int = Field(ge=1)
    person_id: int | None = Field(default=None, ge=1)
    role_type: str | None = Field(default=None, min_length=1, max_length=50)
    start_date: str | None = Field(default=None, min_length=10, max_length=10)
    end_date: str | None = Field(default=None, min_length=10, max_length=10)
    status: str | None = Field(default=None, min_length=1, max_length=20)
    notes: str | None = None


class PersonRoleResponse(ApiModel):
    id: int
    person_id: int
    role_type: str
    start_date: str
    end_date: str | None
    status: str
    notes: str | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class FamilyLinkRequest(ApiModel):
    person_id: int = Field(ge=1)


class FamilyMemberResponse(ApiModel):
    id: int
    first_name: str
    last_name: str
    archived_at: str | None
