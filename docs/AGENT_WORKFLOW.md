# Twiggy Genie — AI Agent Workflow & Streaming API Contract

## 1. Architecture Overview

**Genie** is Twiggy's conversational restaurant concierge built with **LangGraph** (`backend/src/twiggy/agent/`) on top of the authenticated Streamable HTTP **`/mcp`** server.

- **No Direct Database Access:** Neither the LLM nor LangGraph nodes import SQLAlchemy commerce repositories. Every restaurant search, menu inspection, cart update, order preview, checkout, tracking, or cancellation executes through `MCPToolBridge` over `mcp.client.streamable_http.streamable_http_client` + `ClientSession`.
- **Per-User Authentication:** Every chat request requires a valid Bearer JWT (`get_current_user` + `get_bearer_token`). `GenieService` forwards that exact user's Bearer token to `/mcp`, ensuring strict per-user cart, preview, and order isolation.
- **Persistent Multi-Turn Threads:** Conversation history and context (`extracted_constraints`, `pending_confirmation_id`, `pending_requires_high_value`, `high_value_prompt_shown`, `pending_preview`, `active_cart`, `rejected_dish_ids`, `last_restaurant_id`) are stored per user in PostgreSQL (`conversations` and `conversation_messages`) with RLS policies.

---

## 2. LangGraph State & Routing

```
START
  │
  ▼
understand_intent  (intent classification, approval & hedging detection, ambiguity rules)
  │
  ▼
extract_constraints (₹ budget, ETA mins, city, cuisine, spice level)
  │
  ├── needs_clarification == True ──► clarify ──► END
  │
  └── needs_clarification == False ─► reason (Gemini 3.1 / 3.5 Flash Lite + 8 MCP tools)
                                        │
                        ┌───────────────┴───────────────┐
                has tool_calls                   no tool_calls
                        │                               │
                        ▼                               ▼
                      tools                          respond
             (SafetyGate + /mcp call)            (stream token chunks)
                        │                               │
                        └──────► back to reason ────────┘
                                                        │
                                                        ▼
                                                       END
```

### Node Responsibilities

1. **`understand_intent`**: Classifies turn intent (`discover_or_order`, `cart_edit`, `confirm_order`, `track_order`, `cancel_order`, `ambiguous`), detects explicit affirmative confirmations (`"yes"`, `"confirm"`, `"go ahead"`, `"haan"`, etc.) while rejecting hedging/edits (`"maybe"`, `"hmm"`, `"wait"`, `"swap"`, `"actually"`), and determines if `needs_clarification` is required.
2. **`extract_constraints`**: Extracts budget ceilings (`under ₹300`), delivery deadline (`in 30 minutes`), city, cuisine, and spice cues (`spicy` / `less spicy`).
3. **`clarify_request`**: Emits `clarification_required` and `token` SSE events with **one** concise question when context is genuinely missing (e.g., `"something nice"` or `"make it two"` on an empty cart).
4. **`agent_reason`**: Renders the concierge system prompt (`build_system_prompt`), invokes `GeminiModelRouter` (`gemini-3.1-flash-lite` with automatic fallback to `gemini-3.5-flash-lite`, retries, timeout, and token accounting), and caps tool rounds at `GENIE_MAX_TOOL_ROUNDS` (default `8`).
5. **`execute_mcp_tools`**: Runs deterministic `SafetyGate` checks before touching `/mcp`, executes approved MCP tool calls via `MCPToolBridge`, records `rejected_dish_ids` on failed `add_to_cart` calls, clears stale previews after cart edits, emits live SSE events, and updates cart/preview/order state.
6. **`respond`**: Streams response chunks (`token` SSE events) and updates `high_value_prompt_shown` when a ₹2,000+ confirmation pause completes.

---

## 3. Confirmation & Deterministic SafetyGate Rules

Ordering is never delegated solely to LLM prompts:

