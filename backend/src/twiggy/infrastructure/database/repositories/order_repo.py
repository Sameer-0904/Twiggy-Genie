from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.domain.enums.order import ACTIVE_SIMULATOR_STATUSES
from twiggy.infrastructure.database.models.order import OrderModel


class OrderRepository:
    """Persistence operations for orders, snapshots, and lifecycle transitions."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id_for_user(
        self,
        user_id: UUID,
        order_id: str,
        *,
        for_update: bool = False,
    ) -> OrderModel | None:
        """Fetch an order strictly scoped to its owning user."""
        stmt = select(OrderModel).where(
            OrderModel.id == order_id.strip(),
            OrderModel.user_id == user_id,
        )
        if for_update:
            stmt = stmt.with_for_update()
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id(
        self,
        order_id: str,
        *,
        for_update: bool = False,
    ) -> OrderModel | None:
        """Fetch an order by ID for internal lifecycle simulator transitions."""
        stmt = select(OrderModel).where(OrderModel.id == order_id.strip())
        if for_update:
            stmt = stmt.with_for_update()
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_idempotency_key(
        self,
        user_id: UUID,
        idempotency_key: str,
    ) -> OrderModel | None:
        """Find an existing order created under the user's idempotency key."""
        stmt = select(OrderModel).where(
            OrderModel.user_id == user_id,
            OrderModel.idempotency_key == idempotency_key,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_confirmation_id_for_user(
        self,
        user_id: UUID,
        confirmation_id: str,
    ) -> OrderModel | None:
        """Find an existing order associated with a consumed confirmation_id."""
        stmt = select(OrderModel).where(
            OrderModel.user_id == user_id,
            OrderModel.confirmation_id == confirmation_id.strip(),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_latest_for_user(self, user_id: UUID) -> OrderModel | None:
        """Fetch the most recently placed order owned by the user."""
        stmt = (
            select(OrderModel)
            .where(OrderModel.user_id == user_id)
            .order_by(OrderModel.placed_at.desc(), OrderModel.id.desc())
            .limit(1)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        user_id: UUID,
        *,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[OrderModel], int]:
        """List a user's order history ordered newest-first alongside total count."""
        count_stmt = select(func.count(OrderModel.id)).where(OrderModel.user_id == user_id)
        total = int((await self._session.execute(count_stmt)).scalar_one())

        stmt = (
            select(OrderModel)
            .where(OrderModel.user_id == user_id)
            .order_by(OrderModel.placed_at.desc(), OrderModel.id.desc())
            .offset(offset)
            .limit(limit)
        )
        orders = list((await self._session.execute(stmt)).scalars().all())
        return orders, total

    async def list_active_for_simulator(self) -> list[OrderModel]:
        """Fetch all non-terminal orders eligible for simulator progression."""
        stmt = (
            select(OrderModel)
            .where(OrderModel.status.in_(ACTIVE_SIMULATOR_STATUSES))
            .order_by(OrderModel.placed_at.asc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    def add_order(self, order: OrderModel) -> OrderModel:
        """Stage a new OrderModel in the session."""
        self._session.add(order)
        return order
