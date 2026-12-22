from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.infrastructure.database.models import OrderConfirmationModel


class ConfirmationRepository:
    """Persistence operations for expiring single-use order confirmations."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id_for_user(
        self,
        user_id: UUID,
        confirmation_id: str,
        *,
        for_update: bool = False,
    ) -> OrderConfirmationModel | None:
        """Fetch an order confirmation strictly scoped to its owning user."""
        stmt = select(OrderConfirmationModel).where(
            OrderConfirmationModel.id == confirmation_id.strip(),
            OrderConfirmationModel.user_id == user_id,
        )
        if for_update:
            stmt = stmt.with_for_update()
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    def add(self, confirmation: OrderConfirmationModel) -> OrderConfirmationModel:
        """Stage a new OrderConfirmationModel in the current session."""
        self._session.add(confirmation)
        return confirmation

    async def mark_consumed_atomic(
        self,
        *,
        confirmation_id: str,
        user_id: UUID,
        consumed_at: datetime,
        idempotency_key: str | None,
    ) -> bool:
        """Atomically mark confirmation consumed only if still unconsumed (CAS guard)."""
        stmt = (
            update(OrderConfirmationModel)
            .where(
                OrderConfirmationModel.id == confirmation_id,
                OrderConfirmationModel.user_id == user_id,
                OrderConfirmationModel.consumed_at.is_(None),
            )
            .values(
                consumed_at=consumed_at,
                consumed_idempotency_key=idempotency_key,
            )
        )
        result = await self._session.execute(stmt)
        return bool(getattr(result, "rowcount", 0) == 1)
