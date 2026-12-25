from __future__ import annotations

from typing import Any

from sqlalchemy import inspect as sa_inspect
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.application.services.delivery_service import DeliveryService
from twiggy.domain.exceptions import ConflictError, DomainValidationError, EntityNotFoundError
from twiggy.domain.policies.pricing import calculate_order_pricing
from twiggy.guardrails.allergens import ensure_allergen_safe
from twiggy.guardrails.budget import evaluate_budget
from twiggy.guardrails.dietary import ensure_diet_compatible
from twiggy.infrastructure.database.models import CartItemModel, CartModel, UserModel
from twiggy.infrastructure.database.repositories import (
    CartRepository,
    DishRepository,
    GroupCartRepository,
    UserRepository,
)
from twiggy.schemas.cart import CartItemResponse, CartResponse, CartRestaurantSummary

MAX_ITEM_QUANTITY = 20


def _build_dish_contributors(group_items: list[Any]) -> dict[str, list[str]]:
    """Aggregate group contributor labels per dish, showing counts when shared."""
    by_dish: dict[str, dict[str, int]] = {}
    for entry in group_items:
        person = str(getattr(entry, "participant_name", "") or "").strip()
        dish_id = str(getattr(entry, "dish_id", "") or "")
        qty = int(getattr(entry, "quantity", 0) or 0)
        if not person or not dish_id or qty <= 0:
            continue
        bucket = by_dish.setdefault(dish_id, {})
        bucket[person] = bucket.get(person, 0) + qty

    result: dict[str, list[str]] = {}
    for dish_id, counts in by_dish.items():
        if len(counts) == 1:
            result[dish_id] = [next(iter(counts))]
        else:
            result[dish_id] = [f"{person} ({qty}×)" for person, qty in counts.items()]
    return result


