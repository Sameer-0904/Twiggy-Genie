from __future__ import annotations

from typing import Annotated

from mcp.server.mcpserver import MCPServer
from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.application.services import OrderService
from twiggy.config.settings import Settings
from twiggy.infrastructure.database.models import UserModel
from twiggy.mcp.context import run_authenticated_tool
from twiggy.schemas.mcp import MCPTrackOrderOutput


def register_track_order(mcp: MCPServer) -> None:
    """Register the track_order MCP tool."""

    @mcp.tool(
        name="track_order",
        description=(
            "Track live lifecycle status and event timeline for an owned order "
            "(defaults to the user's most recent order when order_id is omitted)."
        ),
    )
    async def track_order(
        order_id: Annotated[
            str | None,
            Field(description="Order ID to track; omits to track latest order."),
        ] = None,
    ) -> MCPTrackOrderOutput:
        async def _run(
            session: AsyncSession,
            user: UserModel,
            _settings: Settings,
        ) -> MCPTrackOrderOutput:
            tracked = await OrderService(session).track_order(user.id, order_id)
            return MCPTrackOrderOutput(
                order_id=tracked.order_id,
                restaurant_id=tracked.restaurant_id,
                restaurant_name=tracked.restaurant_name,
                status=tracked.status,
                estimated_eta_minutes=tracked.estimated_eta_minutes,
                can_cancel=tracked.can_cancel,
                placed_at=tracked.placed_at,
                accepted_at=tracked.accepted_at,
                preparing_at=tracked.preparing_at,
                out_for_delivery_at=tracked.out_for_delivery_at,
                delivered_at=tracked.delivered_at,
                cancelled_at=tracked.cancelled_at,
                timeline=tracked.timeline,
            )

        return await run_authenticated_tool(_run)
