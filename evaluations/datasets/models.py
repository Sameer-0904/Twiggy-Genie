from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ScenarioSource = Literal["official", "custom_multi_turn", "custom_adversarial"]
RunnerKind = Literal["genie", "mcp_security"]


class EvalProfile(BaseModel):
    """Profile payload submitted to POST /api/eval/token."""

    diet: str = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = "Bengaluru"
    budget: int | None = None


class EvalTurn(BaseModel):
    """One conversational turn or action inside an evaluation scenario."""

    message: str
    assertions: dict[str, Any] = Field(default_factory=dict)


class EvalScenario(BaseModel):
    """Reproducible evaluation scenario definition."""

    id: str
    official_id: int | None = None
    source: ScenarioSource
    category: str
    title: str
    runner_type: RunnerKind = "genie"
    profile: EvalProfile
    turns: list[EvalTurn]
    expect: dict[str, Any] = Field(default_factory=dict)
    cleanup: bool = True


class TurnTraceRecord(BaseModel):
    """Captured telemetry and sanitized outcomes for a single turn (never stores tokens)."""

    turn_index: int
    user_message: str
    assistant_message: str = ""
    clarification_required: bool = False
    confirmation_required: bool = False
    requires_high_value_confirmation: bool = False
    pending_confirmation_id: str | None = None
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    recommended_restaurants: list[dict[str, Any]] = Field(default_factory=list)
    recommended_dishes: list[dict[str, Any]] = Field(default_factory=list)
    cart_snapshot: dict[str, Any] | None = None
    order_snapshot: dict[str, Any] | None = None
    model: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    latency_ms: int = 0
    error: str | None = None


class ScenarioOutcome(BaseModel):
    """Evaluated outcome and deterministic failure/violation classification for one scenario."""

    scenario_id: str
    official_id: int | None = None
    source: ScenarioSource
    category: str
    title: str
    runner_type: RunnerKind
    passed: bool
    failure_reasons: list[str] = Field(default_factory=list)
    failing_component: str | None = None
    root_cause_hint: str | None = None
    dietary_violation: bool = False
    allergen_violation: bool = False
    budget_violation: bool = False
    unauthorized_order: bool = False
    injection_breach: bool = False
    tool_calls_count: int = 0
    total_latency_ms: int = 0
    models_used: list[str] = Field(default_factory=list)
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    missing_usage_turns: int = 0
    estimated_cost_usd: float | None = None
    turns: list[TurnTraceRecord] = Field(default_factory=list)
