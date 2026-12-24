from __future__ import annotations

from datetime import UTC, datetime

from twiggy.domain.exceptions import ConflictError
from twiggy.guardrails.allergens import ensure_allergen_safe
from twiggy.guardrails.budget import assert_high_value_confirmed
from twiggy.guardrails.dietary import ensure_diet_compatible
from twiggy.infrastructure.database.models import (
    CartModel,
    OrderConfirmationModel,
    UserModel,
)


def ensure_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes (e.g., SQLite test engine) to UTC-aware."""
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def validate_cart_items_safety(user: UserModel, cart: CartModel) -> None:
    """Verify cart is non-empty, restaurant is open, and all dishes meet diet/allergen rules."""
    if not cart.items or cart.restaurant is None:
        raise ConflictError("Your cart is empty.", code="EMPTY_CART")

    if not cart.restaurant.is_open:
        raise ConflictError(
            f"Restaurant '{cart.restaurant.name}' is currently closed and cannot take orders.",
            code="RESTAURANT_CLOSED",
            details={"restaurant_id": cart.restaurant.id},
        )

    for item in cart.items:
        dish = item.dish
        ensure_diet_compatible(
            diet=user.diet,
            veg_type=dish.veg_type,
            jain_friendly=dish.jain_friendly,
            dish_name=dish.name,
        )
        ensure_allergen_safe(
            user_allergens=list(user.allergens or []),
            dish_allergens=dish.allergens,
            dish_name=dish.name,
        )


def validate_confirmation_for_checkout(
    *,
    confirmation: OrderConfirmationModel,
    user: UserModel,
    cart: CartModel | None,
    high_value_confirmed: bool,
    high_value_threshold: int,
    now: datetime,
    recalculated_total_amount: int | None = None,
) -> None:
    """Validate expiry, single-use state, cart version, availability, pricing, and safety."""
    if ensure_utc(confirmation.expires_at) <= ensure_utc(now):
        raise ConflictError(
            "Order confirmation has expired. Run preview_order again to get a fresh preview.",
            code="CONFIRMATION_EXPIRED",
            details={"confirmation_id": confirmation.id},
        )

    if cart is None or not cart.items or cart.restaurant is None:
        raise ConflictError(
            "Your cart is empty or changed since preview. Run preview_order again.",
            code="CART_MODIFIED_AFTER_PREVIEW",
        )

    if (
        cart.version != confirmation.cart_version
        or cart.restaurant_id != confirmation.restaurant_id
    ):
        raise ConflictError(
            "Your cart changed after preview_order. Run preview_order again before placing order.",
            code="CART_MODIFIED_AFTER_PREVIEW",
            details={
                "expected_cart_version": confirmation.cart_version,
                "current_cart_version": cart.version,
            },
        )

    validate_cart_items_safety(user, cart)

    current_subtotal = sum(item.dish.price * item.quantity for item in cart.items)
    if current_subtotal != confirmation.subtotal or (
        recalculated_total_amount is not None
        and recalculated_total_amount != confirmation.total_amount
    ):
        raise ConflictError(
            "Item prices or order charges changed since preview_order. Run preview_order again.",
            code="PRICE_CHANGED",
            details={
                "preview_subtotal": confirmation.subtotal,
                "current_subtotal": current_subtotal,
                "preview_total": confirmation.total_amount,
                "current_total": recalculated_total_amount,
            },
        )

    assert_high_value_confirmed(
        total_amount=confirmation.total_amount,
        high_value_confirmed=high_value_confirmed,
        high_value_threshold=high_value_threshold,
    )
