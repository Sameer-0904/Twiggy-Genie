from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from twiggy.schemas.common import PaginationMeta


class RestaurantSummary(BaseModel):
    """Restaurant discovery view enriched with menu aggregates and ETA estimates."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    city: str
    cuisine: str
    description: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int = Field(ge=1, le=4)
    dish_count: int = Field(ge=0)
    veg_dish_count: int = Field(ge=0)
    jain_dish_count: int = Field(ge=0)
    min_dish_price: int | None = None
    max_dish_price: int | None = None
    estimated_travel_minutes: int | None = None
    estimated_min_eta_minutes: int | None = None
    injection_sanitized: bool = False


class RestaurantDetailResponse(RestaurantSummary):
    """Single restaurant response with coordinate estimation metadata."""

    city_centroid_fallback_used: bool = False


class RestaurantListResponse(BaseModel):
    """Paginated list of restaurants."""

    items: list[RestaurantSummary]
    pagination: PaginationMeta
