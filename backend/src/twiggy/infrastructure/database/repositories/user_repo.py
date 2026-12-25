from __future__ import annotations

from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.infrastructure.database.models.user import UserAddressModel, UserModel


class UserRepository:
    """Persistence operations for users and delivery addresses."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, user_id: UUID) -> UserModel | None:
        """Fetch a user by internal UUID."""
        result = await self._session.execute(select(UserModel).where(UserModel.id == user_id))
        return result.scalar_one_or_none()

    async def get_by_supabase_uid(self, supabase_uid: UUID) -> UserModel | None:
        """Fetch a Google OAuth user by Supabase subject UUID."""
        result = await self._session.execute(
            select(UserModel).where(UserModel.supabase_uid == supabase_uid)
        )
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> UserModel | None:
        """Fetch a user by lowercase email."""
        result = await self._session.execute(
            select(UserModel).where(UserModel.email == email.strip().lower())
        )
        return result.scalar_one_or_none()

    def add_user(self, user: UserModel) -> UserModel:
        """Stage a new UserModel in the current session."""
        self._session.add(user)
        return user

    async def list_addresses(self, user_id: UUID) -> list[UserAddressModel]:
        """List saved addresses owned by the user, default address first."""
        stmt = (
            select(UserAddressModel)
            .where(UserAddressModel.user_id == user_id)
            .order_by(UserAddressModel.is_default.desc(), UserAddressModel.created_at.asc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_address_for_user(
        self,
        user_id: UUID,
        address_id: UUID,
    ) -> UserAddressModel | None:
        """Fetch an address strictly scoped to its owning user."""
        stmt = select(UserAddressModel).where(
            UserAddressModel.id == address_id,
            UserAddressModel.user_id == user_id,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_default_address(self, user_id: UUID) -> UserAddressModel | None:
        """Return the user's default address if configured."""
        stmt = select(UserAddressModel).where(
            UserAddressModel.user_id == user_id,
            UserAddressModel.is_default.is_(True),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_default_coordinates(self, user_id: UUID) -> tuple[float | None, float | None]:
        """Fetch only (lat, lng) for the user's default delivery address."""
        stmt = (
            select(UserAddressModel.lat, UserAddressModel.lng)
            .where(
                UserAddressModel.user_id == user_id,
                UserAddressModel.is_default.is_(True),
            )
            .limit(1)
        )
        row = (await self._session.execute(stmt)).first()
        if row is None:
            return None, None
        return row[0], row[1]

    async def clear_default_addresses(self, user_id: UUID) -> None:
        """Unset existing default flags for a user before assigning a new default."""
        stmt = (
            update(UserAddressModel)
            .where(UserAddressModel.user_id == user_id, UserAddressModel.is_default.is_(True))
            .values(is_default=False)
        )
        await self._session.execute(stmt)

    def add_address(self, address: UserAddressModel) -> UserAddressModel:
        """Stage a new UserAddressModel in the current session."""
        self._session.add(address)
        return address

    async def delete_address(self, address: UserAddressModel) -> None:
        """Delete an address row."""
        await self._session.delete(address)
