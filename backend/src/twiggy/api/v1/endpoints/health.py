from __future__ import annotations

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import text

from twiggy import __version__
from twiggy.config.settings import get_settings
from twiggy.infrastructure.database import get_session_factory

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    """Health check response payload."""

    status: str
    service: str
    version: str
    environment: str
    database: str = "not_checked"


@router.get("/health", response_model=HealthResponse, summary="Service health check")
async def health_check(
    check_db: bool = Query(default=False, description="Optionally run a SELECT 1 probe"),
) -> HealthResponse:
    """Return service liveness metadata and optional database connectivity state."""
    settings = get_settings()
    db_status = "not_checked"
    if check_db:
        try:
            session_factory = get_session_factory()
            async with session_factory() as session:
                await session.execute(text("SELECT 1"))
            db_status = "ok"
        except Exception:
            db_status = "error"

    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=__version__,
        environment=settings.app_env,
        database=db_status,
    )
