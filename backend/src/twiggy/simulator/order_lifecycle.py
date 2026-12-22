from __future__ import annotations

import asyncio
import contextlib
from datetime import UTC, datetime

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from twiggy.application.services.order_service import OrderService
from twiggy.domain.enums.order import NEXT_SIMULATOR_STATUS, OrderStatus
from twiggy.domain.exceptions import ConflictError
from twiggy.infrastructure.database.models import OrderModel
from twiggy.infrastructure.database.repositories import OrderRepository

logger = structlog.get_logger(__name__)


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _last_transition_time(order: OrderModel) -> datetime:
    if order.status == OrderStatus.OUT_FOR_DELIVERY and order.out_for_delivery_at:
        return _ensure_utc(order.out_for_delivery_at)
    if order.status == OrderStatus.PREPARING and order.preparing_at:
        return _ensure_utc(order.preparing_at)
    if order.status == OrderStatus.ACCEPTED and order.accepted_at:
        return _ensure_utc(order.accepted_at)
    return _ensure_utc(order.placed_at)


class OrderLifecycleSimulator:
    """Deterministic simulator advancing active orders through valid lifecycle steps."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._order_repo = OrderRepository(session)
        self._order_service = OrderService(session)

    async def advance_order(self, order_id: str) -> OrderModel:
        """Advance a single order to its next deterministic lifecycle stage."""
        order = await self._order_repo.get_by_id(order_id)
        if order is None:
            return await self._order_service.transition_order(order_id, OrderStatus.ACCEPTED)

        next_status = NEXT_SIMULATOR_STATUS.get(order.status)
        if next_status is None:
            raise ConflictError(
                f"Order '{order.id}' is already in terminal status '{order.status.value}'.",
                code="INVALID_ORDER_TRANSITION",
            )
        return await self._order_service.transition_order(
            order.id,
            next_status,
            actor="simulator",
        )

    async def tick_due_orders(
        self,
        *,
        step_seconds: int,
        now: datetime | None = None,
    ) -> list[str]:
        """Advance all active orders whose current stage elapsed >= step_seconds."""
        current_time = _ensure_utc(now or datetime.now(UTC))
        active_orders = await self._order_repo.list_active_for_simulator()
        advanced_ids: list[str] = []

        for order in active_orders:
            next_status = NEXT_SIMULATOR_STATUS.get(order.status)
            if next_status is None:
                continue
            elapsed = (current_time - _last_transition_time(order)).total_seconds()
            if elapsed >= step_seconds:
                await self._order_service.transition_order(
                    order.id,
                    next_status,
                    actor="simulator",
                )
                advanced_ids.append(order.id)

        return advanced_ids


async def run_simulator_loop(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    step_seconds: int,
    stop_event: asyncio.Event,
) -> None:
    """Periodic background loop driving automatic order lifecycle progression."""
    poll_interval = max(1, min(step_seconds, 10))
    while not stop_event.is_set():
        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.wait_for(stop_event.wait(), timeout=poll_interval)
        if stop_event.is_set():
            break

        try:
            async with session_factory() as session:
                simulator = OrderLifecycleSimulator(session)
                advanced = await simulator.tick_due_orders(step_seconds=step_seconds)
                if advanced:
                    logger.info("simulator_orders_advanced", order_ids=advanced)
        except Exception as exc:
            logger.warning("simulator_tick_skipped", error=str(exc))
