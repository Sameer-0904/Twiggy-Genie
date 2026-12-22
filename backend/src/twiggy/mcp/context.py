from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TypeVar
from uuid import UUID

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.mcpserver.exceptions import ToolError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from twiggy.config.settings import Settings, get_settings
from twiggy.domain.exceptions import AuthenticationError, TwiggyDomainError
from twiggy.infrastructure.database import get_session_factory
from twiggy.infrastructure.database.models import UserModel
from twiggy.infrastructure.database.repositories import UserRepository
from twiggy.infrastructure.security import TokenVerifier as JwtTokenVerifier

T = TypeVar("T")


@dataclass
class _MCPRuntimeOverrides:
    session_factory: async_sessionmaker[AsyncSession] | None = None
    settings: Settings | None = None
    verifier: JwtTokenVerifier | None = None


_runtime = _MCPRuntimeOverrides()


def configure_mcp_runtime(
    *,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
    settings: Settings | None = None,
    verifier: JwtTokenVerifier | None = None,
) -> None:
    """Override runtime dependencies for isolated MCP testing."""
    _runtime.session_factory = session_factory
    _runtime.settings = settings
    _runtime.verifier = verifier


def reset_mcp_runtime() -> None:
    """Restore default production MCP runtime dependencies."""
    _runtime.session_factory = None
    _runtime.settings = None
    _runtime.verifier = None


def get_mcp_settings() -> Settings:
    """Return active Settings for MCP authentication and business rules."""
    return _runtime.settings or get_settings()


def get_mcp_session_factory() -> async_sessionmaker[AsyncSession]:
    """Return active async_sessionmaker for MCP tool execution."""
    return _runtime.session_factory or get_session_factory()


def get_mcp_jwt_verifier() -> JwtTokenVerifier:
    """Return active JWT verifier for MCP bearer authentication."""
    return _runtime.verifier or JwtTokenVerifier(get_mcp_settings())


async def resolve_authenticated_user(session: AsyncSession) -> UserModel:
    """Load the authenticated UserModel exclusively from the MCP AccessToken context."""
    access_token = get_access_token()
    if access_token is None or not access_token.subject:
        raise AuthenticationError("Unauthenticated MCP request: Bearer token required.")

    try:
        user_id = UUID(access_token.subject)
    except ValueError as exc:
        raise AuthenticationError("Invalid user subject in MCP access token.") from exc

    user = await UserRepository(session).get_by_id(user_id)
    if user is None:
        raise AuthenticationError("Authenticated MCP user no longer exists.")
    return user


async def run_authenticated_tool(
    handler: Callable[[AsyncSession, UserModel, Settings], Awaitable[T]],
) -> T:
    """Run an MCP tool inside a scoped DB session with uniform error mapping."""
    settings = get_mcp_settings()
    session_factory = get_mcp_session_factory()
    async with session_factory() as session:
        try:
            user = await resolve_authenticated_user(session)
            return await handler(session, user, settings)
        except TwiggyDomainError as exc:
            error_payload = {
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                }
            }
            raise ToolError(json.dumps(error_payload)) from exc
