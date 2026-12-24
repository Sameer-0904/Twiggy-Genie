from __future__ import annotations

from typing import Annotated, Literal

from mcp.server.mcpserver import MCPServer
from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.application.services import CartService
from twiggy.config.settings import Settings
from twiggy.guardrails.budget import evaluate_budget
from twiggy.infrastructure.database.models import UserModel
from twiggy.mcp.context import run_authenticated_tool
from twiggy.schemas.cart import CartResponse
from twiggy.schemas.mcp import MCPCartOutput


def to_mcp_cart_output(cart: CartResponse, settings: Settings) -> MCPCartOutput:
    """Convert CartResponse into typed MCPCartOutput."""
    budget_eval = evaluate_budget(
        total_amount=cart.total_amount,
        user_budget=None,
        high_value_threshold=settings.high_value_threshold_inr,
    )
    return MCPCartOutput(
        cart_id=cart.cart_id,
        cart_version=cart.version,
        restaurant=cart.restaurant,
        items=cart.items,
        item_count=cart.item_count,
        subtotal=cart.subtotal,
        delivery_fee=cart.delivery_fee,
        taxes=cart.taxes,
        total_amount=cart.total_amount,
        estimated_eta_minutes=cart.estimated_eta_minutes,
        restaurant_is_open=cart.restaurant_is_open,
        budget_exceeded=cart.budget_exceeded,
        requires_high_value_confirmation=budget_eval.requires_high_value_confirmation,
    )


def register_add_to_cart(mcp: MCPServer) -> None:
    """Register the add_to_cart MCP tool."""

    @mcp.tool(
        name="add_to_cart",
        description=(
            "Modify the authenticated user's cart: add a dish (action='add'), set an exact "
            "quantity (action='set'), remove one dish (action='remove' or quantity=0), or "
            "empty the cart completely (action='clear'). Enforces open restaurant status, "
            "dietary/Jain compatibility, allergen safety, and single-restaurant cart rules."
        ),
    )
    async def add_to_cart(
        dish_id: Annotated[
            str | None,
            Field(
                min_length=1,
                max_length=16,
                description="Dish ID to add, update, or remove (omit when action='clear').",
            ),
        ] = None,
        quantity: Annotated[
            int,
            Field(ge=0, le=20, description="Quantity to add or set; 0 removes the dish."),
        ] = 1,
        action: Annotated[
            Literal["add", "set", "remove", "clear"],
            Field(
                description=(
                    "Cart operation: 'add' increments quantity, 'set' sets exact quantity, "
                    "'remove' deletes dish_id, 'clear' empties the entire cart."
                )
            ),
        ] = "add",
        replace_restaurant_cart: Annotated[
            bool,
            Field(description="Set true to clear an existing cart from another restaurant."),
        ] = False,
        exclude_allergens: Annotated[
            list[str] | None,
            Field(description="Additional turn allergens to block alongside profile allergens."),
        ] = None,
        jain_only: Annotated[
            bool | None,
            Field(description="Set true when turn requires Jain-friendly compatibility."),
        ] = None,
    ) -> MCPCartOutput:
        async def _run(
            session: AsyncSession,
            user: UserModel,
            settings: Settings,
        ) -> MCPCartOutput:
            cart = await CartService(session).modify_dish_item(
                user,
                dish_id=dish_id,
                quantity=quantity,
                action=action,
                replace_restaurant_cart=replace_restaurant_cart,
                extra_allergens=exclude_allergens,
                require_jain=bool(jain_only),
            )
            return to_mcp_cart_output(cart, settings)

        return await run_authenticated_tool(_run)
