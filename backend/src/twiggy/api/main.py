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
from twiggy.config.settings import Settings, get_settings
from twiggy.infrastructure.database import dispose_engine, get_session_factory
from twiggy.mcp.server import create_mcp_bundle
from twiggy.simulator import run_simulator_loop


def create_app(settings_override: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI Commerce API and /mcp Streamable HTTP server."""
    settings = settings_override or get_settings()
    configure_logging(
        log_level=settings.log_level,
        json_logs=settings.app_env.lower() == "production",
    )

    mcp_server, mcp_http_app = create_mcp_bundle(settings)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
        """Manage MCP Streamable HTTP session manager, simulator loop, and DB disposal."""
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

        async with mcp_server.session_manager.run():
            try:
                yield
            finally:
                stop_event.set()
                if sim_task is not None:
                    sim_task.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await sim_task
                await dispose_engine()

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

    # Mount /mcp at root after REST routers to avoid Starlette Mount('/mcp') 307 redirects.
    application.mount("/", mcp_http_app)
    return application


app = create_app()
