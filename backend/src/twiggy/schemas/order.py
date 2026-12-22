from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from twiggy.domain.enums.food import VegType
from twiggy.domain.enums.order import OrderStatus
from twiggy.schemas.common import PaginationMeta


class OrderCreateRequest(BaseModel):
    """Request to convert the user's active cart into an atomic order."""

    address_id: UUID | None = None
    delivery_address: str | None = Field(default=None, min_length=3, max_length=500)
    delivery_city: str | None = Field(default=None, min_length=2, max_length=80)
    delivery_lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    delivery_lng: float | None = Field(default=None, ge=-180.0, le=180.0)
    notes: str | None = Field(default=None, max_length=500)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)

    @model_validator(mode="after")
    def validate_coordinate_pair(self) -> OrderCreateRequest:
        """Require delivery_lat and delivery_lng together if supplied."""
        if (self.delivery_lat is None) != (self.delivery_lng is None):
            raise ValueError("Both 'delivery_lat' and 'delivery_lng' must be provided together.")
        return self


class OrderCancelRequest(BaseModel):
    """Optional cancellation reason."""

    reason: str | None = Field(default=None, max_length=300)


class OrderItemResponse(BaseModel):
    """Immutable dish snapshot captured on an order."""

    id: UUID
    dish_id: str
    dish_name: str
    veg_type: VegType
    unit_price: int
    quantity: int
    line_total: int


class OrderStatusEventResponse(BaseModel):
    """Lifecycle audit event entry."""

    from_status: OrderStatus | None = None
    to_status: OrderStatus
    actor: str
    note: str | None = None
    created_at: datetime


class OrderResponse(BaseModel):
    """Complete order details including snapshots and lifecycle timestamps."""

    id: str
    user_id: UUID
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
    notes: str | None = None
    cancellation_reason: str | None = None
    placed_at: datetime
    accepted_at: datetime | None = None
    preparing_at: datetime | None = None
    out_for_delivery_at: datetime | None = None
    delivered_at: datetime | None = None
    cancelled_at: datetime | None = None
    items: list[OrderItemResponse] = Field(default_factory=list)
    timeline: list[OrderStatusEventResponse] = Field(default_factory=list)


class OrderListResponse(BaseModel):
    """Paginated user order history."""

    items: list[OrderResponse]
    pagination: PaginationMeta


class OrderTrackResponse(BaseModel):
    """Focused order tracking payload."""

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
    timeline: list[OrderStatusEventResponse] = Field(default_factory=list)
