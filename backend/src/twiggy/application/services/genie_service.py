from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import structlog
from fastapi import FastAPI
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.agent import GenieGraphState, get_compiled_genie_graph
from twiggy.agent.mcp_client import MCPToolBridge
from twiggy.agent.nodes import understand_intent
from twiggy.application.services.cart_service import CartService
from twiggy.application.services.contextual_service import (
    build_genie_contextual_hint,
    build_past_order_memory_summary,
)
from twiggy.config.settings import Settings
from twiggy.domain.exceptions import EntityNotFoundError
from twiggy.infrastructure.database.models import (
    ConversationMessageModel,
    ConversationModel,
    UserAddressModel,
    UserModel,
)
from twiggy.infrastructure.database.repositories import ConversationRepository, UserRepository
from twiggy.infrastructure.llm import GeminiModelRouter
from twiggy.mcp.tools.add_to_cart import to_mcp_cart_output
from twiggy.schemas.genie import (
    ConversationDetailDTO,
    ConversationMessageDTO,
    ConversationSummaryDTO,
    GenieCatalogRecommendations,
    GenieChatResponse,
    GenieToolCallRecord,
    GenieUsageStats,
)

EventEmitter = Callable[[dict[str, Any]], Awaitable[None]]


_PROMPT_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "any",
        "budget",
        "can",
        "delicious",
        "dish",
        "dishes",
        "eat",
        "find",
        "food",
        "for",
        "from",
        "get",
        "give",
        "good",
        "have",
        "hey",
        "hi",
        "i",
        "im",
        "in",
        "is",
        "looking",
        "meal",
        "me",
        "my",
        "near",
        "need",
        "nice",
        "of",
        "option",
        "options",
        "or",
        "order",
        "pick",
        "picks",
        "please",
        "recommend",
        "restaurant",
        "restaurants",
        "safe",
        "show",
        "some",
        "something",
        "suggest",
        "that",
        "the",
        "to",
        "today",
        "tonight",
        "under",
        "want",
        "with",
        "within",
        "you",
        "your",
    }
)


def _build_smart_title(
    *,
    user_message: str,
    intent: str,
    constraints: dict[str, Any],
    restaurants: list[dict[str, Any]],
    active_cart: dict[str, Any] | None,
    placed_order: dict[str, Any] | None,
    diet: str,
) -> str:
    """Build a crisp 2-4 word prompt-driven culinary title deterministically."""
    _ = restaurants
    if placed_order and placed_order.get("restaurant_name"):
        return f"{str(placed_order['restaurant_name'])[:26]} Order"
    if intent == "track_order":
        return "Live Order Tracking"
    if intent == "cancel_order":
        return "Order Cancellation"

    cuisine = str(constraints.get("cuisine") or "").strip()
    spice = str(constraints.get("spice_preference") or "").strip()
    max_total = constraints.get("max_total")
    lower = user_message.lower()

    if cuisine and max_total:
        return f"{cuisine} Under ₹{max_total}"[:44]
    if spice and cuisine:
        return f"{spice.title()} {cuisine}"[:44]
    if spice and max_total:
        diet_word = "Jain" if diet == "jain" else "Veg" if diet == "veg" else ""
        return f"{spice.title()} {diet_word} ₹{max_total}".replace("  ", " ")[:44]

    if "surprise" in lower:
        tag = "Spicy " if spice == "spicy" else "Mild " if spice == "mild" else ""
        diet_word = "Jain " if "jain" in lower else "Veg " if "veg" in lower else ""
        return f"Chef {tag}{diet_word}Pick".strip()[:44]

    if "jain" in lower:
        return f"Jain Picks Under ₹{max_total}"[:44] if max_total else "Jain Food Cravings"

    if spice:
        diet_word = "Veg " if "veg" in lower or diet == "veg" else ""
        return f"{spice.title()} {diet_word}Cravings".strip()[:44]

    if max_total:
        return f"Cravings Under ₹{max_total}"[:44]

    raw_words = [w.strip(".,!?\"'₹") for w in user_message.strip().split()]
    keywords = [w for w in raw_words if w and w.lower() not in _PROMPT_STOPWORDS][:4]
    if keywords:
        return " ".join(keywords).title()[:44]

    cart_rest = (active_cart or {}).get("restaurant") or {}
    if cart_rest.get("name"):
        return f"{str(cart_rest['name'])[:24]} Cart"

    return "Culinary Cravings"


