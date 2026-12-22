from __future__ import annotations

from dataclasses import dataclass

from twiggy.domain.exceptions import ConflictError


@dataclass(frozen=True, slots=True)
class BudgetEvaluation:
    """Deterministic budget and high-value threshold assessment."""

    budget_exceeded: bool
    requires_high_value_confirmation: bool


def evaluate_budget(
    *,
    total_amount: int,
    user_budget: int | None,
    high_value_threshold: int = 2000,
) -> BudgetEvaluation:
    """Evaluate user budget exceedance and > ₹2,000 extra-confirmation requirement."""
    return BudgetEvaluation(
        budget_exceeded=(user_budget is not None and total_amount > user_budget),
        requires_high_value_confirmation=(total_amount > high_value_threshold),
    )


def assert_high_value_confirmed(
    *,
    total_amount: int,
    high_value_confirmed: bool,
    high_value_threshold: int = 2000,
) -> None:
    """Block orders exceeding ₹2,000 unless high_value_confirmed=True is explicitly sent."""
    if total_amount > high_value_threshold and not high_value_confirmed:
        raise ConflictError(
            f"Order total ₹{total_amount} exceeds ₹{high_value_threshold}. "
            "Explicit secondary user confirmation (high_value_confirmed=true) is required.",
            code="HIGH_VALUE_CONFIRMATION_REQUIRED",
            details={
                "total_amount": total_amount,
                "high_value_threshold": high_value_threshold,
            },
        )
