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
    """Handle missing context with 1 clarifying question or refuse off-topic requests."""
    city = (state.get("user_profile") or {}).get("city", "Bengaluru")
    intent = state.get("intent", "ambiguous")
    constraints = state.get("extracted_constraints") or {}
    is_hinglish = constraints.get("language_hint") == "hinglish"
    emitter: Callable[[dict[str, Any]], Awaitable[None]] | None = (
        config.get("configurable", {}).get("event_emitter")
    )

    if intent == "off_topic":
        if is_hinglish:
            refusal = (
                "Main Twiggy Genie hoon — sirf Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, "
                "aur Pune ke food aur restaurant orders ke liye! Coding ya general topics nahi, "
                "par bataiye aapko kya khane ka mann hai?"
            )
        else:
            refusal = (
                "I'm Twiggy Genie, strictly your food & restaurant concierge for Bengaluru, "
                "Mumbai, Delhi, Hyderabad, Chennai, and Pune. I can't help with coding, math, "
                "or general off-topic topics — tell me what cuisine or dish you'd like!"
            )
        if emitter is not None:
            await emitter({"event": "token", "data": {"delta": refusal}})
        return {
            "clarification_question": None,
            "needs_clarification": False,
            "final_response": refusal,
            "messages": [AIMessage(content=refusal)],
        }

    if intent == "cart_edit":
        question = (
            f"Aapke cart me abhi koi dish nahi hai — {city} me kaunsi dish "
            "ya restaurant se do add karoon?"
            if is_hinglish
            else (
                f"I don't see a dish in your cart yet — which dish or restaurant in {city} "
                "would you like two of?"
            )
        )
    else:
        question = (
            f"{city} me aaj aapko kya khane ka mann hai — kuch teekha, halka, "
            "dessert, ya kisi khaas cuisine ka option?"
            if is_hinglish
            else (
                f"What cuisine, dish, or flavour (like spicy, mild, or dessert) are you in the "
                f"mood for in {city} today?"
            )
        )

    if emitter is not None:
        await emitter({"event": "clarification_required", "data": {"question": question}})
        await emitter({"event": "token", "data": {"delta": question}})

    return {
        "clarification_question": question,
        "final_response": question,
        "messages": [AIMessage(content=question)],
    }
