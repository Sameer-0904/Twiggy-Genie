from __future__ import annotations

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from twiggy.domain.exceptions import TwiggyDomainError
from twiggy.schemas.common import ErrorDetail, ErrorResponse

logger = structlog.get_logger(__name__)


def _error_response(
    *,
    status_code: int,
    code: str,
    message: str,
    details: dict[str, object] | None = None,
) -> JSONResponse:
    payload = ErrorResponse(
        error=ErrorDetail(
            code=code,
            message=message,
            details=details or {},
        )
    )
    headers = {"WWW-Authenticate": "Bearer"} if status_code == 401 else None
    return JSONResponse(status_code=status_code, content=payload.model_dump(), headers=headers)


async def domain_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Convert domain exceptions into uniform HTTP error responses."""
    assert isinstance(exc, TwiggyDomainError)
    return _error_response(
        status_code=exc.status_code,
        code=exc.code,
        message=exc.message,
        details=exc.details,
    )


async def validation_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Normalize FastAPI request validation errors into ErrorResponse format."""
    assert isinstance(exc, RequestValidationError)
    return _error_response(
        status_code=422,
        code="VALIDATION_ERROR",
        message="Invalid request parameters.",
        details={"errors": exc.errors()},
    )


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Log unexpected exceptions without leaking internal stack traces."""
    logger.exception("unhandled_api_error", path=request.url.path, method=request.method)
    return _error_response(
        status_code=500,
        code="INTERNAL_SERVER_ERROR",
        message="An unexpected error occurred.",
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register centralized exception handlers on the FastAPI application."""
    app.add_exception_handler(TwiggyDomainError, domain_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)
