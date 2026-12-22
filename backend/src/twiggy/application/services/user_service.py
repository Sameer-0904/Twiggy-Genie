from __future__ import annotations

from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.domain.enums.food import (
    DietaryPreference,
    normalize_allergen_list,
    normalize_city,
)
from twiggy.domain.exceptions import DomainValidationError, EntityNotFoundError
from twiggy.infrastructure.database.models import UserAddressModel, UserModel
from twiggy.infrastructure.database.repositories import UserRepository
from twiggy.schemas.user import (
    UserAddressCreateRequest,
    UserAddressResponse,
    UserAddressUpdateRequest,
    UserProfileResponse,
    UserProfileUpdateRequest,
)


class UserService:
    """Profile, dietary preference, and delivery address management scoped to owner."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = UserRepository(session)

    async def get_profile(self, user: UserModel) -> UserProfileResponse:
        """Return authenticated user profile and owned delivery addresses."""
        addresses = await self._repo.list_addresses(user.id)
        return UserProfileResponse(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            avatar_url=user.avatar_url,
            auth_provider=user.auth_provider,
            is_eval_user=user.is_eval_user,
            diet=user.diet,
            allergens=list(user.allergens or []),
            city=user.city,
            default_budget=user.default_budget,
            addresses=[UserAddressResponse.model_validate(addr) for addr in addresses],
        )

    async def update_profile(
        self,
        user: UserModel,
        payload: UserProfileUpdateRequest,
    ) -> UserProfileResponse:
        """Update dietary preference, allergens, city, default budget, or name."""
        if payload.full_name is not None:
            user.full_name = payload.full_name.strip()
        if payload.diet is not None:
            try:
                user.diet = DietaryPreference.normalize(payload.diet)
            except ValueError as exc:
                raise DomainValidationError(str(exc)) from exc
        if payload.allergens is not None:
            user.allergens = normalize_allergen_list(payload.allergens)
        if payload.city is not None:
            try:
                user.city = normalize_city(payload.city)
            except ValueError as exc:
                raise DomainValidationError(str(exc)) from exc
        if "default_budget" in payload.model_fields_set:
            user.default_budget = payload.default_budget

        await self._session.commit()
        await self._session.refresh(user)
        return await self.get_profile(user)

    async def list_addresses(self, user_id: UUID) -> list[UserAddressResponse]:
        """List saved addresses owned by the authenticated user."""
        rows = await self._repo.list_addresses(user_id)
        return [UserAddressResponse.model_validate(row) for row in rows]

    async def create_address(
        self,
        user_id: UUID,
        payload: UserAddressCreateRequest,
    ) -> UserAddressResponse:
        """Add a delivery address for the user, enforcing single default invariant."""
        try:
            canonical_city = normalize_city(payload.city)
        except ValueError as exc:
            raise DomainValidationError(str(exc)) from exc

        existing = await self._repo.list_addresses(user_id)
        make_default = payload.is_default or len(existing) == 0
        if make_default and existing:
            await self._repo.clear_default_addresses(user_id)

        address = UserAddressModel(
            id=uuid4(),
            user_id=user_id,
            label=payload.label.strip(),
            address_line=payload.address_line.strip(),
            city=canonical_city,
            lat=payload.lat,
            lng=payload.lng,
            is_default=make_default,
        )
        self._repo.add_address(address)
        await self._session.commit()
        await self._session.refresh(address)
        return UserAddressResponse.model_validate(address)

    async def update_address(
        self,
        user_id: UUID,
        address_id: UUID,
        payload: UserAddressUpdateRequest,
    ) -> UserAddressResponse:
        """Update an owned delivery address."""
        address = await self._repo.get_address_for_user(user_id, address_id)
        if address is None:
            raise EntityNotFoundError("Address", str(address_id))

        if payload.label is not None:
            address.label = payload.label.strip()
        if payload.address_line is not None:
            address.address_line = payload.address_line.strip()
        if payload.city is not None:
            try:
                address.city = normalize_city(payload.city)
            except ValueError as exc:
                raise DomainValidationError(str(exc)) from exc
        if "lat" in payload.model_fields_set or "lng" in payload.model_fields_set:
            if (payload.lat is None) != (payload.lng is None):
                raise DomainValidationError("Both 'lat' and 'lng' must be provided together.")
            address.lat = payload.lat
            address.lng = payload.lng
        if payload.is_default is True and not address.is_default:
            await self._repo.clear_default_addresses(user_id)
            address.is_default = True
        elif payload.is_default is False:
            address.is_default = False

        await self._session.commit()
        await self._session.refresh(address)
        return UserAddressResponse.model_validate(address)

    async def delete_address(self, user_id: UUID, address_id: UUID) -> None:
        """Delete an owned delivery address and promote a fallback default if needed."""
        address = await self._repo.get_address_for_user(user_id, address_id)
        if address is None:
            raise EntityNotFoundError("Address", str(address_id))

        was_default = address.is_default
        await self._repo.delete_address(address)
        await self._session.flush()

        if was_default:
            remaining = await self._repo.list_addresses(user_id)
            if remaining:
                remaining[0].is_default = True

        await self._session.commit()
