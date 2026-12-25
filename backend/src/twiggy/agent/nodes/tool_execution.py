from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from typing import Any

import httpx
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.runnables import RunnableConfig

from twiggy.agent.mcp_client import MCPToolBridge, MCPToolCallOutcome
from twiggy.agent.state import GenieGraphState
from twiggy.guardrails.allergens import validate_allergen_safety
from twiggy.guardrails.prompt_injection import sanitize_catalog_text


def _safety_gate_check(state: GenieGraphState, tool_name: str, args: dict[str, Any]) -> str | None:
    """Enforce deterministic Python checkout & turn-allergen safety before calling /mcp."""
    if tool_name == "add_to_cart" and str(args.get("action") or "add") in ("add", "set"):
        constraints = state.get("extracted_constraints") or {}
        turn_allergens = [
            str(a) for a in (constraints.get("excluded_allergens") or []) if str(a).strip()
        ]
        dish_id = str(args.get("dish_id") or "").strip().upper()
        if turn_allergens and dish_id:
            for cached in state.get("recent_catalog_dishes") or []:
                if str(cached.get("id") or "").upper() == dish_id:
                    reasons = validate_allergen_safety(turn_allergens, cached.get("allergens"))
                    if reasons:
                        return json.dumps(
                            {
                                "ok": False,
                                "error": {
                                    "code": "ALLERGEN_VIOLATION",
                                    "message": f"Blocked by SafetyGate: {reasons[0]}",
                                },
                            }
                        )
        return None

    if tool_name != "place_order":
        return None

    pending_conf = state.get("pending_confirmation_id")
    if not pending_conf:
        return json.dumps(
            {
                "ok": False,
                "error": {
                    "code": "PREVIEW_REQUIRED",
                    "message": (
                        "Blocked by SafetyGate: call view_cart and preview_order, present the "
                        "complete summary to the user, and wait for explicit approval first."
                    ),
                },
            }
        )

    if not state.get("user_explicitly_approved", False):
        return json.dumps(
            {
                "ok": False,
                "error": {
                    "code": "EXPLICIT_APPROVAL_REQUIRED",
                    "message": (
                        "Blocked by SafetyGate: the user has not given unambiguous explicit "
                        "approval in this turn. Ask the user directly before calling place_order."
                    ),
                },
            }
        )

    if state.get("pending_requires_high_value", False) and not state.get(
        "high_value_explicitly_approved", False
    ):
        total = (state.get("pending_preview") or {}).get("total_amount", ">2000")
        return json.dumps(
            {
                "ok": False,
                "error": {
                    "code": "HIGH_VALUE_SECOND_CONFIRMATION_REQUIRED",
                    "message": (
                        f"Blocked by SafetyGate: order total ₹{total} exceeds ₹2,000. "
                        "Ask the user for explicit secondary confirmation before placing the order."
                    ),
                },
            }
        )

    if str(args.get("confirmation_id") or "").strip() != pending_conf:
        return json.dumps(
            {
                "ok": False,
                "error": {
                    "code": "CONFIRMATION_MISMATCH",
                    "message": (
                        f"Blocked by SafetyGate: confirmation_id must match active preview "
                        f"'{pending_conf}'."
                    ),
                },
            }
        )
    return None


