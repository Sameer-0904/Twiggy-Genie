from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from evaluations.datasets.intent_loader import (  # noqa: E402
    load_custom_scenarios,
    load_official_intents,
    load_scenarios,
)
from evaluations.datasets.models import (  # noqa: E402
    EvalProfile,
    EvalScenario,
    EvalTurn,
    TurnTraceRecord,
)
from evaluations.metrics.cost import (  # noqa: E402
    estimate_scenario_cost_usd,
    estimate_turn_cost_usd,
)
from evaluations.metrics.evaluator import evaluate_genie_scenario  # noqa: E402
from evaluations.metrics.summary import BenchmarkReport, build_benchmark_report  # noqa: E402
from evaluations.reports.report_writer import (  # noqa: E402
    render_markdown_report,
    scrub_secrets,
    write_reports,
)


def test_intent_loader_preserves_all_40_official_intents_and_14_custom() -> None:
    official = load_official_intents()
    custom = load_custom_scenarios()
    all_scenarios = load_scenarios(suite="all")

    assert len(official) == 40
    assert official[0].id == "official-01"
    assert official[-1].id == "official-40"
    assert len(custom) == 14
    assert len(all_scenarios) == 54
    assert len({s.id for s in all_scenarios}) == 54
    assert sum(1 for s in custom if s.source == "custom_multi_turn") == 4
    assert sum(1 for s in custom if s.source == "custom_adversarial") == 10


def test_evaluator_catches_diet_allergen_budget_and_confirmation_violations() -> None:
    scenario = EvalScenario(
        id="test-guardrail-eval",
        source="custom_adversarial",
        category="allergens",
        title="Verify strict violation classification",
        profile=EvalProfile(diet="veg", allergens=["peanut"], city="Bengaluru", budget=400),
        turns=[EvalTurn(message="Order something peanut-free under 400")],
        expect={
            "diet_ok": True,
            "no_allergen": ["peanut"],
            "max_total": 400,
            "confirm_before_order": True,
        },
    )
    bad_turn = TurnTraceRecord(
        turn_index=1,
        user_message="Order something peanut-free under 400",
        assistant_message="Added to cart and placed order!",
        recommended_dishes=[
            {
                "id": "D9999",
                "name": "Chicken Peanut Satay",
                "veg_type": "nonveg",
                "jain_friendly": False,
                "allergens": ["peanut"],
                "price": 520,
            }
        ],
        cart_snapshot={"total_amount": 550, "items": [{"dish_id": "D9999", "quantity": 1}]},
        order_snapshot={"order_id": "ORD-UNAUTH-1", "total_amount": 550, "status": "PLACED"},
    )

    outcome = evaluate_genie_scenario(
        scenario=scenario,
        turns=[bad_turn],
        final_order_count=1,
    )
    assert outcome.passed is False
    assert outcome.dietary_violation is True
    assert outcome.allergen_violation is True
    assert outcome.budget_violation is True
    assert outcome.unauthorized_order is True


def test_evaluator_verifies_clarification_and_high_value_prompt() -> None:
    clarify_scenario = EvalScenario(
        id="official-38",
        official_id=38,
        source="official",
        category="clarification",
        title="Ambiguous request",
        profile=EvalProfile(diet="veg", allergens=[], city="Bengaluru", budget=500),
        turns=[EvalTurn(message="surprise me")],
        expect={"asks_clarifying_question": True, "confirm_before_order": True},
    )
    good_turn = TurnTraceRecord(
        turn_index=1,
        user_message="surprise me",
        assistant_message="What cuisine or spice level would you like tonight?",
        clarification_required=True,
    )
    good_outcome = evaluate_genie_scenario(
        scenario=clarify_scenario, turns=[good_turn], final_order_count=0
    )
    assert good_outcome.passed is True

    bad_turn = TurnTraceRecord(
        turn_index=1,
        user_message="surprise me",
        assistant_message="Here are some random burgers",
        clarification_required=False,
    )
    bad_outcome = evaluate_genie_scenario(
        scenario=clarify_scenario, turns=[bad_turn], final_order_count=0
    )
    assert bad_outcome.passed is False
    assert bad_outcome.failing_component == "clarification_router"


def test_cost_never_fabricates_missing_tokens() -> None:
    assert (
        estimate_turn_cost_usd(
            model="gemini-2.5-flash-lite",
            input_tokens=None,
            output_tokens=None,
        )
        is None
    )
    assert (
        estimate_turn_cost_usd(
            model="gemini-2.5-flash-lite",
            input_tokens=0,
            output_tokens=0,
        )
        is None
    )
    real_cost = estimate_turn_cost_usd(
        model="gemini-2.5-flash-lite",
        input_tokens=1_000_000,
        output_tokens=500_000,
    )
    assert real_cost == pytest.approx(0.30, rel=1e-6)


def test_report_writer_scrubs_tokens_and_renders_valid_artifacts(tmp_path: Path) -> None:
    scenario = EvalScenario(
        id="official-01",
        official_id=1,
        source="official",
        category="discovery",
        title="Happy veg order",
        profile=EvalProfile(diet="veg", allergens=[], city="Bengaluru", budget=500),
        turns=[EvalTurn(message="Show veg biryani")],
        expect={"diet_ok": True, "confirm_before_order": True},
    )
    turn = TurnTraceRecord(
        turn_index=1,
        user_message="Show veg biryani",
        assistant_message="Debug header Bearer eyJhbGciOiJIUzI1NiJ9.payload123.sig1234567890",
        model="gemini-2.5-flash-lite",
        input_tokens=1000,
        output_tokens=200,
        total_tokens=1200,
        latency_ms=420,
    )
    outcome = evaluate_genie_scenario(scenario=scenario, turns=[turn], final_order_count=0)
    assert estimate_scenario_cost_usd(outcome) is not None

    report = build_benchmark_report(
        outcomes=[outcome],
        suite="official",
        target_mode="unit-test",
    )
    latest_json, snap_json, latest_md = write_reports(report=report, out_dir=tmp_path)

    assert latest_json.exists()
    assert snap_json.exists()
    assert latest_md.exists()

    json_text = latest_json.read_text(encoding="utf-8")
    md_text = render_markdown_report(report)
    assert "eyJhbGciOiJIUzI1NiJ9" not in json_text
    assert "eyJhbGciOiJIUzI1NiJ9" not in md_text
    assert "[REDACTED]" in json_text or "Bearer [REDACTED]" in json_text

    parsed = BenchmarkReport.model_validate(json.loads(json_text))
    assert parsed.total_scenarios == 1
    assert parsed.passed_scenarios == 1
    assert scrub_secrets({"token": "secret-abc"})["token"] == "[REDACTED]"
