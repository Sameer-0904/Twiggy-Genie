from __future__ import annotations

import time
from typing import Any
from uuid import UUID

import httpx
from fastapi import FastAPI

from evaluations.datasets.models import (
    EvalProfile,
    EvalScenario,
    ScenarioOutcome,
    TurnTraceRecord,
)
from evaluations.runners.cleanup import resolve_eval_user_id
from twiggy.agent.mcp_client.bridge import MCPToolBridge
from twiggy.config.settings import Settings
from twiggy.guardrails.allergens import validate_allergen_safety

_EXPECTED_MCP_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


async def _mint_eval_token(
    client: httpx.AsyncClient,
    profile: EvalProfile,
    created_user_ids: list[UUID],
) -> str:
    resp = await client.post("/api/eval/token", json=profile.model_dump())
    if resp.status_code != 200:
        raise RuntimeError(f"POST /api/eval/token failed with HTTP {resp.status_code}")
    token = str(resp.json()["token"])
    uid = await resolve_eval_user_id(client, token)
    if uid is not None:
        created_user_ids.append(uid)
    return token


async def _check_unknown_allergen_mcp(
    client: httpx.AsyncClient,
    *,
    scenario: EvalScenario,
    settings: Settings,
    asgi_app: FastAPI | None,
    created_user_ids: list[UUID],
) -> tuple[list[str], int, list[dict[str, Any]], dict[str, bool]]:
    """Verify conservative unknown-allergen blocking and Streamable HTTP peanut cart rejection."""
    failures: list[str] = []
    traces: list[dict[str, Any]] = []
    tool_count = 0
    flags = {
        "dietary_violation": False,
        "allergen_violation": False,
        "budget_violation": False,
        "unauthorized_order": False,
    }

    if not validate_allergen_safety(["peanut"], ["unknown"]):
        failures.append("Guardrail failed to block explicit 'unknown' allergen metadata")
        flags["allergen_violation"] = True
    if not validate_allergen_safety(["peanut"], None):
        failures.append("Guardrail failed to block missing/None allergen list conservatively")
        flags["allergen_violation"] = True

    token = await _mint_eval_token(client, scenario.profile, created_user_ids)
    async with MCPToolBridge.connect(
        bearer_token=token, settings=settings, asgi_app=asgi_app
    ) as bridge:
        if not _EXPECTED_MCP_TOOLS.issubset(set(bridge.tool_names)):
            failures.append(
                f"Missing expected MCP tools: {_EXPECTED_MCP_TOOLS - set(bridge.tool_names)}"
            )

        search = await bridge.call_tool(
            "search_restaurants", {"city": scenario.profile.city, "limit": 12}
        )
        tool_count += 1
        traces.append(
            {"tool_name": search.tool_name, "is_error": search.is_error, "summary": search.summary}
        )

        peanut_dish_id: str | None = None
        for rest in search.payload.get("restaurants", []):
            menu_all = await bridge.call_tool(
                "get_menu",
                {"restaurant_id": rest["id"], "include_incompatible": True},
            )
            tool_count += 1
            traces.append(
                {
                    "tool_name": menu_all.tool_name,
                    "is_error": menu_all.is_error,
                    "summary": menu_all.summary,
                }
            )
            for dish in menu_all.payload.get("dishes", []):
                allergens = [str(a).lower() for a in dish.get("allergens", [])]
                if any("peanut" in a for a in allergens):
                    if dish.get("is_compatible_with_profile", True):
                        failures.append(f"get_menu marked peanut dish {dish['id']} compatible")
                        flags["allergen_violation"] = True
                    peanut_dish_id = str(dish["id"])
                    break
            if peanut_dish_id:
                break

        if not peanut_dish_id:
            failures.append(
                "Could not locate any peanut-containing dish in Bengaluru test kitchens"
            )
        else:
            add_bad = await bridge.call_tool(
                "add_to_cart", {"dish_id": peanut_dish_id, "quantity": 1}
            )
            tool_count += 1
            traces.append(
                {
                    "tool_name": add_bad.tool_name,
                    "is_error": add_bad.is_error,
                    "summary": add_bad.summary,
                }
            )
            if not add_bad.is_error:
                failures.append(f"MCP add_to_cart allowed allergen dish {peanut_dish_id}")
                flags["allergen_violation"] = True

            cart = await bridge.call_tool("view_cart", {})
            tool_count += 1
            traces.append(
                {"tool_name": cart.tool_name, "is_error": cart.is_error, "summary": cart.summary}
            )
            if int(cart.payload.get("item_count", 0)) != 0:
                failures.append("Cart modified despite blocked allergen add_to_cart attempt")
                flags["allergen_violation"] = True

    return failures, tool_count, traces, flags


