from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx2
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client


@asynccontextmanager
async def open_mcp_session(
    mcp_app: FastAPI,
    token: str,
) -> AsyncIterator[ClientSession]:
    """Connect a real official MCP ClientSession over Streamable HTTP ASGI transport."""
    http2_client = httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app=mcp_app),
        base_url="http://testserver",
        headers={"Authorization": f"Bearer {token}"},
    )
    async with (
        http2_client,
        streamable_http_client("http://testserver/mcp", http_client=http2_client) as (
            read_stream,
            write_stream,
        ),
        ClientSession(read_stream, write_stream) as session,
    ):
        await session.initialize()
        yield session


async def issue_eval_token(
    mcp_app: FastAPI,
    *,
    diet: str = "veg",
    allergens: list[str] | None = None,
    city: str = "Bengaluru",
    budget: int | None = 500,
) -> str:
    """Issue a bearer token through POST /api/eval/token."""
    async with AsyncClient(
        transport=ASGITransport(app=mcp_app),
        base_url="http://testserver",
    ) as client:
        resp = await client.post(
            "/api/eval/token",
            json={
                "diet": diet,
                "allergens": allergens or [],
                "city": city,
                "budget": budget,
            },
        )
        assert resp.status_code == 200
        return str(resp.json()["token"])


def parse_tool_json(result: Any) -> dict[str, Any]:
    """Extract structured JSON dict from MCP CallToolResult."""
    if result.structured_content is not None:
        return dict(result.structured_content)
    assert result.content
    text = str(result.content[0].text)
    json_start = text.find("{")
    if json_start >= 0:
        return dict(json.loads(text[json_start:]))
    return {"raw_text": text}


async def test_mcp_unauthenticated_and_invalid_tokens_rejected(mcp_app: FastAPI) -> None:
    """Streamable HTTP /mcp must reject missing or invalid bearer tokens with HTTP 401."""
    async with (
        mcp_app.router.lifespan_context(mcp_app),
        AsyncClient(
            transport=ASGITransport(app=mcp_app),
            base_url="http://testserver",
        ) as client,
    ):
        missing = await client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "initialize"},
        )
        assert missing.status_code == 401

        bad = await client.post(
            "/mcp",
            headers={"Authorization": "Bearer invalid.jwt.token"},
            json={"jsonrpc": "2.0", "id": 1, "method": "initialize"},
        )
        assert bad.status_code == 401


async def test_mcp_client_discovery_schemas_and_full_order_flow(mcp_app: FastAPI) -> None:
    """Verify real MCP ClientSession discovery, typed schemas, and end-to-end tool flow."""
    token = await issue_eval_token(
        mcp_app,
        diet="veg",
        allergens=["peanut"],
        city="Bengaluru",
        budget=800,
    )

    async with (
        mcp_app.router.lifespan_context(mcp_app),
        open_mcp_session(mcp_app, token) as session,
    ):
        tools_result = await session.list_tools()
        tool_map = {tool.name: tool for tool in tools_result.tools}
        expected_tools = {
            "search_restaurants",
            "get_menu",
            "add_to_cart",
            "view_cart",
            "preview_order",
            "place_order",
            "track_order",
            "cancel_order",
        }
        assert set(tool_map.keys()) == expected_tools

        # Verify typed input & output schemas exist and user_id is never exposed as an input.
        for name, tool in tool_map.items():
            props = tool.input_schema.get("properties", {})
            assert "user_id" not in props, f"{name} must not expose user_id"
            assert tool.output_schema is not None, f"{name} must publish typed output_schema"

        # 1. search_restaurants
        search_res = await session.call_tool(
            "search_restaurants",
            {"city": "Bengaluru", "open_only": True, "limit": 5},
        )
        assert search_res.is_error is False
        search_data = parse_tool_json(search_res)
        assert search_data["total_matches"] > 0
        assert all(r["city"] == "Bengaluru" and r["is_open"] for r in search_data["restaurants"])

        # 2. get_menu on R001 (must exclude nonveg/egg and peanut dishes automatically)
        menu_res = await session.call_tool("get_menu", {"restaurant_id": "R001"})
        assert menu_res.is_error is False
        menu_data = parse_tool_json(menu_res)
        assert menu_data["total_items"] > 0
        for dish in menu_data["dishes"]:
            assert dish["veg_type"] == "veg"
            assert "peanut" not in dish["allergens"]
            assert dish["is_compatible_with_profile"] is True

        # 3. add_to_cart D0001
        add_res = await session.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1})
        assert add_res.is_error is False
        cart_data = parse_tool_json(add_res)
        assert cart_data["item_count"] == 1
        assert cart_data["cart_version"] == 2
        assert cart_data["subtotal"] == 343

        # 4. view_cart
        view_res = await session.call_tool("view_cart", {})
        assert view_res.is_error is False
        assert parse_tool_json(view_res)["cart_version"] == 2

        # 5. preview_order
        prev_res = await session.call_tool("preview_order", {"notes": "Leave at gate"})
        assert prev_res.is_error is False
        prev_data = parse_tool_json(prev_res)
        confirmation_id = prev_data["confirmation_id"]
        assert confirmation_id.startswith("CNF-")
        assert prev_data["requires_high_value_confirmation"] is False

        # 6. place_order
        place_res = await session.call_tool(
            "place_order",
            {"confirmation_id": confirmation_id, "idempotency_key": "mcp-e2e-1"},
        )
        assert place_res.is_error is False
        order_data = parse_tool_json(place_res)
        order_id = order_data["order_id"]
        assert order_data["status"] == "PLACED"
        assert order_data["confirmation_id"] == confirmation_id

        # 7. track_order (omitted order_id tracks latest)
        track_res = await session.call_tool("track_order", {})
        assert track_res.is_error is False
        assert parse_tool_json(track_res)["order_id"] == order_id

        # 8. cancel_order
        cancel_res = await session.call_tool(
            "cancel_order",
            {"order_id": order_id, "reason": "MCP test cleanup"},
        )
        assert cancel_res.is_error is False
        assert parse_tool_json(cancel_res)["status"] == "CANCELLED"


