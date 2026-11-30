from arsis.core.api_models import ApiModel


class UpdateStatus(ApiModel):
    enabled: bool
    current_version: str
    available: bool = False
    latest_version: str | None = None
    release_notes: str | None = None
