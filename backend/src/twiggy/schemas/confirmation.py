from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from twiggy.domain.enums.food import VegType


class OrderPreviewRequest(BaseModel):
    """Optional delivery destination override when generating an order preview."""

    address_id: UUID | None = None
    delivery_address: str | None = Field(default=None, min_length=3, max_length=500)
    delivery_city: str | None = Field(default=None, min_length=2, max_length=80)
    delivery_lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    delivery_lng: float | None = Field(default=None, ge=-180.0, le=180.0)
    notes: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_coordinate_pair(self) -> OrderPreviewRequest:
        """Require delivery_lat and delivery_lng together if supplied."""
        if (self.delivery_lat is None) != (self.delivery_lng is None):
            raise ValueError("Both 'delivery_lat' and 'delivery_lng' must be provided together.")
        return self


class PreviewItemSummary(BaseModel):
    """Validated dish line item snapshot inside an order preview."""

    dish_id: str
    dish_name: str
    veg_type: VegType
    jain_friendly: bool
    allergens: list[str]
    unit_price: int
    quantity: int
    line_total: int


class OrderPreviewResponse(BaseModel):
    """Order preview summary containing the single-use expiring confirmation_id."""

    confirmation_id: str
    expires_at: datetime
    cart_id: UUID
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
    notes: str | None = None


class ConfirmOrderRequest(BaseModel):
    """Checkout request requiring a valid unexpired confirmation_id."""

    confirmation_id: str = Field(min_length=4, max_length=48)
    high_value_confirmed: bool = False
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)
