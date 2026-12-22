from __future__ import annotations

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette

from twiggy.config.settings import Settings


def build_mcp_http_app(mcp: MCPServer, settings: Settings) -> Starlette:
    """Create the Streamable HTTP Starlette ASGI app mounted at `/mcp`."""
    security = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=settings.mcp_allowed_hosts,
        allowed_origins=["*"],
    )
    return mcp.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=settings.mcp_stateless_http,
        transport_security=security,
    )
