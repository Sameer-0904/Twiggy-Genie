from __future__ import annotations

from typing import Annotated

from mcp.server.mcpserver import MCPServer
from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.application.services import ConfirmationService
from twiggy.config.settings import Settings
from twiggy.infrastructure.database.models import UserModel
from twiggy.mcp.context import run_authenticated_tool
from twiggy.schemas.confirmation import ConfirmOrderRequest
from twiggy.schemas.mcp import MCPOrderOutput
from twiggy.schemas.order import OrderResponse


def to_mcp_order_output(
    order: OrderResponse,
    *,
    confirmation_id: str | None = None,
) -> MCPOrderOutput:
    """Convert OrderResponse into typed MCPOrderOutput."""
    return MCPOrderOutput(
        order_id=order.id,
        confirmation_id=confirmation_id,
        restaurant_id=order.restaurant_id,
        restaurant_name=order.restaurant_name,
        status=order.status,
        delivery_address=order.delivery_address,
        delivery_city=order.delivery_city,
        subtotal=order.subtotal,
        delivery_fee=order.delivery_fee,
        taxes=order.taxes,
        total_amount=order.total_amount,
        estimated_eta_minutes=order.estimated_eta_minutes,
        can_cancel=order.can_cancel,
        placed_at=order.placed_at,
        cancelled_at=order.cancelled_at,
        cancellation_reason=order.cancellation_reason,
        items=order.items,
        timeline=order.timeline,
    )


def register_place_order(mcp: MCPServer) -> None:
    """Register the place_order MCP tool."""

    @mcp.tool(
        name="place_order",
        description=(
            "Atomically place an order using an unexpired single-use confirmation_id from "
            "preview_order. Requires high_value_confirmed=true when total exceeds ₹2,000."
        ),
    )
    async def place_order(
        confirmation_id: Annotated[str, Field(min_length=4, max_length=48)],
        high_value_confirmed: Annotated[
            bool,
            Field(description="Explicit secondary confirmation required for totals > ₹2,000."),
        ] = False,
        idempotency_key: Annotated[str | None, Field(min_length=1, max_length=128)] = None,
    ) -> MCPOrderOutput:
        async def _run(
            session: AsyncSession,
            user: UserModel,
            settings: Settings,
        ) -> MCPOrderOutput:
            order = await ConfirmationService(session, settings).place_order_with_confirmation(
                user,
                ConfirmOrderRequest(
                    confirmation_id=confirmation_id,
                    high_value_confirmed=high_value_confirmed,
                    idempotency_key=idempotency_key,
                ),
            )
            return to_mcp_order_output(order, confirmation_id=confirmation_id.strip())

        return await run_authenticated_tool(_run)
