from __future__ import annotations

from typing import Annotated

from mcp.server.mcpserver import MCPServer
from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.application.services import OrderService
from twiggy.config.settings import Settings
from twiggy.infrastructure.database.models import UserModel
from twiggy.mcp.context import run_authenticated_tool
from twiggy.mcp.tools.place_order import to_mcp_order_output
from twiggy.schemas.mcp import MCPOrderOutput


def register_cancel_order(mcp: MCPServer) -> None:
    """Register the cancel_order MCP tool."""

    @mcp.tool(
        name="cancel_order",
        description=(
            "Cancel an owned order when still in PLACED or ACCEPTED status. "
            "Rejects cancellations once PREPARING or later."
        ),
    )
    async def cancel_order(
        order_id: Annotated[str, Field(min_length=1, max_length=32)],
        reason: Annotated[str | None, Field(max_length=300)] = None,
    ) -> MCPOrderOutput:
        async def _run(
            session: AsyncSession,
            user: UserModel,
            _settings: Settings,
        ) -> MCPOrderOutput:
            order = await OrderService(session).cancel_order(
                user.id,
                order_id,
                reason=reason,
            )
            return to_mcp_order_output(order)

        return await run_authenticated_tool(_run)