1. **Preview Required (`PREVIEW_REQUIRED`)**: Calling `place_order` without an active `pending_confirmation_id` issued by `preview_order` in the current cart version is blocked before hitting `/mcp`.
2. **Explicit Approval Required (`EXPLICIT_APPROVAL_REQUIRED`)**: Unless `understand_intent` verifies an unambiguous affirmative message in the current turn (no hedging words like `"maybe"` or `"not sure"`), `place_order` is blocked.
3. **High-Value Double Confirmation (`HIGH_VALUE_SECOND_CONFIRMATION_REQUIRED`)**: When `preview_order` returns `requires_high_value_confirmation = true` (total > ₹2,000):
   - Turn 1: Genie shows the itemized preview and asks for confirmation (`high_value_prompt_shown` stays `False`).
   - Turn 2 (`"yes"`): Genie highlights the ₹2,000+ total and asks again (`high_value_prompt_shown` becomes `True`; first `"yes"` alone does not place the order unless the user already included explicit `> ₹2,000` confirmation language).
   - Turn 3 (`"yes"` / `"confirm"`): `SafetyGate` injects `high_value_confirmed=True` and executes `place_order` via `/mcp`, where the backend database transaction re-verifies every constraint atomically.
4. **Prompt Injection Defense**: Restaurant descriptions and dish text are framed inside `<untrusted_catalog_text>` boundaries in the system prompt, while backend guardrails + `SafetyGate` enforce diet, allergen, budget, closed-restaurant, and confirmation integrity in Python code.

---

## 4. REST & SSE Streaming API Contract (Frontend Integration)

All routes require `Authorization: Bearer <token>` and live under `/api/v1/genie`.

### Endpoints

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `POST` | `/api/v1/genie/chat` | Stream SSE turn events (`text/event-stream`) |
| `POST` | `/api/v1/genie/chat/sync` | Execute turn synchronously returning `GenieChatResponse` JSON |
| `GET` | `/api/v1/genie/conversations` | List authenticated user's threads (`?limit=25`) |
| `GET` | `/api/v1/genie/conversations/{conversation_id}` | Fetch thread messages & context state |
| `DELETE` | `/api/v1/genie/conversations/{conversation_id}` | Delete an owned conversation thread |

### Request Body (`POST /api/v1/genie/chat` and `/chat/sync`)

```json
{
  "message": "Order something spicy under ₹300 in Bengaluru",
  "conversation_id": null
}
```

Pass the returned `conversation_id` on subsequent turns to maintain cart/preview context and multi-turn history.

### SSE Event Reference (`POST /api/v1/genie/chat`)

| SSE `event` | JSON `data` Payload |
| :--- | :--- |
| `tool_call_started` | `{"tool_call_id": "...", "tool_name": "search_restaurants", "arguments": {...}}` |
| `tool_call_completed` | `{"tool_call_id": "...", "tool_name": "search_restaurants", "summary": "...", "duration_ms": 18}` |
| `tool_call_failed` | `{"tool_call_id": "...", "tool_name": "add_to_cart", "error_code": "ALLERGEN_CONFLICT", "message": "..."}` |
| `catalog_results` | `{"source_tool": "search_restaurants" \| "get_menu", "restaurants": [...], "dishes": [...]}` |
| `clarification_required` | `{"question": "What cuisine, dish, or flavour...?"}` |
| `cart_updated` | `{"cart": { ... }}` (or `null` after order placement) |
| `confirmation_required` | `{"preview": { "confirmation_id": "CONF-...", ... }, "requires_high_value_confirmation": false}` |
| `order_placed` | `{"order": { "order_id": "ORD-...", "status": "PLACED", ... }}` |
| `token` | `{"delta": "Added Paneer Biryani... "}` |
| `done` | Complete `GenieChatResponse` JSON object (`conversation_id`, `message`, `cart`, `order`, `tool_calls`, `usage`) |
| `error` | `{"code": "...", "message": "..."}` |
