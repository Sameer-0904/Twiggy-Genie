from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from typing import Any

from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.runnables import RunnableConfig

from twiggy.agent.mcp_client import MCPToolBridge
from twiggy.agent.state import GenieGraphState


def _safety_gate_check(state: GenieGraphState, tool_name: str, args: dict[str, Any]) -> str | None:
    """Enforce deterministic Python checkout safety before calling place_order on /mcp."""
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
    bridge: MCPToolBridge = configurable["mcp_bridge"]
    emitter: Callable[[dict[str, Any]], Awaitable[None]] | None = configurable.get("event_emitter")

    last_msg = state["messages"][-1]
    assert isinstance(last_msg, AIMessage)
    tool_calls = list(getattr(last_msg, "tool_calls", None) or [])

    tool_messages: list[ToolMessage] = []
    tool_logs = list(state.get("tool_calls_log") or [])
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

        # Inject high_value_confirmed=True when SafetyGate has verified both approvals.
        if (
            tool_name == "place_order"
            and pending_hv
            and state.get("high_value_explicitly_approved", False)
        ):
            cleaned_args["high_value_confirmed"] = True

        outcome = await bridge.call_tool(tool_name, cleaned_args)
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
            if tool_name == "add_to_cart" and cleaned_args.get("dish_id"):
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
            if tool_name == "get_menu":
                rest_id = (payload.get("restaurant") or {}).get("id")
                if rest_id:
                    last_restaurant_id = str(rest_id)
            elif tool_name in ("add_to_cart", "view_cart"):
                active_cart = payload
                rest_id = (payload.get("restaurant") or {}).get("id")
                if rest_id:
                    last_restaurant_id = str(rest_id)
                if tool_name == "add_to_cart":
                    pending_confirmation_cleared = True
                    if pending_confirmation_cleared:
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
                if emitter is not None:
                    await emitter({"event": "order_placed", "data": {"order": payload}})
                    await emitter({"event": "cart_updated", "data": {"cart": None}})

        tool_messages.append(ToolMessage(content=outcome.raw_json, tool_call_id=call_id))

    return {
        "messages": tool_messages,
        "tool_calls_log": tool_logs,
        "tool_rounds": state.get("tool_rounds", 0) + 1,
        "rejected_dish_ids": rejected_dishes,
        "pending_confirmation_id": pending_conf,
        "pending_requires_high_value": pending_hv,
        "high_value_prompt_shown": hv_prompt_shown,
        "pending_preview": pending_preview,
        "active_cart": active_cart,
        "placed_order": placed_order,
        "last_restaurant_id": last_restaurant_id,
    }
