from __future__ import annotations

from pydantic import BaseModel, Field

from twiggy.schemas.dish import DishItem


class WeatherSnapshot(BaseModel):
    """Live observed weather context fetched from Open-Meteo (null when offline)."""

    city: str
    temperature_c: float
    condition: str
    is_rainy: bool = False
    source: str = "open-meteo"


class UsualFavoriteItem(BaseModel):
    """Repeat order item surfaced by G2 past-order preference memory."""

    dish_id: str
    dish_name: str
    restaurant_id: str
    restaurant_name: str
    cuisine: str
    order_count: int
    price: int
    veg_type: str
    jain_friendly: bool
    spice_level: int


class ContextualRecommendationsResponse(BaseModel):
    """Time-of-day, real weather (when available), G2 past-order usuals, and safe picks."""

    meal_window: str
    greeting: str
    context_label: str
    weather: WeatherSnapshot | None = None
    time_prompts: list[str] = Field(default_factory=list)
    usual_favorites: list[UsualFavoriteItem] = Field(default_factory=list)
    contextual_dishes: list[DishItem] = Field(default_factory=list)
