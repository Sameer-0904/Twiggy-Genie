from __future__ import annotations

from dataclasses import dataclass

from twiggy.domain.policies.delivery import (
    estimate_dish_eta_minutes,
    estimate_travel_minutes,
    haversine_km,
    resolve_coordinates,
)


@dataclass(frozen=True, slots=True)
class DeliveryEstimate:
    """Computed distance and travel time between restaurant and delivery point."""

    distance_km: float | None
    travel_minutes: int | None
    used_fallback_centroid: bool


class DeliveryService:
    """Stateless service computing travel durations and dish delivery ETAs."""

    @staticmethod
    def estimate_for_restaurant(
        *,
        restaurant_lat: float,
        restaurant_lng: float,
        restaurant_city: str,
        user_lat: float | None = None,
        user_lng: float | None = None,
    ) -> DeliveryEstimate:
        """Compute courier travel minutes using explicit coordinates or city centroid."""
        used_fallback = user_lat is None and user_lng is None
        coords = resolve_coordinates(city=restaurant_city, lat=user_lat, lng=user_lng)
        if coords is None:
            return DeliveryEstimate(
                distance_km=None,
                travel_minutes=None,
                used_fallback_centroid=False,
            )

        distance = haversine_km(coords[0], coords[1], restaurant_lat, restaurant_lng)
        travel = estimate_travel_minutes(distance)
        return DeliveryEstimate(
            distance_km=round(distance, 2),
            travel_minutes=travel,
            used_fallback_centroid=used_fallback,
        )

    @staticmethod
    def dish_eta_minutes(prep_minutes: int, travel_minutes: int | None) -> int | None:
        """Combine dish preparation time with courier travel minutes."""
        if travel_minutes is None:
            return None
        return estimate_dish_eta_minutes(prep_minutes, travel_minutes)
