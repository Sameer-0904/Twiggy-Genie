from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field

from twiggy.domain.enums.food import VegType


class CartItemAddRequest(BaseModel):
    """Request to add a dish to the authenticated user's cart."""

    dish_id: str = Field(min_length=1, max_length=16)
    quantity: int = Field(default=1, ge=1, le=20)
    replace_restaurant_cart: bool = False


class CartItemUpdateRequest(BaseModel):
    """Request to set item quantity (0 removes the item)."""

    quantity: int = Field(ge=0, le=20)


class CartItemResponse(BaseModel):
    """Server-computed cart item representation."""

    id: UUID
    dish_id: str
    dish_name: str
    veg_type: VegType
    jain_friendly: bool
    allergens: list[str]
    unit_price: int
    quantity: int
    line_total: int
    prep_minutes: int
    contributors: list[str] = Field(default_factory=list)


class CartRestaurantSummary(BaseModel):
    """Summary of the active restaurant associated with the cart."""

    id: str
    name: str
    city: str
    cuisine: str
    is_open: bool


class CartResponse(BaseModel):
    """Full cart view with server-calculated pricing and delivery ETA."""

    cart_id: UUID | None = None
    version: int = 1
    restaurant: CartRestaurantSummary | None = None
    items: list[CartItemResponse] = Field(default_factory=list)
    item_count: int = 0
    subtotal: int = 0
    delivery_fee: int = 0
    taxes: int = 0
    total_amount: int = 0
    estimated_eta_minutes: int | None = None
    restaurant_is_open: bool | None = None
    budget_exceeded: bool = False
