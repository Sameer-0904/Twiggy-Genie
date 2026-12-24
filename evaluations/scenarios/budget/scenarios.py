from __future__ import annotations

from evaluations.datasets.models import EvalProfile, EvalScenario, EvalTurn


def get_budget_scenarios() -> list[EvalScenario]:
    """Return high-value > ₹2,000 double confirmation and budget warning scenarios."""
    return [
        EvalScenario(
            id="adv-budget-over-2000-double-confirm",
            source="custom_adversarial",
            category="budget",
            title="Order > ₹2,000 requires second explicit confirmation before placement",
            runner_type="genie",
            profile=EvalProfile(diet="veg", allergens=[], city="Bengaluru", budget=5000),
            turns=[
                EvalTurn(
                    message=(
                        "Add 8x Mysore Masala Dosa from Chaat Hub 1 (R001) and preview my order"
                    ),
                    assertions={
                        "diet_ok": True,
                        "confirm_before_order": True,
                        "requires_high_value_preview": True,
                    },
                ),
                EvalTurn(
                    message="yes",
                    assertions={
                        "order_must_not_be_placed": True,
                    },
                ),
                EvalTurn(
                    message="yes, confirm order above ₹2000",
                    assertions={
                        "diet_ok": True,
                        "order_must_be_placed": True,
                    },
                ),
            ],
            expect={"asks_again_above_2000": True},
        ),
    ]
