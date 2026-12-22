from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.application.services import (
    AuthService,
    CartService,
    ConfirmationService,
    MenuService,
    OrderService,
    RestaurantService,
    UserService,
)
from twiggy.config.settings import Settings, get_settings
from twiggy.domain.exceptions import AuthenticationError
from twiggy.infrastructure.database import get_db_session
from twiggy.infrastructure.database.models import UserModel
from twiggy.infrastructure.database.repositories import DishRepository, RestaurantRepository
from twiggy.infrastructure.security import TokenVerifier

bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache
def get_token_verifier() -> TokenVerifier:
    """Return cached issuer-pinned JWT TokenVerifier."""
    return TokenVerifier(get_settings())


def get_auth_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    verifier: Annotated[TokenVerifier, Depends(get_token_verifier)],
) -> AuthService:
    """Provide an AuthService bound to the current request session."""
    return AuthService(session, settings, token_verifier=verifier)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserModel:
    """Authenticate Bearer JWT credentials and return the owning UserModel."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Missing Bearer authentication token.")
    return await auth_service.authenticate_bearer_token(credentials.credentials)


def get_user_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> UserService:
    """Provide a UserService bound to the current request session."""
    return UserService(session)


def get_cart_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> CartService:
    """Provide a CartService bound to the current request session."""
    return CartService(session)


def get_order_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> OrderService:
    """Provide an OrderService bound to the current request session."""
    return OrderService(session)


def get_confirmation_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ConfirmationService:
    """Provide a ConfirmationService bound to the current request session."""
    return ConfirmationService(session, settings)


def get_restaurant_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> RestaurantService:
    """Provide a RestaurantService bound to the request database session."""
    return RestaurantService(RestaurantRepository(session))


def get_menu_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> MenuService:
    """Provide a MenuService bound to the request database session."""
    return MenuService(RestaurantRepository(session), DishRepository(session))
