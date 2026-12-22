from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.application.services import MenuService, RestaurantService
from twiggy.infrastructure.database import get_db_session
from twiggy.infrastructure.database.repositories import DishRepository, RestaurantRepository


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
