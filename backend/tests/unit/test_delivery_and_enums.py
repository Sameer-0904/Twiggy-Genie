from __future__ import annotations

import pytest

from twiggy.domain.enums.food import DietaryPreference
from twiggy.domain.exceptions import DomainValidationError
from twiggy.domain.policies.delivery import (
    estimate_dish_eta_minutes,
    estimate_travel_minutes,
    haversine_km,
    resolve_coordinates,
)
from twiggy.infrastructure.database.connection import normalize_async_database_url


def test_dietary_preference_normalization() -> None:
    """Ensure hyphenated and aliased diet inputs map cleanly."""
    assert DietaryPreference.normalize("non-veg") == DietaryPreference.NONVEG
    assert DietaryPreference.normalize("JAIN") == DietaryPreference.JAIN
    assert DietaryPreference.normalize("vegetarian") == DietaryPreference.VEG
    assert DietaryPreference.normalize("eggetarian") == DietaryPreference.EGGETARIAN
    with pytest.raises(ValueError):
        DietaryPreference.normalize("keto")


def test_haversine_and_eta_calculation() -> None:
    """Verify distance and ETA formula behave monotonically."""
    zero_dist = haversine_km(12.97, 77.59, 12.97, 77.59)
    assert zero_dist == pytest.approx(0.0, abs=1e-6)
    assert estimate_travel_minutes(0.0) == 5

    dist = haversine_km(12.96801, 77.58710, 13.04221, 77.61355)
    assert 8.0 < dist < 10.0
    travel = estimate_travel_minutes(dist)
    assert travel >= 20
    assert estimate_dish_eta_minutes(10, travel) == 10 + travel


def test_resolve_coordinates_requires_paired_lat_lng() -> None:
    """Reject half-specified coordinates and fall back to city centroid when omitted."""
    assert resolve_coordinates(city="bengaluru") == (12.96801, 77.58710)
    assert resolve_coordinates(lat=12.9, lng=77.6) == (12.9, 77.6)
    with pytest.raises(DomainValidationError):
        resolve_coordinates(lat=12.9)


def test_supabase_database_url_normalization() -> None:
    """Verify asyncpg URL normalization, SSL enforcement, and Supavisor port 6543 handling."""
    url, args = normalize_async_database_url(
        "postgresql://postgres:secret@aws-0-ap-south-1.pooler.supabase.com:6543/postgres?sslmode=require"
    )
    assert url.startswith("postgresql+asyncpg://")
    assert "sslmode" not in url
    assert args["ssl"] == "require"
    assert args["statement_cache_size"] == 0
    assert args["prepared_statement_cache_size"] == 0