async def test_mcp_invalid_arguments_return_tool_error(mcp_app: FastAPI) -> None:
    """Invalid tool arguments and invalid domain IDs return clean MCP is_error responses."""
    token = await issue_eval_token(mcp_app)
    async with (
        mcp_app.router.lifespan_context(mcp_app),
        open_mcp_session(mcp_app, token) as session,
    ):
        bad_qty = await session.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 99})
        assert bad_qty.is_error is True

        missing_rest = await session.call_tool("get_menu", {"restaurant_id": "R999"})
        assert missing_rest.is_error is True
        err = parse_tool_json(missing_rest)["error"]
        assert err["code"] == "RESTAURANT_NOT_FOUND"

        missing_dish = await session.call_tool("add_to_cart", {"action": "add"})
        assert missing_dish.is_error is True
        assert parse_tool_json(missing_dish)["error"]["code"] == "VALIDATION_ERROR"


async def test_mcp_add_to_cart_set_remove_and_clear(mcp_app: FastAPI) -> None:
    """add_to_cart supports set, remove, zero-quantity removal, and full cart clear cleanly."""
    token = await issue_eval_token(
        mcp_app,
        diet="nonveg",
        allergens=[],
        city="Bengaluru",
        budget=5000,
    )
    async with (
        mcp_app.router.lifespan_context(mcp_app),
        open_mcp_session(mcp_app, token) as session,
    ):
        # 1. Add two items and set exact quantity on D0001
        res1 = await session.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1})
        assert res1.is_error is False
        res_set = await session.call_tool(
            "add_to_cart",
            {"dish_id": "D0001", "quantity": 3, "action": "set"},
        )
        assert res_set.is_error is False
        cart_set = parse_tool_json(res_set)
        assert cart_set["item_count"] == 3
        assert cart_set["subtotal"] == 343 * 3

        res2 = await session.call_tool("add_to_cart", {"dish_id": "D0002", "quantity": 1})
        assert res2.is_error is False
        assert parse_tool_json(res2)["item_count"] == 4

        # 2. Remove D0001 explicitly via action='remove'
        res_rem = await session.call_tool(
            "add_to_cart",
            {"dish_id": "D0001", "action": "remove"},
        )
        assert res_rem.is_error is False
        cart_rem = parse_tool_json(res_rem)
        assert cart_rem["item_count"] == 1
        assert [i["dish_id"] for i in cart_rem["items"]] == ["D0002"]

        # 3. Remove D0002 via quantity=0
        res_zero = await session.call_tool(
            "add_to_cart",
            {"dish_id": "D0002", "quantity": 0},
        )
        assert res_zero.is_error is False
        cart_zero = parse_tool_json(res_zero)
        assert cart_zero["item_count"] == 0
        assert cart_zero["items"] == []
        assert cart_zero["restaurant"] is None

        # 4. Re-add D0001, preview, clear cart via action='clear', ensure preview invalidated
        await session.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1})
        prev_res = await session.call_tool("preview_order", {})
        assert prev_res.is_error is False
        conf_id = parse_tool_json(prev_res)["confirmation_id"]

        res_clr = await session.call_tool("add_to_cart", {"action": "clear"})
        assert res_clr.is_error is False
        cart_clr = parse_tool_json(res_clr)
        assert cart_clr["item_count"] == 0
        assert cart_clr["items"] == []

        stale_place = await session.call_tool("place_order", {"confirmation_id": conf_id})
        assert stale_place.is_error is True

        # 5. get_menu jain_only + min_spice filters strictly even for a veg user
        jain_rests = parse_tool_json(
            await session.call_tool("search_restaurants", {"jain_only": True, "limit": 5})
        )["restaurants"]
        assert len(jain_rests) > 0
        filtered_menu = parse_tool_json(
            await session.call_tool(
                "get_menu",
                {
                    "restaurant_id": jain_rests[0]["id"],
                    "jain_only": True,
                    "min_spice": 3,
                },
            )
        )
        for dish in filtered_menu["dishes"]:
            assert dish["jain_friendly"] is True
            assert dish["spice_level"] >= 3
