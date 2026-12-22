from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from twiggy.mcp.tools.add_to_cart import register_add_to_cart
from twiggy.mcp.tools.cancel_order import register_cancel_order
from twiggy.mcp.tools.get_menu import register_get_menu
from twiggy.mcp.tools.place_order import register_place_order
from twiggy.mcp.tools.preview_order import register_preview_order
from twiggy.mcp.tools.search_restaurants import register_search_restaurants
from twiggy.mcp.tools.track_order import register_track_order
from twiggy.mcp.tools.view_cart import register_view_cart


def register_all_tools(mcp: MCPServer) -> None:
    """Register all eight required Twiggy MCP tools onto the MCPServer instance."""
    register_search_restaurants(mcp)
    register_get_menu(mcp)
    register_add_to_cart(mcp)
    register_view_cart(mcp)
    register_preview_order(mcp)
    register_place_order(mcp)
    register_track_order(mcp)
    register_cancel_order(mcp)
