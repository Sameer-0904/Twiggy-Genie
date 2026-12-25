from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.application.services.delivery_service import DeliveryService
from twiggy.application.services.order_service import OrderService
from twiggy.config.settings import Settings
from twiggy.domain.exceptions import ConflictError, EntityNotFoundError
from twiggy.domain.policies.pricing import calculate_order_pricing
from twiggy.guardrails.budget import evaluate_budget
from twiggy.guardrails.transaction import (
    validate_cart_items_safety,
    validate_confirmation_for_checkout,
)
from twiggy.infrastructure.database.models import OrderConfirmationModel, UserModel
from twiggy.infrastructure.database.repositories import (
    CartRepository,
    ConfirmationRepository,
    OrderRepository,
)
from twiggy.schemas.confirmation import (
    ConfirmOrderRequest,
    OrderPreviewRequest,
    OrderPreviewResponse,
    PreviewItemSummary,
)
from twiggy.schemas.order import OrderResponse


class ConfirmationService:
    """Preview-and-confirm checkout orchestration enforcing single-use confirmations."""

    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._cart_repo = CartRepository(session)
        self._conf_repo = ConfirmationRepository(session)
        self._order_repo = OrderRepository(session)
        self._order_service = OrderService(session)

    async def preview_order(
        self,
        user: UserModel,
        payload: OrderPreviewRequest,
    ) -> OrderPreviewResponse:
        """Validate cart, pricing, and guardrails, then mint an expiring confirmation_id."""
        cart = await self._cart_repo.get_by_user_id(user.id, for_update=True)
        if cart is None:
            raise ConflictError("Your cart is empty.", code="EMPTY_CART")

        await self._session.refresh(cart, attribute_names=["items", "restaurant"])
        validate_cart_items_safety(user, cart)
        restaurant = cart.restaurant
        assert restaurant is not None

        delivery_address, delivery_city, delivery_lat, delivery_lng = (
            await self._order_service.resolve_delivery_destination(
                user,
                address_id=payload.address_id,
                delivery_address=payload.delivery_address,
                delivery_city=payload.delivery_city,
                delivery_lat=payload.delivery_lat,
                delivery_lng=payload.delivery_lng,
            )
        )

        delivery_est = DeliveryService.estimate_for_restaurant(
            restaurant_lat=restaurant.lat,
            restaurant_lng=restaurant.lng,
            restaurant_city=restaurant.city,
            user_lat=delivery_lat,
            user_lng=delivery_lng,
        )

        subtotal = 0
        max_prep = 0
        preview_items: list[PreviewItemSummary] = []
        snapshot_dicts: list[dict[str, object]] = []
        for item in cart.items:
            dish = item.dish
            line_total = dish.price * item.quantity
            subtotal += line_total
            if dish.prep_minutes > max_prep:
                max_prep = dish.prep_minutes
            preview_items.append(
                PreviewItemSummary(
                    dish_id=dish.id,
                    dish_name=dish.name,
                    veg_type=dish.veg_type,
                    jain_friendly=dish.jain_friendly,
                    allergens=list(dish.allergens or []),
                    unit_price=dish.price,
                    quantity=item.quantity,
                    line_total=line_total,
                )
            )
            snapshot_dicts.append(
                {
                    "dish_id": dish.id,
                    "dish_name": dish.name,
                    "veg_type": dish.veg_type.value,
                    "unit_price": dish.price,
                    "quantity": item.quantity,
                    "line_total": line_total,
                }
            )

        pricing = calculate_order_pricing(subtotal, distance_km=delivery_est.distance_km)
        eta_minutes = DeliveryService.dish_eta_minutes(max_prep, delivery_est.travel_minutes)
        assert eta_minutes is not None

        budget_eval = evaluate_budget(
            total_amount=pricing.total_amount,
            user_budget=user.default_budget,
            high_value_threshold=self._settings.high_value_threshold_inr,
        )

        now = datetime.now(UTC)
        expires_at = now + timedelta(seconds=self._settings.confirmation_ttl_seconds)
        confirmation_id = f"CNF-{secrets.token_hex(12).upper()}"
        notes = payload.notes.strip() if payload.notes else None

        confirmation = OrderConfirmationModel(
            id=confirmation_id,
            user_id=user.id,
            cart_id=cart.id,
            cart_version=cart.version,
            restaurant_id=restaurant.id,
            diet_snapshot=user.diet,
            allergens_snapshot=list(user.allergens or []),
            delivery_address=delivery_address,
            delivery_city=delivery_city,
            delivery_lat=delivery_lat,
            delivery_lng=delivery_lng,
            subtotal=pricing.subtotal,
            delivery_fee=pricing.delivery_fee,
            taxes=pricing.taxes,
            total_amount=pricing.total_amount,
            estimated_eta_minutes=eta_minutes,
            requires_high_value_confirmation=budget_eval.requires_high_value_confirmation,
            items_snapshot=snapshot_dicts,
            notes=notes,
            expires_at=expires_at,
        )
        self._conf_repo.add(confirmation)
        await self._session.commit()

        return OrderPreviewResponse(
            confirmation_id=confirmation_id,
            expires_at=expires_at,
            cart_id=cart.id,
            cart_version=cart.version,
            restaurant_id=restaurant.id,
            restaurant_name=restaurant.name,
            delivery_address=delivery_address,
            delivery_city=delivery_city,
            subtotal=pricing.subtotal,
            delivery_fee=pricing.delivery_fee,
            taxes=pricing.taxes,
            total_amount=pricing.total_amount,
            estimated_eta_minutes=eta_minutes,
            budget_exceeded=budget_eval.budget_exceeded,
            requires_high_value_confirmation=budget_eval.requires_high_value_confirmation,
            items=preview_items,
            notes=notes,
        )

    async def place_order_with_confirmation(
        self,
        user: UserModel,
        payload: ConfirmOrderRequest,
    ) -> OrderResponse:
        """Consume a valid confirmation_id atomically and place the order."""
        conf_id = payload.confirmation_id.strip()
        idem_key = payload.idempotency_key.strip() if payload.idempotency_key else None

        confirmation = await self._conf_repo.get_by_id_for_user(
            user.id,
            conf_id,
            for_update=True,
        )
        if confirmation is None:
            raise EntityNotFoundError("OrderConfirmation", conf_id)

        if confirmation.consumed_at is not None:
            if idem_key is not None and confirmation.consumed_idempotency_key == idem_key:
                existing = await self._order_repo.get_by_confirmation_id_for_user(
                    user.id,
                    confirmation.id,
                )
                if existing is not None:
                    return OrderService.to_order_response(existing)
            raise ConflictError(
                "This confirmation_id has already been used. Run preview_order again.",
                code="CONFIRMATION_ALREADY_USED",
                details={"confirmation_id": conf_id},
            )

        cart = await self._cart_repo.get_by_user_id(user.id, for_update=True)
        if cart is not None:
            await self._session.refresh(cart, attribute_names=["items", "restaurant"])

        if cart is None or not cart.items or cart.version != confirmation.cart_version:
            await self._session.refresh(confirmation, attribute_names=["consumed_at"])
            if confirmation.consumed_at is not None:
                raise ConflictError(
                    "This confirmation_id has already been used.",
                    code="CONFIRMATION_ALREADY_USED",
                    details={"confirmation_id": conf_id},
                )

        now = datetime.now(UTC)
        recalculated_total: int | None = None
        if cart is not None and cart.items and cart.restaurant is not None:
            delivery_est = DeliveryService.estimate_for_restaurant(
                restaurant_lat=cart.restaurant.lat,
                restaurant_lng=cart.restaurant.lng,
                restaurant_city=cart.restaurant.city,
                user_lat=confirmation.delivery_lat,
                user_lng=confirmation.delivery_lng,
            )
            current_subtotal = sum(item.dish.price * item.quantity for item in cart.items)
            recalculated_total = calculate_order_pricing(
                current_subtotal,
                distance_km=delivery_est.distance_km,
            ).total_amount

        validate_confirmation_for_checkout(
            confirmation=confirmation,
            user=user,
            cart=cart,
            high_value_confirmed=payload.high_value_confirmed,
            high_value_threshold=self._settings.high_value_threshold_inr,
            now=now,
            recalculated_total_amount=recalculated_total,
        )
        assert cart is not None

        # Atomic CAS update protects single-use guarantee even on engines without FOR UPDATE.
        claimed = await self._conf_repo.mark_consumed_atomic(
            confirmation_id=confirmation.id,
            user_id=user.id,
            consumed_at=now,
            idempotency_key=idem_key,
        )
        if not claimed:
            await self._session.rollback()
            raise ConflictError(
                "This confirmation_id has already been used.",
                code="CONFIRMATION_ALREADY_USED",
            )

        try:
            return await self._order_service.finalize_order_from_cart(
                user=user,
                cart=cart,
                delivery_address=confirmation.delivery_address,
                delivery_city=confirmation.delivery_city,
                delivery_lat=confirmation.delivery_lat,
                delivery_lng=confirmation.delivery_lng,
                notes=confirmation.notes,
                idempotency_key=idem_key,
                confirmation_id=confirmation.id,
            )
        except IntegrityError:
            await self._session.rollback()
            if idem_key is not None:
                existing = await self._order_repo.get_by_confirmation_id_for_user(
                    user.id,
                    conf_id,
                )
                if existing is not None and existing.idempotency_key == idem_key:
                    return OrderService.to_order_response(existing)
            raise ConflictError(
                "This confirmation_id has already been consumed.",
                code="CONFIRMATION_ALREADY_USED",
            ) from None
