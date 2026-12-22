from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from twiggy.api.dependencies import get_auth_service, get_current_user
from twiggy.application.services import AuthService
from twiggy.infrastructure.database.models import UserModel
from twiggy.schemas import (
    AuthenticatedUserResponse,
    ErrorResponse,
    GoogleOAuthUrlResponse,
)

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.get(
    "/google/url",
    response_model=GoogleOAuthUrlResponse,
    responses={422: {"model": ErrorResponse}},
    summary="Get Supabase Google OAuth sign-in URL",
)
async def get_google_oauth_url(
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    redirect_to: Annotated[str | None, Query()] = None,
) -> GoogleOAuthUrlResponse:
    """Return the Supabase Google OAuth authorization URL (Google-only authentication)."""
    url = auth_service.build_google_oauth_url(redirect_to=redirect_to)
    return GoogleOAuthUrlResponse(url=url)


@router.post(
    "/session",
    response_model=AuthenticatedUserResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Verify Supabase Google OAuth token and sync local user",
)
async def sync_oauth_session(
    current_user: Annotated[UserModel, Depends(get_current_user)],
) -> AuthenticatedUserResponse:
    """Verify the Bearer JWT, provision the Google user if new, and return user identity."""
    return AuthService.to_auth_response(current_user)


@router.get(
    "/me",
    response_model=AuthenticatedUserResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Get current authenticated user",
)
async def get_me(
    current_user: Annotated[UserModel, Depends(get_current_user)],
) -> AuthenticatedUserResponse:
    """Return the authenticated user's identity and dietary profile summary."""
    return AuthService.to_auth_response(current_user)
