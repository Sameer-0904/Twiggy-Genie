from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

import httpx
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from twiggy.infrastructure.database.models import (
    CartModel,
    ConversationModel,
    GroupCartModel,
    OrderConfirmationModel,
    OrderModel,
    UserAddressModel,
    UserModel,
)


async def resolve_eval_user_id(client: httpx.AsyncClient, token: str) -> UUID | None:
    """Resolve authenticated eval user's UUID cleanly via /api/v1/users/me."""
    try:
        response = await client.get(
            "/api/v1/users/me",
            headers={"Authorization": f"Bearer {token}"},
        )
    except Exception:
        return None
    if response.status_code != 200:
        return None
    raw_id = response.json().get("id")
    if not raw_id:
        return None
    try:
        return UUID(str(raw_id))
    except ValueError:
        return None


async def cleanup_eval_users(
    session_factory: async_sessionmaker[AsyncSession],
    user_ids: Sequence[UUID | str],
) -> int:
    """Delete only ephemeral is_eval_user accounts created during evaluation in FK-safe order."""
    parsed_ids: list[UUID] = []
    seen: set[UUID] = set()
    for raw in user_ids:
        try:
            uid = raw if isinstance(raw, UUID) else UUID(str(raw))
        except ValueError:
            continue
        if uid not in seen:
            seen.add(uid)
            parsed_ids.append(uid)

    if not parsed_ids:
        return 0

    async with session_factory() as session, session.begin():
        eval_rows = await session.execute(
            select(UserModel.id).where(
                UserModel.id.in_(parsed_ids),
                UserModel.is_eval_user.is_(True),
            )
        )
        eval_uids = [row[0] for row in eval_rows.all()]
        if not eval_uids:
            return 0

        # Delete orders first because orders.confirmation_id references order_confirmations.
        await session.execute(delete(OrderModel).where(OrderModel.user_id.in_(eval_uids)))
        await session.execute(
            delete(OrderConfirmationModel).where(OrderConfirmationModel.user_id.in_(eval_uids))
        )
        await session.execute(
            delete(ConversationModel).where(ConversationModel.user_id.in_(eval_uids))
        )
        await session.execute(delete(CartModel).where(CartModel.user_id.in_(eval_uids)))
        await session.execute(
            delete(GroupCartModel).where(GroupCartModel.owner_user_id.in_(eval_uids))
        )
        await session.execute(
            delete(UserAddressModel).where(UserAddressModel.user_id.in_(eval_uids))
        )
        deleted = await session.execute(
            delete(UserModel).where(
                UserModel.id.in_(eval_uids),
                UserModel.is_eval_user.is_(True),
            )
        )
        return int(deleted.rowcount or len(eval_uids))
