from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.application.services import AuthService, CartService, OrderService
from twiggy.config.settings import Settings
from twiggy.domain.enums.order import OrderStatus
from twiggy.domain.exceptions import ConflictError
from twiggy.infrastructure.database.models import OrderModel, RestaurantModel
from twiggy.schemas import OrderCreateRequest
from twiggy.simulator import OrderLifecycleSimulator


async def test_order_lifecycle_simulator_and_invalid_transitions(
    seeded_session: AsyncSession,
    test_settings: Settings,
) -> None:
    """Verify PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED & guards."""
    auth = AuthService(seeded_session, test_settings)
    user, _ = await auth.create_eval_user_and_token(
        diet_raw="veg",
        allergens=[],
        city_raw="Bengaluru",
        budget=1000,
    )
    await CartService(seeded_session).add_item(user, dish_id="D0001", quantity=1)
    order_service = OrderService(seeded_session)
    order_dto = await order_service.create_order(user, OrderCreateRequest())

    # Invalid jump PLACED -> DELIVERED must fail.
    with pytest.raises(ConflictError) as exc_info:
        await order_service.transition_order(order_dto.id, OrderStatus.DELIVERED)
    assert exc_info.value.code == "INVALID_ORDER_TRANSITION"

    sim = OrderLifecycleSimulator(seeded_session)
    await sim.advance_order(order_dto.id)  # ACCEPTED
    await sim.advance_order(order_dto.id)  # PREPARING

    # Cancellation once PREPARING must fail.
    with pytest.raises(ConflictError) as cancel_exc:
        await order_service.cancel_order(user.id, order_dto.id)
    assert cancel_exc.value.code == "ORDER_NOT_CANCELLABLE"

    # Tick-based time progression through OUT_FOR_DELIVERY and DELIVERED.
    future = datetime.now(UTC) + timedelta(seconds=60)
    advanced_1 = await sim.tick_due_orders(step_seconds=15, now=future)
    assert order_dto.id in advanced_1

    future_2 = future + timedelta(seconds=60)
    advanced_2 = await sim.tick_due_orders(step_seconds=15, now=future_2)
    assert order_dto.id in advanced_2

    final_track = await order_service.track_order(user.id, order_dto.id)
    assert final_track.status == OrderStatus.DELIVERED
    assert final_track.can_cancel is False
    assert [e.to_status for e in final_track.timeline] == [
        OrderStatus.PLACED,
        OrderStatus.ACCEPTED,
        OrderStatus.PREPARING,
        OrderStatus.OUT_FOR_DELIVERY,
        OrderStatus.DELIVERED,
    ]


async def test_closed_restaurant_at_checkout_and_transaction_rollback(
    seeded_session: AsyncSession,
    test_settings: Settings,
) -> None:
    """Verify checkout blocks closed restaurants and rolls back cleanly on DB failure."""
    auth = AuthService(seeded_session, test_settings)
    user, _ = await auth.create_eval_user_and_token(
        diet_raw="veg",
        allergens=[],
        city_raw="Bengaluru",
        budget=1000,
    )
    cart_service = CartService(seeded_session)
    await cart_service.add_item(user, dish_id="D0001", quantity=1)

    # Restaurant closes after user added dish to cart -> checkout must reject & keep cart.
    rest = await seeded_session.get(RestaurantModel, "R001")
    assert rest is not None
    rest.is_open = False
    await seeded_session.commit()

    order_service = OrderService(seeded_session)
    with pytest.raises(ConflictError) as closed_exc:
        await order_service.create_order(user, OrderCreateRequest())
    assert closed_exc.value.code == "RESTAURANT_CLOSED"
    assert len((await cart_service.get_cart(user)).items) == 1

    # Re-open restaurant, then simulate commit failure to verify full atomic rollback.
    rest.is_open = True
    await seeded_session.commit()

    with (
        patch.object(seeded_session, "commit", side_effect=RuntimeError("simulated db outage")),
        pytest.raises(RuntimeError, match="simulated db outage"),
    ):
        await order_service.create_order(user, OrderCreateRequest())

    order_count = int(
        (await seeded_session.execute(select(func.count(OrderModel.id)))).scalar_one()
    )
    assert order_count == 0
    await seeded_session.refresh(user)
    assert len((await cart_service.get_cart(user)).items) == 1
