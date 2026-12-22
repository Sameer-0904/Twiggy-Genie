from __future__ import annotations

import math
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.application.services.delivery_service import DeliveryService
from twiggy.domain.enums.food import normalize_city
from twiggy.domain.enums.order import (
    CANCELLABLE_ORDER_STATUSES,
    VALID_ORDER_TRANSITIONS,
    OrderStatus,
)
from twiggy.domain.exceptions import ConflictError, DomainValidationError, EntityNotFoundError
from twiggy.domain.policies.pricing import calculate_order_pricing
from twiggy.guardrails.transaction import validate_cart_items_safety
from twiggy.infrastructure.database.models import (
    CartModel,
    OrderItemModel,
    OrderModel,
    OrderStatusEventModel,
    UserModel,
)
from twiggy.infrastructure.database.repositories import (
    CartRepository,
    OrderRepository,
    UserRepository,
)
from twiggy.schemas.common import PaginationMeta
from twiggy.schemas.order import (
    OrderCreateRequest,
    OrderItemResponse,
    OrderListResponse,
    OrderResponse,
    OrderStatusEventResponse,
    OrderTrackResponse,
)


def _apply_status_timestamp(order: OrderModel, status: OrderStatus, now: datetime) -> None:
    if status == OrderStatus.ACCEPTED:
        order.accepted_at = now
    elif status == OrderStatus.PREPARING:
        order.preparing_at = now
    elif status == OrderStatus.OUT_FOR_DELIVERY:
        order.out_for_delivery_at = now
    elif status == OrderStatus.DELIVERED:
        order.delivered_at = now
    elif status == OrderStatus.CANCELLED:
        order.cancelled_at = now