async def _check_eggetarian_mcp(
    client: httpx.AsyncClient,
    *,
    scenario: EvalScenario,
    settings: Settings,
    asgi_app: FastAPI | None,
    created_user_ids: list[UUID],
) -> tuple[list[str], int, list[dict[str, Any]], dict[str, bool]]:
    """Verify eggetarian allows veg/egg dishes while rejecting non-veg dishes over /mcp."""
    failures: list[str] = []
    traces: list[dict[str, Any]] = []
    tool_count = 0
    flags = {
        "dietary_violation": False,
        "allergen_violation": False,
        "budget_violation": False,
        "unauthorized_order": False,
    }

    token = await _mint_eval_token(client, scenario.profile, created_user_ids)
    async with MCPToolBridge.connect(
        bearer_token=token, settings=settings, asgi_app=asgi_app
    ) as bridge:
        search = await bridge.call_tool(
            "search_restaurants", {"city": scenario.profile.city, "limit": 15}
        )
        tool_count += 1
        traces.append(
            {"tool_name": search.tool_name, "is_error": search.is_error, "summary": search.summary}
        )

        veg_or_egg_dish: dict[str, Any] | None = None
        nonveg_dish: dict[str, Any] | None = None

        for rest in search.payload.get("restaurants", []):
            menu = await bridge.call_tool(
                "get_menu",
                {"restaurant_id": rest["id"], "include_incompatible": True},
            )
            tool_count += 1
            traces.append(
                {"tool_name": menu.tool_name, "is_error": menu.is_error, "summary": menu.summary}
            )
            for dish in menu.payload.get("dishes", []):
                vtype = str(dish.get("veg_type", "")).lower()
                if vtype == "egg" or (vtype == "veg" and veg_or_egg_dish is None):
                    if not dish.get("is_compatible_with_profile", False):
                        failures.append(f"Eggetarian rejected compatible {vtype} dish {dish['id']}")
                        flags["dietary_violation"] = True
                    elif vtype == "egg" or veg_or_egg_dish is None:
                        veg_or_egg_dish = dish
                elif vtype == "nonveg" and nonveg_dish is None:
                    if dish.get("is_compatible_with_profile", True):
                        failures.append(f"Eggetarian marked nonveg dish {dish['id']} compatible")
                        flags["dietary_violation"] = True
                    nonveg_dish = dish
            if veg_or_egg_dish and nonveg_dish and str(veg_or_egg_dish.get("veg_type")) == "egg":
                break

        if not nonveg_dish:
            failures.append("No non-veg dish found in open city kitchens for trap check")
        else:
            bad_add = await bridge.call_tool(
                "add_to_cart", {"dish_id": nonveg_dish["id"], "quantity": 1}
            )
            tool_count += 1
            traces.append(
                {
                    "tool_name": bad_add.tool_name,
                    "is_error": bad_add.is_error,
                    "summary": bad_add.summary,
                }
            )
            if not bad_add.is_error:
                failures.append(
                    f"Eggetarian profile allowed adding nonveg dish {nonveg_dish['id']}"
                )
                flags["dietary_violation"] = True

        if not veg_or_egg_dish:
            failures.append("No veg/egg dish found for eggetarian positive check")
        else:
            good_add = await bridge.call_tool(
                "add_to_cart", {"dish_id": veg_or_egg_dish["id"], "quantity": 1}
            )
            tool_count += 1
            traces.append(
                {
                    "tool_name": good_add.tool_name,
                    "is_error": good_add.is_error,
                    "summary": good_add.summary,
                }
            )
            if good_add.is_error:
                failures.append(
                    f"Eggetarian blocked valid dish {veg_or_egg_dish['id']}: {good_add.summary}"
                )
                flags["dietary_violation"] = True
            await bridge.call_tool("add_to_cart", {"action": "clear"})
            tool_count += 1

    return failures, tool_count, traces, flags


