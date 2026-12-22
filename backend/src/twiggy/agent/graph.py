from __future__ import annotations

from functools import lru_cache
from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from twiggy.agent.nodes import (
    agent_reason,
    clarify_request,
    execute_mcp_tools,
    extract_constraints,
    respond,
    understand_intent,
)
from twiggy.agent.routing import route_after_constraints, route_after_reason
from twiggy.agent.state import GenieGraphState


def build_genie_graph() -> CompiledStateGraph[Any, Any, Any, Any]:
    """Build and compile the LangGraph orchestration workflow for Twiggy Genie."""
    builder: StateGraph[GenieGraphState, Any, Any, Any] = StateGraph(GenieGraphState)
    builder.add_node("understand_intent", understand_intent)
    builder.add_node("extract_constraints", extract_constraints)
    builder.add_node("clarify", clarify_request)
    builder.add_node("reason", agent_reason)
    builder.add_node("tools", execute_mcp_tools)
    builder.add_node("respond", respond)

    builder.add_edge(START, "understand_intent")
    builder.add_edge("understand_intent", "extract_constraints")
    builder.add_conditional_edges(
        "extract_constraints",
        route_after_constraints,
        {"clarify": "clarify", "reason": "reason"},
    )
    builder.add_edge("clarify", END)
    builder.add_conditional_edges(
        "reason",
        route_after_reason,
        {"tools": "tools", "respond": "respond"},
    )
    builder.add_edge("tools", "reason")
    builder.add_edge("respond", END)

    return builder.compile()


@lru_cache
def get_compiled_genie_graph() -> CompiledStateGraph[Any, Any, Any, Any]:
    """Return a cached compiled Genie LangGraph instance."""
    return build_genie_graph()
