from __future__ import annotations

from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from twiggy.infrastructure.database.models.cart import CartItemModel, CartModel
from twiggy.infrastructure.database.models.group_cart import GroupCartModel
from twiggy.infrastructure.database.models.restaurant import RestaurantModel


class CartRepository:
    """Persistence operations for per-user shopping carts."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_user_id(
        self,
        user_id: UUID,
        *,
        for_update: bool = False,
    ) -> CartModel | None:
        """Fetch a user's cart, optionally acquiring a row-level lock."""
        stmt = (
            select(CartModel)
            .options(
                selectinload(CartModel.restaurant).lazyload(RestaurantModel.dishes),
                selectinload(CartModel.items).joinedload(CartItemModel.dish),
            )
            .where(CartModel.user_id == user_id)
            .execution_options(populate_existing=True)
        )
        if for_update:
            stmt = stmt.with_for_update()
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_or_create_for_user(
        self,
        user_id: UUID,
        *,
        for_update: bool = False,
    ) -> CartModel:
        """Retrieve or create the user's sole active cart safely."""
        cart = await self.get_by_user_id(user_id, for_update=for_update)
        if cart is not None:
            return cart

        new_cart = CartModel(user_id=user_id, version=1, restaurant=None, items=[])
        try:
            async with self._session.begin_nested():
                self._session.add(new_cart)
                await self._session.flush()
            return new_cart
        except IntegrityError:
            existing = await self.get_by_user_id(user_id, for_update=for_update)
            assert existing is not None
            return existing

    async def get_item_for_user(
        self,
        user_id: UUID,
        item_id: UUID,
    ) -> CartItemModel | None:
        """Fetch a cart item strictly owned by the given user."""
        stmt = (
            select(CartItemModel)
            .join(CartModel, CartItemModel.cart_id == CartModel.id)
            .where(CartModel.user_id == user_id, CartItemModel.id == item_id)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_item_by_dish(self, cart_id: UUID, dish_id: str) -> CartItemModel | None:
        """Find an existing dish entry inside a cart."""
        stmt = select(CartItemModel).where(
            CartItemModel.cart_id == cart_id,
            CartItemModel.dish_id == dish_id,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    def add_item(self, item: CartItemModel) -> CartItemModel:
        """Stage a new CartItemModel in the session."""
        self._session.add(item)
        return item

    async def delete_item(self, item: CartItemModel) -> None:
        """Delete a CartItemModel from the session."""
        await self._session.delete(item)

    async def clear_cart(self, cart: CartModel) -> None:
        """Remove all items from a cart and clear its active restaurant safely."""
        for item in list(cart.items):
            await self._session.delete(item)
        cart.items.clear()
        cart.restaurant_id = None
        cart.restaurant = None
        await self._session.execute(
            update(GroupCartModel)
            .where(
                GroupCartModel.owner_user_id == cart.user_id,
                GroupCartModel.status == "LOCKED",
            )
            .values(status="CLOSED")
        )
        await self._session.flush()
