"""HTTP contracts for GitHub issue reporting."""

from pydantic import Field

from arsis.core.api_models import ApiModel


class IssueCreateRequest(ApiModel):
    title: str = Field(min_length=1, max_length=256)
    body: str = Field(min_length=1, max_length=65_536)


class IssueResponse(ApiModel):
    number: int
    url: str
