from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from twiggy.domain.enums.food import VegType
from twiggy.schemas.restaurant import RestaurantDetailResponse


class DishItem(BaseModel):
    """Menu dish representation with delivery ETA estimate."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    restaurant_id: str
    name: str
    veg_type: VegType
    jain_friendly: bool
    spice_level: int = Field(ge=0, le=5)
    allergens: list[str]
    price: int = Field(gt=0)
    prep_minutes: int = Field(gt=0)
    rating: float
    estimated_eta_minutes: int | None = None
    restaurant_name: str | None = None
    cuisine: str | None = None


class RestaurantMenuResponse(BaseModel):
    """Filtered menu payload for a specific restaurant."""

    restaurant: RestaurantDetailResponse
    items: list[DishItem]
    total_items: int = Field(ge=0)
