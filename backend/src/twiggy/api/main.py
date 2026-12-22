from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from twiggy import __version__
from twiggy.api.exception_handlers import register_exception_handlers
from twiggy.api.v1.endpoints.eval import router as eval_router
from twiggy.api.v1.endpoints.health import router as health_router
from twiggy.api.v1.router import api_v1_router
from twiggy.config.logging import configure_logging
from twiggy.config.settings import get_settings
from twiggy.infrastructure.database import dispose_engine, get_session_factory
from twiggy.simulator import run_simulator_loop


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage background order simulator and clean database pool disposal."""
    settings = get_settings()
    stop_event = asyncio.Event()
    sim_task: asyncio.Task[None] | None = None

    if settings.enable_background_simulator:
        sim_task = asyncio.create_task(
            run_simulator_loop(
                get_session_factory(),
                step_seconds=settings.order_simulator_step_seconds,
                stop_event=stop_event,
            )
        )

    try:
        yield
    finally:
        stop_event.set()
        if sim_task is not None:
            sim_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await sim_task
        await dispose_engine()


def create_app() -> FastAPI:
    """Create and configure the FastAPI Commerce API application."""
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
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)
    application.include_router(health_router)
    application.include_router(eval_router)
    application.include_router(api_v1_router)
    return application


app = create_app()
