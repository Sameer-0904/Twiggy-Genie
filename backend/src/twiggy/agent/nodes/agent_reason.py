from __future__ import annotations

from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, SystemMessage
from langchain_core.runnables import RunnableConfig

from twiggy.agent.prompts import build_system_prompt
from twiggy.agent.state import GenieGraphState
from twiggy.infrastructure.llm import GeminiModelRouter, extract_ai_text, extract_usage_tokens


async def agent_reason(
    state: GenieGraphState,
    config: RunnableConfig,
) -> dict[str, Any]:
    """Invoke Gemini 3.1/3.5 Flash Lite with bound MCP tools to plan next step or reply."""
    configurable = config.get("configurable", {})
    router: GeminiModelRouter = configurable["llm_router"]
    tools = configurable.get("tools", [])

    if state.get("tool_rounds", 0) >= state.get("max_tool_rounds", 8):
        fallback_msg = (
            "I reached the tool-step limit while checking options. Please let me know the exact "
            "restaurant or dish you'd like to proceed with."
        )
        return {
            "messages": [AIMessage(content=fallback_msg)],
            "final_response": fallback_msg,
        }

    system_prompt = build_system_prompt(
        user_profile=state["user_profile"],
        constraints=state.get("extracted_constraints") or {},
        pending_confirmation_id=state.get("pending_confirmation_id"),
        pending_requires_high_value=bool(state.get("pending_requires_high_value", False)),
        high_value_prompt_shown=bool(state.get("high_value_prompt_shown", False)),
        active_cart=state.get("active_cart"),
        rejected_dish_ids=state.get("rejected_dish_ids") or [],
    )

    prompt_messages: list[BaseMessage] = [
        SystemMessage(content=system_prompt),
        *list(state["messages"]),
    ]

    try:
        ai_msg, model_used = await router.invoke_with_tools(prompt_messages, tools)
    except Exception as exc:
        err_reply = (
            "I'm temporarily unable to reach our recommendation model right now. "
            "Please try again in a moment — your cart and orders remain safely unchanged."
        )
        return {
            "messages": [AIMessage(content=err_reply)],
            "final_response": f"{err_reply} ({type(exc).__name__})",
        }

    inp, out, total = extract_usage_tokens(ai_msg)
    updates: dict[str, Any] = {
        "messages": [ai_msg],
        "model_used": model_used,
        "input_tokens": state.get("input_tokens", 0) + inp,
        "output_tokens": state.get("output_tokens", 0) + out,
        "total_tokens": state.get("total_tokens", 0) + total,
    }
    if not getattr(ai_msg, "tool_calls", None):
        updates["final_response"] = extract_ai_text(ai_msg)
    return updates
