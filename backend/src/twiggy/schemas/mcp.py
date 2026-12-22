from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from twiggy.domain.enums.food import VegType
from twiggy.domain.enums.order import OrderStatus
from twiggy.schemas.cart import CartItemResponse, CartRestaurantSummary
from twiggy.schemas.confirmation import PreviewItemSummary
from twiggy.schemas.order import OrderItemResponse, OrderStatusEventResponse


class MCPRestaurantResult(BaseModel):
    """Sanitized restaurant search result returned by search_restaurants."""

    id: str
    name: str
    city: str
    cuisine: str
    description: str
    injection_sanitized: bool = False
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    dish_count: int
    veg_dish_count: int
    jain_dish_count: int
    min_dish_price: int | None = None
    max_dish_price: int | None = None
    estimated_travel_minutes: int | None = None
    estimated_min_eta_minutes: int | None = None


class MCPSearchRestaurantsOutput(BaseModel):
    """Typed output schema for search_restaurants."""

    total_matches: int
    city_filter: str | None = None
    restaurants: list[MCPRestaurantResult]


class MCPDishResult(BaseModel):
    """Menu dish output annotated with profile compatibility and ETA."""

    id: str
    restaurant_id: str
    name: str
    veg_type: VegType
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float
    estimated_eta_minutes: int | None = None
    is_compatible_with_profile: bool = True
    incompatibility_reasons: list[str] = Field(default_factory=list)


class MCPGetMenuOutput(BaseModel):
    """Typed output schema for get_menu."""

    restaurant: MCPRestaurantResult
    total_items: int
    dishes: list[MCPDishResult]


class MCPCartOutput(BaseModel):
    """Typed output schema for add_to_cart and view_cart."""

    cart_id: UUID | None = None
    cart_version: int = 1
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
    requires_high_value_confirmation: bool = False


class MCPPreviewOrderOutput(BaseModel):
    """Typed output schema for preview_order returning an expiring confirmation_id."""

    confirmation_id: str
    expires_at: datetime
    cart_version: int
    restaurant_id: str
    restaurant_name: str
    delivery_address: str
    delivery_city: str
    subtotal: int
    delivery_fee: int
    taxes: int
    total_amount: int
    estimated_eta_minutes: int
    budget_exceeded: bool
    requires_high_value_confirmation: bool
    items: list[PreviewItemSummary]
    confirmation_note: str


class MCPOrderOutput(BaseModel):
    """Typed output schema for place_order and cancel_order."""

    order_id: str
    confirmation_id: str | None = None
    restaurant_id: str
    restaurant_name: str
    status: OrderStatus
    delivery_address: str
    delivery_city: str
    subtotal: int
    delivery_fee: int
    taxes: int
    total_amount: int
    estimated_eta_minutes: int
    can_cancel: bool
    placed_at: datetime
    cancelled_at: datetime | None = None
    cancellation_reason: str | None = None
    items: list[OrderItemResponse]
    timeline: list[OrderStatusEventResponse]


class MCPTrackOrderOutput(BaseModel):
    """Typed output schema for track_order."""

    order_id: str
    restaurant_id: str
    restaurant_name: str
    status: OrderStatus
    estimated_eta_minutes: int
    can_cancel: bool
    placed_at: datetime
    accepted_at: datetime | None = None
    preparing_at: datetime | None = None
    out_for_delivery_at: datetime | None = None
    delivered_at: datetime | None = None
    cancelled_at: datetime | None = None
    timeline: list[OrderStatusEventResponse]
