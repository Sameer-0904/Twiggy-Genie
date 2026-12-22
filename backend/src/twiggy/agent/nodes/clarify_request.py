from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableConfig

from twiggy.agent.state import GenieGraphState


async def clarify_request(
    state: GenieGraphState,
    config: RunnableConfig,
) -> dict[str, Any]:
    """Ask a single targeted clarifying question when required context is missing."""
    city = (state.get("user_profile") or {}).get("city", "Bengaluru")
    intent = state.get("intent", "ambiguous")

    if intent == "cart_edit":
        question = (
            f"I don't see a dish in your cart yet — which dish or restaurant in {city} "
            "would you like two of?"
        )
    else:
        question = (
            f"What cuisine, dish, or flavour (like spicy, mild, or dessert) are you in the mood "
            f"for in {city} today?"
        )

    emitter: Callable[[dict[str, Any]], Awaitable[None]] | None = (
        config.get("configurable", {}).get("event_emitter")
    )
    if emitter is not None:
        await emitter({"event": "clarification_required", "data": {"question": question}})
        await emitter({"event": "token", "data": {"delta": question}})

    return {
        "clarification_question": question,
        "final_response": question,
        "messages": [AIMessage(content=question)],
    }
