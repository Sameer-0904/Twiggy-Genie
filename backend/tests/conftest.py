from __future__ import annotations

from collections.abc import AsyncGenerator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from twiggy.api.dependencies import get_token_verifier
from twiggy.api.main import app
from twiggy.config.settings import Settings, get_settings
from twiggy.infrastructure.database.base import Base
from twiggy.infrastructure.database.dataset_loader import validate_and_load_dataset
from twiggy.infrastructure.database.repositories import DishRepository, RestaurantRepository
from twiggy.infrastructure.database.session import get_db_session
from twiggy.infrastructure.security import TokenVerifier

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
    )


@pytest.fixture
def test_settings() -> Settings:
    """Expose deterministic test settings to tests."""
    return build_test_settings()


@pytest.fixture
async def db_engine() -> AsyncGenerator[AsyncEngine, None]:
    """Create an isolated in-memory SQLite async engine for unit and API tests."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_session(db_engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    """Provide a clean AsyncSession against the isolated test engine."""
    session_factory = async_sessionmaker(
        bind=db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    async with session_factory() as session:
        yield session


@pytest.fixture
async def seeded_session(db_session: AsyncSession) -> AsyncSession:
    """Populate the isolated test session with the official dataset."""
    report = validate_and_load_dataset(RAW_DATA_DIR, source="json", check_parity=True)
    await RestaurantRepository(db_session).upsert_many(report.restaurants)
    await DishRepository(db_session).upsert_many(report.dishes)
    await db_session.commit()
    return db_session


def _apply_app_overrides(session: AsyncSession, settings: Settings) -> None:
    async def _override_db_session() -> AsyncGenerator[AsyncSession, None]:
        yield session

    verifier = TokenVerifier(settings)
    app.dependency_overrides[get_db_session] = _override_db_session
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_token_verifier] = lambda: verifier


@pytest.fixture
async def async_client(
    db_session: AsyncSession,
    test_settings: Settings,
) -> AsyncGenerator[AsyncClient, None]:
    """Provide an HTTPX AsyncClient wired to the isolated test session."""
    _apply_app_overrides(db_session, test_settings)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture
async def seeded_client(
    seeded_session: AsyncSession,
    test_settings: Settings,
) -> AsyncGenerator[AsyncClient, None]:
    """Provide an HTTPX AsyncClient backed by the seeded 120-restaurant dataset."""
    _apply_app_overrides(seeded_session, test_settings)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
    app.dependency_overrides.clear()
