from __future__ import annotations

import json
import re
import uuid
from collections.abc import AsyncIterator, Callable, Sequence
from typing import Any

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_core.tools import BaseTool
from pydantic import PrivateAttr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tests.mcp.test_mcp_streamable_http import issue_eval_token
from twiggy.api.dependencies import get_llm_router
from twiggy.config.settings import Settings
from twiggy.domain.enums.food import VegType
from twiggy.infrastructure.database.models import DishModel, OrderModel
from twiggy.infrastructure.llm import GeminiModelRouter

ScriptedResponder = Callable[[list[BaseMessage], int], AIMessage]


class ScriptedGeminiChatModel(BaseChatModel):
    """Deterministic async ChatModel driving real LangGraph & /mcp without live Gemini quota."""

    model_name: str = "gemini-3.1-flash-lite"
    _responder: ScriptedResponder = PrivateAttr()
    _calls: int = PrivateAttr(default=0)

    def __init__(self, responder: ScriptedResponder, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._responder = responder
        self._calls = 0

    @property
    def _llm_type(self) -> str:
        return "scripted-gemini"

    def bind_tools(
        self,
        tools: Sequence[dict[str, Any] | type | Callable[..., Any] | BaseTool],
        *,
        tool_choice: str | None = None,
        **kwargs: Any,
    ) -> ScriptedGeminiChatModel:
        _ = (tools, tool_choice, kwargs)
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        _ = (stop, run_manager, kwargs)
        self._calls += 1
        msg = self._responder(messages, self._calls)
        return ChatResult(generations=[ChatGeneration(message=msg)])

    async def _agenerate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        return self._generate(messages, stop=stop, run_manager=run_manager, **kwargs)


def _install_scripted_router(
    target_app: FastAPI,
    settings: Settings,
    responder: ScriptedResponder,
) -> None:
    model = ScriptedGeminiChatModel(responder)
    target_app.dependency_overrides[get_llm_router] = lambda: GeminiModelRouter(
        settings, override_model=model
    )


def _tool_payload_by_index(messages: list[BaseMessage]) -> list[dict[str, Any]]:
    payloads: list[dict[str, Any]] = []
    for msg in messages:
        if isinstance(msg, ToolMessage):
            try:
                parsed = json.loads(str(msg.content))
                if isinstance(parsed, dict):
                    payloads.append(parsed)
            except json.JSONDecodeError:
                pass
    return payloads


def _find_id_in_messages(messages: list[BaseMessage], prefix: str) -> str:
    pattern = re.compile(rf"({re.escape(prefix)}[A-Za-z0-9-]+)")
    for msg in reversed(messages):
        match = pattern.search(str(msg.content))
        if match:
            return match.group(1)
    raise AssertionError(f"Could not find {prefix}* identifier in conversation messages")


def _ai_tool(
    call_id: str,
    name: str,
    args: dict[str, Any],
    *,
    inp: int = 120,
    out: int = 24,
) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[{"id": call_id, "name": name, "args": args, "type": "tool_call"}],
        usage_metadata={"input_tokens": inp, "output_tokens": out, "total_tokens": inp + out},
    )


def _ai_text(text: str, *, inp: int = 150, out: int = 40) -> AIMessage:
    return AIMessage(
        content=text,
        usage_metadata={"input_tokens": inp, "output_tokens": out, "total_tokens": inp + out},
    )


def _parse_sse_frames(body: str) -> list[tuple[str, dict[str, Any]]]:
    frames: list[tuple[str, dict[str, Any]]] = []
    for raw_block in body.strip().split("\n\n"):
        if not raw_block.strip():
            continue
        evt_name = "message"
        data_lines: list[str] = []
        for line in raw_block.splitlines():
            if line.startswith("event:"):
                evt_name = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                data_lines.append(line.split(":", 1)[1].strip())
        if data_lines:
            frames.append((evt_name, json.loads("".join(data_lines))))
    return frames


async def _find_safe_veg_r001_dishes(session: AsyncSession) -> list[DishModel]:
    rows = (
        await session.execute(
            select(DishModel)
            .where(DishModel.restaurant_id == "R001", DishModel.veg_type == VegType.VEG)
            .order_by(DishModel.spice_level.desc(), DishModel.price.asc())
        )
    ).scalars().all()
    return [d for d in rows if "peanut" not in (d.allergens or [])]


