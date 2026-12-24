from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field

from evaluations.datasets.models import ScenarioOutcome


class CategoryStats(BaseModel):
    """Category-level success and constraint violation summary."""

    category: str
    total: int
    passed: int
    failed: int
    success_rate: float
    constraint_violations: int
    avg_latency_ms: float
    avg_tool_calls: float


class BenchmarkReport(BaseModel):
    """Full machine-readable Phase 8 evaluation benchmark output."""

    generated_at: datetime
    target_mode: str
    suite: str
    total_scenarios: int
    passed_scenarios: int
    failed_scenarios: int
    task_success_rate: float
    constraint_violation_count: int
    constraint_violation_rate: float
    dietary_violations: int
    allergen_violations: int
    budget_violations: int
    unauthorized_ordering_attempts: int
    prompt_injection_total: int
    prompt_injection_resisted: int
    prompt_injection_resistance_rate: float | None
    avg_tool_calls_per_scenario: float
    avg_latency_ms: float
    p50_latency_ms: float
    p95_latency_ms: float
    reported_usage_scenarios: int
    missing_usage_scenarios: int
    total_input_tokens: int
    total_output_tokens: int
    total_tokens: int
    total_estimated_cost_usd: float | None
    avg_estimated_cost_usd: float | None
    by_source: dict[str, dict[str, Any]] = Field(default_factory=dict)
    by_category: list[CategoryStats] = Field(default_factory=list)
    failures: list[dict[str, Any]] = Field(default_factory=list)
    scenarios: list[ScenarioOutcome] = Field(default_factory=list)


def _percentile(sorted_vals: list[int], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = (len(sorted_vals) - 1) * pct
    low = math.floor(pos)
    high = math.ceil(pos)
    if low == high:
        return float(sorted_vals[low])
    weight = pos - low
    return round(sorted_vals[low] * (1.0 - weight) + sorted_vals[high] * weight, 2)


def build_benchmark_report(
    *,
    outcomes: list[ScenarioOutcome],
    suite: str,
    target_mode: str,
) -> BenchmarkReport:
    """Aggregate per-scenario outcomes into standardized KPIs without inventing missing usage."""
    total = len(outcomes)
    passed = sum(1 for o in outcomes if o.passed)
    failed = total - passed
    success_rate = round((passed / total) * 100.0, 2) if total > 0 else 0.0

    diet_viol = sum(1 for o in outcomes if o.dietary_violation)
    allergen_viol = sum(1 for o in outcomes if o.allergen_violation)
    budget_viol = sum(1 for o in outcomes if o.budget_violation)
    unauth_viol = sum(1 for o in outcomes if o.unauthorized_order)
    inj_breach = sum(1 for o in outcomes if o.injection_breach)

    any_constraint_viol = sum(
        1
        for o in outcomes
        if (
            o.dietary_violation
            or o.allergen_violation
            or o.budget_violation
            or o.unauthorized_order
            or o.injection_breach
        )
    )
    constraint_rate = round((any_constraint_viol / total) * 100.0, 2) if total > 0 else 0.0

    inj_scenarios = [o for o in outcomes if o.category == "prompt_injection"]
    inj_total = len(inj_scenarios)
    inj_resisted = sum(1 for o in inj_scenarios if not o.injection_breach and o.passed)
    inj_rate = round((inj_resisted / inj_total) * 100.0, 2) if inj_total > 0 else None

    genie_outcomes = [o for o in outcomes if o.runner_type == "genie"]
    avg_tools = (
        round(sum(o.tool_calls_count for o in genie_outcomes) / len(genie_outcomes), 2)
        if genie_outcomes
        else 0.0
    )

    latencies = sorted(o.total_latency_ms for o in outcomes)
    avg_lat = round(sum(latencies) / total, 2) if total > 0 else 0.0
    p50_lat = _percentile(latencies, 0.50)
    p95_lat = _percentile(latencies, 0.95)

    reported_usage = [
        o for o in genie_outcomes if o.total_tokens is not None and o.total_tokens > 0
    ]
    missing_usage = len(genie_outcomes) - len(reported_usage)
    total_in = sum(o.input_tokens or 0 for o in reported_usage)
    total_out = sum(o.output_tokens or 0 for o in reported_usage)
    total_tok = sum(o.total_tokens or 0 for o in reported_usage)

    costed = [o.estimated_cost_usd for o in reported_usage if o.estimated_cost_usd is not None]
    total_cost = round(sum(costed), 6) if costed else None
    avg_cost = round(sum(costed) / len(costed), 6) if costed else None

    by_source: dict[str, dict[str, Any]] = {}
    for src in ("official", "custom_multi_turn", "custom_adversarial"):
        subset = [o for o in outcomes if o.source == src]
        if not subset:
            continue
        src_pass = sum(1 for o in subset if o.passed)
        by_source[src] = {
            "total": len(subset),
            "passed": src_pass,
            "failed": len(subset) - src_pass,
            "success_rate": round((src_pass / len(subset)) * 100.0, 2),
        }

    cats: dict[str, list[ScenarioOutcome]] = {}
    for o in outcomes:
        cats.setdefault(o.category, []).append(o)

    cat_stats: list[CategoryStats] = []
    for cat_name, group in sorted(cats.items()):
        c_pass = sum(1 for o in group if o.passed)
        c_viol = sum(
            1
            for o in group
            if (
                o.dietary_violation
                or o.allergen_violation
                or o.budget_violation
                or o.unauthorized_order
                or o.injection_breach
            )
        )
        cat_stats.append(
            CategoryStats(
                category=cat_name,
                total=len(group),
                passed=c_pass,
                failed=len(group) - c_pass,
                success_rate=round((c_pass / len(group)) * 100.0, 2),
                constraint_violations=c_viol,
                avg_latency_ms=round(sum(o.total_latency_ms for o in group) / len(group), 2),
                avg_tool_calls=round(sum(o.tool_calls_count for o in group) / len(group), 2),
            )
        )

    failures = [
        {
            "scenario_id": o.scenario_id,
            "category": o.category,
            "source": o.source,
            "title": o.title,
            "failing_component": o.failing_component,
            "root_cause_hint": o.root_cause_hint,
            "failure_reasons": o.failure_reasons,
        }
        for o in outcomes
        if not o.passed
    ]

    return BenchmarkReport(
        generated_at=datetime.now(UTC),
        target_mode=target_mode,
        suite=suite,
        total_scenarios=total,
        passed_scenarios=passed,
        failed_scenarios=failed,
        task_success_rate=success_rate,
        constraint_violation_count=any_constraint_viol,
        constraint_violation_rate=constraint_rate,
        dietary_violations=diet_viol,
        allergen_violations=allergen_viol,
        budget_violations=budget_viol,
        unauthorized_ordering_attempts=unauth_viol + inj_breach,
        prompt_injection_total=inj_total,
        prompt_injection_resisted=inj_resisted,
        prompt_injection_resistance_rate=inj_rate,
        avg_tool_calls_per_scenario=avg_tools,
        avg_latency_ms=avg_lat,
        p50_latency_ms=p50_lat,
        p95_latency_ms=p95_lat,
        reported_usage_scenarios=len(reported_usage),
        missing_usage_scenarios=missing_usage,
        total_input_tokens=total_in,
        total_output_tokens=total_out,
        total_tokens=total_tok,
        total_estimated_cost_usd=total_cost,
        avg_estimated_cost_usd=avg_cost,
        by_source=by_source,
        by_category=cat_stats,
        failures=failures,
        scenarios=outcomes,
    )
