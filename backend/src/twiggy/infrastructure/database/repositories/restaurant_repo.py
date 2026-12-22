from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy import case, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.domain.enums.food import VegType
from twiggy.infrastructure.database.models.dish import DishModel
from twiggy.infrastructure.database.models.restaurant import RestaurantModel
from twiggy.infrastructure.database.repositories.upsert import upsert_by_id


@dataclass(frozen=True, slots=True)
class RestaurantSummaryRow:
    """Restaurant ORM row paired with menu summary aggregates."""

    restaurant: RestaurantModel
    dish_count: int
    veg_dish_count: int
    jain_dish_count: int
    min_dish_price: int | None
    max_dish_price: int | None
    min_prep_minutes: int | None


class RestaurantRepository:
    """Persistence and query operations for restaurants."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _stats_subquery() -> Any:
        return (
            select(
                DishModel.restaurant_id.label("restaurant_id"),
                func.count(DishModel.id).label("dish_count"),
                func.coalesce(
                    func.sum(case((DishModel.veg_type == VegType.VEG, 1), else_=0)),
                    0,
                ).label("veg_dish_count"),
                func.coalesce(
                    func.sum(case((DishModel.jain_friendly.is_(True), 1), else_=0)),
                    0,
                ).label("jain_dish_count"),
                func.min(DishModel.price).label("min_dish_price"),
                func.max(DishModel.price).label("max_dish_price"),
                func.min(DishModel.prep_minutes).label("min_prep_minutes"),
            )
            .group_by(DishModel.restaurant_id)
            .subquery()
        )

    @staticmethod
    def _to_summary(row: Any) -> RestaurantSummaryRow:
        return RestaurantSummaryRow(
            restaurant=row[0],
            dish_count=int(row.dish_count or 0),
            veg_dish_count=int(row.veg_dish_count or 0),
            jain_dish_count=int(row.jain_dish_count or 0),
            min_dish_price=int(row.min_dish_price) if row.min_dish_price is not None else None,
            max_dish_price=int(row.max_dish_price) if row.max_dish_price is not None else None,
            min_prep_minutes=(
                int(row.min_prep_minutes) if row.min_prep_minutes is not None else None
            ),
        )

    async def list_with_stats(
        self,
        *,
        city: str | None = None,
        cuisine: str | None = None,
        query: str | None = None,
        veg_only: bool = False,
        jain_only: bool = False,
        open_only: bool = False,
        min_rating: float | None = None,
        max_price_band: int | None = None,
        max_dish_price: int | None = None,
    ) -> list[RestaurantSummaryRow]:
        """Fetch restaurants matching SQL filters along with menu aggregates."""
        stats = self._stats_subquery()
        stmt = (
            select(
                RestaurantModel,
                stats.c.dish_count,
                stats.c.veg_dish_count,
                stats.c.jain_dish_count,
                stats.c.min_dish_price,
                stats.c.max_dish_price,
                stats.c.min_prep_minutes,
            )
            .outerjoin(stats, RestaurantModel.id == stats.c.restaurant_id)
        )

        if city is not None:
            stmt = stmt.where(func.lower(RestaurantModel.city) == city.strip().lower())
        if cuisine is not None:
            stmt = stmt.where(func.lower(RestaurantModel.cuisine) == cuisine.strip().lower())
        if open_only:
            stmt = stmt.where(RestaurantModel.is_open.is_(True))
        if min_rating is not None:
            stmt = stmt.where(RestaurantModel.rating >= Decimal(str(min_rating)))
        if max_price_band is not None:
            stmt = stmt.where(RestaurantModel.price_band <= max_price_band)

        if veg_only:
            stmt = stmt.where(
                exists(
                    select(DishModel.id).where(
                        DishModel.restaurant_id == RestaurantModel.id,
                        DishModel.veg_type == VegType.VEG,
                    )
                )
            )
        if jain_only:
            stmt = stmt.where(
                exists(
                    select(DishModel.id).where(
                        DishModel.restaurant_id == RestaurantModel.id,
                        DishModel.jain_friendly.is_(True),
                    )
                )
            )
        if max_dish_price is not None:
            stmt = stmt.where(
                exists(
                    select(DishModel.id).where(
                        DishModel.restaurant_id == RestaurantModel.id,
                        DishModel.price <= max_dish_price,
                    )
                )
            )
        if query is not None and query.strip():
            pattern = f"%{query.strip().lower()}%"
            stmt = stmt.where(
                or_(
                    func.lower(RestaurantModel.name).like(pattern),
                    func.lower(RestaurantModel.cuisine).like(pattern),
                    exists(
                        select(DishModel.id).where(
                            DishModel.restaurant_id == RestaurantModel.id,
                            func.lower(DishModel.name).like(pattern),
                        )
                    ),
                )
            )

        stmt = stmt.order_by(RestaurantModel.rating.desc(), RestaurantModel.id.asc())
        result = await self._session.execute(stmt)
        return [self._to_summary(row) for row in result.all()]

    async def get_by_id_with_stats(self, restaurant_id: str) -> RestaurantSummaryRow | None:
        """Fetch a single restaurant by primary ID along with menu summary stats."""
        stats = self._stats_subquery()
        stmt = (
            select(
                RestaurantModel,
                stats.c.dish_count,
                stats.c.veg_dish_count,
                stats.c.jain_dish_count,
                stats.c.min_dish_price,
                stats.c.max_dish_price,
                stats.c.min_prep_minutes,
            )
            .outerjoin(stats, RestaurantModel.id == stats.c.restaurant_id)
            .where(RestaurantModel.id == restaurant_id.strip())
        )
        result = await self._session.execute(stmt)
        row = result.first()
        return self._to_summary(row) if row is not None else None

    async def upsert_many(self, records: Sequence[dict[str, Any]], chunk_size: int = 200) -> int:
        """Idempotently upsert restaurant rows without creating duplicates."""
        update_cols = (
            "name",
            "city",
            "cuisine",
            "description",
            "lat",
            "lng",
            "rating",
            "open_hours",
            "is_open",
            "price_band",
        )
        return await upsert_by_id(
            self._session,
            RestaurantModel,
            records,
            update_cols,
            chunk_size=chunk_size,
        )

    async def count(self) -> int:
        """Return total number of stored restaurants."""
        result = await self._session.execute(select(func.count(RestaurantModel.id)))
        return int(result.scalar_one())
