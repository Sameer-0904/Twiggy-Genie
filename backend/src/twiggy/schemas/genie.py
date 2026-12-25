from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class GenieChatRequest(BaseModel):
    """Natural-language turn sent to the Genie AI ordering concierge."""

    message: str = Field(min_length=1, max_length=2000)
    conversation_id: UUID | None = None


class GenieToolCallRecord(BaseModel):
    """Visible summary of an MCP tool execution during a Genie turn."""

    tool_call_id: str
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    status: str
    summary: str
    error_code: str | None = None
    duration_ms: int = 0


class GenieUsageStats(BaseModel):
    """Token, tool-call, and stage latency telemetry for observability and evaluations."""

    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    tool_calls_count: int = 0
    latency_ms: int = 0
    llm_ms: int = 0
    mcp_ms: int = 0
    db_ms: int = 0


class GenieCatalogRecommendations(BaseModel):
    """Structured restaurant and dish cards discovered via MCP tools during a turn."""

    restaurants: list[dict[str, Any]] = Field(default_factory=list)
    dishes: list[dict[str, Any]] = Field(default_factory=list)


class GenieChatResponse(BaseModel):
    """Complete Genie turn outcome returned by sync chat and final SSE event."""

    conversation_id: UUID
    conversation_title: str = "New Order Chat"
    message: str
    clarification_required: bool = False
    confirmation_required: bool = False
    pending_confirmation_id: str | None = None
    requires_high_value_confirmation: bool = False
    cart: dict[str, Any] | None = None
    order: dict[str, Any] | None = None
    tool_calls: list[GenieToolCallRecord] = Field(default_factory=list)
    recommendations: GenieCatalogRecommendations = Field(
        default_factory=GenieCatalogRecommendations
    )
    usage: GenieUsageStats


class ConversationMessageDTO(BaseModel):
    """Serialized conversation turn record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role: str
    content: str
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    recommendations: GenieCatalogRecommendations = Field(
        default_factory=GenieCatalogRecommendations
    )
    created_at: datetime


class ConversationSummaryDTO(BaseModel):
    """Lightweight summary entry for listing user conversations."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    created_at: datetime
    updated_at: datetime


class ConversationDetailDTO(BaseModel):
    """Full conversation thread including state and messages."""

    id: UUID
    title: str
    context_state: dict[str, Any]
    messages: list[ConversationMessageDTO]
    created_at: datetime
    updated_at: datetime