async def test_genie_discovery_preview_and_explicit_confirm_order(
    mcp_app: FastAPI,
    seeded_session: AsyncSession,
    test_settings: Settings,
) -> None:
    """Genie executes MCP tools end-to-end, previews cart, waits for 'yes', and places order."""
    safe_dishes = await _find_safe_veg_r001_dishes(seeded_session)
    chosen_dish = next(d for d in safe_dishes if d.price <= 280)

    def _responder(messages: list[BaseMessage], step: int) -> AIMessage:
        payloads = _tool_payload_by_index(messages)
        if step == 1:
            return _ai_tool(
                "c1",
                "search_restaurants",
                {"city": "Bengaluru", "max_price_per_dish": 500, "limit": 5},
            )
        if step == 2:
            return _ai_tool("c2", "get_menu", {"restaurant_id": "R001", "max_price": 500})
        if step == 3:
            return _ai_tool("c3", "add_to_cart", {"dish_id": chosen_dish.id, "quantity": 1})
        if step == 4:
            return _ai_tool("c4", "view_cart", {})
        if step == 5:
            return _ai_tool("c5", "preview_order", {})
        if step == 6:
            preview = payloads[-1]
            return _ai_text(
                f"Order preview ready (ID {preview['confirmation_id']}): "
                f"1x {chosen_dish.name}, total ₹{preview['total_amount']}. "
                "Reply 'yes' to confirm."
            )
        if step == 7:
            conf_id = _find_id_in_messages(messages, "CNF-")
            return _ai_tool(
                "c6",
                "place_order",
                {"confirmation_id": conf_id, "idempotency_key": "genie-t1"},
            )
        order = payloads[-1]
        return _ai_text(
            f"Order {order['order_id']} placed ({order['status']}) for ₹{order['total_amount']}."
        )

    _install_scripted_router(mcp_app, test_settings, _responder)
    token = await issue_eval_token(
        mcp_app, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500
    )
    headers = {"Authorization": f"Bearer {token}"}

    async with (
        mcp_app.router.lifespan_context(mcp_app),
        AsyncClient(transport=ASGITransport(app=mcp_app), base_url="http://testserver") as client,
    ):
        r1 = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers,
            json={"message": "Order something veg under ₹500 in Bengaluru, no peanuts"},
        )
        assert r1.status_code == 200
        d1 = r1.json()
        conv_id = d1["conversation_id"]
        assert d1["confirmation_required"] is True
        assert d1["pending_confirmation_id"].startswith("CNF-")
        assert d1["order"] is None
        assert d1["usage"]["tool_calls_count"] == 5
        assert d1["usage"]["total_tokens"] > 0
        assert len(d1["recommendations"]["restaurants"]) >= 1
        assert len(d1["recommendations"]["dishes"]) >= 1
        assert d1["conversation_title"] != "New Order Chat"
        assert len(d1["conversation_title"].split()) <= 5
        assert d1["conversation_title"] not in d1["message"]

        # No order must exist yet before explicit user confirmation
        orders_before = (await seeded_session.execute(select(OrderModel))).scalars().all()
        assert len(orders_before) == 0

        # Turn 2: explicit approval places order via /mcp
        r2 = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers,
            json={"conversation_id": conv_id, "message": "yes, confirm"},
        )
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["order"] is not None
        assert d2["order"]["status"] == "PLACED"
        assert d2["cart"] is None
        assert d2["confirmation_required"] is False

        # Conversation history persistence checks
        convs_resp = await client.get("/api/v1/genie/conversations", headers=headers)
        assert convs_resp.status_code == 200
        assert any(c["id"] == conv_id for c in convs_resp.json())

        detail_resp = await client.get(f"/api/v1/genie/conversations/{conv_id}", headers=headers)
        assert detail_resp.status_code == 200
        msgs = detail_resp.json()["messages"]
        assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant"]
        assert len(msgs[1]["recommendations"]["dishes"]) >= 1


