from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RestaurantEntity:
    """Immutable domain representation of a restaurant."""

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
    price_band: int