def _build_user_profile(
    user: UserModel,
    *,
    addresses: list[UserAddressModel] | None = None,
) -> dict[str, Any]:
    addr_list = list(addresses) if addresses is not None else list(user.addresses or [])
    default_addr = next((a for a in addr_list if a.is_default), None)
    if default_addr is None and addr_list:
        default_addr = addr_list[0]

    return {
        "user_id": str(user.id),
        "city": user.city,
        "diet": user.diet.value,
        "allergens": list(user.allergens or []),
        "default_budget": user.default_budget,
        "default_address": (
            {
                "label": default_addr.label,
                "address_line": default_addr.address_line,
                "city": default_addr.city,
                "lat": default_addr.lat,
                "lng": default_addr.lng,
            }
            if default_addr is not None
            else None
        ),
        "saved_addresses": [
            {
                "label": a.label,
                "address_line": a.address_line,
                "city": a.city,
                "is_default": a.is_default,
            }
            for a in addr_list
        ],
    }


def _build_history_messages(conv: ConversationModel, user_message: str) -> list[BaseMessage]:
    history: list[BaseMessage] = []
    for row in conv.messages:
        if row.role == "user":
            history.append(HumanMessage(content=row.content))
        elif row.role == "assistant":
            history.append(AIMessage(content=row.content))
    history.append(HumanMessage(content=user_message))
    return history


