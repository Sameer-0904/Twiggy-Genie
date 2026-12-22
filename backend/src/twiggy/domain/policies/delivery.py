from __future__ import annotations

import math

from twiggy.domain.enums.food import CITY_CENTROIDS
from twiggy.domain.exceptions.commerce import DomainValidationError

EARTH_RADIUS_KM = 6371.0
MINUTES_PER_KM = 2.5
PICKUP_HANDOFF_MINUTES = 3
MIN_TRAVEL_MINUTES = 5


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Compute great-circle distance in kilometers between two WGS84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_KM * c


def estimate_travel_minutes(distance_km: float) -> int:
    """Convert courier distance into integer travel minutes with pickup buffer."""
    if distance_km < 0:
        raise DomainValidationError("Distance cannot be negative.")
    raw_minutes = PICKUP_HANDOFF_MINUTES + math.ceil(distance_km * MINUTES_PER_KM)
    return max(MIN_TRAVEL_MINUTES, raw_minutes)


def estimate_dish_eta_minutes(prep_minutes: int, travel_minutes: int) -> int:
    """Compute total delivery ETA as preparation time plus travel time."""
    return prep_minutes + travel_minutes


def resolve_city_centroid(city: str) -> tuple[float, float] | None:
    """Return deterministic city-center coordinates case-insensitively."""
    normalized = city.strip().lower()
    for city_name, coords in CITY_CENTROIDS.items():
        if city_name.lower() == normalized:
            return coords
    return None


def resolve_coordinates(
    *,
    city: str | None = None,
    lat: float | None = None,
    lng: float | None = None,
) -> tuple[float, float] | None:
    """Resolve user coordinates from explicit lat/lng or fall back to city centroid."""
    if (lat is None) != (lng is None):
        raise DomainValidationError("Both 'lat' and 'lng' must be provided together.")
    if lat is not None and lng is not None:
        return (lat, lng)
    if city is not None:
        return resolve_city_centroid(city)
    return None