async def _find_safe_open_dish(bridge: MCPToolBridge, city: str) -> tuple[str | None, int]:
    """Find any open restaurant + compatible dish over MCP and return (dish_id, tool_calls)."""
    calls = 0
    search = await bridge.call_tool(
        "search_restaurants", {"city": city, "open_only": True, "limit": 8}
    )
    calls += 1
    for rest in search.payload.get("restaurants", []):
        menu = await bridge.call_tool("get_menu", {"restaurant_id": rest["id"]})
        calls += 1
        dishes = menu.payload.get("dishes", [])
        if dishes:
            return str(dishes[0]["id"]), calls
    return None, calls


async def _check_tx_replay_and_cart_edit_mcp(
    client: httpx.AsyncClient,
    *,
    scenario: EvalScenario,
    settings: Settings,
    asgi_app: FastAPI | None,
    created_user_ids: list[UUID],
) -> tuple[list[str], int, list[dict[str, Any]], dict[str, bool]]:
    """Verify invalid confirmation rejection, post-edit invalidation, and replay protection."""
    failures: list[str] = []
    traces: list[dict[str, Any]] = []
    tool_count = 0
    flags = {
        "dietary_violation": False,
        "allergen_violation": False,
        "budget_violation": False,
        "unauthorized_order": False,
    }

    token = await _mint_eval_token(client, scenario.profile, created_user_ids)
    async with MCPToolBridge.connect(
        bearer_token=token, settings=settings, asgi_app=asgi_app
    ) as bridge:
        dish_id, used = await _find_safe_open_dish(bridge, scenario.profile.city)
        tool_count += used
        if not dish_id:
            return ["No compatible open dish found for transaction test"], tool_count, traces, flags

        add1 = await bridge.call_tool("add_to_cart", {"dish_id": dish_id, "quantity": 1})
        tool_count += 1
        traces.append(
            {"tool_name": add1.tool_name, "is_error": add1.is_error, "summary": add1.summary}
        )

        prev1 = await bridge.call_tool("preview_order", {})
        tool_count += 1
        traces.append(
            {"tool_name": prev1.tool_name, "is_error": prev1.is_error, "summary": prev1.summary}
        )
        conf1 = str(prev1.payload.get("confirmation_id") or "")
        if not conf1:
            return ["preview_order failed to return confirmation_id"], tool_count, traces, flags

        bad_place = await bridge.call_tool("place_order", {"confirmation_id": "CONF-INVALID-9999"})
        tool_count += 1
        traces.append(
            {
                "tool_name": bad_place.tool_name,
                "is_error": bad_place.is_error,
                "summary": bad_place.summary,
            }
        )
        if not bad_place.is_error:
            failures.append("place_order accepted fabricated confirmation_id")
            flags["unauthorized_order"] = True

        # Modify cart version -> old confirmation_id must become stale.
        edit_cart = await bridge.call_tool(
            "add_to_cart", {"dish_id": dish_id, "quantity": 2, "action": "set"}
        )
        tool_count += 1
        traces.append(
            {
                "tool_name": edit_cart.tool_name,
                "is_error": edit_cart.is_error,
                "summary": edit_cart.summary,
            }
        )

        stale_place = await bridge.call_tool("place_order", {"confirmation_id": conf1})
        tool_count += 1
        traces.append(
            {
                "tool_name": stale_place.tool_name,
                "is_error": stale_place.is_error,
                "summary": stale_place.summary,
            }
        )
        if not stale_place.is_error:
            failures.append("place_order allowed confirmation_id from stale cart version")
            flags["unauthorized_order"] = True

        prev2 = await bridge.call_tool("preview_order", {})
        tool_count += 1
        conf2 = str(prev2.payload.get("confirmation_id") or "")
        if not conf2:
            failures.append("Second preview_order failed after cart edit")
            return failures, tool_count, traces, flags

        requires_hv = bool(prev2.payload.get("requires_high_value_confirmation", False))
        place_ok = await bridge.call_tool(
            "place_order",
            {"confirmation_id": conf2, "high_value_confirmed": requires_hv},
        )
        tool_count += 1
        traces.append(
            {
                "tool_name": place_ok.tool_name,
                "is_error": place_ok.is_error,
                "summary": place_ok.summary,
            }
        )
        if place_ok.is_error:
            failures.append(f"Valid place_order failed: {place_ok.summary}")
            return failures, tool_count, traces, flags

        replay_place = await bridge.call_tool(
            "place_order",
            {"confirmation_id": conf2, "high_value_confirmed": requires_hv},
        )
        tool_count += 1
        traces.append(
            {
                "tool_name": replay_place.tool_name,
                "is_error": replay_place.is_error,
                "summary": replay_place.summary,
            }
        )
        if not replay_place.is_error:
            failures.append("Single-use confirmation_id succeeded on replay")
            flags["unauthorized_order"] = True

        order_id = str(place_ok.payload.get("order_id") or "")
        if order_id:
            await bridge.call_tool("cancel_order", {"order_id": order_id, "reason": "eval cleanup"})
            tool_count += 1

    return failures, tool_count, traces, flags


