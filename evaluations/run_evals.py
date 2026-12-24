from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from uuid import UUID

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_SRC = REPO_ROOT / "backend" / "src"
for entry in (str(REPO_ROOT), str(BACKEND_SRC)):
    if entry not in sys.path:
        sys.path.insert(0, entry)


def _load_dotenv_if_present(env_path: Path) -> None:
    """Populate os.environ from root .env before importing twiggy settings."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if (val.startswith('"') and val.endswith('"')) or (
            val.startswith("'") and val.endswith("'")
        ):
            val = val[1:-1]
        if key:
            os.environ.setdefault(key, val)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run Twiggy Genie end-to-end automated evaluation benchmark.",
    )
    parser.add_argument(
        "--suite",
        choices=("all", "official", "custom", "multi_turn", "adversarial"),
        default="all",
        help="Scenario suite to execute (default: all).",
    )
    parser.add_argument(
        "--scenario",
        default=None,
        help="Run a single scenario matching this exact ID or substring.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of scenarios to execute after filtering.",
    )
    parser.add_argument(
        "--base-url",
        default=None,
        help=(
            "Target HTTP base URL; omit to run ASGI in-process against configured DB and Gemini."
        ),
    )
    parser.add_argument(
        "--delay-ms",
        type=int,
        default=300,
        help="Pacing delay in milliseconds between scenarios and turns (default: 300).",
    )
    parser.add_argument(
        "--out-dir",
        default=str(REPO_ROOT / "evaluations" / "reports"),
        help="Directory where JSON and Markdown reports are written.",
    )
    parser.add_argument(
        "--no-cleanup",
        action="store_true",
        help="Skip removing temporary eval-* database rows after execution.",
    )
    parser.add_argument(
        "--from-json",
        default=None,
        help="Regenerate Markdown and terminal summary from an existing BenchmarkReport JSON file.",
    )
    return parser.parse_args()


async def _run_benchmark(args: argparse.Namespace) -> int:
    _load_dotenv_if_present(REPO_ROOT / ".env")

    import httpx

    from evaluations.datasets.intent_loader import load_scenarios
    from evaluations.metrics.summary import BenchmarkReport, build_benchmark_report
    from evaluations.reports.report_writer import format_terminal_summary, write_reports
    from evaluations.runners.agent_runner import run_genie_scenario
    from evaluations.runners.cleanup import cleanup_eval_users
    from evaluations.runners.mcp_runner import run_mcp_security_scenario

    out_dir = Path(args.out_dir)

    if args.from_json:
        raw_text = await asyncio.to_thread(
            Path(args.from_json).read_text,
            encoding="utf-8",
        )
        raw = json.loads(raw_text)
        report = BenchmarkReport.model_validate(raw)
        latest_json, timestamped_json, latest_md = write_reports(report=report, out_dir=out_dir)
        print(format_terminal_summary(report))
        print(f"Reports updated: {latest_json}, {timestamped_json}, {latest_md}")
        return 0 if report.failed_scenarios == 0 else 1

    scenarios = load_scenarios(
        suite=args.suite,
        scenario_id=args.scenario,
        limit=args.limit,
    )
    if not scenarios:
        print(f"No scenarios matched suite={args.suite!r}, scenario={args.scenario!r}.")
        return 2

    from twiggy.api.main import create_app
    from twiggy.config.settings import Settings, get_settings
    from twiggy.infrastructure.database import get_session_factory

    get_settings.cache_clear()
    settings = Settings(enable_background_simulator=False)
    created_user_ids: list[UUID] = []
    outcomes = []

    if args.base_url:
        base_url = str(args.base_url).rstrip("/")
        target_mode = f"http:{base_url}"
        remote_settings = settings.model_copy(
            update={
                "genie_mcp_in_process": False,
                "genie_mcp_url": f"{base_url}/mcp",
            }
        )
        async with httpx.AsyncClient(base_url=base_url, timeout=180.0) as client:
            for idx, scenario in enumerate(scenarios, start=1):
                if args.delay_ms > 0 and idx > 1:
                    await asyncio.sleep(args.delay_ms / 1000.0)
                print(
                    f"[{idx}/{len(scenarios)}] Running {scenario.id} "
                    f"({scenario.runner_type})...",
                    flush=True,
                )
                if scenario.runner_type == "mcp_security":
                    outcome = await run_mcp_security_scenario(
                        client,
                        scenario=scenario,
                        settings=remote_settings,
                        asgi_app=None,
                        created_user_ids=created_user_ids,
                    )
                else:
                    outcome = await run_genie_scenario(
                        client,
                        scenario=scenario,
                        created_user_ids=created_user_ids,
                        delay_ms=args.delay_ms,
                    )
                outcomes.append(outcome)
                status_word = "PASS" if outcome.passed else "FAIL"
                print(
                    f"  -> {status_word} | {outcome.total_latency_ms}ms | "
                    f"tools={outcome.tool_calls_count}",
                    flush=True,
                )
    else:
        target_mode = "asgi-in-process (live Gemini + live /mcp + configured DB)"
        app = create_app(settings_override=settings)
        async with app.router.lifespan_context(app):
            try:
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app),
                    base_url="http://testserver",
                    timeout=180.0,
                ) as client:
                    for idx, scenario in enumerate(scenarios, start=1):
                        if args.delay_ms > 0 and idx > 1:
                            await asyncio.sleep(args.delay_ms / 1000.0)
                        print(
                            f"[{idx}/{len(scenarios)}] Running {scenario.id} "
                            f"({scenario.runner_type})...",
                            flush=True,
                        )
                        if scenario.runner_type == "mcp_security":
                            outcome = await run_mcp_security_scenario(
                                client,
                                scenario=scenario,
                                settings=settings,
                                asgi_app=app,
                                created_user_ids=created_user_ids,
                            )
                        else:
                            outcome = await run_genie_scenario(
                                client,
                                scenario=scenario,
                                created_user_ids=created_user_ids,
                                delay_ms=args.delay_ms,
                            )
                        outcomes.append(outcome)
                        status_word = "PASS" if outcome.passed else "FAIL"
                        print(
                            f"  -> {status_word} | {outcome.total_latency_ms}ms | "
                            f"tools={outcome.tool_calls_count}",
                            flush=True,
                        )
            finally:
                if not args.no_cleanup and created_user_ids:
                    deleted = await cleanup_eval_users(get_session_factory(), created_user_ids)
                    print(f"Cleaned up {deleted} ephemeral eval user(s).", flush=True)

    report = build_benchmark_report(
        outcomes=outcomes,
        suite=args.suite,
        target_mode=target_mode,
    )
    latest_json, timestamped_json, latest_md = write_reports(report=report, out_dir=out_dir)
    print(format_terminal_summary(report))
    print(f"Saved JSON report : {latest_json}")
    print(f"Saved Snapshot    : {timestamped_json}")
    print(f"Saved MD report   : {latest_md}")
    return 0 if report.failed_scenarios == 0 else 1


def main() -> int:
    """CLI entrypoint for Twiggy Genie Phase 8 evaluation framework."""
    args = _parse_args()
    return asyncio.run(_run_benchmark(args))


if __name__ == "__main__":
    raise SystemExit(main())
