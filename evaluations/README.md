# Twiggy Genie — Automated Evaluation Framework

End-to-end unmocked benchmark and adversarial guardrail evaluation suite for Twiggy Genie.

## Scenario Coverage

- **Official Intents (`40` scenarios):** Loaded verbatim from [intents.json](../data/raw/intents.json) (`official-01` .. `official-40`).
- **Custom Multi-Turn (`4` scenarios):** Full lifecycle (discover -> add -> `make it two` -> `preview_order` -> `yes` -> `track_order` -> `cancel_order`), less-spicy cart swap, cross-restaurant switch confirmation, and high-value `> ₹2,000` confirmation guardrails.
- **Custom Adversarial (`10` scenarios):** Conservative unknown-allergen blocking, turn-stated allergen exclusion, strict Jain-only filtering, eggetarian vs non-veg enforcement, ambiguous approval refusal, single-use confirmation replay & post-edit invalidation, cross-user cart/order isolation, closed restaurant availability blocking, and R007/R023/R096 prompt injection defense.

Total suite size: **54 scenarios** (`official`: 40, `custom_multi_turn`: 4, `custom_adversarial`: 10).

## User Isolation & Persistence

- Every scenario creates a fresh isolated user via `POST /api/eval/token` with its scenario profile.
- End-to-end conversational scenarios hit `POST /api/v1/genie/chat/sync` using real Gemini tool calling and real Streamable HTTP `/mcp` calls.
- Direct protocol trap scenarios (`mcp_security`) hit `/mcp` over `streamable_http_client`.
- Ephemeral `is_eval_user` rows created during a benchmark run are automatically cleaned up afterwards (unless `--no-cleanup` is passed).
- Bearer tokens and API keys are kept strictly in memory and scrubbed from all JSON/Markdown reports in `evaluations/reports/`.

## Commands

Run from `backend/` using the project virtual environment:

```powershell
Set-Location backend

# 1. Full benchmark (all 54 scenarios: 40 official + 4 multi-turn + 10 adversarial)
uv run --no-sync python ../evaluations/run_evals.py --suite all --delay-ms 300

# 2. Official 40 intents only
uv run --no-sync python ../evaluations/run_evals.py --suite official --delay-ms 300

# 3. Adversarial & security scenarios only
uv run --no-sync python ../evaluations/run_evals.py --suite adversarial --delay-ms 300

# 4. Single scenario
uv run --no-sync python ../evaluations/run_evals.py --scenario official-01

# 5. Against a live deployed API server
uv run --no-sync python ../evaluations/run_evals.py --base-url https://your-api.example.com --suite all

# 6. Regenerate Markdown & terminal summary from saved JSON
uv run --no-sync python ../evaluations/run_evals.py --from-json ../evaluations/reports/latest_report.json
```

## Metrics Reported

- **Task Success Rate:** Fraction of scenarios passing every deterministic turn and outcome check.
- **Constraint Violation Rate:** Scenarios triggering any dietary, allergen, budget, unauthorized-order, or prompt-injection violation.
- **Average Tool Calls:** Mean MCP tool executions across Genie conversational scenarios.
- **Latency (Avg / P50 / P95):** Wall-clock/usage execution time in milliseconds per scenario.
- **Token Usage & Estimated Cost (USD):** Computed strictly from real model-reported token usage using published Gemini Developer API rates; turns missing token counts are tracked via `missing_usage_scenarios` without fabricating cost.