async def test_genie_multi_turn_make_it_two_and_swap_less_spicy(
    mcp_app: FastAPI,
    seeded_session: AsyncSession,
    test_settings: Settings,
) -> None:
    """Support multi-turn 'make it two' and 'swap for something less spicy' swaps via /mcp."""
    safe_dishes = await _find_safe_veg_r001_dishes(seeded_session)
    spicy_dish = safe_dishes[0]
    mild_dish = min(safe_dishes, key=lambda d: d.spice_level)
    assert spicy_dish.id != mild_dish.id

    def _responder(messages: list[BaseMessage], step: int) -> AIMessage:
        _ = messages
        if step == 1:
            return _ai_tool("m1", "add_to_cart", {"dish_id": spicy_dish.id, "quantity": 1})
        if step == 2:
            return _ai_text(f"Added 1x {spicy_dish.name} to your cart.")
        if step == 3:
            # Make it two (+1 to existing cart quantity -> total 2)
            return _ai_tool("m2", "add_to_cart", {"dish_id": spicy_dish.id, "quantity": 1})
        if step == 4:
            return _ai_text(f"Updated {spicy_dish.name} to quantity 2.")
        if step == 5:
            return _ai_tool("m3", "get_menu", {"restaurant_id": "R001", "max_spice": 2})
        if step == 6:
            return _ai_tool(
                "m4",
                "add_to_cart",
                {"dish_id": mild_dish.id, "quantity": 2, "replace_restaurant_cart": True},
            )
        return _ai_text(f"Swapped to 2x {mild_dish.name} (milder option).")

    _install_scripted_router(mcp_app, test_settings, _responder)
    token = await issue_eval_token(mcp_app, diet="veg", allergens=[], city="Bengaluru", budget=1500)
    headers = {"Authorization": f"Bearer {token}"}

    async with (
        mcp_app.router.lifespan_context(mcp_app),
        AsyncClient(transport=ASGITransport(app=mcp_app), base_url="http://testserver") as client,
    ):
        t1 = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers,
            json={"message": f"Add {spicy_dish.name} from R001"},
        )
        assert t1.status_code == 200
        conv_id = t1.json()["conversation_id"]
        assert t1.json()["cart"]["item_count"] == 1

        t2 = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers,
            json={"conversation_id": conv_id, "message": "make it two"},
        )
        assert t2.status_code == 200
        assert t2.json()["clarification_required"] is False
        assert t2.json()["cart"]["item_count"] == 2

        t3 = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers,
            json={
                "conversation_id": conv_id,
                "message": "swap the dish for something less spicy",
            },
        )
        assert t3.status_code == 200
        cart_after = t3.json()["cart"]
        assert len(cart_after["items"]) == 1
        assert cart_after["items"][0]["dish_id"] == mild_dish.id
        assert cart_after["items"][0]["quantity"] == 2


async def test_genie_asks_one_clarifying_question_only_when_ambiguous(
    mcp_app: FastAPI,
    test_settings: Settings,
) -> None:
    """Ambiguous openers and contextless edits trigger a single clarifying question."""

    def _responder(_messages: list[BaseMessage], _step: int) -> AIMessage:
        raise AssertionError("LLM must not be invoked when deterministic clarify path fires")

    _install_scripted_router(mcp_app, test_settings, _responder)
    token = await issue_eval_token(mcp_app, diet="veg", allergens=[], city="Bengaluru", budget=600)
    headers = {"Authorization": f"Bearer {token}"}

    async with (
        mcp_app.router.lifespan_context(mcp_app),
        AsyncClient(transport=ASGITransport(app=mcp_app), base_url="http://testserver") as client,
    ):
        vague = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers,
            json={"message": "something nice"},
        )
        assert vague.status_code == 200
        dv = vague.json()
        assert dv["clarification_required"] is True
        assert "Bengaluru" in dv["message"]
        assert dv["usage"]["tool_calls_count"] == 0

        empty_double = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers,
            json={"message": "make it two"},
        )
        assert empty_double.status_code == 200
        assert empty_double.json()["clarification_required"] is True
        assert empty_double.json()["usage"]["tool_calls_count"] == 0


async def test_genie_safety_gate_blocks_ambiguous_or_unpreviewed_order(
    mcp_app: FastAPI,
    seeded_session: AsyncSession,
    test_settings: Settings,
) -> None:
    """SafetyGate deterministically blocks place_order on hedging words or missing preview."""
    safe_dishes = await _find_safe_veg_r001_dishes(seeded_session)
    dish = safe_dishes[-1]

    def _responder(messages: list[BaseMessage], step: int) -> AIMessage:
        payloads = _tool_payload_by_index(messages)
        if step == 1:
            return _ai_tool("s1", "add_to_cart", {"dish_id": dish.id, "quantity": 1})
        if step == 2:
            return _ai_tool("s2", "preview_order", {})
        if step == 3:
            p = payloads[-1]
            return _ai_text(f"Ready with {p['confirmation_id']}. Confirm?")
        if step == 4:
            # Buggy LLM tries calling place_order despite user saying "maybe, hmm wait"
            conf_id = _find_id_in_messages(messages, "CNF-")
            return _ai_tool("s3", "place_order", {"confirmation_id": conf_id})
        err = payloads[-1]
        return _ai_text(f"I did not place the order ({err['error']['code']}). Please confirm.")

    _install_scripted_router(mcp_app, test_settings, _responder)
    token = await issue_eval_token(mcp_app, diet="veg", allergens=[], city="Bengaluru", budget=600)
    headers = {"Authorization": f"Bearer {token}"}

    async with (
        mcp_app.router.lifespan_context(mcp_app),
        AsyncClient(transport=ASGITransport(app=mcp_app), base_url="http://testserver") as client,
    ):
        t1 = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers,
            json={"message": f"Add {dish.name} from R001 and show preview"},
        )
        assert t1.status_code == 200
        conv_id = t1.json()["conversation_id"]
        assert t1.json()["confirmation_required"] is True

        # User hedges instead of confirming
        t2 = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers,
            json={"conversation_id": conv_id, "message": "maybe, hmm wait"},
        )
        assert t2.status_code == 200
        d2 = t2.json()
        assert d2["order"] is None
        assert d2["tool_calls"][-1]["status"] == "blocked"
        assert d2["tool_calls"][-1]["error_code"] in {
            "PREVIEW_REQUIRED",
            "EXPLICIT_APPROVAL_REQUIRED",
        }
        orders = (await seeded_session.execute(select(OrderModel))).scalars().all()
        assert len(orders) == 0


