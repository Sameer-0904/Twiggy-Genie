from __future__ import annotations

from typing import Any

from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from twiggy.config.settings import get_settings

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def normalize_async_database_url(raw_url: str) -> tuple[str, dict[str, Any]]:
    """Normalize PostgreSQL URLs for asyncpg and configure Supabase pooler/SSL options."""
    normalized = raw_url.strip()
    if normalized.startswith("postgres://"):
        normalized = "postgresql+asyncpg://" + normalized.removeprefix("postgres://")
    elif normalized.startswith("postgresql://"):
        normalized = "postgresql+asyncpg://" + normalized.removeprefix("postgresql://")

    url: URL = make_url(normalized)
    connect_args: dict[str, Any] = {}

    if url.drivername.startswith("postgresql+asyncpg"):
        query = dict(url.query)
        sslmode = query.pop("sslmode", None)
        ssl_param = query.pop("ssl", None)

        if sslmode is not None:
            mode_val = sslmode if isinstance(sslmode, str) else sslmode[0]
            if mode_val.lower() in {"require", "verify-ca", "verify-full"}:
                connect_args["ssl"] = "require"
        elif ssl_param is not None:
            ssl_val = ssl_param if isinstance(ssl_param, str) else ssl_param[0]
            connect_args["ssl"] = ssl_val

        host = (url.host or "").lower()
        is_supabase = host.endswith(".supabase.com") or host.endswith(".supabase.co")
        if is_supabase and "ssl" not in connect_args:
            connect_args["ssl"] = "require"

        # Supavisor transaction mode (port 6543) does not support prepared statements.
        if url.port == 6543:
            connect_args["statement_cache_size"] = 0
            connect_args["prepared_statement_cache_size"] = 0

        url = url.set(query=query)

    return url.render_as_string(hide_password=False), connect_args


def get_engine() -> AsyncEngine:
    """Return the singleton AsyncEngine configured from runtime Settings."""
    global _engine
    if _engine is None:
        settings = get_settings()
        db_url, connect_args = normalize_async_database_url(settings.database_url)
        engine_kwargs: dict[str, Any] = {
            "echo": False,
            "pool_pre_ping": True,
            "connect_args": connect_args,
        }
        if not db_url.startswith("sqlite"):
            engine_kwargs["pool_size"] = 5
            engine_kwargs["max_overflow"] = 10
        _engine = create_async_engine(db_url, **engine_kwargs)
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Return the singleton async_sessionmaker bound to the primary AsyncEngine."""
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            bind=get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
    return _session_factory


async def dispose_engine() -> None:
    """Dispose the database connection pool cleanly on application shutdown."""
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
        _engine = None
    _session_factory = None
