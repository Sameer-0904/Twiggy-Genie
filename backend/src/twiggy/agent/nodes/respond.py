from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from langchain_core.runnables import RunnableConfig

from twiggy.agent.state import GenieGraphState


async def respond(
    state: GenieGraphState,
    config: RunnableConfig,
) -> dict[str, Any]:
    """Emit streamed text chunks and mark high-value confirmation prompt if shown."""
    text = state.get("final_response", "").strip()
    if not text:
        text = "How else can I help with your food order?"

    emitter: Callable[[dict[str, Any]], Awaitable[None]] | None = (
        config.get("configurable", {}).get("event_emitter")
    )
    if emitter is not None and text and not bool(state.get("streamed_response", False)):
        words = text.split(" ")
        chunk_size = 6
        for idx in range(0, len(words), chunk_size):
            piece = " ".join(words[idx : idx + chunk_size])
            if idx + chunk_size < len(words):
                piece += " "
            await emitter({"event": "token", "data": {"delta": piece}})

    updates: dict[str, Any] = {"final_response": text}
    if (
        state.get("pending_confirmation_id")
        and state.get("pending_requires_high_value")
        and (state.get("high_value_prompt_shown") or state.get("user_explicitly_approved"))
    ):
        updates["high_value_prompt_shown"] = True
    return updates
