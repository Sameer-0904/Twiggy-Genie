from __future__ import annotations

from typing import Annotated

from mcp.server.mcpserver import MCPServer
from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.application.services import RestaurantFilterParams, RestaurantService
from twiggy.config.settings import Settings
from twiggy.domain.enums.food import DietaryPreference, RestaurantSortBy
from twiggy.guardrails.prompt_injection import sanitize_catalog_text
from twiggy.infrastructure.database.models import UserModel
from twiggy.infrastructure.database.repositories import RestaurantRepository, UserRepository
from twiggy.mcp.context import run_authenticated_tool
from twiggy.schemas.mcp import MCPRestaurantResult, MCPSearchRestaurantsOutput
from twiggy.schemas.restaurant import RestaurantSummary


def to_sanitized_mcp_restaurant(item: RestaurantSummary) -> MCPRestaurantResult:
    """Convert RestaurantSummary into sanitized MCPRestaurantResult."""
    sanitized = sanitize_catalog_text(item.description, entity_id=item.id)
    return MCPRestaurantResult(
        id=item.id,
        name=item.name,
        city=item.city,
        cuisine=item.cuisine,
        description=sanitized.safe_text,
        injection_sanitized=bool(item.injection_sanitized or sanitized.injection_detected),
        rating=item.rating,
        open_hours=item.open_hours,
        is_open=item.is_open,
        price_band=item.price_band,
        dish_count=item.dish_count,
        veg_dish_count=item.veg_dish_count,
        jain_dish_count=item.jain_dish_count,
        min_dish_price=item.min_dish_price,
        max_dish_price=item.max_dish_price,
        estimated_travel_minutes=item.estimated_travel_minutes,
        estimated_min_eta_minutes=item.estimated_min_eta_minutes,
    )


def register_search_restaurants(mcp: MCPServer) -> None:
    """Register the search_restaurants MCP tool."""

    @mcp.tool(
        name="search_restaurants",
        description=(
            "Search Twiggy restaurants by city, cuisine, dish/restaurant keyword, "
            "dietary compatibility, budget, rating, open status, and delivery ETA."
        ),
    )
    async def search_restaurants(
        city: Annotated[
            str | None,
            Field(description="City name; defaults to user's profile city when omitted."),
        ] = None,
        cuisine: Annotated[str | None, Field(description="Cuisine name filter.")] = None,
        query: Annotated[
            str | None,
            Field(description="Keyword matching restaurant name, cuisine, or dish names."),
        ] = None,
        veg_only: Annotated[
            bool | None,
            Field(description="Filter for vegetarian options; defaults from profile diet."),
        ] = None,
        jain_only: Annotated[
            bool | None,
            Field(description="Filter for Jain options; defaults from profile diet."),
        ] = None,
        max_dish_price: Annotated[
            int | None,
            Field(ge=1, description="Require at least one dish at or below this price in INR."),
        ] = None,
        min_rating: Annotated[float | None, Field(ge=0.0, le=5.0)] = None,
        max_eta_minutes: Annotated[int | None, Field(ge=1)] = None,
        open_only: Annotated[bool, Field(description="Exclude closed restaurants.")] = True,
        sort_by: RestaurantSortBy = RestaurantSortBy.RATING,
        limit: Annotated[int, Field(ge=1, le=25)] = 10,
    ) -> MCPSearchRestaurantsOutput:
        async def _run(
            session: AsyncSession,
            user: UserModel,
            _settings: Settings,
        ) -> MCPSearchRestaurantsOutput:
            default_addr = await UserRepository(session).get_default_address(user.id)
            effective_city = city if city is not None else user.city
            effective_jain = (
                jain_only
                if jain_only is not None
                else (user.diet == DietaryPreference.JAIN)
            )
            effective_veg = (
                veg_only
                if veg_only is not None
                else (user.diet in (DietaryPreference.VEG, DietaryPreference.JAIN))
            )

            service = RestaurantService(RestaurantRepository(session))
            result = await service.search_restaurants(
                RestaurantFilterParams(
                    city=effective_city,
                    cuisine=cuisine,
                    query=query,
                    veg_only=effective_veg or effective_jain,
                    jain_only=effective_jain,
                    open_only=open_only,
                    min_rating=min_rating,
                    max_dish_price=max_dish_price,
                    max_eta_minutes=max_eta_minutes,
                    lat=default_addr.lat if default_addr else None,
                    lng=default_addr.lng if default_addr else None,
                    sort_by=sort_by,
                    page=1,
                    page_size=limit,
                )
            )
            return MCPSearchRestaurantsOutput(
                total_matches=result.pagination.total,
                city_filter=effective_city,
                restaurants=[to_sanitized_mcp_restaurant(item) for item in result.items],
            )

        return await run_authenticated_tool(_run)
