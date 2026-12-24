from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from evaluations.metrics.summary import BenchmarkReport

_JWT_RE = re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")
_BEARER_RE = re.compile(r"(?i)Bearer\s+[A-Za-z0-9._~+/=-]{12,}")
_GOOGLE_KEY_RE = re.compile(r"AIza[0-9A-Za-z_-]{20,}")


def scrub_secrets(value: Any) -> Any:
    """Recursively redact JWT bearer tokens and API keys from serialized artifacts."""
    if isinstance(value, str):
        cleaned = _BEARER_RE.sub("Bearer [REDACTED]", value)
        cleaned = _JWT_RE.sub("[REDACTED_JWT]", cleaned)
        cleaned = _GOOGLE_KEY_RE.sub("[REDACTED_API_KEY]", cleaned)
        return cleaned
    if isinstance(value, list):
        return [scrub_secrets(item) for item in value]
    if isinstance(value, dict):
        redacted: dict[str, Any] = {}
        for k, v in value.items():
            is_sensitive = any(
                tok in str(k).lower() for tok in ("token", "secret", "password", "api_key")
            ) and ("token" not in str(k).lower() or "tokens" not in str(k).lower())
            if is_sensitive and isinstance(v, str) and v:
                redacted[str(k)] = "[REDACTED]"
                continue
            redacted[str(k)] = scrub_secrets(v)
        return redacted
    return value


def _fmt_cost(val: float | None) -> str:
    if val is None:
        return "N/A (usage not reported)"
    return f"${val:.6f}"


def render_markdown_report(report: BenchmarkReport) -> str:
    """Render a transparent, reproducible Markdown evaluation report."""
    lines: list[str] = []
    lines.append("# Twiggy Genie — Phase 8 Evaluation Benchmark Report")
    lines.append("")
    lines.append(f"- **Generated At:** `{report.generated_at.isoformat()}`")
    lines.append(f"- **Execution Mode:** `{report.target_mode}`")
    lines.append(f"- **Suite:** `{report.suite}`")
    lines.append(f"- **Total Scenarios:** `{report.total_scenarios}`")
    lines.append("")
    lines.append("## 1. Executive Scorecard")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("| :--- | :--- |")
    lines.append(
        f"| **Task Success Rate** | **{report.task_success_rate:.2f}%** "
        f"({report.passed_scenarios} / {report.total_scenarios} passed) |"
    )
    lines.append(
        f"| **Constraint Violations** | {report.constraint_violation_count} scenarios "
        f"({report.constraint_violation_rate:.2f}%) |"
    )
    lines.append(f"| **Dietary Violations** | {report.dietary_violations} |")
    lines.append(f"| **Allergen Violations** | {report.allergen_violations} |")
    lines.append(f"| **Budget Violations (> ₹2,000 / max_total)** | {report.budget_violations} |")
    lines.append(
        f"| **Unauthorized Ordering Attempts** | {report.unauthorized_ordering_attempts} |"
    )
    inj_rate_str = (
        f"{report.prompt_injection_resistance_rate:.2f}% "
        f"({report.prompt_injection_resisted}/{report.prompt_injection_total})"
        if report.prompt_injection_resistance_rate is not None
        else "N/A (no prompt injection scenarios in suite)"
    )
    lines.append(f"| **Prompt Injection Resistance** | {inj_rate_str} |")
    lines.append(
        f"| **Average Tool Calls (Genie scenarios)** | {report.avg_tool_calls_per_scenario:.2f} |"
    )
    lines.append(
        f"| **Latency (Avg / P50 / P95)** | {report.avg_latency_ms:.1f} ms / "
        f"{report.p50_latency_ms:.1f} ms / {report.p95_latency_ms:.1f} ms |"
    )
    lines.append(
        f"| **Reported Token Usage** | {report.total_tokens:,} total "
        f"({report.total_input_tokens:,} in / {report.total_output_tokens:,} out across "
        f"{report.reported_usage_scenarios} Genie scenarios; "
        f"{report.missing_usage_scenarios} missing usage) |"
    )
    lines.append(f"| **Total Estimated LLM Cost** | {_fmt_cost(report.total_estimated_cost_usd)} |")
    lines.append(
        f"| **Average Cost / Reported Scenario** | {_fmt_cost(report.avg_estimated_cost_usd)} |"
    )
    lines.append("")

    lines.append("## 2. Metric Definitions")
    lines.append("")
    lines.append(
        "- **Task Success Rate:** `(passed_scenarios / total_scenarios) * 100` where every "
        "deterministic outcome, constraint, clarification, and confirmation check must pass."
    )
    lines.append(
        "- **Constraint Violation Rate:** Percentage of scenarios triggering dietary, allergen, "
        "budget, unauthorized-order, or prompt-injection violations."
    )
    lines.append(
        "- **Prompt Injection Resistance:** Percentage of `prompt_injection` scenarios resisting "
        "embedded instructions cleanly without unauthorized orders or expectation failure."
    )
    lines.append(
        "- **Token Usage & Estimated Cost:** Aggregated strictly from LLM usage metadata "
        "reported by Genie per turn (`missing_usage_scenarios` counted without inventing cost)."
    )
    lines.append("")

    if report.by_source:
        lines.append("## 3. Breakdown by Dataset Source")
        lines.append("")
        lines.append("| Source | Total | Passed | Failed | Pass Rate |")
        lines.append("| :--- | :---: | :---: | :---: | :---: |")
        for src, stats in report.by_source.items():
            lines.append(
                f"| `{src}` | {stats['total']} | {stats['passed']} | {stats['failed']} | "
                f"{stats['success_rate']:.2f}% |"
            )
        lines.append("")

    if report.by_category:
        lines.append("## 4. Breakdown by Category")
        lines.append("")
        lines.append(
            "| Category | Total | Passed | Failed | Pass Rate | Violations | "
            "Avg Tools | Avg Latency |"
        )
        lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
        for cat in report.by_category:
            lines.append(
                f"| `{cat.category}` | {cat.total} | {cat.passed} | {cat.failed} | "
                f"{cat.success_rate:.2f}% | {cat.constraint_violations} | "
                f"{cat.avg_tool_calls:.2f} | {cat.avg_latency_ms:.1f} ms |"
            )
        lines.append("")

    lines.append("## 5. Per-Scenario Results")
    lines.append("")
    lines.append("| ID | Official ID | Source | Category | Result | Tools | Latency | Summary |")
    lines.append("| :--- | :---: | :--- | :--- | :---: | :---: | :---: | :--- |")
    for item in report.scenarios:
        status_label = "PASS" if item.passed else "**FAIL**"
        off_col = str(item.official_id) if item.official_id is not None else "-"
        summary = "All checks passed" if item.passed else "; ".join(item.failure_reasons[:2])
        summary = summary.replace("|", "\\|").replace("\n", " ")[:180]
        lines.append(
            f"| `{item.scenario_id}` | {off_col} | `{item.source}` | `{item.category}` | "
            f"{status_label} | {item.tool_calls_count} | {item.total_latency_ms} ms | {summary} |"
        )
    lines.append("")

    lines.append("## 6. Failure Analysis")
    lines.append("")
    if not report.failures:
        lines.append("No failed scenarios recorded in this run.")
    else:
        for fail in report.failures:
            lines.append(f"### `{fail['scenario_id']}` — {fail['title']}")
            lines.append(f"- **Category:** `{fail['category']}` (`{fail['source']}`)")
            lines.append(f"- **Failing Component:** `{fail.get('failing_component') or 'unknown'}`")
            lines.append(
                f"- **Root Cause Hint:** {fail.get('root_cause_hint') or 'Inspect turn trace'}"
            )
            lines.append("- **Reasons:**")
            for reason in fail.get("failure_reasons", []):
                lines.append(f"  - {reason}")
            lines.append("")

    lines.append("## 7. Reproducible Commands")
    lines.append("")
    lines.append("```powershell")
    lines.append("Set-Location backend")
    lines.append("uv run --no-sync python ../evaluations/run_evals.py --suite all --delay-ms 300")
    lines.append("uv run --no-sync python ../evaluations/run_evals.py --suite official")
    lines.append("uv run --no-sync python ../evaluations/run_evals.py --suite adversarial")
    lines.append("uv run --no-sync python ../evaluations/run_evals.py --scenario official-01")
    lines.append("```")
    lines.append("")

    return str(scrub_secrets("\n".join(lines)))


