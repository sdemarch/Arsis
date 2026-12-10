from collections.abc import Mapping
from typing import Any


class DomainError(Exception):
    """Base class for errors that are safe to expose through the API."""

    def __init__(
        self,
        *,
        code: str,
        message: str,
        status_code: int,
        details: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = dict(details) if details else None
        self.headers = dict(headers) if headers else None


class ResourceNotFoundError(DomainError):
    def __init__(self, resource: str, resource_id: int | str) -> None:
        super().__init__(
            code="RESOURCE_NOT_FOUND",
            message=f"Risorsa non trovata: {resource}",
            status_code=404,
            details={"resource": resource, "resource_id": resource_id},
        )


class ConflictError(DomainError):
    def __init__(
        self,
        message: str,
        *,
        code: str = "CONFLICT",
        details: Mapping[str, Any] | None = None,
    ) -> None:
        super().__init__(code=code, message=message, status_code=409, details=details)


class StaleVersionError(ConflictError):
    def __init__(self, *, expected_version: int, current_version: int) -> None:
        super().__init__(
            "Il record è stato modificato da un'altra operazione",
            code="STALE_VERSION",
            details={
                "expected_version": expected_version,
                "current_version": current_version,
            },
        )


class InvalidSortError(DomainError):
    def __init__(self, field: str, allowed_fields: set[str]) -> None:
        super().__init__(
            code="INVALID_SORT",
            message=f"Ordinamento non supportato: {field}",
            status_code=422,
            details={"field": field, "allowed_fields": sorted(allowed_fields)},
        )


class ImportValidationError(DomainError):
    def __init__(self, message: str, *, details: Mapping[str, Any] | None = None) -> None:
        super().__init__(
            code="IMPORT_VALIDATION_ERROR",
            message=message,
            status_code=422,
            details=details,
        )


class InvalidPersonError(DomainError, ValueError):
    """Registry data that breaks a date rule of the person (422)."""

    def __init__(self, message: str, *, details: Mapping[str, Any] | None = None) -> None:
        super().__init__(
            code="INVALID_PERSON",
            message=message,
            status_code=422,
            details=details,
        )


class InvalidPersonRoleError(DomainError, ValueError):
    """A role assignment that breaks the catalogue or date rules (422).

    Also a ValueError, so callers that validate row by row (Excel import) keep
    catching it as before.
    """

    def __init__(self, message: str, *, details: Mapping[str, Any] | None = None) -> None:
        super().__init__(
            code="INVALID_PERSON_ROLE",
            message=message,
            status_code=422,
            details=details,
        )


class UnauthorizedError(DomainError):
    def __init__(
        self,
        message: str = "Credenziali non valide",
        *,
        code: str = "INVALID_CREDENTIALS",
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        )
