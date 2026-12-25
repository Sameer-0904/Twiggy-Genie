from __future__ import annotations

from typing import Annotated, Any, NotRequired, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class GenieGraphState(TypedDict):
    """Typed LangGraph state flowing across Genie orchestration nodes."""

    messages: Annotated[list[BaseMessage], add_messages]
    user_profile: dict[str, Any]
    user_message: str
    intent: str
    extracted_constraints: dict[str, Any]
    needs_clarification: bool
    clarification_question: str | None
    user_explicitly_approved: bool
    high_value_explicitly_approved: bool
    high_value_prompt_shown: bool
    pending_confirmation_id: str | None
    pending_requires_high_value: bool
    pending_preview: dict[str, Any] | None
    active_cart: dict[str, Any] | None
    placed_order: dict[str, Any] | None
    rejected_dish_ids: list[str]
    last_restaurant_id: str | None
    recent_catalog_dishes: list[dict[str, Any]]
    tool_calls_log: list[dict[str, Any]]
    recommendations_restaurants: list[dict[str, Any]]
    recommendations_dishes: list[dict[str, Any]]
    tool_rounds: int
    max_tool_rounds: int
    model_used: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    streamed_response: bool
    final_response: str
    llm_ms: NotRequired[int]
    mcp_ms: NotRequired[int]
    past_orders_summary: NotRequired[str]
    contextual_hint: NotRequired[str]
