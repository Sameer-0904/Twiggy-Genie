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


class AuthenticationError(TwiggyDomainError):
    """Raised when bearer credentials are missing, expired, or invalid."""

    def __init__(self, message: str = "Invalid or expired authentication token.") -> None:
        super().__init__(
            message,
            code="AUTHENTICATION_ERROR",
            status_code=401,
        )


class AuthorizationError(TwiggyDomainError):
    """Raised when an authenticated principal lacks permission for an action."""

    def __init__(
        self,
        message: str = "You do not have permission to perform this action.",
        *,
        code: str = "AUTHORIZATION_ERROR",
    ) -> None:
        super().__init__(
            message,
            code=code,
            status_code=403,
        )


class ConflictError(TwiggyDomainError):
    """Raised when resource state prevents an operation (e.g., closed restaurant)."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "CONFLICT_ERROR",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            code=code,
            status_code=409,
            details=details,
        )