async def execute_mcp_tools(
    state: GenieGraphState,
    config: RunnableConfig,
) -> dict[str, Any]:
    """Execute requested tool calls via authenticated Streamable HTTP /mcp client."""
    configurable = config.get("configurable", {})
    bridge: MCPToolBridge | None = configurable.get("mcp_bridge")
    if bridge is None:
        connector = configurable["mcp_connector"]
        bridge, _ = await connector.ensure_connected()
    emitter: Callable[[dict[str, Any]], Awaitable[None]] | None = configurable.get("event_emitter")

    last_msg = state["messages"][-1]
    assert isinstance(last_msg, AIMessage)
    tool_calls = list(getattr(last_msg, "tool_calls", None) or [])

    tool_messages: list[ToolMessage] = []
    tool_logs = list(state.get("tool_calls_log") or [])
    rec_restaurants = list(state.get("recommendations_restaurants") or [])
    rec_dishes = list(state.get("recommendations_dishes") or [])
    recent_dishes = list(state.get("recent_catalog_dishes") or [])
    rejected_dishes = list(state.get("rejected_dish_ids") or [])

    pending_conf = state.get("pending_confirmation_id")
    pending_hv = bool(state.get("pending_requires_high_value", False))
    hv_prompt_shown = bool(state.get("high_value_prompt_shown", False))
    pending_preview = state.get("pending_preview")
    active_cart = state.get("active_cart")
    placed_order = state.get("placed_order")
    last_restaurant_id = state.get("last_restaurant_id")

    for call in tool_calls:
        call_id = str(call.get("id") or call.get("name"))
        tool_name = str(call.get("name") or "")
        raw_args = dict(call.get("args") or {})
        cleaned_args = {k: v for k, v in raw_args.items() if v is not None}

        # Deterministically enforce extracted turn dietary, allergen, spice, and budget constraints.
        constraints = state.get("extracted_constraints") or {}
        turn_allergens = [
            str(a) for a in (constraints.get("excluded_allergens") or []) if str(a).strip()
        ]
        if tool_name == "search_restaurants":
            if constraints.get("jain_only") and "jain_only" not in cleaned_args:
                cleaned_args["jain_only"] = True
            if constraints.get("veg_only") and "veg_only" not in cleaned_args:
                cleaned_args["veg_only"] = True
            if (
                constraints.get("max_total") is not None
                and "max_dish_price" not in cleaned_args
                and not cleaned_args.get("query")
            ):
                cleaned_args["max_dish_price"] = int(constraints["max_total"])
        elif tool_name == "get_menu":
            if constraints.get("jain_only") and "jain_only" not in cleaned_args:
                cleaned_args["jain_only"] = True
            if turn_allergens:
                existing_ex = [str(a) for a in (cleaned_args.get("exclude_allergens") or [])]
                cleaned_args["exclude_allergens"] = list(
                    dict.fromkeys([*existing_ex, *turn_allergens])
                )
            if (
                constraints.get("max_total") is not None
                and "max_price" not in cleaned_args
                and not cleaned_args.get("query")
            ):
                cleaned_args["max_price"] = int(constraints["max_total"])
            if (
                not cleaned_args.get("query")
                and "min_spice" not in cleaned_args
                and "max_spice" not in cleaned_args
            ):
                if constraints.get("min_spice") is not None:
                    cleaned_args["min_spice"] = int(constraints["min_spice"])
                elif constraints.get("max_spice") is not None:
                    cleaned_args["max_spice"] = int(constraints["max_spice"])
        elif tool_name == "add_to_cart" and str(cleaned_args.get("action") or "add") in (
            "add",
            "set",
        ):
            if constraints.get("jain_only") and "jain_only" not in cleaned_args:
                cleaned_args["jain_only"] = True
            if turn_allergens:
                existing_cart_ex = [str(a) for a in (cleaned_args.get("exclude_allergens") or [])]
                cleaned_args["exclude_allergens"] = list(
                    dict.fromkeys([*existing_cart_ex, *turn_allergens])
                )

        if emitter is not None:
            await emitter(
                {
                    "event": "tool_call_started",
                    "data": {
                        "tool_call_id": call_id,
                        "tool_name": tool_name,
                        "arguments": cleaned_args,
                    },
                }
            )

        # Deterministic SafetyGate pre-check before touching /mcp
        gate_block = _safety_gate_check(state, tool_name, cleaned_args)
        if gate_block is not None:
            parsed_block = json.loads(gate_block)
            err = parsed_block["error"]
            if (
                err["code"] == "HIGH_VALUE_SECOND_CONFIRMATION_REQUIRED"
                and pending_conf is not None
            ):
                hv_prompt_shown = True
            tool_logs.append(
                {
                    "tool_call_id": call_id,
                    "tool_name": tool_name,
                    "arguments": cleaned_args,
                    "status": "blocked",
                    "summary": err["message"],
                    "error_code": err["code"],
                    "duration_ms": 0,
                }
            )
            if emitter is not None:
                await emitter(
                    {
                        "event": "tool_call_failed",
                        "data": {
                            "tool_call_id": call_id,
                            "tool_name": tool_name,
                            "error_code": err["code"],
                            "message": err["message"],
                        },
                    }
                )
            tool_messages.append(ToolMessage(content=gate_block, tool_call_id=call_id))
            continue

        # Circuit breaker: stop infinite retries on identical repeated tool failures.
        args_key = json.dumps(cleaned_args, sort_keys=True, default=str)
        prior_identical_failures = sum(
            1
            for entry in tool_logs
            if entry.get("tool_name") == tool_name
            and entry.get("status") in ("failed", "blocked")
            and json.dumps(entry.get("arguments") or {}, sort_keys=True, default=str) == args_key
        )
        if prior_identical_failures >= 2:
            loop_msg = (
                f"Repeated failing call to '{tool_name}' stopped after 2 retries. "
                "Explain the issue to the user or choose a different approach."
            )
            loop_err: dict[str, Any] = {
                "ok": False,
                "error": {
                    "code": "TOOL_LOOP_BLOCKED",
                    "message": loop_msg,
                },
            }
            loop_json = json.dumps(loop_err)
            tool_logs.append(
                {
                    "tool_call_id": call_id,
                    "tool_name": tool_name,
                    "arguments": cleaned_args,
                    "status": "blocked",
                    "summary": loop_msg,
                    "error_code": "TOOL_LOOP_BLOCKED",
                    "duration_ms": 0,
                }
            )
            if emitter is not None:
                await emitter(
                    {
                        "event": "tool_call_failed",
                        "data": {
                            "tool_call_id": call_id,
                            "tool_name": tool_name,
                            "error_code": "TOOL_LOOP_BLOCKED",
                            "message": loop_msg,
                        },
                    }
                )
            tool_messages.append(ToolMessage(content=loop_json, tool_call_id=call_id))
            continue

        # Inject high_value_confirmed=True when SafetyGate has verified both approvals.
        if (
            tool_name == "place_order"
            and pending_hv
            and state.get("high_value_explicitly_approved", False)
        ):
            cleaned_args["high_value_confirmed"] = True

        try:
            outcome = await bridge.call_tool(tool_name, cleaned_args)
        except Exception as exc:
            is_timeout = isinstance(exc, TimeoutError | httpx.TimeoutException)
            err_code = "TOOL_TIMEOUT" if is_timeout else "TOOL_UNAVAILABLE"
            err_msg = (
                f"Tool '{tool_name}' timed out; please retry or try another option."
                if is_timeout
                else f"Tool '{tool_name}' failed temporarily ({type(exc).__name__})."
            )
            outcome = MCPToolCallOutcome(
                tool_name=tool_name,
                is_error=True,
                payload={"error": {"code": err_code, "message": err_msg}},
                summary=err_msg,
                error_code=err_code,
                duration_ms=0,
                raw_json=json.dumps({"ok": False, "error": {"code": err_code, "message": err_msg}}),
            )
        status = "failed" if outcome.is_error else "completed"
        tool_logs.append(
            {
                "tool_call_id": call_id,
                "tool_name": tool_name,
                "arguments": cleaned_args,
                "status": status,
                "summary": outcome.summary,
                "error_code": outcome.error_code,
                "duration_ms": outcome.duration_ms,
            }
        )

        if outcome.is_error:
            if (
                tool_name == "add_to_cart"
                and cleaned_args.get("dish_id")
                and str(cleaned_args.get("action") or "add") == "add"
            ):
                dish_id = str(cleaned_args["dish_id"])
                if dish_id not in rejected_dishes:
                    rejected_dishes.append(dish_id)
            if emitter is not None:
                await emitter(
                    {
                        "event": "tool_call_failed",
                        "data": {
                            "tool_call_id": call_id,
                            "tool_name": tool_name,
                            "error_code": outcome.error_code or "TOOL_ERROR",
                            "message": outcome.summary,
                        },
                    }
                )
        else:
            if emitter is not None:
                await emitter(
                    {
                        "event": "tool_call_completed",
                        "data": {
                            "tool_call_id": call_id,
                            "tool_name": tool_name,
                            "summary": outcome.summary,
                            "duration_ms": outcome.duration_ms,
                        },
                    }
                )
            payload = outcome.payload
            if tool_name == "search_restaurants":
                batch_rests = [
                    dict(r) for r in (payload.get("restaurants") or []) if isinstance(r, dict)
                ][:6]
                seen_r = {str(r.get("id")) for r in rec_restaurants}
                for rest_item in batch_rests:
                    if str(rest_item.get("id")) not in seen_r:
                        rec_restaurants.append(rest_item)
                        seen_r.add(str(rest_item.get("id")))
                if emitter is not None and batch_rests:
                    await emitter(
                        {
                            "event": "catalog_results",
                            "data": {
                                "source_tool": "search_restaurants",
                                "restaurants": batch_rests,
                                "dishes": [],
                            },
                        }
                    )
            elif tool_name == "get_menu":
                rest_obj = payload.get("restaurant") or {}
                rest_id = rest_obj.get("id")
                rest_name = sanitize_catalog_text(
                    str(rest_obj.get("name") or ""),
                    entity_id=str(rest_id or ""),
                ).safe_text
                rest_cuisine = str(rest_obj.get("cuisine") or "")
                if rest_id:
                    last_restaurant_id = str(rest_id)
                require_jain = bool(constraints.get("jain_only") or cleaned_args.get("jain_only"))
                req_min_spice = cleaned_args.get("min_spice")
                req_max_spice = cleaned_args.get("max_spice")
                req_max_price = cleaned_args.get("max_price")
                safe_dishes: list[dict[str, Any]] = []
                compact_menu: list[dict[str, Any]] = []
                for raw_d in payload.get("dishes") or []:
                    if not isinstance(raw_d, dict):
                        continue
                    if not raw_d.get("is_compatible_with_profile", True):
                        continue
                    if require_jain and not bool(raw_d.get("jain_friendly", False)):
                        continue
                    if turn_allergens and validate_allergen_safety(
                        turn_allergens,
                        raw_d.get("allergens"),
                    ):
                        continue
                    if req_max_price is not None and int(raw_d.get("price") or 0) > int(
                        req_max_price
                    ):
                        continue
                    spice_val = int(raw_d.get("spice_level") or 0)
                    if req_min_spice is not None and spice_val < int(req_min_spice):
                        continue
                    if req_max_spice is not None and spice_val > int(req_max_spice):
                        continue
                    safe_name = sanitize_catalog_text(
                        str(raw_d.get("name") or ""),
                        entity_id=str(raw_d.get("id") or ""),
                    ).safe_text
                    enriched = dict(raw_d)
                    if safe_name:
                        enriched["name"] = safe_name
                    if rest_name:
                        enriched["restaurant_name"] = rest_name
                    if rest_cuisine:
                        enriched["cuisine"] = rest_cuisine
                    if len(safe_dishes) < 8:
                        safe_dishes.append(enriched)
                    if len(compact_menu) < 25:
                        compact_menu.append(
                            {
                                "id": raw_d.get("id"),
                                "name": safe_name or raw_d.get("name"),
                                "price": raw_d.get("price"),
                                "spice_level": raw_d.get("spice_level"),
                                "jain_friendly": bool(raw_d.get("jain_friendly", False)),
                                "allergens": list(raw_d.get("allergens") or []),
                                "restaurant_id": str(rest_id or ""),
                                "restaurant_name": rest_name,
                            }
                        )
                    if len(safe_dishes) >= 8 and len(compact_menu) >= 25:
                        break
                seen_recent = {str(d.get("id")) for d in compact_menu}
                recent_dishes = [
                    *compact_menu,
                    *(d for d in recent_dishes if str(d.get("id")) not in seen_recent),
                ][:25]
                seen_d = {str(d.get("id")) for d in rec_dishes}
                for d_item in safe_dishes:
                    if str(d_item.get("id")) not in seen_d:
                        rec_dishes.append(d_item)
                        seen_d.add(str(d_item.get("id")))
                if emitter is not None and safe_dishes:
                    await emitter(
                        {
                            "event": "catalog_results",
                            "data": {
                                "source_tool": "get_menu",
                                "restaurants": [dict(rest_obj)] if rest_obj else [],
                                "dishes": safe_dishes,
                            },
                        }
                    )
            elif tool_name in ("add_to_cart", "view_cart"):
                active_cart = payload
                rest_id = (payload.get("restaurant") or {}).get("id")
                has_items_now = bool(payload.get("items"))
                if rest_id and has_items_now:
                    last_restaurant_id = str(rest_id)
                elif not has_items_now and str(cleaned_args.get("action") or "") == "clear":
                    last_restaurant_id = None
                if tool_name == "add_to_cart":
                    pending_conf = None
                    pending_hv = False
                    hv_prompt_shown = False
                    pending_preview = None
                if emitter is not None:
                    await emitter({"event": "cart_updated", "data": {"cart": payload}})
            elif tool_name == "preview_order":
                pending_preview = payload
                pending_conf = str(payload.get("confirmation_id") or "")
                pending_hv = bool(payload.get("requires_high_value_confirmation", False))
                hv_prompt_shown = False
                if emitter is not None:
                    await emitter(
                        {
                            "event": "confirmation_required",
                            "data": {
                                "preview": payload,
                                "requires_high_value_confirmation": pending_hv,
                            },
                        }
                    )
            elif tool_name == "place_order":
                placed_order = payload
                pending_conf = None
                pending_hv = False
                hv_prompt_shown = False
                pending_preview = None
                active_cart = None
                last_restaurant_id = None
                if emitter is not None:
                    await emitter({"event": "order_placed", "data": {"order": payload}})
                    await emitter({"event": "cart_updated", "data": {"cart": None}})

        tool_messages.append(ToolMessage(content=outcome.raw_json, tool_call_id=call_id))

    step_mcp_ms = sum(int(entry.get("duration_ms") or 0) for entry in tool_logs)
    return {
        "messages": tool_messages,
        "tool_calls_log": tool_logs,
        "mcp_ms": step_mcp_ms,
        "recommendations_restaurants": rec_restaurants[:6],
        "recommendations_dishes": rec_dishes[:12],
        "tool_rounds": state.get("tool_rounds", 0) + 1,
        "rejected_dish_ids": rejected_dishes,
        "pending_confirmation_id": pending_conf,
        "pending_requires_high_value": pending_hv,
        "high_value_prompt_shown": hv_prompt_shown,
        "pending_preview": pending_preview,
        "active_cart": active_cart,
        "placed_order": placed_order,
        "last_restaurant_id": last_restaurant_id,
        "recent_catalog_dishes": recent_dishes,
    }