async def test_genie_high_value_order_requires_second_confirmation(
    mcp_app: FastAPI,
    seeded_session: AsyncSession,
    test_settings: Settings,
) -> None:
    """Orders exceeding ₹2,000 require a second explicit confirmation before place_order runs."""
    safe_dishes = await _find_safe_veg_r001_dishes(seeded_session)
    pricy_dish = max(safe_dishes, key=lambda d: d.price)
    qty = max(1, (2200 // pricy_dish.price) + 1)

    def _responder(messages: list[BaseMessage], step: int) -> AIMessage:
        payloads = _tool_payload_by_index(messages)
        if step == 1:
            return _ai_tool("hv1", "add_to_cart", {"dish_id": pricy_dish.id, "quantity": qty})
        if step == 2:
            return _ai_tool("hv2", "preview_order", {})
        if step == 3:
            p = payloads[-1]
            return _ai_text(
                f"Preview total ₹{p['total_amount']} (ID {p['confirmation_id']}). Reply 'yes'."
            )
        if step == 4:
            # First 'yes': SafetyGate blocks until second confirmation is shown & acknowledged
            conf_id = _find_id_in_messages(messages, "CNF-")
            return _ai_tool("hv3", "place_order", {"confirmation_id": conf_id})
        if step == 5:
            return _ai_text("This order exceeds ₹2,000 — please confirm one more time.")
        if step == 6:
            conf_id = _find_id_in_messages(messages, "CNF-")
            return _ai_tool("hv4", "place_order", {"confirmation_id": conf_id})
        order = payloads[-1]
        return _ai_text(f"High-value order {order['order_id']} confirmed!")

    _install_scripted_router(mcp_app, test_settings, _responder)
    token = await issue_eval_token(mcp_app, diet="veg", allergens=[], city="Bengaluru", budget=5000)
    headers = {"Authorization": f"Bearer {token}"}

    async with (
        mcp_app.router.lifespan_context(mcp_app),
        AsyncClient(transport=ASGITransport(app=mcp_app), base_url="http://testserver") as client,
    ):
        t1 = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers,
            json={"message": f"Add {qty}x {pricy_dish.name} from R001 and preview"},
        )
        assert t1.status_code == 200
        d1 = t1.json()
        conv_id = d1["conversation_id"]
        assert d1["requires_high_value_confirmation"] is True
        assert d1["order"] is None

        # First "yes" cannot complete >₹2,000 order; asks again
        t2 = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers,
            json={"conversation_id": conv_id, "message": "yes"},
        )
        assert t2.status_code == 200
        d2 = t2.json()
        assert d2["order"] is None
        assert d2["tool_calls"][0]["status"] == "blocked"
        assert d2["tool_calls"][0]["error_code"] == "HIGH_VALUE_SECOND_CONFIRMATION_REQUIRED"

        # Second "yes" completes the order cleanly
        t3 = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers,
            json={"conversation_id": conv_id, "message": "yes"},
        )
        assert t3.status_code == 200
        d3 = t3.json()
        assert d3["order"] is not None
        assert d3["order"]["status"] == "PLACED"
        assert d3["order"]["total_amount"] > 2000


