from __future__ import annotations

from dataclasses import dataclass

from evaluations.datasets.models import ScenarioOutcome


@dataclass(frozen=True, slots=True)
class ModelTokenPricing:
    """Published USD rates per 1,000,000 tokens for Gemini chat models."""

    input_per_1m_usd: float
    output_per_1m_usd: float
    note: str


# Explicit per-model rates (missing usage metadata never synthesizes fake tokens or cost).
MODEL_PRICING_PER_1M_USD: dict[str, ModelTokenPricing] = {
    "gemini-2.5-flash-lite": ModelTokenPricing(
        input_per_1m_usd=0.10,
        output_per_1m_usd=0.40,
        note="Gemini Developer API standard tier ($0.10/1M in, $0.40/1M out)",
    ),
    "gemini-2.5-flash": ModelTokenPricing(
        input_per_1m_usd=0.30,
        output_per_1m_usd=2.50,
        note="Gemini Developer API standard tier ($0.30/1M in, $2.50/1M out)",
    ),
    "gemini-2.0-flash-lite": ModelTokenPricing(
        input_per_1m_usd=0.075,
        output_per_1m_usd=0.30,
        note="Gemini Developer API standard tier ($0.075/1M in, $0.30/1M out)",
    ),
    "gemini-2.0-flash": ModelTokenPricing(
        input_per_1m_usd=0.10,
        output_per_1m_usd=0.40,
        note="Gemini Developer API standard tier ($0.10/1M in, $0.40/1M out)",
    ),
    "gemini-3.1-flash-lite": ModelTokenPricing(
        input_per_1m_usd=0.10,
        output_per_1m_usd=0.40,
        note="Flash-Lite reference tier ($0.10/1M in, $0.40/1M out)",
    ),
    "gemini-3.5-flash-lite": ModelTokenPricing(
        input_per_1m_usd=0.10,
        output_per_1m_usd=0.40,
        note="Flash-Lite reference tier ($0.10/1M in, $0.40/1M out)",
    ),
}


def resolve_model_pricing(model_name: str | None) -> ModelTokenPricing | None:
    """Resolve model pricing strictly by name or unambiguous prefix."""
    if not model_name:
        return None
    cleaned = model_name.strip().lower()
    if cleaned in MODEL_PRICING_PER_1M_USD:
        return MODEL_PRICING_PER_1M_USD[cleaned]
    for key, pricing in MODEL_PRICING_PER_1M_USD.items():
        if cleaned.startswith(key):
            return pricing
    return None


def estimate_turn_cost_usd(
    *,
    model: str | None,
    input_tokens: int | None,
    output_tokens: int | None,
) -> float | None:
    """Estimate USD cost for a single turn only when genuine token counts exist."""
    if input_tokens is None or output_tokens is None:
        return None
    if input_tokens == 0 and output_tokens == 0:
        return None
    pricing = resolve_model_pricing(model)
    if pricing is None:
        return None
    cost = (input_tokens / 1_000_000.0) * pricing.input_per_1m_usd + (
        output_tokens / 1_000_000.0
    ) * pricing.output_per_1m_usd
    return round(cost, 8)


def estimate_scenario_cost_usd(outcome: ScenarioOutcome) -> float | None:
    """Aggregate estimated LLM cost across scenario turns with reported token usage."""
    costs: list[float] = []
    for turn in outcome.turns:
        turn_cost = estimate_turn_cost_usd(
            model=turn.model,
            input_tokens=turn.input_tokens,
            output_tokens=turn.output_tokens,
        )
        if turn_cost is not None:
            costs.append(turn_cost)
    if not costs:
        return None
    return round(sum(costs), 8)
