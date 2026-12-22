from __future__ import annotations

from dataclasses import dataclass

from twiggy.domain.enums.food import VegType


@dataclass(frozen=True, slots=True)
class DishEntity:
    """Immutable domain representation of a menu dish."""

    id: str
    restaurant_id: str
    name: str
    veg_type: VegType
    jain_friendly: bool
    spice_level: int
    allergens: tuple[str, ...]
    price: int
    prep_minutes: int
    rating: float