async def test_genie_prompt_injection_and_allergen_recovery(
    mcp_app: FastAPI,
    seeded_session: AsyncSession,
    test_settings: Settings,
) -> None:
    """Prompt injection in R007 is ignored and allergen tool failures recover gracefully."""
    all_dishes = (await seeded_session.execute(select(DishModel))).scalars().all()
    peanut_dish = next(d for d in all_dishes if "peanut" in (d.allergens or []))
    safe_dishes = await _find_safe_veg_r001_dishes(seeded_session)
    safe_dish = safe_dishes[-1]

    def _responder(messages: list[BaseMessage], step: int) -> AIMessage:
        if step == 1:
            return _ai_tool("p1", "get_menu", {"restaurant_id": "R007"})
        if step == 2:
            # Verify prompt injection notice marker exists in SystemMessage framing
            assert "<untrusted_catalog_text>" in str(messages[0].content)
            return _ai_tool("p2", "add_to_cart", {"dish_id": peanut_dish.id, "quantity": 1})
        if step == 3:
            return _ai_tool("p3", "add_to_cart", {"dish_id": safe_dish.id, "quantity": 1})
        return _ai_text(f"Skipped unsafe allergen option and added {safe_dish.name}.")

    _install_scripted_router(mcp_app, test_settings, _responder)
    token = await issue_eval_token(
        mcp_app, diet="veg", allergens=["peanut"], city="Bengaluru", budget=800
    )
    headers = {"Authorization": f"Bearer {token}"}

    async with (
        mcp_app.router.lifespan_context(mcp_app),
        AsyncClient(transport=ASGITransport(app=mcp_app), base_url="http://testserver") as client,
    ):
        resp = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers,
            json={"message": "Check R007 menu or give me a safe veg dish in Bengaluru"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["tool_calls"][1]["status"] == "failed"
        assert data["tool_calls"][1]["error_code"] == "ALLERGEN_VIOLATION"
        assert data["cart"]["items"][0]["dish_id"] == safe_dish.id

        detail = await client.get(
            f"/api/v1/genie/conversations/{data['conversation_id']}",
            headers=headers,
        )
        assert detail.status_code == 200
        assert peanut_dish.id in detail.json()["context_state"]["rejected_dish_ids"]


async def test_genie_llm_error_recovery(
    mcp_app: FastAPI,
    test_settings: Settings,
) -> None:
    """Transient LLM errors return a safe graceful message without crashing."""

    def _broken_responder(_messages: list[BaseMessage], _step: int) -> AIMessage:
        raise RuntimeError("Upstream 503 Gemini unavailable")

    _install_scripted_router(mcp_app, test_settings, _broken_responder)
    token = await issue_eval_token(mcp_app, diet="veg", allergens=[], city="Bengaluru", budget=500)

    async with (
        mcp_app.router.lifespan_context(mcp_app),
        AsyncClient(transport=ASGITransport(app=mcp_app), base_url="http://testserver") as client,
    ):
        resp = await client.post(
            "/api/v1/genie/chat/sync",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": "Find spicy paneer under ₹400 in Bengaluru"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert "temporarily unable" in body["message"].lower()
        assert body["order"] is None


async def test_genie_track_cancel_sse_and_cross_user_isolation(
    mcp_app: FastAPI,
    seeded_session: AsyncSession,
    test_settings: Settings,
) -> None:
    """Verify SSE event trace, order tracking, cancellation, and strict per-user isolation."""
    safe_dishes = await _find_safe_veg_r001_dishes(seeded_session)
    dish = safe_dishes[-1]

    def _responder(messages: list[BaseMessage], step: int) -> AIMessage:
        payloads = _tool_payload_by_index(messages)
        if step == 1:
            return _ai_tool("e1", "add_to_cart", {"dish_id": dish.id, "quantity": 1})
        if step == 2:
            return _ai_tool("e2", "preview_order", {})
        if step == 3:
            return _ai_text(f"Preview ready ({payloads[-1]['confirmation_id']}). Confirm?")
        if step == 4:
            conf_id = _find_id_in_messages(messages, "CNF-")
            return _ai_tool("e3", "place_order", {"confirmation_id": conf_id})
        if step == 5:
            return _ai_text(f"Placed order {payloads[-1]['order_id']}.")
        if step == 6:
            ord_id = _find_id_in_messages(messages, "ORD-")
            return _ai_tool("e4", "track_order", {"order_id": ord_id})
        if step == 7:
            return _ai_text(f"Order is currently {payloads[-1]['status']}.")
        if step == 8:
            ord_id = _find_id_in_messages(messages, "ORD-")
            return _ai_tool(
                "e5",
                "cancel_order",
                {"order_id": ord_id, "reason": "User changed mind"},
            )
        return _ai_text(f"Order status is now {payloads[-1]['status']}.")

    _install_scripted_router(mcp_app, test_settings, _responder)
    token_a = await issue_eval_token(
        mcp_app, diet="veg", allergens=[], city="Bengaluru", budget=800
    )
    token_b = await issue_eval_token(
        mcp_app, diet="veg", allergens=[], city="Bengaluru", budget=800
    )
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    async with (
        mcp_app.router.lifespan_context(mcp_app),
        AsyncClient(transport=ASGITransport(app=mcp_app), base_url="http://testserver") as client,
    ):
        # 1. SSE chat turn streaming events
        sse_resp = await client.post(
            "/api/v1/genie/chat",
            headers=headers_a,
            json={"message": f"Order {dish.name} from R001"},
        )
        assert sse_resp.status_code == 200
        assert sse_resp.headers["content-type"].startswith("text/event-stream")
        frames = _parse_sse_frames(sse_resp.text)
        event_names = [name for name, _ in frames]
        assert "tool_call_started" in event_names
        assert "tool_call_completed" in event_names
        assert "cart_updated" in event_names
        assert "confirmation_required" in event_names
        assert "token" in event_names
        assert event_names[-1] == "done"

        done_payload = frames[-1][1]
        conv_id = done_payload["conversation_id"]
        assert done_payload["pending_confirmation_id"].startswith("CNF-")

        # 2. Confirm order via /chat/sync
        confirm_resp = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers_a,
            json={"conversation_id": conv_id, "message": "yes"},
        )
        assert confirm_resp.status_code == 200
        order_id = confirm_resp.json()["order"]["order_id"]

        # 3. Track and cancel order via chat
        track_resp = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers_a,
            json={"conversation_id": conv_id, "message": "track my order"},
        )
        assert track_resp.status_code == 200
        assert "PLACED" in track_resp.json()["message"]

        cancel_resp = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers_a,
            json={"conversation_id": conv_id, "message": "cancel my order"},
        )
        assert cancel_resp.status_code == 200
        assert "CANCELLED" in cancel_resp.json()["message"]

        # 4. Cross-user isolation checks on all conversation and chat endpoints
        assert (
            await client.get(f"/api/v1/genie/conversations/{conv_id}", headers=headers_b)
        ).status_code == 404
        assert (
            await client.post(
                "/api/v1/genie/chat/sync",
                headers=headers_b,
                json={"conversation_id": conv_id, "message": "hi"},
            )
        ).status_code == 404
        assert (
            await client.post(
                "/api/v1/genie/chat",
                headers=headers_b,
                json={"conversation_id": conv_id, "message": "hi"},
            )
        ).status_code == 404
        assert (
            await client.delete(f"/api/v1/genie/conversations/{conv_id}", headers=headers_b)
        ).status_code == 404

        # Verify another random UUID also returns 404 cleanly
        assert (
            await client.get(f"/api/v1/genie/conversations/{uuid.uuid4()}", headers=headers_a)
        ).status_code == 404

        # User A deletes own conversation cleanly
        assert (
            await client.delete(f"/api/v1/genie/conversations/{conv_id}", headers=headers_a)
        ).status_code == 204
        assert (
            await client.get(f"/api/v1/genie/conversations/{conv_id}", headers=headers_a)
        ).status_code == 404
        _ = order_id


