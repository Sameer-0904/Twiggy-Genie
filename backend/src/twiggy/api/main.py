from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from twiggy import __version__
from twiggy.api.v1.endpoints.health import router as health_router
from twiggy.api.v1.router import api_v1_router
from twiggy.config.logging import configure_logging
from twiggy.config.settings import get_settings


def create_app() -> FastAPI:
    """Create and configure the Phase 0 FastAPI application shell."""
    settings = get_settings()
    configure_logging(
        log_level=settings.log_level,
        json_logs=settings.app_env.lower() == "production",
    )

    application = FastAPI(
        title=settings.app_name,
        version=__version__,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(health_router)
    application.include_router(api_v1_router)
    return application


app = create_app()
