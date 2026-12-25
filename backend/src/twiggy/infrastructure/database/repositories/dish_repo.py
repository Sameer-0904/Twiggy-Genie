from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from twiggy.domain.enums.food import VegType
from twiggy.infrastructure.database.models.dish import DishModel
from twiggy.infrastructure.database.models.restaurant import RestaurantModel
from twiggy.infrastructure.database.repositories.upsert import upsert_by_id


class DishRepository:
    """Persistence and query operations for restaurant menu dishes."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, dish_id: str) -> DishModel | None:
        """Fetch a single dish with its parent restaurant loaded in one JOIN."""
        stmt = (
            select(DishModel)
            .options(joinedload(DishModel.restaurant).lazyload(RestaurantModel.dishes))
            .where(DishModel.id == dish_id.strip())
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_restaurant(
        self,
        restaurant_id: str,
        *,
        veg_type: VegType | None = None,
        jain_only: bool = False,
        min_spice: int | None = None,
        max_spice: int | None = None,
        max_price: int | None = None,
        query: str | None = None,
    ) -> list[DishModel]:
        """Return filtered menu dishes for a restaurant ordered by rating and price."""
        stmt = select(DishModel).where(DishModel.restaurant_id == restaurant_id.strip())

        if veg_type is not None:
            stmt = stmt.where(DishModel.veg_type == veg_type)
        if jain_only:
            stmt = stmt.where(DishModel.jain_friendly.is_(True))
        if min_spice is not None:
            stmt = stmt.where(DishModel.spice_level >= min_spice)
        if max_spice is not None:
            stmt = stmt.where(DishModel.spice_level <= max_spice)
        if max_price is not None:
            stmt = stmt.where(DishModel.price <= max_price)
        if query is not None and query.strip():
            pattern = f"%{query.strip().lower()}%"
            stmt = stmt.where(func.lower(DishModel.name).like(pattern))

        stmt = stmt.order_by(
            DishModel.rating.desc(),
            DishModel.price.asc(),
            DishModel.id.asc(),
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def upsert_many(self, records: Sequence[dict[str, Any]], chunk_size: int = 250) -> int:
        """Idempotently upsert dish rows without creating duplicates."""
        update_cols = (
            "restaurant_id",
            "name",
            "veg_type",
            "jain_friendly",
            "spice_level",
            "allergens",
            "price",
            "prep_minutes",
            "rating",
        )
        return await upsert_by_id(
            self._session,
            DishModel,
            records,
            update_cols,
            chunk_size=chunk_size,
        )

    async def count(self) -> int:
        """Return total number of stored dishes."""
        result = await self._session.execute(select(func.count(DishModel.id)))
        return int(result.scalar_one())
