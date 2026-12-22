from __future__ import annotations

from typing import Literal

from langchain_core.messages import AIMessage

from twiggy.agent.state import GenieGraphState


def route_after_constraints(state: GenieGraphState) -> Literal["clarify", "reason"]:
    """Route to clarification if required request information is missing."""
    if state.get("needs_clarification", False):
        return "clarify"
    return "reason"


def route_after_reason(state: GenieGraphState) -> Literal["tools", "respond"]:
    """Route to MCP tool execution when Gemini emits tool calls, otherwise respond."""
    messages = state.get("messages") or []
    if (
        messages
        and isinstance(messages[-1], AIMessage)
        and getattr(messages[-1], "tool_calls", None)
    ):
        return "tools"
    return "respond"
