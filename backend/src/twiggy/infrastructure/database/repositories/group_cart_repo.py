from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.infrastructure.database.models.group_cart import GroupCartItemModel, GroupCartModel


class GroupCartRepository:
    """Persistence helpers for collaborative shareable group carts."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_code(
        self,
        share_code: str,
        *,
        for_update: bool = False,
    ) -> GroupCartModel | None:
        """Fetch a group cart by share code."""
        stmt = select(GroupCartModel).where(
            GroupCartModel.share_code == share_code.strip().upper()
        )
        if for_update:
            stmt = stmt.with_for_update()
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_owner(self, owner_user_id: UUID, *, limit: int = 10) -> list[GroupCartModel]:
        """List recent group carts created by the owner."""
        stmt = (
            select(GroupCartModel)
            .where(GroupCartModel.owner_user_id == owner_user_id)
            .order_by(GroupCartModel.created_at.desc())
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    def add_group_cart(self, group_cart: GroupCartModel) -> GroupCartModel:
        """Stage a new GroupCartModel for insertion."""
        self._session.add(group_cart)
        return group_cart

    def add_item(self, item: GroupCartItemModel) -> GroupCartItemModel:
        """Stage a new GroupCartItemModel for insertion."""
        self._session.add(item)
        return item

    async def delete_item(self, item: GroupCartItemModel) -> None:
        """Delete one participant item from a group cart."""
        await self._session.delete(item)
