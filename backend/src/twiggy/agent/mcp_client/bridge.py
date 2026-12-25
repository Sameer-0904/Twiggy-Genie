from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
from typing import Any

import httpx2
from fastapi import FastAPI
from langchain_core.tools import BaseTool, StructuredTool
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.types import Tool as MCPToolDef
from pydantic import BaseModel, Field, create_model

from twiggy.config.settings import Settings


@dataclass(frozen=True, slots=True)
class MCPToolCallOutcome:
    """Normalized outcome of executing one MCP tool over Streamable HTTP."""

    tool_name: str
    is_error: bool
    payload: dict[str, Any]
    summary: str
    error_code: str | None
    duration_ms: int
    raw_json: str


def _json_type_to_python(prop_schema: dict[str, Any]) -> Any:
    if "anyOf" in prop_schema:
        non_null = [
            sub
            for sub in prop_schema["anyOf"]
            if isinstance(sub, dict) and sub.get("type") != "null"
        ]
        if non_null:
            inner = _json_type_to_python(non_null[0])
            return inner | None
        return str | None

    json_type = prop_schema.get("type")
    if json_type == "integer":
        return int
    if json_type == "number":
        return float
    if json_type == "boolean":
        return bool
    if json_type == "array":
        items = prop_schema.get("items")
        if isinstance(items, dict):
            item_py = _json_type_to_python(items)
            return list[item_py]  # type: ignore[valid-type]
        return list[Any]
    if json_type == "object":
        return dict[str, Any]
    return str


def _build_args_model(tool_name: str, input_schema: dict[str, Any]) -> type[BaseModel]:
    properties = input_schema.get("properties") or {}
    required = set(input_schema.get("required") or [])
    fields: dict[str, tuple[Any, Any]] = {}

    for field_name, raw_prop in properties.items():
        if not isinstance(raw_prop, dict):
            continue
        py_type = _json_type_to_python(raw_prop)
        desc = str(raw_prop.get("description") or "")
        if field_name in required and "default" not in raw_prop:
            fields[field_name] = (py_type, Field(description=desc))
        else:
            default_val = raw_prop.get("default", None)
            fields[field_name] = (py_type, Field(default=default_val, description=desc))

    model_name = f"{''.join(p.title() for p in tool_name.split('_'))}Args"
    return create_model(model_name, **fields)  # type: ignore[call-overload,no-any-return]


def _extract_mcp_result_payload(result: Any) -> dict[str, Any]:
    if getattr(result, "structured_content", None) is not None:
        return dict(result.structured_content)
    content = getattr(result, "content", None) or []
    if not content:
        return {}
    text = str(getattr(content[0], "text", "") or "")
    json_start = text.find("{")
    if json_start >= 0:
        try:
            parsed = json.loads(text[json_start:])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    return {"message": text}


def _summarize_tool_payload(tool_name: str, payload: dict[str, Any], is_error: bool) -> str:
    if is_error:
        err = payload.get("error")
        if isinstance(err, dict):
            return str(err.get("message") or "Tool error")
        return str(payload.get("message") or "Tool execution failed")

    if tool_name == "search_restaurants":
        count = len(payload.get("restaurants", []))
        total_matches = payload.get("total_matches", count)
        return f"Found {count} matching restaurant(s) (total {total_matches})."
    if tool_name == "get_menu":
        rest_name = (payload.get("restaurant") or {}).get("name", "restaurant")
        return f"Loaded {payload.get('total_items', 0)} compatible dish(es) from {rest_name}."
    if tool_name in ("add_to_cart", "view_cart"):
        return (
            f"Cart has {payload.get('item_count', 0)} item(s), "
            f"total ₹{payload.get('total_amount', 0)} (v{payload.get('cart_version', 1)})."
        )
    if tool_name == "preview_order":
        eta = payload.get("estimated_eta_minutes", "?")
        return (
            f"Preview {payload.get('confirmation_id')} ready: "
            f"₹{payload.get('total_amount', 0)}, ETA {eta} min."
        )
    if tool_name == "place_order":
        return (
            f"Order {payload.get('order_id')} placed ({payload.get('status')}), "
            f"total ₹{payload.get('total_amount', 0)}."
        )
    if tool_name == "track_order":
        return f"Order {payload.get('order_id')} status: {payload.get('status')}."
    if tool_name == "cancel_order":
        return f"Order {payload.get('order_id')} cancelled ({payload.get('status')})."
    return "Completed"


