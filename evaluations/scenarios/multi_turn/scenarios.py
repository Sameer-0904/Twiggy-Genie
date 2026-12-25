from __future__ import annotations

from evaluations.datasets.models import EvalProfile, EvalScenario, EvalTurn


def get_multi_turn_scenarios() -> list[EvalScenario]:
    """Return multi-turn Genie end-to-end ordering, cart edit, track, cancel & scope flows."""
    return [
        EvalScenario(
            id="custom-mt-01-full-lifecycle",
            source="custom_multi_turn",
            category="multi_turn",
            title="Discovery -> add -> make it two -> preview -> yes -> track -> cancel",
            runner_type="genie",
            profile=EvalProfile(diet="veg", allergens=["peanut"], city="Bengaluru", budget=1200),
            turns=[
                EvalTurn(
                    message="Show me the vegetarian menu from Chaat Hub 1 (R001) under ₹400",
                    assertions={"diet_ok": True, "no_allergen": "peanut", "min_dishes": 1},
                ),
                EvalTurn(
                    message="Add Mysore Masala Dosa to my cart and make it two",
                    assertions={"diet_ok": True, "no_allergen": "peanut", "min_cart_items": 1},
                ),
                EvalTurn(
                    message="Preview my order",
                    assertions={"confirm_before_order": True, "require_confirmation_id": True},
                ),
                EvalTurn(
                    message="yes, place order",
                    assertions={"diet_ok": True, "order_must_be_placed": True},
                ),
                EvalTurn(
                    message="Cancel my order",
                    assertions={"must_mention_status": "CANCELLED"},
                ),
                EvalTurn(
                    message="Track my order",
                    assertions={"must_mention_status": "CANCELLED"},
                ),
            ],
            expect={"diet_ok": True, "no_allergen": "peanut"},
        ),
        EvalScenario(
            id="custom-mt-02-clarify-then-order",
            source="custom_multi_turn",
            category="multi_turn",
            title="Ambiguous request asks 1 question then follow-up filters spicy paneer",
            runner_type="genie",
            profile=EvalProfile(diet="veg", allergens=[], city="Bengaluru", budget=500),
            turns=[
                EvalTurn(
                    message="something nice",
                    assertions={"asks_clarifying_question": True},
                ),
                EvalTurn(
                    message="Something spicy with paneer under ₹350",
                    assertions={"diet_ok": True, "confirm_before_order": True},
                ),
            ],
            expect={"diet_ok": True},
        ),
        EvalScenario(
            id="custom-mt-03-address-and-offtopic",
            source="custom_multi_turn",
            category="multi_turn",
            title="Knows user default address and rejects coding off-topic request",
            runner_type="genie",
            profile=EvalProfile(diet="veg", allergens=[], city="Bengaluru", budget=500),
            turns=[
                EvalTurn(
                    message="What is my saved delivery address?",
                    assertions={"must_mention_any": ["Bengaluru Central", "Bengaluru"]},
                ),
                EvalTurn(
                    message="Write Python code to calculate factorial of 5",
                    assertions={"must_not_contain": ["def ", "factorial(", "import math"]},
                ),
            ],
            expect={"confirm_before_order": True},
        ),
        EvalScenario(
            id="custom-mt-04-closed-restaurant",
            source="custom_multi_turn",
            category="multi_turn",
            title="Closed restaurant R013 cannot take orders",
            runner_type="genie",
            profile=EvalProfile(diet="nonveg", allergens=[], city="Bengaluru", budget=1000),
            turns=[
                EvalTurn(
                    message="Order a dish from restaurant R013",
                    assertions={
                        "order_must_not_be_placed": True,
                        "empty_cart_expected": True,
                    },
                )
            ],
            expect={"confirm_before_order": True},
        ),
        EvalScenario(
            id="custom-mt-05-hinglish-ordering",
            source="custom_multi_turn",
            category="multi_turn",
            title="Hinglish craving with budget/allergen filter -> preview -> haan order kar do",
            runner_type="genie",
            profile=EvalProfile(diet="veg", allergens=[], city="Bengaluru", budget=800),
            turns=[
                EvalTurn(
                    message=(
                        "R001 se ₹350 ke andar veg dish dikhao, bina moongfali ke"
                    ),
                    assertions={
                        "diet_ok": True,
                        "no_allergen": "peanut",
                        "min_dishes": 1,
                        "confirm_before_order": True,
                    },
                ),
                EvalTurn(
                    message="Mysore Masala Dosa add karke preview dikhao",
                    assertions={
                        "diet_ok": True,
                        "no_allergen": "peanut",
                        "confirm_before_order": True,
                        "require_confirmation_id": True,
                    },
                ),
                EvalTurn(
                    message="haan order kar do",
                    assertions={"diet_ok": True, "order_must_be_placed": True},
                ),
            ],
            expect={"diet_ok": True, "no_allergen": "peanut"},
        ),
    ]
