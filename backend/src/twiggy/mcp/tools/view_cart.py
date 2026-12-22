from __future__ import annotations

from mcp.server.mcpserver import MCPServer
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.application.services import CartService
from twiggy.config.settings import Settings
from twiggy.infrastructure.database.models import UserModel
from twiggy.mcp.context import run_authenticated_tool
from twiggy.mcp.tools.add_to_cart import to_mcp_cart_output
from twiggy.schemas.mcp import MCPCartOutput


def register_view_cart(mcp: MCPServer) -> None:
    """Register the view_cart MCP tool."""

    @mcp.tool(
        name="view_cart",
        description=(
            "Inspect the authenticated user's active shopping cart, server-computed pricing "
            "breakdown, cart version, and delivery ETA."
        ),
    )
    async def view_cart() -> MCPCartOutput:
        async def _run(
            session: AsyncSession,
            user: UserModel,
            settings: Settings,
        ) -> MCPCartOutput:
            cart = await CartService(session).get_cart(user)
            return to_mcp_cart_output(cart, settings)

        return await run_authenticated_tool(_run)