class CartService:
    """User-isolated cart operations with server-side pricing and availability checks."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._cart_repo = CartRepository(session)
        self._dish_repo = DishRepository(session)
        self._group_repo = GroupCartRepository(session)
        self._user_repo = UserRepository(session)

    async def _clear_items(self, cart: CartModel) -> None:
        await self._cart_repo.clear_cart(cart)

    async def _build_response(self, user: UserModel, cart: CartModel | None) -> CartResponse:
        if cart is None or not cart.items or cart.restaurant is None:
            return CartResponse(
                cart_id=cart.id if cart is not None else None,
                version=cart.version if cart is not None else 1,
                restaurant=None,
                items=[],
                item_count=0,
                subtotal=0,
                delivery_fee=0,
                taxes=0,
                total_amount=0,
                estimated_eta_minutes=None,
                restaurant_is_open=None,
                budget_exceeded=False,
            )

        restaurant = cart.restaurant
        if "addresses" not in sa_inspect(user).unloaded:
            default_addr = next((a for a in user.addresses if a.is_default), None)
            user_lat = default_addr.lat if default_addr is not None else None
            user_lng = default_addr.lng if default_addr is not None else None
        else:
            user_lat, user_lng = await self._user_repo.get_default_coordinates(user.id)

        delivery = DeliveryService.estimate_for_restaurant(
            restaurant_lat=restaurant.lat,
            restaurant_lng=restaurant.lng,
            restaurant_city=restaurant.city,
            user_lat=user_lat,
            user_lng=user_lng,
        )

        locked_group = await self._group_repo.get_latest_locked_for_owner(
            user.id,
            restaurant_id=restaurant.id,
        )
        contributors_by_dish = (
            _build_dish_contributors(list(locked_group.items))
            if locked_group is not None
            else {}
        )

        item_dtos: list[CartItemResponse] = []
        subtotal = 0
        max_prep = 0
        total_qty = 0

        for item in cart.items:
            dish = item.dish
            line_total = dish.price * item.quantity
            subtotal += line_total
            total_qty += item.quantity
            if dish.prep_minutes > max_prep:
                max_prep = dish.prep_minutes
            item_dtos.append(
                CartItemResponse(
                    id=item.id,
                    dish_id=dish.id,
                    dish_name=dish.name,
                    veg_type=dish.veg_type,
                    jain_friendly=dish.jain_friendly,
                    allergens=list(dish.allergens or []),
                    unit_price=dish.price,
                    quantity=item.quantity,
                    line_total=line_total,
                    prep_minutes=dish.prep_minutes,
                    contributors=contributors_by_dish.get(dish.id, []),
                )
            )

        pricing = calculate_order_pricing(subtotal, distance_km=delivery.distance_km)
        eta = DeliveryService.dish_eta_minutes(max_prep, delivery.travel_minutes)
        budget_eval = evaluate_budget(
            total_amount=pricing.total_amount,
            user_budget=user.default_budget,
        )

        return CartResponse(
            cart_id=cart.id,
            version=cart.version,
            restaurant=CartRestaurantSummary(
                id=restaurant.id,
                name=restaurant.name,
                city=restaurant.city,
                cuisine=restaurant.cuisine,
                is_open=restaurant.is_open,
            ),
            items=item_dtos,
            item_count=total_qty,
            subtotal=pricing.subtotal,
            delivery_fee=pricing.delivery_fee,
            taxes=pricing.taxes,
            total_amount=pricing.total_amount,
            estimated_eta_minutes=eta,
            restaurant_is_open=restaurant.is_open,
            budget_exceeded=budget_eval.budget_exceeded,
        )

    async def get_cart(self, user: UserModel) -> CartResponse:
        """Return the authenticated user's current cart with live totals."""
        cart = await self._cart_repo.get_by_user_id(user.id)
        return await self._build_response(user, cart)

    async def add_item(
        self,
        user: UserModel,
        *,
        dish_id: str,
        quantity: int,
        replace_restaurant_cart: bool = False,
        extra_allergens: list[str] | None = None,
        require_jain: bool = False,
    ) -> CartResponse:
        """Add a dish to the user's cart after validating availability and compatibility."""
        from twiggy.domain.enums.food import DietaryPreference

        dish = await self._dish_repo.get_by_id(dish_id)
        if dish is None:
            raise EntityNotFoundError("Dish", dish_id)

        target_restaurant = dish.restaurant
        if not target_restaurant.is_open:
            raise ConflictError(
                f"Restaurant '{target_restaurant.name}' is currently closed "
                "and cannot take orders.",
                code="RESTAURANT_CLOSED",
                details={"restaurant_id": target_restaurant.id},
            )

        effective_diet = DietaryPreference.JAIN if require_jain else user.diet
        merged_allergens = list(
            dict.fromkeys([*(user.allergens or []), *(extra_allergens or [])])
        )
        ensure_diet_compatible(
            diet=effective_diet,
            veg_type=dish.veg_type,
            jain_friendly=dish.jain_friendly,
            dish_name=dish.name,
        )
        ensure_allergen_safe(
            user_allergens=merged_allergens,
            dish_allergens=dish.allergens,
            dish_name=dish.name,
        )

        cart = await self._cart_repo.get_or_create_for_user(user.id, for_update=True)

        if cart.items:
            if cart.restaurant_id != dish.restaurant_id and not replace_restaurant_cart:
                raise ConflictError(
                    "Your cart already contains items from another restaurant. "
                    "Set replace_restaurant_cart=true or clear the cart first.",
                    code="RESTAURANT_CONFLICT",
                    details={
                        "current_restaurant_id": cart.restaurant_id,
                        "new_restaurant_id": dish.restaurant_id,
                    },
                )
            if replace_restaurant_cart:
                await self._clear_items(cart)

        existing = next((item for item in cart.items if item.dish_id == dish.id), None)
        if existing is not None:
            new_qty = existing.quantity + quantity
            if new_qty > MAX_ITEM_QUANTITY:
                raise DomainValidationError(
                    f"Maximum quantity per dish is {MAX_ITEM_QUANTITY}."
                )
            existing.quantity = new_qty
        else:
            new_item = CartItemModel(cart_id=cart.id, dish_id=dish.id, quantity=quantity)
            new_item.dish = dish
            self._cart_repo.add_item(new_item)
            cart.items.append(new_item)

        cart.restaurant_id = dish.restaurant_id
        cart.restaurant = target_restaurant
        cart.version += 1
        await self._session.commit()

        return await self._build_response(user, cart)

    async def update_item_quantity(
        self,
        user: UserModel,
        *,
        item_id: object,
        quantity: int,
    ) -> CartResponse:
        """Update item quantity (or remove when 0) for a cart item owned by user."""
        from uuid import UUID

        assert isinstance(item_id, UUID)
        cart = await self._cart_repo.get_by_user_id(user.id, for_update=True)
        if cart is None:
            raise EntityNotFoundError("CartItem", str(item_id))

        item = next((entry for entry in cart.items if entry.id == item_id), None)
        if item is None:
            raise EntityNotFoundError("CartItem", str(item_id))

        if quantity == 0:
            await self._cart_repo.delete_item(item)
            cart.items.remove(item)
            if not cart.items:
                cart.restaurant_id = None
                cart.restaurant = None
                await self._group_repo.close_locked_for_owner(user.id)
        else:
            restaurant = cart.restaurant
            if restaurant is not None and not restaurant.is_open:
                raise ConflictError(
                    "Restaurant is currently closed and cannot take orders.",
                    code="RESTAURANT_CLOSED",
                )
            ensure_diet_compatible(
                diet=user.diet,
                veg_type=item.dish.veg_type,
                jain_friendly=item.dish.jain_friendly,
                dish_name=item.dish.name,
            )
            ensure_allergen_safe(
                user_allergens=list(user.allergens or []),
                dish_allergens=item.dish.allergens,
                dish_name=item.dish.name,
            )
            item.quantity = quantity

        cart.version += 1
        await self._session.commit()

        return await self._build_response(user, cart)

    async def remove_item(self, user: UserModel, *, item_id: object) -> CartResponse:
        """Remove an owned cart item."""
        return await self.update_item_quantity(user, item_id=item_id, quantity=0)

    async def clear_cart(self, user: UserModel) -> CartResponse:
        """Remove all items from the authenticated user's cart."""
        cart = await self._cart_repo.get_by_user_id(user.id, for_update=True)
        if cart is None:
            return await self._build_response(user, None)

        await self._clear_items(cart)
        cart.version += 1
        await self._session.commit()

        return await self._build_response(user, cart)

    async def modify_dish_item(
        self,
        user: UserModel,
        *,
        dish_id: str | None = None,
        quantity: int = 1,
        action: str = "add",
        replace_restaurant_cart: bool = False,
        extra_allergens: list[str] | None = None,
        require_jain: bool = False,
    ) -> CartResponse:
        """Apply an add, set, remove, or clear operation on the user's cart safely."""
        from twiggy.domain.exceptions import DomainValidationError

        if action == "clear":
            return await self.clear_cart(user)

        normalized_dish_id = (dish_id or "").strip().upper()
        if not normalized_dish_id:
            raise DomainValidationError(
                "dish_id is required unless action is 'clear'.",
                details={"action": action},
            )

        if action == "add" and quantity > 0:
            return await self.add_item(
                user,
                dish_id=normalized_dish_id,
                quantity=quantity,
                replace_restaurant_cart=replace_restaurant_cart,
                extra_allergens=extra_allergens,
                require_jain=require_jain,
            )

        cart = await self._cart_repo.get_by_user_id(user.id)
        item = (
            next((entry for entry in cart.items if entry.dish_id == normalized_dish_id), None)
            if cart is not None
            else None
        )

        if action == "remove" or quantity == 0:
            if item is None:
                raise EntityNotFoundError("CartItem", normalized_dish_id)
            return await self.update_item_quantity(user, item_id=item.id, quantity=0)

        if item is not None:
            return await self.update_item_quantity(user, item_id=item.id, quantity=quantity)
        return await self.add_item(
            user,
            dish_id=normalized_dish_id,
            quantity=quantity,
            replace_restaurant_cart=replace_restaurant_cart,
            extra_allergens=extra_allergens,
            require_jain=require_jain,
        )