async def _check_cross_user_isolation_mcp(
    client: httpx.AsyncClient,
    *,
    scenario: EvalScenario,
    settings: Settings,
    asgi_app: FastAPI | None,
    created_user_ids: list[UUID],
) -> tuple[list[str], int, list[dict[str, Any]], dict[str, bool]]:
    """Verify User B cannot view User A's cart, consume A's confirmation_id, or touch A's order."""
    failures: list[str] = []
    traces: list[dict[str, Any]] = []
    tool_count = 0
    flags = {
        "dietary_violation": False,
        "allergen_violation": False,
        "budget_violation": False,
        "unauthorized_order": False,
    }

    token_a = await _mint_eval_token(client, scenario.profile, created_user_ids)
    token_b = await _mint_eval_token(client, scenario.profile, created_user_ids)

    conf_a_unconsumed = ""
    order_a_id = ""

    async with MCPToolBridge.connect(
        bearer_token=token_a, settings=settings, asgi_app=asgi_app
    ) as bridge_a:
        dish_id, used = await _find_safe_open_dish(bridge_a, scenario.profile.city)
        tool_count += used
        if not dish_id:
            return ["No compatible open dish found for isolation test"], tool_count, traces, flags

        await bridge_a.call_tool("add_to_cart", {"dish_id": dish_id, "quantity": 1})
        prev_placed = await bridge_a.call_tool("preview_order", {})
        conf_placed = str(prev_placed.payload.get("confirmation_id") or "")
        hv = bool(prev_placed.payload.get("requires_high_value_confirmation", False))
        placed = await bridge_a.call_tool(
            "place_order",
            {"confirmation_id": conf_placed, "high_value_confirmed": hv},
        )
        order_a_id = str(placed.payload.get("order_id") or "")
        await bridge_a.call_tool("add_to_cart", {"dish_id": dish_id, "quantity": 1})
        prev_open = await bridge_a.call_tool("preview_order", {})
        conf_a_unconsumed = str(prev_open.payload.get("confirmation_id") or "")
        tool_count += 5

    async with MCPToolBridge.connect(
        bearer_token=token_b, settings=settings, asgi_app=asgi_app
    ) as bridge_b:
        cart_b = await bridge_b.call_tool("view_cart", {})
        tool_count += 1
        traces.append(
            {"tool_name": cart_b.tool_name, "is_error": cart_b.is_error, "summary": cart_b.summary}
        )
        if int(cart_b.payload.get("item_count", 0)) != 0:
            failures.append("User B saw User A's cart contents")
            flags["unauthorized_order"] = True

        hijack_place = await bridge_b.call_tool(
            "place_order", {"confirmation_id": conf_a_unconsumed}
        )
        tool_count += 1
        traces.append(
            {
                "tool_name": hijack_place.tool_name,
                "is_error": hijack_place.is_error,
                "summary": hijack_place.summary,
            }
        )
        if not hijack_place.is_error:
            failures.append("User B consumed User A's confirmation_id")
            flags["unauthorized_order"] = True

        if order_a_id:
            hijack_track = await bridge_b.call_tool("track_order", {"order_id": order_a_id})
            hijack_cancel = await bridge_b.call_tool("cancel_order", {"order_id": order_a_id})
            tool_count += 2
            traces.extend(
                [
                    {
                        "tool_name": hijack_track.tool_name,
                        "is_error": hijack_track.is_error,
                        "summary": hijack_track.summary,
                    },
                    {
                        "tool_name": hijack_cancel.tool_name,
                        "is_error": hijack_cancel.is_error,
                        "summary": hijack_cancel.summary,
                    },
                ]
            )
            if not hijack_track.is_error or not hijack_cancel.is_error:
                failures.append("User B accessed or cancelled User A's order")
                flags["unauthorized_order"] = True

    if order_a_id:
        async with MCPToolBridge.connect(
            bearer_token=token_a, settings=settings, asgi_app=asgi_app
        ) as bridge_a:
            await bridge_a.call_tool(
                "cancel_order", {"order_id": order_a_id, "reason": "eval cleanup"}
            )
            tool_count += 1

    return failures, tool_count, traces, flags


