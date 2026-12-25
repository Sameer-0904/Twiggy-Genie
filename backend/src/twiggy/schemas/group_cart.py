from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from twiggy.domain.enums.food import DietaryPreference, VegType
from twiggy.schemas.cart import CartRestaurantSummary


class GroupCartCreateRequest(BaseModel):
    """Owner request to start a shareable group order session."""

    title: str = Field(default="Group Feast", min_length=2, max_length=120)
    restaurant_id: str | None = Field(default=None, min_length=1, max_length=16)


class GroupCartItemAddRequest(BaseModel):
    """Friend or participant addition to an open shared group cart."""

    dish_id: str = Field(min_length=1, max_length=16)
    participant_name: str = Field(min_length=1, max_length=60)
    quantity: int = Field(default=1, ge=1, le=20)
    note: str | None = Field(default=None, max_length=200)


class GroupCartItemResponse(BaseModel):
    """Single item entry annotated with participant identity."""

    id: UUID
    dish_id: str
    dish_name: str
    veg_type: VegType
    jain_friendly: bool
    participant_name: str
    unit_price: int
    quantity: int
    line_total: int
    note: str | None = None


class GroupCartResponse(BaseModel):
    """Shareable group cart state without leaking owner PII."""

    id: UUID
    share_code: str
    title: str
    status: str
    host_label: str
    host_city: str
    host_diet: DietaryPreference
    host_allergens: list[str] = Field(default_factory=list)
    is_owner: bool = False
    restaurant: CartRestaurantSummary | None = None
    items: list[GroupCartItemResponse] = Field(default_factory=list)
    participant_count: int = 0
    item_count: int = 0
    subtotal: int = 0
    expires_at: datetime
    created_at: datetime
