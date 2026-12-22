from __future__ import annotations

from typing import Any


class TwiggyDomainError(Exception):
    """Base domain exception mapped cleanly to HTTP and MCP error envelopes."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "DOMAIN_ERROR",
        status_code: int = 400,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}


class EntityNotFoundError(TwiggyDomainError):
    """Raised when a requested domain entity does not exist."""

    def __init__(self, entity: str, identifier: str) -> None:
        super().__init__(
            f"{entity} '{identifier}' was not found.",
            code=f"{entity.upper()}_NOT_FOUND",
            status_code=404,
            details={"entity": entity, "id": identifier},
        )


class DomainValidationError(TwiggyDomainError):
    """Raised when query parameters or domain invariants are invalid."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            code="VALIDATION_ERROR",
            status_code=422,
            details=details,
        )
