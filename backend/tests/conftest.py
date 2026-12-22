from __future__ import annotations

from collections.abc import AsyncGenerator, Generator
from pathlib import Path

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from twiggy.api.dependencies import get_token_verifier
from twiggy.api.main import app, create_app
from twiggy.config.settings import Settings, get_settings
from twiggy.infrastructure.database.base import Base
from twiggy.infrastructure.database.dataset_loader import validate_and_load_dataset
from twiggy.infrastructure.database.repositories import DishRepository, RestaurantRepository
from twiggy.infrastructure.database.session import get_db_session
from twiggy.infrastructure.security import TokenVerifier
from twiggy.mcp.context import configure_mcp_runtime, reset_mcp_runtime

RAW_DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"
TEST_SUPABASE_URL = "https://testproject.supabase.co"
TEST_JWT_SECRET = "test-jwt-secret-key-with-at-least-32-characters"


def build_test_settings() -> Settings:
    """Create deterministic Settings isolated from local `.env` files."""
    return Settings(
        app_env="test",
        debug=True,
        jwt_secret_key=TEST_JWT_SECRET,
        jwt_algorithm="HS256",
        supabase_url=TEST_SUPABASE_URL,
        supabase_publishable_key="test-publishable-key",
        supabase_jwt_secret="",
        enable_background_simulator=False,
        mcp_public_base_url="http://testserver",
        mcp_allowed_hosts=[
            "127.0.0.1:*",
            "localhost:*",
            "[::1]:*",
            "testserver",
            "testserver:*",
        ],
    )


@pytest.fixture
def test_settings() -> Settings:
    """Expose deterministic test settings to tests."""
    return build_test_settings()


@pytest.fixture
async def db_engine(tmp_path: Path) -> AsyncGenerator[AsyncEngine, None]:
    """Create an isolated file-backed SQLite engine with per-session connections."""
    db_file = tmp_path / "twiggy_test.db"
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_file.as_posix()}",
        echo=False,
        connect_args={"timeout": 30, "check_same_thread": False},
    )

    @event.listens_for(engine.sync_engine, "connect")
    def _set_sqlite_pragmas(dbapi_conn: object, _record: object) -> None:
        cursor = dbapi_conn.cursor()  # type: ignore[attr-defined]
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
def test_session_factory(db_engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Provide an async_sessionmaker bound to the isolated in-memory test engine."""
    return async_sessionmaker(
        bind=db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )


@pytest.fixture
async def db_session(
    test_session_factory: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncSession, None]:
    """Provide a clean AsyncSession against the isolated test engine."""
    async with test_session_factory() as session:
        yield session


@pytest.fixture
async def seeded_session(db_session: AsyncSession) -> AsyncSession:
    """Populate the isolated test session with the official dataset."""
    report = validate_and_load_dataset(RAW_DATA_DIR, source="json", check_parity=True)
    await RestaurantRepository(db_session).upsert_many(report.restaurants)
    await DishRepository(db_session).upsert_many(report.dishes)
    await db_session.commit()
    return db_session


def _apply_app_overrides(
    target_app: FastAPI,
    session: AsyncSession,
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> None:
    async def _override_db_session() -> AsyncGenerator[AsyncSession, None]:
        yield session

    verifier = TokenVerifier(settings)
    target_app.dependency_overrides[get_db_session] = _override_db_session
    target_app.dependency_overrides[get_settings] = lambda: settings
    target_app.dependency_overrides[get_token_verifier] = lambda: verifier
    configure_mcp_runtime(
        session_factory=session_factory,
        settings=settings,
        verifier=verifier,
    )


@pytest.fixture
async def async_client(
    db_session: AsyncSession,
    test_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
) -> AsyncGenerator[AsyncClient, None]:
    """Provide an HTTPX AsyncClient wired to the isolated test session."""
    _apply_app_overrides(app, db_session, test_session_factory, test_settings)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
    app.dependency_overrides.clear()
    reset_mcp_runtime()


@pytest.fixture
async def seeded_client(
    seeded_session: AsyncSession,
    test_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
) -> AsyncGenerator[AsyncClient, None]:
    """Provide an HTTPX AsyncClient backed by the seeded 120-restaurant dataset."""
    _apply_app_overrides(app, seeded_session, test_session_factory, test_settings)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
    app.dependency_overrides.clear()
    reset_mcp_runtime()


@pytest.fixture
def mcp_app(
    seeded_session: AsyncSession,
    test_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
) -> Generator[FastAPI, None, None]:
    """Provide an isolated FastAPI + Streamable HTTP /mcp app without cross-task lifespan."""
    isolated_app = create_app(test_settings)
    _apply_app_overrides(isolated_app, seeded_session, test_session_factory, test_settings)
    yield isolated_app
    isolated_app.dependency_overrides.clear()
    reset_mcp_runtime()