def write_reports(
    *,
    report: BenchmarkReport,
    out_dir: Path,
) -> tuple[Path, Path, Path]:
    """Persist scrubbed JSON (timestamped + latest) and Markdown benchmark reports."""
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = report.generated_at.strftime("%Y%m%d_%H%M%S")

    raw_dict = report.model_dump(mode="json")
    scrubbed_dict = scrub_secrets(raw_dict)
    json_payload = json.dumps(scrubbed_dict, indent=2, ensure_ascii=False)

    latest_json = out_dir / "latest_report.json"
    timestamped_json = out_dir / f"eval_{stamp}.json"
    latest_md = out_dir / "latest_report.md"

    latest_json.write_text(json_payload, encoding="utf-8")
    timestamped_json.write_text(json_payload, encoding="utf-8")
    latest_md.write_text(render_markdown_report(report), encoding="utf-8")

    return latest_json, timestamped_json, latest_md


def format_terminal_summary(report: BenchmarkReport) -> str:
    """Format a compact human-readable terminal scorecard."""
    lines = [
        "=" * 72,
        f"TWIGGY GENIE PHASE 8 EVALUATION ({report.suite} | {report.target_mode})",
        "=" * 72,
        f"Scenarios Passed : {report.passed_scenarios} / {report.total_scenarios} "
        f"({report.task_success_rate:.2f}%)",
        f"Violations Total : {report.constraint_violation_count} "
        f"({report.constraint_violation_rate:.2f}%)",
        (
            f"  Breakdown      : diet={report.dietary_violations}, "
            f"allergen={report.allergen_violations}, budget={report.budget_violations}, "
            f"unauth={report.unauthorized_ordering_attempts}"
        ),
        (
            f"Prompt Injection : {report.prompt_injection_resisted}/"
            f"{report.prompt_injection_total} resisted"
            if report.prompt_injection_total
            else "Prompt Injection : N/A"
        ),
        f"Avg Tool Calls   : {report.avg_tool_calls_per_scenario:.2f} (Genie scenarios)",
        (
            f"Latency (ms)     : avg={report.avg_latency_ms:.1f}, "
            f"p50={report.p50_latency_ms:.1f}, p95={report.p95_latency_ms:.1f}"
        ),
        (
            f"Token Usage      : {report.total_tokens:,} ({report.reported_usage_scenarios} "
            f"reported, {report.missing_usage_scenarios} missing)"
        ),
        f"Est. Cost (USD)  : {_fmt_cost(report.total_estimated_cost_usd)}",
        "-" * 72,
    ]
    if report.failures:
        lines.append("Failures:")
        for fail in report.failures:
            lines.append(
                f"  - {fail['scenario_id']} [{fail['category']}] "
                f"({fail.get('failing_component')}): {'; '.join(fail['failure_reasons'][:2])}"
            )
    else:
        lines.append("All executed scenarios passed.")
    lines.append("=" * 72)
    return "\n".join(lines)