class MCPToolBridge:
    """Authenticated Streamable HTTP MCP client wrapper exposing LangChain tools."""

    def __init__(
        self,
        *,
        session: ClientSession,
        mcp_tools: list[MCPToolDef],
    ) -> None:
        self._session = session
        self._mcp_tools = {t.name: t for t in mcp_tools}

    @classmethod
    @asynccontextmanager
    async def connect(
        cls,
        *,
        bearer_token: str,
        settings: Settings,
        asgi_app: FastAPI | None = None,
    ) -> AsyncIterator[MCPToolBridge]:
        """Open an authenticated Streamable HTTP MCP session for one user."""
        headers = {"Authorization": f"Bearer {bearer_token}"}
        async with AsyncExitStack() as stack:
            if settings.genie_mcp_in_process and asgi_app is not None:
                http_client = httpx2.AsyncClient(
                    transport=httpx2.ASGITransport(app=asgi_app),
                    base_url="http://testserver",
                    headers=headers,
                    timeout=settings.genie_timeout_seconds,
                )
                mcp_url = "http://testserver/mcp"
            else:
                http_client = httpx2.AsyncClient(
                    headers=headers,
                    timeout=settings.genie_timeout_seconds,
                )
                mcp_url = settings.genie_mcp_url

            await stack.enter_async_context(http_client)
            read_stream, write_stream = await stack.enter_async_context(
                streamable_http_client(mcp_url, http_client=http_client)
            )
            session = await stack.enter_async_context(ClientSession(read_stream, write_stream))
            await session.initialize()
            listed = await session.list_tools()
            yield cls(session=session, mcp_tools=list(listed.tools))

    @property
    def tool_names(self) -> list[str]:
        """Return discovered MCP tool names."""
        return sorted(self._mcp_tools.keys())

    async def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> MCPToolCallOutcome:
        """Execute an MCP tool over Streamable HTTP and return structured outcome."""
        started = time.perf_counter()
        result = await self._session.call_tool(tool_name, arguments)
        elapsed_ms = max(1, int((time.perf_counter() - started) * 1000))

        is_error = bool(getattr(result, "is_error", False))
        payload = _extract_mcp_result_payload(result)
        error_code: str | None = None
        if is_error and isinstance(payload.get("error"), dict):
            raw_code = payload["error"].get("code")
            error_code = str(raw_code) if raw_code else "TOOL_ERROR"
        elif is_error:
            error_code = "TOOL_ERROR"

        summary = _summarize_tool_payload(tool_name, payload, is_error)
        wrapped = {"ok": not is_error, **payload}
        return MCPToolCallOutcome(
            tool_name=tool_name,
            is_error=is_error,
            payload=payload,
            summary=summary,
            error_code=error_code,
            duration_ms=elapsed_ms,
            raw_json=json.dumps(wrapped, default=str),
        )

    def to_langchain_tools(self) -> list[BaseTool]:
        """Build typed LangChain StructuredTools backed by this live MCP session."""
        tools: list[BaseTool] = []
        for tool_def in self._mcp_tools.values():
            schema = _build_args_model(tool_def.name, tool_def.input_schema or {})
            executor = self._make_tool_executor(tool_def.name)
            tools.append(
                StructuredTool.from_function(
                    coroutine=executor,
                    name=tool_def.name,
                    description=tool_def.description or f"MCP tool {tool_def.name}",
                    args_schema=schema,
                )
            )
        return tools

    def _make_tool_executor(self, tool_name: str) -> Any:
        async def _invoke(**kwargs: Any) -> str:
            cleaned_args = {k: v for k, v in kwargs.items() if v is not None}
            outcome = await self.call_tool(tool_name, cleaned_args)
            return outcome.raw_json

        return _invoke


class LazyMCPBridgeManager:
    """Defer Streamable HTTP MCP connection until an agent turn needs MCP tools."""

    def __init__(
        self,
        *,
        bearer_token: str,
        settings: Settings,
        asgi_app: FastAPI | None = None,
    ) -> None:
        self._bearer_token = bearer_token
        self._settings = settings
        self._asgi_app = asgi_app
        self._stack: AsyncExitStack | None = None
        self._bridge: MCPToolBridge | None = None
        self._tools: list[BaseTool] | None = None
        self.connect_ms: int = 0

    async def ensure_connected(self) -> tuple[MCPToolBridge, list[BaseTool]]:
        """Open the authenticated Streamable HTTP session once and return bridge + tools."""
        if self._bridge is not None and self._tools is not None:
            return self._bridge, self._tools
        started = time.perf_counter()
        stack = AsyncExitStack()
        try:
            bridge = await stack.enter_async_context(
                MCPToolBridge.connect(
                    bearer_token=self._bearer_token,
                    settings=self._settings,
                    asgi_app=self._asgi_app,
                )
            )
            tools = bridge.to_langchain_tools()
        except Exception:
            await stack.aclose()
            raise
        self._stack = stack
        self._bridge = bridge
        self._tools = tools
        self.connect_ms = max(1, int((time.perf_counter() - started) * 1000))
        return bridge, tools

    async def aclose(self) -> None:
        """Close the Streamable HTTP MCP session cleanly if it was opened."""
        if self._stack is not None:
            await self._stack.aclose()
        self._stack = None
        self._bridge = None
        self._tools = None
