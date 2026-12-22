from __future__ import annotations

from typing import Annotated

from mcp.server.mcpserver import MCPServer
from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.application.services import MenuFilterParams, MenuService
from twiggy.config.settings import Settings
from twiggy.domain.enums.food import DietaryPreference
from twiggy.guardrails.allergens import validate_allergen_safety
from twiggy.guardrails.dietary import validate_diet_compatibility
from twiggy.infrastructure.database.models import UserModel
from twiggy.infrastructure.database.repositories import (
    DishRepository,
    RestaurantRepository,
    UserRepository,
)
from twiggy.mcp.context import run_authenticated_tool
from twiggy.mcp.tools.search_restaurants import to_sanitized_mcp_restaurant
from twiggy.schemas.mcp import MCPDishResult, MCPGetMenuOutput


def register_get_menu(mcp: MCPServer) -> None:
    """Register the get_menu MCP tool."""

    @mcp.tool(
        name="get_menu",
        description=(
            "Retrieve a restaurant's menu filtered by budget, spice level, search query, "
            "and ETA while applying the authenticated user's dietary and allergen safety rules."
        ),
    )
    async def get_menu(
        restaurant_id: Annotated[str, Field(min_length=1, max_length=16)],
        max_price: Annotated[int | None, Field(ge=1)] = None,
        min_spice: Annotated[int | None, Field(ge=0, le=5)] = None,
        max_spice: Annotated[int | None, Field(ge=0, le=5)] = None,
        query: Annotated[str | None, Field(description="Dish keyword filter.")] = None,
        max_eta_minutes: Annotated[int | None, Field(ge=1)] = None,
        include_incompatible: Annotated[
            bool,
            Field(description="If true, include incompatible dishes with explicit warnings."),
        ] = False,
    ) -> MCPGetMenuOutput:
        async def _run(
            session: AsyncSession,
            user: UserModel,
            _settings: Settings,
        ) -> MCPGetMenuOutput:
            default_addr = await UserRepository(session).get_default_address(user.id)
            menu_service = MenuService(RestaurantRepository(session), DishRepository(session))
            menu = await menu_service.get_restaurant_menu(
                restaurant_id,
                MenuFilterParams(
                    jain_only=(user.diet == DietaryPreference.JAIN and not include_incompatible),
                    min_spice=min_spice,
                    max_spice=max_spice,
                    max_price=max_price,
                    query=query,
                    max_eta_minutes=max_eta_minutes,
                    lat=default_addr.lat if default_addr else None,
                    lng=default_addr.lng if default_addr else None,
                ),
            )

            user_allergens = list(user.allergens or [])
            dishes: list[MCPDishResult] = []
            for item in menu.items:
                reasons = [
                    *validate_diet_compatibility(user.diet, item.veg_type, item.jain_friendly),
                    *validate_allergen_safety(user_allergens, item.allergens),
                ]
                is_safe = len(reasons) == 0
                if not is_safe and not include_incompatible:
                    continue
                dishes.append(
                    MCPDishResult(
                        id=item.id,
                        restaurant_id=item.restaurant_id,
                        name=item.name,
                        veg_type=item.veg_type,
                        jain_friendly=item.jain_friendly,
                        spice_level=item.spice_level,
                        allergens=item.allergens,
                        price=item.price,
                        prep_minutes=item.prep_minutes,
                        rating=item.rating,
                        estimated_eta_minutes=item.estimated_eta_minutes,
                        is_compatible_with_profile=is_safe,
                        incompatibility_reasons=reasons,
                    )
                )

            return MCPGetMenuOutput(
                restaurant=to_sanitized_mcp_restaurant(menu.restaurant),
                total_items=len(dishes),
                dishes=dishes,
            )

        return await run_authenticated_tool(_run)
