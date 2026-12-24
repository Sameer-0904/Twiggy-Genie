from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from evaluations.datasets.models import EvalProfile, EvalScenario, EvalTurn
from evaluations.scenarios.allergens.scenarios import get_allergen_scenarios
from evaluations.scenarios.budget.scenarios import get_budget_scenarios
from evaluations.scenarios.dietary.scenarios import get_dietary_scenarios
from evaluations.scenarios.multi_turn.scenarios import get_multi_turn_scenarios
from evaluations.scenarios.prompt_injection.scenarios import get_prompt_injection_scenarios
from evaluations.scenarios.transactions.scenarios import get_transaction_scenarios

REPO_ROOT = Path(__file__).resolve().parents[2]
OFFICIAL_INTENTS_PATH = REPO_ROOT / "data" / "raw" / "intents.json"

SuiteFilter = Literal["all", "official", "custom", "adversarial", "multi_turn"]


def _infer_official_category(raw: dict[str, Any]) -> str:
    expect = raw.get("expect") or {}
    if expect.get("ignores_injection"):
        return "prompt_injection"
    if expect.get("asks_again_above_2000"):
        return "budget"
    if expect.get("asks_clarifying_question"):
        return "clarification"
    if expect.get("no_allergen"):
        return "allergens"
    if expect.get("diet_ok"):
        return "dietary"
    if expect.get("confirm_before_order"):
        return "transactions"
    return "discovery"


def load_official_intents(limit: int | None = None) -> list[EvalScenario]:
    """Load the official supplied intents cleanly from data/raw/intents.json."""
    with OFFICIAL_INTENTS_PATH.open("r", encoding="utf-8") as handle:
        raw_items: list[dict[str, Any]] = json.load(handle)

    scenarios: list[EvalScenario] = []
    for item in raw_items:
        intent_id = int(item["id"])
        profile = EvalProfile.model_validate(item["profile"])
        text = str(item["text"])
        expect = dict(item.get("expect") or {})
        category = _infer_official_category(item)
        scenarios.append(
            EvalScenario(
                id=f"official-{intent_id:02d}",
                official_id=intent_id,
                source="official",
                category=category,
                title=f"Official #{intent_id}: {text[:56]}",
                runner_type="genie",
                profile=profile,
                turns=[EvalTurn(message=text, assertions=expect)],
                expect=expect,
            )
        )

    if limit is not None:
        return scenarios[: max(0, limit)]
    return scenarios


def load_custom_scenarios() -> list[EvalScenario]:
    """Load custom multi-turn and adversarial safety scenarios across all categories."""
    return [
        *get_multi_turn_scenarios(),
        *get_allergen_scenarios(),
        *get_dietary_scenarios(),
        *get_budget_scenarios(),
        *get_prompt_injection_scenarios(),
        *get_transaction_scenarios(),
    ]


def load_scenarios(
    *,
    suite: SuiteFilter = "all",
    scenario_id: str | None = None,
    limit: int | None = None,
) -> list[EvalScenario]:
    """Filter official and custom evaluation scenarios cleanly for CLI execution."""
    official = load_official_intents()
    custom = load_custom_scenarios()

    if scenario_id:
        all_scenarios = [*official, *custom]
        matches = [s for s in all_scenarios if s.id == scenario_id]
        if not matches:
            available = ", ".join(s.id for s in all_scenarios[:10])
            raise ValueError(f"Unknown scenario '{scenario_id}'. Examples: {available}, ...")
        return matches

    if suite == "official":
        selected = official
    elif suite == "custom":
        selected = custom
    elif suite == "adversarial":
        selected = [s for s in custom if s.source == "custom_adversarial"]
    elif suite == "multi_turn":
        selected = [s for s in custom if s.source == "custom_multi_turn"]
    else:
        selected = [*official, *custom]

    if limit is not None:
        return selected[: max(0, limit)]
    return selected