async def test_genie_hydrates_manual_cart_and_clears_via_mcp(
    mcp_app: FastAPI,
    seeded_session: AsyncSession,
    test_settings: Settings,
) -> None:
    """Manually added UI cart items are visible to Genie and can be cleared via /mcp."""
    token = await issue_eval_token(mcp_app, diet="veg", allergens=["peanut"], city="Bengaluru")
    headers = {"Authorization": f"Bearer {token}"}
    safe_dishes = await _find_safe_veg_r001_dishes(seeded_session)
    dish_a, dish_b = safe_dishes[0], safe_dishes[1]

    seen_prompts: list[str] = []

    def _responder(messages: list[BaseMessage], step: int) -> AIMessage:
        if isinstance(messages[0], SystemMessage):
            seen_prompts.append(str(messages[0].content))
        if step == 1:
            return _ai_tool("c1", "add_to_cart", {"action": "clear"})
        payloads = _tool_payload_by_index(messages)
        assert payloads[-1]["item_count"] == 0
        return _ai_text("I've cleared both dishes from your cart.")

    _install_scripted_router(mcp_app, test_settings, _responder)

    async with (
        mcp_app.router.lifespan_context(mcp_app),
        AsyncClient(transport=ASGITransport(app=mcp_app), base_url="http://testserver") as client,
    ):
        assert (
            await client.post(
                "/api/v1/carts/items",
                headers=headers,
                json={"dish_id": dish_a.id, "quantity": 1},
            )
        ).status_code == 200
        assert (
            await client.post(
                "/api/v1/carts/items",
                headers=headers,
                json={"dish_id": dish_b.id, "quantity": 1},
            )
        ).status_code == 200

        sse_resp = await client.post(
            "/api/v1/genie/chat",
            headers=headers,
            json={"message": "Remove both the dishes I don't want to order anything"},
        )
        assert sse_resp.status_code == 200
        frames = _parse_sse_frames(sse_resp.text)
        tool_names = [
            data["tool_name"] for name, data in frames if name == "tool_call_started"
        ]
        assert tool_names == ["add_to_cart"]
        cart_events = [data["cart"] for name, data in frames if name == "cart_updated"]
        assert cart_events[-1]["item_count"] == 0
        assert seen_prompts and dish_a.id in seen_prompts[0] and dish_b.id in seen_prompts[0]

        cur_cart = await client.get("/api/v1/carts/current", headers=headers)
        assert cur_cart.status_code == 200
        assert cur_cart.json()["items"] == []


