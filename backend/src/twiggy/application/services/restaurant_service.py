from __future__ import annotations

import math
from dataclasses import dataclass

from twiggy.application.services.delivery_service import DeliveryService
from twiggy.domain.enums.food import RestaurantSortBy
from twiggy.domain.exceptions.commerce import DomainValidationError, EntityNotFoundError
from twiggy.domain.policies.delivery import resolve_coordinates
from twiggy.guardrails.prompt_injection import sanitize_catalog_text
from twiggy.infrastructure.database.repositories import (
    RestaurantRepository,
    RestaurantSummaryRow,
)
from twiggy.schemas.common import PaginationMeta
from twiggy.schemas.restaurant import (
    RestaurantDetailResponse,
    RestaurantListResponse,
    RestaurantSummary,
)


@dataclass(frozen=True, slots=True)
class RestaurantFilterParams:
    """Validated query criteria for restaurant search."""

    city: str | None = None
    cuisine: str | None = None
    query: str | None = None
    veg_only: bool = False
    jain_only: bool = False
    open_only: bool = False
    min_rating: float | None = None
    max_price_band: int | None = None
    max_dish_price: int | None = None
    max_eta_minutes: int | None = None
    lat: float | None = None
    lng: float | None = None
    sort_by: RestaurantSortBy = RestaurantSortBy.RATING
    page: int = 1
    page_size: int = 20


class RestaurantService:
    """Application use cases for searching and inspecting restaurants."""

    def __init__(self, restaurant_repo: RestaurantRepository) -> None:
        self._repo = restaurant_repo

    @staticmethod
    def _build_summary(
        row: RestaurantSummaryRow,
        *,
        user_lat: float | None,
        user_lng: float | None,
    ) -> tuple[RestaurantSummary, bool]:
        model = row.restaurant
        estimate = DeliveryService.estimate_for_restaurant(
            restaurant_lat=model.lat,
            restaurant_lng=model.lng,
            restaurant_city=model.city,
            user_lat=user_lat,
            user_lng=user_lng,
        )
        min_eta = (
            DeliveryService.dish_eta_minutes(row.min_prep_minutes, estimate.travel_minutes)
            if row.min_prep_minutes is not None
            else None
        )
        sanitized = sanitize_catalog_text(model.description, entity_id=model.id)
        summary = RestaurantSummary(
            id=model.id,
            name=model.name,
            city=model.city,
            cuisine=model.cuisine,
            description=sanitized.safe_text,
            injection_sanitized=sanitized.injection_detected,
            lat=model.lat,
            lng=model.lng,
            rating=float(model.rating),
            open_hours=model.open_hours,
            is_open=model.is_open,
            price_band=model.price_band,
            dish_count=row.dish_count,
            veg_dish_count=row.veg_dish_count,
            jain_dish_count=row.jain_dish_count,
            min_dish_price=row.min_dish_price,
            max_dish_price=row.max_dish_price,
            estimated_travel_minutes=estimate.travel_minutes,
            estimated_min_eta_minutes=min_eta,
        )
        return summary, estimate.used_fallback_centroid

    async def search_restaurants(self, params: RestaurantFilterParams) -> RestaurantListResponse:
        """Search restaurants with dietary, price, rating, availability, and ETA filters."""
        if (params.lat is None) != (params.lng is None):
            raise DomainValidationError("Both 'lat' and 'lng' must be provided together.")
        if params.city is not None:
            resolve_coordinates(city=params.city, lat=params.lat, lng=params.lng)

        rows = await self._repo.list_with_stats(
            city=params.city,
            cuisine=params.cuisine,
            query=params.query,
            veg_only=params.veg_only,
            jain_only=params.jain_only,
            open_only=params.open_only,
            min_rating=params.min_rating,
            max_price_band=params.max_price_band,
            max_dish_price=params.max_dish_price,
        )

        summaries: list[RestaurantSummary] = []
        for row in rows:
            summary, _ = self._build_summary(row, user_lat=params.lat, user_lng=params.lng)
            if params.max_eta_minutes is not None and (
                summary.estimated_min_eta_minutes is None
                or summary.estimated_min_eta_minutes > params.max_eta_minutes
            ):
                continue
            summaries.append(summary)

        if params.sort_by == RestaurantSortBy.ETA:
            summaries.sort(
                key=lambda s: (
                    s.estimated_min_eta_minutes
                    if s.estimated_min_eta_minutes is not None
                    else 9999,
                    -s.rating,
                    s.id,
                )
            )
        elif params.sort_by == RestaurantSortBy.PRICE_BAND:
            summaries.sort(key=lambda s: (s.price_band, -s.rating, s.id))
        else:
            summaries.sort(key=lambda s: (-s.rating, s.id))

        total = len(summaries)
        total_pages = math.ceil(total / params.page_size) if total > 0 else 0
        offset = (params.page - 1) * params.page_size
        page_items = summaries[offset : offset + params.page_size]

        return RestaurantListResponse(
            items=page_items,
            pagination=PaginationMeta(
                total=total,
                page=params.page,
                page_size=params.page_size,
                total_pages=total_pages,
            ),
        )

    async def get_restaurant(
        self,
        restaurant_id: str,
        *,
        lat: float | None = None,
        lng: float | None = None,
    ) -> RestaurantDetailResponse:
        """Retrieve a single restaurant with menu summary stats and travel ETA."""
        if (lat is None) != (lng is None):
            raise DomainValidationError("Both 'lat' and 'lng' must be provided together.")

        row = await self._repo.get_by_id_with_stats(restaurant_id)
        if row is None:
            raise EntityNotFoundError("Restaurant", restaurant_id)

        summary, used_fallback = self._build_summary(row, user_lat=lat, user_lng=lng)
        return RestaurantDetailResponse(
            **summary.model_dump(),
            city_centroid_fallback_used=used_fallback,
        )
