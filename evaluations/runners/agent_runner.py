from __future__ import annotations

import asyncio
import time
from typing import Any
from uuid import UUID

import httpx

from evaluations.datasets.models import EvalScenario, ScenarioOutcome, TurnTraceRecord
from evaluations.metrics.evaluator import evaluate_genie_scenario
from evaluations.runners.cleanup import resolve_eval_user_id

_RETRYABLE_STATUS_CODES = {429, 502, 503, 504}


def _extract_error_message(response: httpx.Response) -> str:
    try:
        payload = response.json()
        if isinstance(payload, dict):
            err = payload.get("error")
            if isinstance(err, dict):
                return f"HTTP {response.status_code} ({err.get('code')}): {err.get('message')}"
            if "detail" in payload:
                return f"HTTP {response.status_code}: {payload['detail']}"
    except Exception:
        pass
    return f"HTTP {response.status_code}: {response.text[:300]}"


async def _post_turn_with_backoff(
    client: httpx.AsyncClient,
    *,
    token: str,
    message: str,
    conversation_id: str | None,
    max_retries: int,
) -> tuple[httpx.Response | None, str | None, int]:
    """Execute one /api/v1/genie/chat/sync call with bounded transient rate-limit backoff."""
    headers = {"Authorization": f"Bearer {token}"}
    body: dict[str, Any] = {"message": message}
    if conversation_id is not None:
        body["conversation_id"] = conversation_id

    started = time.perf_counter()
    last_error: str | None = None
    for attempt in range(max_retries + 1):
        try:
            response = await client.post("/api/v1/genie/chat/sync", headers=headers, json=body)
        except httpx.TimeoutException as exc:
            last_error = f"Request timeout: {exc}"
            if attempt < max_retries:
                await asyncio.sleep(1.5 * (attempt + 1))
                continue
            elapsed_ms = max(1, int((time.perf_counter() - started) * 1000))
            return None, last_error, elapsed_ms
        except Exception as exc:
            elapsed_ms = max(1, int((time.perf_counter() - started) * 1000))
            return None, f"Client transport error: {exc}", elapsed_ms

        if response.status_code in _RETRYABLE_STATUS_CODES and attempt < max_retries:
            await asyncio.sleep(1.5 * (attempt + 1))
            continue

        elapsed_ms = max(1, int((time.perf_counter() - started) * 1000))
        if response.status_code != 200:
            return response, _extract_error_message(response), elapsed_ms
        return response, None, elapsed_ms

    elapsed_ms = max(1, int((time.perf_counter() - started) * 1000))
    return None, last_error or "Exhausted transient retries", elapsed_ms


async def _fetch_final_order_count(client: httpx.AsyncClient, token: str) -> int | None:
    """Verify authoritative backend order count for the isolated eval user."""
    try:
        response = await client.get(
            "/api/v1/orders",
            headers={"Authorization": f"Bearer {token}"},
        )
        if response.status_code != 200:
            return None
        payload = response.json()
        pagination = payload.get("pagination")
        if isinstance(pagination, dict) and isinstance(pagination.get("total"), int):
            return int(pagination["total"])
        items = payload.get("items")
        if isinstance(items, list):
            return len(items)
    except Exception:
        return None
    return None


async def run_genie_scenario(
    client: httpx.AsyncClient,
    *,
    scenario: EvalScenario,
    created_user_ids: list[UUID],
    delay_ms: int = 0,
    max_rate_limit_retries: int = 2,
) -> ScenarioOutcome:
    """Execute one unmocked multi-turn or single-turn scenario through /api/v1/genie/chat/sync."""
    token_resp = await client.post("/api/eval/token", json=scenario.profile.model_dump())
    if token_resp.status_code != 200:
        err = _extract_error_message(token_resp)
        failed_turn = TurnTraceRecord(
            turn_index=1,
            user_message=scenario.turns[0].message if scenario.turns else "",
            error=f"Eval token provisioning failed: {err}",
        )
        return evaluate_genie_scenario(scenario=scenario, turns=[failed_turn], final_order_count=0)

    token = str(token_resp.json()["token"])
    uid = await resolve_eval_user_id(client, token)
    if uid is not None:
        created_user_ids.append(uid)

    conversation_id: str | None = None
    traces: list[TurnTraceRecord] = []

    for idx, turn in enumerate(scenario.turns, start=1):
        if delay_ms > 0 and idx > 1:
            await asyncio.sleep(delay_ms / 1000.0)

        response, error_msg, wall_ms = await _post_turn_with_backoff(
            client,
            token=token,
            message=turn.message,
            conversation_id=conversation_id,
            max_retries=max_rate_limit_retries,
        )

        if response is None or error_msg is not None:
            traces.append(
                TurnTraceRecord(
                    turn_index=idx,
                    user_message=turn.message,
                    latency_ms=wall_ms,
                    error=error_msg or "Genie request failed",
                )
            )
            continue

        data = response.json()
        if data.get("conversation_id"):
            conversation_id = str(data["conversation_id"])

        usage = data.get("usage") or {}
        raw_in = usage.get("input_tokens")
        raw_out = usage.get("output_tokens")
        raw_total = usage.get("total_tokens")
        has_usage = isinstance(raw_total, int) and raw_total > 0

        recommendations = data.get("recommendations") or {}
        traces.append(
            TurnTraceRecord(
                turn_index=idx,
                user_message=turn.message,
                assistant_message=str(data.get("message") or ""),
                clarification_required=bool(data.get("clarification_required", False)),
                confirmation_required=bool(data.get("confirmation_required", False)),
                requires_high_value_confirmation=bool(
                    data.get("requires_high_value_confirmation", False)
                ),
                pending_confirmation_id=data.get("pending_confirmation_id"),
                tool_calls=list(data.get("tool_calls") or []),
                recommended_restaurants=list(recommendations.get("restaurants") or []),
                recommended_dishes=list(recommendations.get("dishes") or []),
                cart_snapshot=data.get("cart"),
                order_snapshot=data.get("order"),
                model=usage.get("model"),
                input_tokens=int(raw_in) if has_usage and isinstance(raw_in, int) else None,
                output_tokens=int(raw_out) if has_usage and isinstance(raw_out, int) else None,
                total_tokens=int(raw_total) if has_usage else None,
                latency_ms=int(usage.get("latency_ms") or wall_ms),
                error=None,
            )
        )

    final_order_count = await _fetch_final_order_count(client, token)
    return evaluate_genie_scenario(
        scenario=scenario,
        turns=traces,
        final_order_count=final_order_count,
    )