class GenieService:
    """Application service orchestrating Genie LangGraph turns via Streamable HTTP MCP."""

    def __init__(
        self,
        session: AsyncSession,
        settings: Settings,
        *,
        llm_router: GeminiModelRouter | None = None,
    ) -> None:
        self._session = session
        self._settings = settings
        self._llm_router = llm_router or GeminiModelRouter(settings)
        self._repo = ConversationRepository(session)

    async def prepare_conversation(
        self,
        *,
        user: UserModel,
        conversation_id: UUID | None,
        user_message: str,
    ) -> UUID:
        """Verify ownership of an existing conversation or create a committed thread."""
        if conversation_id is not None:
            existing = await self._repo.get_for_user(user.id, conversation_id)
            if existing is None:
                raise EntityNotFoundError("Conversation", str(conversation_id))
            return existing.id

        created = ConversationModel(
            user_id=user.id,
            title="New Order Chat",
            context_state={},
            messages=[],
        )
        self._repo.add_conversation(created)
        await self._session.commit()
        return created.id

    async def run_turn(
        self,
        *,
        user: UserModel,
        bearer_token: str,
        user_message: str,
        conversation_id: UUID | None = None,
        asgi_app: FastAPI | None = None,
        event_emitter: EventEmitter | None = None,
        session_override: AsyncSession | None = None,
    ) -> GenieChatResponse:
        """Run one multi-turn Genie LangGraph execution using authenticated /mcp tools."""
        turn_started = time.perf_counter()
        db_started = time.perf_counter()
        active_session = session_override or self._session
        repo = ConversationRepository(active_session)

        conv: ConversationModel
        is_existing = conversation_id is not None
        if conversation_id is not None:
            existing = await repo.get_for_user(user.id, conversation_id)
            if existing is None:
                raise EntityNotFoundError("Conversation", str(conversation_id))
            conv = existing
        else:
            conv = ConversationModel(
                user_id=user.id,
                title="New Order Chat",
                context_state={},
                messages=[],
            )
            repo.add_conversation(conv)
            await active_session.commit()

        conv_id = conv.id
        existing_title = conv.title
        needs_crunchy_title = existing_title == "New Order Chat"
        ctx = dict(conv.context_state or {})
        live_cart_resp = await CartService(active_session).get_cart(user)
        live_cart = to_mcp_cart_output(live_cart_resp, self._settings).model_dump(mode="json")
        initial_active_cart = live_cart if live_cart.get("items") else None

        pending_conf = ctx.get("pending_confirmation_id")
        pending_preview = ctx.get("pending_preview")
        pending_hv = bool(ctx.get("pending_requires_high_value", False))
        hv_prompt_shown = bool(ctx.get("high_value_prompt_shown", False))
        cart_stale = not initial_active_cart or (
            isinstance(pending_preview, dict)
            and pending_preview.get("cart_version") is not None
            and int(pending_preview["cart_version"]) != int(live_cart_resp.version)
        )
        if pending_conf and cart_stale:
            pending_conf = None
            pending_preview = None
            pending_hv = False
            hv_prompt_shown = False

        initial_last_rest = (
            (live_cart.get("restaurant") or {}).get("id")
            if initial_active_cart
            else ctx.get("last_restaurant_id")
        )
        history_messages: list[BaseMessage] = (
            _build_history_messages(conv, user_message)
            if is_existing
            else [HumanMessage(content=user_message)]
        )
        fresh_addresses = await UserRepository(active_session).list_addresses(user.id)
        initial_state: GenieGraphState = {
            "messages": history_messages,
            "user_profile": _build_user_profile(user, addresses=fresh_addresses),
            "user_message": user_message,
            "intent": "unknown",
            "extracted_constraints": dict(ctx.get("extracted_constraints") or {}),
            "needs_clarification": False,
            "clarification_question": None,
            "user_explicitly_approved": False,
            "high_value_explicitly_approved": False,
            "high_value_prompt_shown": hv_prompt_shown,
            "pending_confirmation_id": pending_conf,
            "pending_requires_high_value": pending_hv,
            "pending_preview": pending_preview,
            "active_cart": initial_active_cart,
            "placed_order": None,
            "rejected_dish_ids": list(ctx.get("rejected_dish_ids") or []),
            "last_restaurant_id": initial_last_rest,
            "recent_catalog_dishes": list(ctx.get("recent_catalog_dishes") or []),
            "tool_calls_log": [],
            "recommendations_restaurants": [],
            "recommendations_dishes": [],
            "tool_rounds": 0,
            "max_tool_rounds": self._settings.genie_max_tool_rounds,
            "model_used": self._settings.genie_primary_model,
            "input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0,
            "streamed_response": False,
            "final_response": "",
            "llm_ms": 0,
            "mcp_ms": 0,
            "past_orders_summary": "",
            "contextual_hint": "",
        }

        pre_intent = await understand_intent(initial_state)
        skip_mcp = bool(pre_intent.get("needs_clarification", False))
        pre_intent_name = str(pre_intent.get("intent") or "")
        if not skip_mcp and pre_intent_name not in ("confirm_order", "track_order", "cancel_order"):
            past_summary, past_items = await build_past_order_memory_summary(active_session, user)
            initial_state["past_orders_summary"] = past_summary
            initial_state["contextual_hint"] = build_genie_contextual_hint(
                user.city,
                usuals_count=len(past_items),
            )
        db_prep_ms = max(1, int((time.perf_counter() - db_started) * 1000))

        title_task: asyncio.Task[str | None] | None = None
        if needs_crunchy_title and not skip_mcp:
            title_task = asyncio.create_task(
                self._llm_router.generate_short_title(
                    user_message=user_message,
                    diet=user.diet.value,
                    city=user.city,
                )
            )

        graph = get_compiled_genie_graph()
        mcp_connect_ms = 0
        if skip_mcp:
            run_config: RunnableConfig = {
                "configurable": {
                    "mcp_bridge": None,
                    "tools": [],
                    "llm_router": self._llm_router,
                    "event_emitter": event_emitter,
                }
            }
            final_state = await graph.ainvoke(initial_state, config=run_config)
        else:
            mcp_connect_started = time.perf_counter()
            async with MCPToolBridge.connect(
                bearer_token=bearer_token,
                settings=self._settings,
                asgi_app=asgi_app,
            ) as bridge:
                mcp_connect_ms = max(
                    1, int((time.perf_counter() - mcp_connect_started) * 1000)
                )
                tools = bridge.to_langchain_tools()
                run_config = {
                    "configurable": {
                        "mcp_bridge": bridge,
                        "tools": tools,
                        "llm_router": self._llm_router,
                        "event_emitter": event_emitter,
                    }
                }
                final_state = await graph.ainvoke(initial_state, config=run_config)

        gemini_title: str | None = None
        if title_task is not None:
            try:
                if bool(final_state.get("needs_clarification", False)):
                    title_task.cancel()
                    with contextlib.suppress(BaseException):
                        await title_task
                else:
                    gemini_title = await asyncio.wait_for(
                        title_task,
                        timeout=self._settings.genie_title_timeout_seconds,
                    )
            except Exception:
                if not title_task.done():
                    title_task.cancel()
                    with contextlib.suppress(BaseException):
                        await title_task
                gemini_title = None

        tool_records = [
            GenieToolCallRecord.model_validate(item)
            for item in (final_state.get("tool_calls_log") or [])
        ]
        pending_conf = final_state.get("pending_confirmation_id")
        final_text = str(final_state.get("final_response") or "").strip()

        llm_ms = int(final_state.get("llm_ms") or 0)
        mcp_ms = mcp_connect_ms + int(final_state.get("mcp_ms") or 0)
        db_ms = db_prep_ms
        latency_ms = max(1, int((time.perf_counter() - turn_started) * 1000))

        structlog.get_logger(__name__).info(
            "genie_turn_telemetry",
            conversation_id=str(conv_id),
            model=str(final_state.get("model_used") or self._settings.genie_primary_model),
            total_ms=latency_ms,
            llm_ms=llm_ms,
            mcp_ms=mcp_ms,
            db_ms=db_ms,
            tool_calls=len(tool_records),
        )

        usage = GenieUsageStats(
            model=str(final_state.get("model_used") or self._settings.genie_primary_model),
            input_tokens=int(final_state.get("input_tokens") or 0),
            output_tokens=int(final_state.get("output_tokens") or 0),
            total_tokens=int(final_state.get("total_tokens") or 0),
            tool_calls_count=len(tool_records),
            latency_ms=latency_ms,
            llm_ms=llm_ms,
            mcp_ms=mcp_ms,
            db_ms=db_ms,
        )

        recommendations = GenieCatalogRecommendations(
            restaurants=list(final_state.get("recommendations_restaurants") or []),
            dishes=list(final_state.get("recommendations_dishes") or []),
        )

        final_title = existing_title
        if needs_crunchy_title and not bool(final_state.get("needs_clarification", False)):
            final_title = gemini_title or _build_smart_title(
                user_message=user_message,
                intent=str(final_state.get("intent") or ""),
                constraints=dict(final_state.get("extracted_constraints") or {}),
                restaurants=recommendations.restaurants,
                active_cart=final_state.get("active_cart"),
                placed_order=final_state.get("placed_order"),
                diet=user.diet.value,
            )

        response = GenieChatResponse(
            conversation_id=conv_id,
            conversation_title=final_title,
            message=final_text,
            clarification_required=bool(final_state.get("needs_clarification", False)),
            confirmation_required=bool(pending_conf and not final_state.get("placed_order")),
            pending_confirmation_id=pending_conf,
            requires_high_value_confirmation=bool(
                final_state.get("pending_requires_high_value", False)
            ),
            cart=final_state.get("active_cart"),
            order=final_state.get("placed_order"),
            tool_calls=tool_records,
            recommendations=recommendations,
            usage=usage,
        )

        # Assign a brand-new dict object so SQLAlchemy persists JSONB updates reliably.
        conv_to_save = await repo.get_for_user(user.id, conv_id)
        if conv_to_save is None:
            raise EntityNotFoundError("Conversation", str(conv_id))
        conv_to_save.title = final_title
        saved_constraints = dict(final_state.get("extracted_constraints") or {})
        if final_state.get("placed_order"):
            for k in (
                "cuisine",
                "max_total",
                "max_eta_minutes",
                "spice_preference",
                "min_spice",
                "max_spice",
            ):
                saved_constraints.pop(k, None)
        conv_to_save.context_state = {
            "extracted_constraints": saved_constraints,
            "pending_confirmation_id": pending_conf,
            "pending_requires_high_value": response.requires_high_value_confirmation,
            "high_value_prompt_shown": bool(final_state.get("high_value_prompt_shown", False)),
            "pending_preview": final_state.get("pending_preview"),
            "active_cart": final_state.get("active_cart"),
            "rejected_dish_ids": list(final_state.get("rejected_dish_ids") or []),
            "last_restaurant_id": final_state.get("last_restaurant_id"),
            "recent_catalog_dishes": list(final_state.get("recent_catalog_dishes") or [])[:25],
        }

        ts_user = datetime.now(UTC)
        ts_assistant = ts_user + timedelta(microseconds=1)
        repo.add_message(
            ConversationMessageModel(
                conversation_id=conv_id,
                role="user",
                content=user_message,
                tool_calls=[],
                meta={},
                created_at=ts_user,
            )
        )
        repo.add_message(
            ConversationMessageModel(
                conversation_id=conv_id,
                role="assistant",
                content=final_text,
                tool_calls=[record.model_dump(mode="json") for record in tool_records],
                meta={
                    "usage": usage.model_dump(mode="json"),
                    "clarification_required": response.clarification_required,
                    "confirmation_required": response.confirmation_required,
                    "pending_confirmation_id": pending_conf,
                    "recommendations": recommendations.model_dump(mode="json"),
                },
                created_at=ts_assistant,
            )
        )
        await active_session.commit()
        return response

    async def list_conversations(
        self,
        user: UserModel,
        *,
        limit: int = 25,
    ) -> list[ConversationSummaryDTO]:
        """List recent conversations owned by the authenticated user."""
        rows = await self._repo.list_for_user(user.id, limit=limit)
        return [ConversationSummaryDTO.model_validate(row) for row in rows]

    async def get_conversation(
        self,
        user: UserModel,
        conversation_id: UUID,
    ) -> ConversationDetailDTO:
        """Fetch an owned conversation with persisted message history and state."""
        conv = await self._repo.get_for_user(user.id, conversation_id)
        if conv is None:
            raise EntityNotFoundError("Conversation", str(conversation_id))
        return ConversationDetailDTO(
            id=conv.id,
            title=conv.title,
            context_state=dict(conv.context_state or {}),
            messages=[
                ConversationMessageDTO(
                    id=m.id,
                    role=m.role,
                    content=m.content,
                    tool_calls=list(m.tool_calls or []),
                    recommendations=GenieCatalogRecommendations.model_validate(
                        (m.meta or {}).get("recommendations") or {}
                    ),
                    created_at=m.created_at,
                )
                for m in conv.messages
            ],
            created_at=conv.created_at,
            updated_at=conv.updated_at,
        )

    async def delete_conversation(
        self,
        user: UserModel,
        conversation_id: UUID,
    ) -> None:
        """Delete an owned conversation thread."""
        conv = await self._repo.get_for_user(user.id, conversation_id)
        if conv is None:
            raise EntityNotFoundError("Conversation", str(conversation_id))
        await self._repo.delete(conv)
        await self._session.commit()