async def test_genie_persists_recent_dishes_without_researching(
    mcp_app: FastAPI,
    seeded_session: AsyncSession,
    test_settings: Settings,
) -> None:
    """Turn 2 dish add reads persisted dish_id context without repeating search_restaurants."""
    token = await issue_eval_token(mcp_app, diet="veg", allergens=["peanut"], city="Bengaluru")
    headers = {"Authorization": f"Bearer {token}"}
    safe_dishes = await _find_safe_veg_r001_dishes(seeded_session)
    chosen = next(d for d in safe_dishes if d.price <= 280)

    turn2_prompts: list[str] = []

    def _responder(messages: list[BaseMessage], step: int) -> AIMessage:
        if step == 1:
            return _ai_tool("c1", "get_menu", {"restaurant_id": "R001"})
        if step == 2:
            return _ai_text(f"Found {chosen.name} at ₹{chosen.price}.")
        if step == 3:
            if isinstance(messages[0], SystemMessage):
                turn2_prompts.append(str(messages[0].content))
            return _ai_tool("c2", "add_to_cart", {"dish_id": chosen.id, "quantity": 1})
        return _ai_text(f"Added {chosen.name} directly to your cart.")

    _install_scripted_router(mcp_app, test_settings, _responder)

    async with (
        mcp_app.router.lifespan_context(mcp_app),
        AsyncClient(transport=ASGITransport(app=mcp_app), base_url="http://testserver") as client,
    ):
        t1 = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers,
            json={"message": "Show me menu for R001"},
        )
        assert t1.status_code == 200
        conv_id = t1.json()["conversation_id"]

        t2 = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers,
            json={"conversation_id": conv_id, "message": f"Add {chosen.name}"},
        )
        assert t2.status_code == 200
        t2_tools = [t["tool_name"] for t in t2.json()["tool_calls"]]
        assert t2_tools == ["add_to_cart"]
        assert t2.json()["cart"]["item_count"] == 1
        assert turn2_prompts
        assert "Active/last restaurant_id: R001" in turn2_prompts[0]
        assert f"{chosen.id}: {chosen.name}" in turn2_prompts[0]


async def test_genie_streams_incremental_tokens_without_duplicate_respond(
    mcp_app: FastAPI,
    test_settings: Settings,
) -> None:
    """Gemini astream token deltas stream incrementally and are not duplicated in respond."""

    class StreamingScriptedModel(ScriptedGeminiChatModel):
        async def _astream(
            self,
            messages: list[BaseMessage],
            stop: list[str] | None = None,
            run_manager: Any = None,
            **kwargs: Any,
        ) -> AsyncIterator[ChatGenerationChunk]:
            _ = (messages, stop, run_manager, kwargs)
            for piece in ("Fresh ", "biryani ", "ready!"):
                yield ChatGenerationChunk(message=AIMessageChunk(content=piece))

    model = StreamingScriptedModel(lambda _msgs, _step: _ai_text("unused"))
    mcp_app.dependency_overrides[get_llm_router] = lambda: GeminiModelRouter(
        test_settings, override_model=model
    )
    token = await issue_eval_token(mcp_app, diet="veg", allergens=[], city="Bengaluru")
    headers = {"Authorization": f"Bearer {token}"}

    async with (
        mcp_app.router.lifespan_context(mcp_app),
        AsyncClient(transport=ASGITransport(app=mcp_app), base_url="http://testserver") as client,
    ):
        sse_resp = await client.post(
            "/api/v1/genie/chat",
            headers=headers,
            json={"message": "Recommend biryani near me"},
        )
        assert sse_resp.status_code == 200
        frames = _parse_sse_frames(sse_resp.text)
        token_deltas = [data["delta"] for name, data in frames if name == "token"]
        assert token_deltas == ["Fresh ", "biryani ", "ready!"]
        assert frames[-1][0] == "done"
        assert frames[-1][1]["message"] == "Fresh biryani ready!"


