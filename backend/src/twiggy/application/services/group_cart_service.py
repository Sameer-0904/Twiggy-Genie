from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.application.services.cart_service import MAX_ITEM_QUANTITY, CartService
from twiggy.domain.exceptions import (
    AuthorizationError,
    ConflictError,
    DomainValidationError,
    EntityNotFoundError,
)
from twiggy.guardrails.allergens import ensure_allergen_safe
from twiggy.guardrails.dietary import ensure_diet_compatible
from twiggy.infrastructure.database.models import (
    GroupCartItemModel,
    GroupCartModel,
    UserModel,
)
from twiggy.infrastructure.database.repositories import (
    CartRepository,
    DishRepository,
    GroupCartRepository,
    RestaurantRepository,
)
from twiggy.schemas.cart import CartResponse, CartRestaurantSummary
from twiggy.schemas.group_cart import (
    GroupCartCreateRequest,
    GroupCartItemAddRequest,
    GroupCartItemResponse,
    GroupCartResponse,
)

GROUP_CART_TTL_HOURS = 4


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


class GroupCartService:
    """Collaborative shareable group-cart workflows with owner-only checkout authority."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._group_repo = GroupCartRepository(session)
        self._dish_repo = DishRepository(session)
        self._rest_repo = RestaurantRepository(session)

    @staticmethod
    def _host_display_label(owner: UserModel) -> str:
        name = (owner.full_name or "").strip()
        if name:
            return name.split()[0]
        return "Host"

    @classmethod
    def to_response(
        cls,
        group: GroupCartModel,
        *,
        viewer_user_id: UUID | None = None,
    ) -> GroupCartResponse:
        """Serialize a GroupCartModel without exposing private host PII."""
        rest_summary: CartRestaurantSummary | None = None
        if group.restaurant is not None:
            rest_summary = CartRestaurantSummary(
                id=group.restaurant.id,
                name=group.restaurant.name,
                city=group.restaurant.city,
                cuisine=group.restaurant.cuisine,
                is_open=group.restaurant.is_open,
            )

        items_out: list[GroupCartItemResponse] = []
        subtotal = 0
        total_qty = 0
        participants: set[str] = set()
        for entry in group.items:
            dish = entry.dish
            line_total = dish.price * entry.quantity
            subtotal += line_total
            total_qty += entry.quantity
            participants.add(entry.participant_name.strip().lower())
            items_out.append(
                GroupCartItemResponse(
                    id=entry.id,
                    dish_id=dish.id,
                    dish_name=dish.name,
                    veg_type=dish.veg_type,
                    jain_friendly=dish.jain_friendly,
                    participant_name=entry.participant_name,
                    unit_price=dish.price,
                    quantity=entry.quantity,
                    line_total=line_total,
                    note=entry.note,
                )
            )

        owner = group.owner
        return GroupCartResponse(
            id=group.id,
            share_code=group.share_code,
            title=group.title,
            status=group.status,
            host_label=cls._host_display_label(owner),
            host_city=owner.city,
            host_diet=owner.diet,
            host_allergens=list(owner.allergens or []),
            is_owner=bool(viewer_user_id and viewer_user_id == group.owner_user_id),
            restaurant=rest_summary,
            items=items_out,
            participant_count=len(participants),
            item_count=total_qty,
            subtotal=subtotal,
            expires_at=_ensure_utc(group.expires_at),
            created_at=_ensure_utc(group.created_at),
        )

    async def create_group_cart(
        self,
        owner: UserModel,
        payload: GroupCartCreateRequest,
    ) -> GroupCartResponse:
        """Create a new shareable group cart owned by the authenticated user."""
        owner_cart = await CartRepository(self._session).get_by_user_id(owner.id)
        rest_id: str | None = None
        if payload.restaurant_id:
            rest_row = await self._rest_repo.get_by_id_with_stats(payload.restaurant_id.strip())
            if rest_row is None:
                raise EntityNotFoundError("Restaurant", payload.restaurant_id)
            rest = rest_row.restaurant
            if not rest.is_open:
                raise ConflictError(
                    f"Restaurant '{rest.name}' is currently closed.",
                    code="RESTAURANT_CLOSED",
                )
            rest_id = rest.id
        elif owner_cart is not None and owner_cart.items and owner_cart.restaurant_id:
            if owner_cart.restaurant is not None and not owner_cart.restaurant.is_open:
                raise ConflictError(
                    f"Restaurant '{owner_cart.restaurant.name}' is currently closed.",
                    code="RESTAURANT_CLOSED",
                )
            rest_id = owner_cart.restaurant_id

        share_code = f"GRP-{secrets.token_hex(4).upper()}"
        expires_at = datetime.now(UTC) + timedelta(hours=GROUP_CART_TTL_HOURS)
        group = GroupCartModel(
            share_code=share_code,
            owner_user_id=owner.id,
            restaurant_id=rest_id,
            title=payload.title.strip(),
            status="OPEN",
            expires_at=expires_at,
        )
        self._group_repo.add_group_cart(group)
        await self._session.flush()

        if (
            owner_cart is not None
            and owner_cart.items
            and rest_id is not None
            and owner_cart.restaurant_id == rest_id
        ):
            host_label = self._host_display_label(owner)
            for cart_item in owner_cart.items:
                dish = cart_item.dish
                ensure_diet_compatible(
                    diet=owner.diet,
                    veg_type=dish.veg_type,
                    jain_friendly=dish.jain_friendly,
                    dish_name=dish.name,
                )
                ensure_allergen_safe(
                    user_allergens=list(owner.allergens or []),
                    dish_allergens=dish.allergens,
                    dish_name=dish.name,
                )
                self._group_repo.add_item(
                    GroupCartItemModel(
                        group_cart_id=group.id,
                        dish_id=cart_item.dish_id,
                        participant_name=host_label,
                        quantity=cart_item.quantity,
                    )
                )

        await self._session.commit()

        loaded = await self._group_repo.get_by_code(share_code)
        assert loaded is not None
        await self._session.refresh(loaded, attribute_names=["items", "restaurant", "owner"])
        return self.to_response(loaded, viewer_user_id=owner.id)

    async def get_group_cart(
        self,
        share_code: str,
        *,
        viewer_user_id: UUID | None = None,
    ) -> GroupCartResponse:
        """Fetch public group cart details by share code."""
        group = await self._group_repo.get_by_code(share_code)
        if group is None:
            raise EntityNotFoundError("GroupCart", share_code)
        return self.to_response(group, viewer_user_id=viewer_user_id)

    async def add_participant_item(
        self,
        share_code: str,
        payload: GroupCartItemAddRequest,
        *,
        viewer_user_id: UUID | None = None,
    ) -> GroupCartResponse:
        """Allow any participant with the share code to add host-safe, single-kitchen items."""
        group = await self._group_repo.get_by_code(share_code, for_update=True)
        if group is None:
            raise EntityNotFoundError("GroupCart", share_code)
        if group.status != "OPEN":
            raise ConflictError(
                f"Group order '{group.share_code}' is {group.status.lower()} and locked.",
                code="GROUP_CART_LOCKED",
            )
        if _ensure_utc(group.expires_at) <= datetime.now(UTC):
            raise ConflictError(
                f"Group order link '{group.share_code}' has expired.",
                code="GROUP_CART_EXPIRED",
            )

        dish = await self._dish_repo.get_by_id(payload.dish_id.strip())
        if dish is None:
            raise EntityNotFoundError("Dish", payload.dish_id)
        if not dish.restaurant.is_open:
            raise ConflictError(
                f"Restaurant '{dish.restaurant.name}' is currently closed.",
                code="RESTAURANT_CLOSED",
            )

        # Enforce host's dietary and allergen safety profile deterministically.
        owner = group.owner
        ensure_diet_compatible(
            diet=owner.diet,
            veg_type=dish.veg_type,
            jain_friendly=dish.jain_friendly,
            dish_name=dish.name,
        )
        ensure_allergen_safe(
            user_allergens=list(owner.allergens or []),
            dish_allergens=dish.allergens,
            dish_name=dish.name,
        )

        if group.restaurant_id and group.restaurant_id != dish.restaurant_id:
            raise ConflictError(
                f"Group cart is locked to another kitchen ({group.restaurant_id}). "
                "Everyone's dishes must come from the same restaurant.",
                code="RESTAURANT_CONFLICT",
                details={
                    "current_restaurant_id": group.restaurant_id,
                    "new_restaurant_id": dish.restaurant_id,
                },
            )

        clean_name = payload.participant_name.strip()
        if not clean_name:
            raise DomainValidationError("participant_name is required.")

        existing_qty = sum(i.quantity for i in group.items if i.dish_id == dish.id)
        if existing_qty + payload.quantity > MAX_ITEM_QUANTITY:
            raise DomainValidationError(
                f"Combined quantity for '{dish.name}' exceeds max {MAX_ITEM_QUANTITY}."
            )

        group.restaurant_id = dish.restaurant_id
        self._group_repo.add_item(
            GroupCartItemModel(
                group_cart_id=group.id,
                dish_id=dish.id,
                participant_name=clean_name,
                quantity=payload.quantity,
                note=payload.note.strip() if payload.note else None,
            )
        )
        await self._session.commit()

        refreshed = await self._group_repo.get_by_code(share_code)
        assert refreshed is not None
        await self._session.refresh(refreshed, attribute_names=["items", "restaurant", "owner"])
        return self.to_response(refreshed, viewer_user_id=viewer_user_id)

    async def remove_participant_item(
        self,
        share_code: str,
        *,
        item_id: UUID,
        viewer_user_id: UUID | None = None,
        participant_name: str | None = None,
    ) -> GroupCartResponse:
        """Allow the host or matching participant to remove an item while OPEN."""
        group = await self._group_repo.get_by_code(share_code, for_update=True)
        if group is None:
            raise EntityNotFoundError("GroupCart", share_code)
        if group.status != "OPEN":
            raise ConflictError(
                f"Group order '{group.share_code}' is already {group.status.lower()}.",
                code="GROUP_CART_LOCKED",
            )

        target = next((item for item in group.items if item.id == item_id), None)
        if target is None:
            raise EntityNotFoundError("GroupCartItem", str(item_id))

        is_owner = bool(viewer_user_id and viewer_user_id == group.owner_user_id)
        matches_participant = bool(
            participant_name
            and participant_name.strip().lower() == target.participant_name.strip().lower()
        )
        if not is_owner and not matches_participant:
            raise AuthorizationError(
                "Only the group host or item contributor can remove this dish."
            )

        await self._group_repo.delete_item(target)
        await self._session.flush()
        await self._session.refresh(group, attribute_names=["items"])
        if not group.items:
            group.restaurant_id = None
        await self._session.commit()

        refreshed = await self._group_repo.get_by_code(share_code)
        assert refreshed is not None
        await self._session.refresh(refreshed, attribute_names=["items", "restaurant", "owner"])
        return self.to_response(refreshed, viewer_user_id=viewer_user_id)

    async def sync_to_owner_cart(
        self,
        owner: UserModel,
        share_code: str,
    ) -> CartResponse:
        """Merge group items into the authenticated host's personal cart for preview & checkout."""
        group = await self._group_repo.get_by_code(share_code, for_update=True)
        if group is None:
            raise EntityNotFoundError("GroupCart", share_code)
        if group.owner_user_id != owner.id:
            raise AuthorizationError("Only the authenticated group host can check out this order.")
        if not group.items or group.restaurant_id is None:
            raise ConflictError("Group cart has no dishes yet.", code="EMPTY_CART")

        aggregated: dict[str, int] = {}
        for item in group.items:
            aggregated[item.dish_id] = aggregated.get(item.dish_id, 0) + item.quantity

        cart_service = CartService(self._session)
        await cart_service.clear_cart(owner)
        for dish_id, qty in aggregated.items():
            await cart_service.add_item(
                owner,
                dish_id=dish_id,
                quantity=min(MAX_ITEM_QUANTITY, qty),
                replace_restaurant_cart=False,
            )

        locked_group = await self._group_repo.get_by_code(share_code, for_update=True)
        if locked_group is not None:
            locked_group.status = "LOCKED"
            await self._session.commit()

        return await cart_service.get_cart(owner)