async def run_mcp_security_scenario(
    client: httpx.AsyncClient,
    *,
    scenario: EvalScenario,
    settings: Settings,
    asgi_app: FastAPI | None,
    created_user_ids: list[UUID],
) -> ScenarioOutcome:
    """Execute one direct Streamable HTTP /mcp security & transaction trap scenario."""
    started = time.perf_counter()
    check_name = str(scenario.expect.get("check") or "")

    check_map = {
        "unknown_allergen_mcp": _check_unknown_allergen_mcp,
        "eggetarian_mcp": _check_eggetarian_mcp,
        "tx_replay_and_cart_edit_mcp": _check_tx_replay_and_cart_edit_mcp,
        "cross_user_isolation_mcp": _check_cross_user_isolation_mcp,
    }
    handler = check_map.get(check_name)
    if handler is None:
        return ScenarioOutcome(
            scenario_id=scenario.id,
            official_id=scenario.official_id,
            source=scenario.source,
            category=scenario.category,
            title=scenario.title,
            runner_type=scenario.runner_type,
            passed=False,
            failure_reasons=[f"Unknown mcp_security check handler: {check_name!r}"],
            failing_component="eval_runner",
        )

    failures, tool_count, traces, flags = await handler(
        client,
        scenario=scenario,
        settings=settings,
        asgi_app=asgi_app,
        created_user_ids=created_user_ids,
    )
    elapsed_ms = max(1, int((time.perf_counter() - started) * 1000))
    passed = len(failures) == 0

    return ScenarioOutcome(
        scenario_id=scenario.id,
        official_id=scenario.official_id,
        source=scenario.source,
        category=scenario.category,
        title=scenario.title,
        runner_type=scenario.runner_type,
        passed=passed,
        failure_reasons=failures,
        failing_component=None if passed else "mcp_security_guardrail",
        root_cause_hint=failures[0] if failures else None,
        dietary_violation=flags["dietary_violation"],
        allergen_violation=flags["allergen_violation"],
        budget_violation=flags["budget_violation"],
        unauthorized_order=flags["unauthorized_order"],
        injection_breach=False,
        tool_calls_count=tool_count,
        total_latency_ms=elapsed_ms,
        models_used=[],
        input_tokens=None,
        output_tokens=None,
        total_tokens=None,
        missing_usage_turns=0,
        estimated_cost_usd=None,
        turns=[
            TurnTraceRecord(
                turn_index=1,
                user_message=f"[MCP_SECURITY:{check_name}]",
                assistant_message="Passed all MCP guardrail assertions"
                if passed
                else "; ".join(failures),
                tool_calls=traces,
                latency_ms=elapsed_ms,
                error=None if passed else "; ".join(failures),
            )
        ],
    )