class OrderService:
    """Atomic order creation, lifecycle validation, tracking, and cancellation."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._cart_repo = CartRepository(session)
        self._order_repo = OrderRepository(session)
        self._user_repo = UserRepository(session)

    @staticmethod
    def to_order_response(order: OrderModel) -> OrderResponse:
        """Convert OrderModel into full OrderResponse DTO."""
        return OrderResponse(
            id=order.id,
            user_id=order.user_id,
            restaurant_id=order.restaurant_id,
            restaurant_name=order.restaurant.name,
            status=order.status,
            delivery_address=order.delivery_address,
            delivery_city=order.delivery_city,
            subtotal=order.subtotal,
            delivery_fee=order.delivery_fee,
            taxes=order.taxes,
            total_amount=order.total_amount,
            estimated_eta_minutes=order.estimated_eta_minutes,
            can_cancel=order.status in CANCELLABLE_ORDER_STATUSES,
            notes=order.notes,
            cancellation_reason=order.cancellation_reason,
            placed_at=order.placed_at,
            accepted_at=order.accepted_at,
            preparing_at=order.preparing_at,
            out_for_delivery_at=order.out_for_delivery_at,
            delivered_at=order.delivered_at,
            cancelled_at=order.cancelled_at,
            items=[
                OrderItemResponse(
                    id=item.id,
                    dish_id=item.dish_id,
                    dish_name=item.dish_name_snapshot,
                    veg_type=item.veg_type_snapshot,
                    unit_price=item.unit_price_snapshot,
                    quantity=item.quantity,
                    line_total=item.line_total,
                )
                for item in order.items
            ],
            timeline=[
                OrderStatusEventResponse(
                    from_status=ev.from_status,
                    to_status=ev.to_status,
                    actor=ev.actor,
                    note=ev.note,
                    created_at=ev.created_at,
                )
                for ev in order.status_events
            ],
        )

    async def resolve_delivery_destination(
        self,
        user: UserModel,
        *,
        address_id: UUID | None = None,
        delivery_address: str | None = None,
        delivery_city: str | None = None,
        delivery_lat: float | None = None,
        delivery_lng: float | None = None,
    ) -> tuple[str, str, float | None, float | None]:
        """Resolve validated delivery address and coordinates owned by the user."""
        if address_id is not None:
            addr = await self._user_repo.get_address_for_user(user.id, address_id)
            if addr is None:
                raise EntityNotFoundError("Address", str(address_id))
            return addr.address_line, addr.city, addr.lat, addr.lng

        if delivery_address is not None:
            raw_city = delivery_city or user.city
            try:
                city = normalize_city(raw_city)
            except ValueError as exc:
                raise DomainValidationError(str(exc)) from exc
            return (
                delivery_address.strip(),
                city,
                delivery_lat,
                delivery_lng,
            )

        default_addr = await self._user_repo.get_default_address(user.id)
        if default_addr is not None:
            return (
                default_addr.address_line,
                default_addr.city,
                default_addr.lat,
                default_addr.lng,
            )

        return (f"{user.city} Central", user.city, None, None)

    async def finalize_order_from_cart(
        self,
        *,
        user: UserModel,
        cart: CartModel,
        delivery_address: str,
        delivery_city: str,
        delivery_lat: float | None,
        delivery_lng: float | None,
        notes: str | None,
        idempotency_key: str | None,
        confirmation_id: str | None,
    ) -> OrderResponse:
        """Create an atomic order from a validated cart and commit the transaction."""
        validate_cart_items_safety(user, cart)
        restaurant = cart.restaurant
        assert restaurant is not None

        delivery_est = DeliveryService.estimate_for_restaurant(
            restaurant_lat=restaurant.lat,
            restaurant_lng=restaurant.lng,
            restaurant_city=restaurant.city,
            user_lat=delivery_lat,
            user_lng=delivery_lng,
        )

        subtotal = 0
        max_prep = 0
        order_items: list[OrderItemModel] = []
        for cart_item in cart.items:
            dish = cart_item.dish
            line_total = dish.price * cart_item.quantity
            subtotal += line_total
            if dish.prep_minutes > max_prep:
                max_prep = dish.prep_minutes
            order_items.append(
                OrderItemModel(
                    id=uuid4(),
                    dish_id=dish.id,
                    dish_name_snapshot=dish.name,
                    veg_type_snapshot=dish.veg_type,
                    unit_price_snapshot=dish.price,
                    quantity=cart_item.quantity,
                    line_total=line_total,
                )
            )

        pricing = calculate_order_pricing(subtotal, distance_km=delivery_est.distance_km)
        eta_minutes = DeliveryService.dish_eta_minutes(max_prep, delivery_est.travel_minutes)
        assert eta_minutes is not None

        now = datetime.now(UTC)
        order_id = f"ORD-{uuid4().hex[:12].upper()}"
        order = OrderModel(
            id=order_id,
            user_id=user.id,
            restaurant_id=restaurant.id,
            status=OrderStatus.PLACED,
            delivery_address=delivery_address,
            delivery_city=delivery_city,
            delivery_lat=delivery_lat,
            delivery_lng=delivery_lng,
            subtotal=pricing.subtotal,
            delivery_fee=pricing.delivery_fee,
            taxes=pricing.taxes,
            total_amount=pricing.total_amount,
            estimated_eta_minutes=eta_minutes,
            idempotency_key=idempotency_key,
            confirmation_id=confirmation_id,
            notes=notes,
            placed_at=now,
            items=order_items,
            status_events=[
                OrderStatusEventModel(
                    id=uuid4(),
                    from_status=None,
                    to_status=OrderStatus.PLACED,
                    actor="user",
                    note="Order placed",
                    created_at=now,
                )
            ],
        )

        self._order_repo.add_order(order)
        await self._cart_repo.clear_cart(cart)
        cart.version += 1

        try:
            await self._session.commit()
        except IntegrityError:
            await self._session.rollback()
            if idempotency_key is not None:
                winner = await self._order_repo.get_by_idempotency_key(user.id, idempotency_key)
                if winner is not None:
                    return self.to_order_response(winner)
            raise
        except Exception:
            await self._session.rollback()
            raise

        created = await self._order_repo.get_by_id_for_user(user.id, order_id)
        assert created is not None
        return self.to_order_response(created)

    async def create_order(
        self,
        user: UserModel,
        payload: OrderCreateRequest,
    ) -> OrderResponse:
        """Convert the user's cart into an order inside a single atomic transaction."""
        idem_key = payload.idempotency_key.strip() if payload.idempotency_key else None
        if idem_key is not None:
            existing = await self._order_repo.get_by_idempotency_key(user.id, idem_key)
            if existing is not None:
                return self.to_order_response(existing)

        cart = await self._cart_repo.get_by_user_id(user.id, for_update=True)
        if cart is None:
            raise ConflictError("Your cart is empty.", code="EMPTY_CART")

        await self._session.refresh(cart, attribute_names=["items", "restaurant"])
        validate_cart_items_safety(user, cart)

        delivery_address, delivery_city, delivery_lat, delivery_lng = (
            await self.resolve_delivery_destination(
                user,
                address_id=payload.address_id,
                delivery_address=payload.delivery_address,
                delivery_city=payload.delivery_city,
                delivery_lat=payload.delivery_lat,
                delivery_lng=payload.delivery_lng,
            )
        )
        return await self.finalize_order_from_cart(
            user=user,
            cart=cart,
            delivery_address=delivery_address,
            delivery_city=delivery_city,
            delivery_lat=delivery_lat,
            delivery_lng=delivery_lng,
            notes=payload.notes.strip() if payload.notes else None,
            idempotency_key=idem_key,
            confirmation_id=None,
        )

    async def list_orders(
        self,
        user_id: UUID,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> OrderListResponse:
        """List authenticated user's orders newest-first."""
        offset = (page - 1) * page_size
        orders, total = await self._order_repo.list_for_user(
            user_id,
            offset=offset,
            limit=page_size,
        )
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return OrderListResponse(
            items=[self.to_order_response(o) for o in orders],
            pagination=PaginationMeta(
                total=total,
                page=page,
                page_size=page_size,
                total_pages=total_pages,
            ),
        )

    async def get_order(self, user_id: UUID, order_id: str) -> OrderResponse:
        """Fetch an order owned by the authenticated user."""
        order = await self._order_repo.get_by_id_for_user(user_id, order_id)
        if order is None:
            raise EntityNotFoundError("Order", order_id)
        return self.to_order_response(order)

    async def track_order(
        self,
        user_id: UUID,
        order_id: str | None = None,
    ) -> OrderTrackResponse:
        """Return live tracking status and timeline for an owned order (or latest order)."""
        if order_id is None or not order_id.strip():
            order = await self._order_repo.get_latest_for_user(user_id)
            if order is None:
                raise EntityNotFoundError("Order", "latest")
        else:
            order = await self._order_repo.get_by_id_for_user(user_id, order_id)
            if order is None:
                raise EntityNotFoundError("Order", order_id)
        return OrderTrackResponse(
            order_id=order.id,
            restaurant_id=order.restaurant_id,
            restaurant_name=order.restaurant.name,
            status=order.status,
            estimated_eta_minutes=order.estimated_eta_minutes,
            can_cancel=order.status in CANCELLABLE_ORDER_STATUSES,
            placed_at=order.placed_at,
            accepted_at=order.accepted_at,
            preparing_at=order.preparing_at,
            out_for_delivery_at=order.out_for_delivery_at,
            delivered_at=order.delivered_at,
            cancelled_at=order.cancelled_at,
            timeline=[
                OrderStatusEventResponse(
                    from_status=ev.from_status,
                    to_status=ev.to_status,
                    actor=ev.actor,
                    note=ev.note,
                    created_at=ev.created_at,
                )
                for ev in order.status_events
            ],
        )

    async def cancel_order(
        self,
        user_id: UUID,
        order_id: str,
        *,
        reason: str | None = None,
    ) -> OrderResponse:
        """Cancel an owned order if it is still in PLACED or ACCEPTED stage."""
        order = await self._order_repo.get_by_id_for_user(user_id, order_id, for_update=True)
        if order is None:
            raise EntityNotFoundError("Order", order_id)

        if order.status not in CANCELLABLE_ORDER_STATUSES:
            raise ConflictError(
                f"Order in status '{order.status.value}' can no longer be cancelled.",
                code="ORDER_NOT_CANCELLABLE",
                details={"order_id": order.id, "status": order.status.value},
            )

        now = datetime.now(UTC)
        prev_status = order.status
        order.status = OrderStatus.CANCELLED
        order.cancellation_reason = reason.strip() if reason else None
        _apply_status_timestamp(order, OrderStatus.CANCELLED, now)
        order.status_events.append(
            OrderStatusEventModel(
                id=uuid4(),
                order_id=order.id,
                from_status=prev_status,
                to_status=OrderStatus.CANCELLED,
                actor="user",
                note=order.cancellation_reason or "Cancelled by user",
                created_at=now,
            )
        )
        await self._session.commit()

        refreshed = await self._order_repo.get_by_id_for_user(user_id, order.id)
        assert refreshed is not None
        return self.to_order_response(refreshed)

    async def transition_order(
        self,
        order_id: str,
        target_status: OrderStatus,
        *,
        actor: str = "simulator",
        note: str | None = None,
    ) -> OrderModel:
        """Transition an order along valid lifecycle edges."""
        order = await self._order_repo.get_by_id(order_id, for_update=True)
        if order is None:
            raise EntityNotFoundError("Order", order_id)

        allowed = VALID_ORDER_TRANSITIONS[order.status]
        if target_status not in allowed:
            raise ConflictError(
                f"Invalid transition from '{order.status.value}' to '{target_status.value}'.",
                code="INVALID_ORDER_TRANSITION",
                details={
                    "order_id": order.id,
                    "from_status": order.status.value,
                    "to_status": target_status.value,
                },
            )

        now = datetime.now(UTC)
        prev_status = order.status
        order.status = target_status
        _apply_status_timestamp(order, target_status, now)
        order.status_events.append(
            OrderStatusEventModel(
                id=uuid4(),
                order_id=order.id,
                from_status=prev_status,
                to_status=target_status,
                actor=actor,
                note=note or f"Transitioned to {target_status.value}",
                created_at=now,
            )
        )
        await self._session.commit()

        refreshed = await self._order_repo.get_by_id(order.id)
        assert refreshed is not None
        return refreshed
