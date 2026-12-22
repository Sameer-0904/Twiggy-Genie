from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import FastAPI
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.agent import GenieGraphState, get_compiled_genie_graph
from twiggy.agent.mcp_client import MCPToolBridge
from twiggy.config.settings import Settings
from twiggy.domain.exceptions import EntityNotFoundError
from twiggy.infrastructure.database.models import (
    ConversationMessageModel,
    ConversationModel,
    UserModel,
)
from twiggy.infrastructure.database.repositories import ConversationRepository
from twiggy.infrastructure.llm import GeminiModelRouter
from twiggy.schemas.genie import (
    ConversationDetailDTO,
    ConversationMessageDTO,
    ConversationSummaryDTO,
    GenieChatResponse,
    GenieToolCallRecord,
    GenieUsageStats,
)

EventEmitter = Callable[[dict[str, Any]], Awaitable[None]]


def _derive_title(user_message: str) -> str:
    collapsed = " ".join(user_message.strip().split())
    if not collapsed:
        return "New Order Chat"
    if len(collapsed) <= 72:
        return collapsed
    return f"{collapsed[:69]}..."


def _build_user_profile(user: UserModel) -> dict[str, Any]:
    addresses = list(user.addresses or [])
    default_addr = next((a for a in addresses if a.is_default), None)
    if default_addr is None and addresses:
        default_addr = addresses[0]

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
            title=_derive_title(user_message),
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
                title=_derive_title(user_message),
                context_state={},
                messages=[],
            )
            repo.add_conversation(conv)
            await active_session.commit()

        conv_id = conv.id
        ctx = dict(conv.context_state or {})
        history_messages: list[BaseMessage] = (
            _build_history_messages(conv, user_message)
            if is_existing
            else [HumanMessage(content=user_message)]
        )
        initial_state: GenieGraphState = {
            "messages": history_messages,
            "user_profile": _build_user_profile(user),
            "user_message": user_message,
            "intent": "unknown",
            "extracted_constraints": dict(ctx.get("extracted_constraints") or {}),
            "needs_clarification": False,
            "clarification_question": None,
            "user_explicitly_approved": False,
            "high_value_explicitly_approved": False,
            "high_value_prompt_shown": bool(ctx.get("high_value_prompt_shown", False)),
            "pending_confirmation_id": ctx.get("pending_confirmation_id"),
            "pending_requires_high_value": bool(ctx.get("pending_requires_high_value", False)),
            "pending_preview": ctx.get("pending_preview"),
            "active_cart": ctx.get("active_cart"),
            "placed_order": None,
            "rejected_dish_ids": list(ctx.get("rejected_dish_ids") or []),
            "last_restaurant_id": ctx.get("last_restaurant_id"),
            "tool_calls_log": [],
            "tool_rounds": 0,
            "max_tool_rounds": self._settings.genie_max_tool_rounds,
            "model_used": self._settings.genie_primary_model,
            "input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0,
            "final_response": "",
        }

        started = time.perf_counter()
        async with MCPToolBridge.connect(
            bearer_token=bearer_token,
            settings=self._settings,
            asgi_app=asgi_app,
        ) as bridge:
            tools = bridge.to_langchain_tools()
            graph = get_compiled_genie_graph()
            run_config: RunnableConfig = {
                "configurable": {
                    "mcp_bridge": bridge,
                    "tools": tools,
                    "llm_router": self._llm_router,
                    "event_emitter": event_emitter,
                }
            }
            final_state = await graph.ainvoke(initial_state, config=run_config)

        latency_ms = max(1, int((time.perf_counter() - started) * 1000))
        tool_records = [
            GenieToolCallRecord.model_validate(item)
            for item in (final_state.get("tool_calls_log") or [])
        ]
        pending_conf = final_state.get("pending_confirmation_id")
        final_text = str(final_state.get("final_response") or "").strip()

        usage = GenieUsageStats(
            model=str(final_state.get("model_used") or self._settings.genie_primary_model),
            input_tokens=int(final_state.get("input_tokens") or 0),
            output_tokens=int(final_state.get("output_tokens") or 0),
            total_tokens=int(final_state.get("total_tokens") or 0),
            tool_calls_count=len(tool_records),
            latency_ms=latency_ms,
        )

        response = GenieChatResponse(
            conversation_id=conv_id,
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
            usage=usage,
        )

        # Assign a brand-new dict object so SQLAlchemy persists JSONB updates reliably.
        conv_to_save = await repo.get_for_user(user.id, conv_id)
        if conv_to_save is None:
            raise EntityNotFoundError("Conversation", str(conv_id))
        conv_to_save.context_state = {
            "extracted_constraints": dict(final_state.get("extracted_constraints") or {}),
            "pending_confirmation_id": pending_conf,
            "pending_requires_high_value": response.requires_high_value_confirmation,
            "high_value_prompt_shown": bool(final_state.get("high_value_prompt_shown", False)),
            "pending_preview": final_state.get("pending_preview"),
            "active_cart": final_state.get("active_cart"),
            "rejected_dish_ids": list(final_state.get("rejected_dish_ids") or []),
            "last_restaurant_id": final_state.get("last_restaurant_id"),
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
            messages=[ConversationMessageDTO.model_validate(m) for m in conv.messages],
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