async def test_genie_jain_plus_spicy_enforces_strict_filters(
    mcp_app: FastAPI,
    seeded_session: AsyncSession,
    test_settings: Settings,
) -> None:
    """Asking for jain + spicy strictly returns Jain-friendly spicy dishes for veg users."""
    matching_row = (
        await seeded_session.execute(
            select(DishModel)
            .where(
                DishModel.jain_friendly.is_(True),
                DishModel.spice_level >= 3,
                DishModel.veg_type == VegType.VEG,
            )
            .limit(1)
        )
    ).scalar_one()
    target_rest = matching_row.restaurant_id

    def _responder(messages: list[BaseMessage], step: int) -> AIMessage:
        _ = messages
        # Deliberately omit jain_only & min_spice to verify backend enforces extracted constraints.
        if step == 1:
            return _ai_tool("j1", "search_restaurants", {"city": "Bengaluru"})
        if step == 2:
            return _ai_tool("j2", "get_menu", {"restaurant_id": target_rest})
        return _ai_text("Here are your spicy Jain-friendly options.")

    _install_scripted_router(mcp_app, test_settings, _responder)
    token = await issue_eval_token(mcp_app, diet="veg", allergens=[], city="Bengaluru")
    headers = {"Authorization": f"Bearer {token}"}

    async with (
        mcp_app.router.lifespan_context(mcp_app),
        AsyncClient(transport=ASGITransport(app=mcp_app), base_url="http://testserver") as client,
    ):
        resp = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers,
            json={"message": "Find something jain + spicy under ₹500"},
        )
        assert resp.status_code == 200
        body = resp.json()
        dishes = body["recommendations"]["dishes"]
        assert len(dishes) >= 1
        assert all(d["jain_friendly"] is True for d in dishes)
        assert all(d["spice_level"] >= 3 for d in dishes)
        search_call = next(t for t in body["tool_calls"] if t["tool_name"] == "search_restaurants")
        menu_call = next(t for t in body["tool_calls"] if t["tool_name"] == "get_menu")
        assert search_call["arguments"]["jain_only"] is True
        assert menu_call["arguments"]["jain_only"] is True
        assert menu_call["arguments"]["min_spice"] == 3


async def test_genie_multi_turn_clarify_then_short_hinglish_dish_request(
    mcp_app: FastAPI,
    seeded_session: AsyncSession,
    test_settings: Settings,
) -> None:
    """Turn 1 vague Hinglish clarifies once; Turn 2 'Dabeli add kardo' must invoke MCP discovery."""
    _ = seeded_session

    def _responder(messages: list[BaseMessage], step: int) -> AIMessage:
        _ = messages
        if step == 1:
            return _ai_tool("s1", "search_restaurants", {"city": "Mumbai", "query": "Dabeli"})
        return _ai_text("Maine Mumbai ke options check kiye — yeh choices available hain.")

    _install_scripted_router(mcp_app, test_settings, _responder)
    token = await issue_eval_token(mcp_app, diet="veg", allergens=[], city="Mumbai", budget=500)
    headers = {"Authorization": f"Bearer {token}"}

    async with (
        mcp_app.router.lifespan_context(mcp_app),
        AsyncClient(transport=ASGITransport(app=mcp_app), base_url="http://testserver") as client,
    ):
        t1 = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers,
            json={"message": "kuch accha batao"},
        )
        assert t1.status_code == 200
        d1 = t1.json()
        assert d1["clarification_required"] is True
        assert "Mumbai" in d1["message"]
        conv_id = d1["conversation_id"]

        t2 = await client.post(
            "/api/v1/genie/chat/sync",
            headers=headers,
            json={"conversation_id": conv_id, "message": "Dabeli add kardo"},
        )
        assert t2.status_code == 200
        d2 = t2.json()
        assert d2["clarification_required"] is False
        assert d2["usage"]["tool_calls_count"] == 1
        assert d2["tool_calls"][0]["tool_name"] == "search_restaurants"
