from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from twiggy.infrastructure.database.models import ConversationMessageModel, ConversationModel


class ConversationRepository:
    """Persistence operations for user-isolated Genie conversations."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_for_user(
        self,
        user_id: UUID,
        conversation_id: UUID,
    ) -> ConversationModel | None:
        """Fetch a conversation strictly owned by user_id."""
        stmt = (
            select(ConversationModel)
            .options(selectinload(ConversationModel.messages))
            .where(
                ConversationModel.id == conversation_id,
                ConversationModel.user_id == user_id,
            )
            .execution_options(populate_existing=True)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        user_id: UUID,
        *,
        limit: int = 25,
    ) -> list[ConversationModel]:
        """List recent conversations owned by user_id."""
        stmt = (
            select(ConversationModel)
            .where(ConversationModel.user_id == user_id)
            .order_by(ConversationModel.updated_at.desc())
            .limit(limit)
            .execution_options(populate_existing=True)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    def add_conversation(self, conversation: ConversationModel) -> ConversationModel:
        """Stage a new ConversationModel in the current session."""
        self._session.add(conversation)
        return conversation

    def add_message(self, message: ConversationMessageModel) -> ConversationMessageModel:
        """Stage a new ConversationMessageModel in the current session."""
        self._session.add(message)
        return message

    async def delete(self, conversation: ConversationModel) -> None:
        """Delete an owned conversation."""
        await self._session.delete(conversation)
