from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from twiggy.api.dependencies import get_menu_service, get_restaurant_service
from twiggy.application.services import (
    MenuFilterParams,
    MenuService,
    RestaurantFilterParams,
    RestaurantService,
)
from twiggy.domain.enums.food import RestaurantSortBy, VegType
from twiggy.schemas import (
    ErrorResponse,
    RestaurantDetailResponse,
    RestaurantListResponse,
    RestaurantMenuResponse,
)

router = APIRouter(prefix="/restaurants", tags=["Restaurants"])


def _split_allergen_values(raw_values: list[str] | None) -> tuple[str, ...]:
    if not raw_values:
        return ()
    parsed: list[str] = []
    for entry in raw_values:
        for token in entry.split(","):
            cleaned = token.strip().lower()
            if cleaned:
                parsed.append(cleaned)
    return tuple(dict.fromkeys(parsed))


@router.get(
    "",
    response_model=RestaurantListResponse,
    responses={422: {"model": ErrorResponse}},
    summary="Search and filter restaurants",
)
async def list_restaurants(
    service: Annotated[RestaurantService, Depends(get_restaurant_service)],
    city: str | None = Query(default=None, description="Filter by city name"),
    cuisine: str | None = Query(default=None, description="Filter by cuisine"),
    query: str | None = Query(
        default=None,
        description="Keyword search across restaurant name, cuisine, and dish names",
    ),
    veg_only: bool = Query(default=False, description="Require at least one vegetarian dish"),
    jain_only: bool = Query(default=False, description="Require at least one Jain-friendly dish"),
    open_only: bool = Query(default=False, description="Return only open restaurants"),
    min_rating: float | None = Query(default=None, ge=0.0, le=5.0),
    max_price_band: int | None = Query(default=None, ge=1, le=4),
    max_dish_price: int | None = Query(
        default=None,
        ge=1,
        description="Require at least one dish priced at or below this rupee budget",
    ),
    max_eta_minutes: int | None = Query(
        default=None,
        ge=1,
        description="Filter restaurants whose minimum delivery ETA fits within minutes",
    ),
    lat: float | None = Query(default=None, ge=-90.0, le=90.0),
    lng: float | None = Query(default=None, ge=-180.0, le=180.0),
    sort_by: Annotated[RestaurantSortBy, Query()] = RestaurantSortBy.RATING,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> RestaurantListResponse:
    """Discover restaurants with filtering, ETA estimation, sorting, and pagination."""
    params = RestaurantFilterParams(
        city=city,
        cuisine=cuisine,
        query=query,
        veg_only=veg_only,
        jain_only=jain_only,
        open_only=open_only,
        min_rating=min_rating,
        max_price_band=max_price_band,
        max_dish_price=max_dish_price,
        max_eta_minutes=max_eta_minutes,
        lat=lat,
        lng=lng,
        sort_by=sort_by,
        page=page,
        page_size=page_size,
    )
    return await service.search_restaurants(params)


@router.get(
    "/{restaurant_id}",
    response_model=RestaurantDetailResponse,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Get restaurant details",
)
async def get_restaurant_detail(
    restaurant_id: str,
    service: Annotated[RestaurantService, Depends(get_restaurant_service)],
    lat: float | None = Query(default=None, ge=-90.0, le=90.0),
    lng: float | None = Query(default=None, ge=-180.0, le=180.0),
) -> RestaurantDetailResponse:
    """Retrieve a single restaurant's details, summary metrics, and travel ETA."""
    return await service.get_restaurant(restaurant_id, lat=lat, lng=lng)


@router.get(
    "/{restaurant_id}/menu",
    response_model=RestaurantMenuResponse,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Retrieve filtered restaurant menu",
)
async def get_restaurant_menu(
    restaurant_id: str,
    service: Annotated[MenuService, Depends(get_menu_service)],
    veg_type: Annotated[VegType | None, Query()] = None,
    jain_only: Annotated[bool, Query()] = False,
    min_spice: Annotated[int | None, Query(ge=0, le=5)] = None,
    max_spice: Annotated[int | None, Query(ge=0, le=5)] = None,
    exclude_allergens: Annotated[
        list[str] | None,
        Query(description="Allergens to exclude (repeatable or comma-separated)"),
    ] = None,
    max_price: int | None = Query(default=None, ge=1),
    query: str | None = Query(default=None, description="Filter dishes by name"),
    max_eta_minutes: int | None = Query(default=None, ge=1),
    lat: float | None = Query(default=None, ge=-90.0, le=90.0),
    lng: float | None = Query(default=None, ge=-180.0, le=180.0),
) -> RestaurantMenuResponse:
    """Retrieve a restaurant's menu filtered by dietary, allergen, spice, budget, and ETA rules."""
    params = MenuFilterParams(
        veg_type=veg_type,
        jain_only=jain_only,
        min_spice=min_spice,
        max_spice=max_spice,
        exclude_allergens=_split_allergen_values(exclude_allergens),
        max_price=max_price,
        query=query,
        max_eta_minutes=max_eta_minutes,
        lat=lat,
        lng=lng,
    )
    return await service.get_restaurant_menu(restaurant_id, params)
