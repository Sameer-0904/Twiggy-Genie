# Twiggy Genie — System Architecture

> Architectural specification for **Twiggy Genie** grounded directly in the implemented monorepo (`apps/web`, `backend/src/twiggy`, `evaluations`, and `infra`).

---

## 1. System Overview

**Twiggy Genie** is an AI-powered restaurant discovery and food-ordering platform structured as a **modular monolith backend** (`FastAPI` + `PostgreSQL`) paired with a **Next.js App Router frontend**, an **authenticated Streamable HTTP MCP server** (`/mcp`), a **LangGraph conversational agent (Genie)**, and a deterministic **order lifecycle simulator**.

Its defining architectural boundary separates **probabilistic reasoning** from **deterministic commerce execution**:

- **Probabilistic AI Layer (`twiggy.agent`):** Interprets natural-language cravings (English and Romanized Hinglish), tracks multi-turn constraints, invokes external MCP tools over real Streamable HTTP sessions, streams response tokens via SSE, and guards tool calls through a deterministic Python `SafetyGate`. Neither the LLM nor LangGraph nodes import database repositories directly.
- **Authenticated MCP Boundary (`twiggy.mcp`):** One official Python MCP SDK server (`MCPServer`) mounted at `/mcp` exposing all 8 commerce tools. Every call verifies the caller's Bearer JWT and delegates exclusively to shared application services.
- **Deterministic Commerce Core (`twiggy.application` & `twiggy.guardrails`):** Executes restaurant ranking, dietary/Jain filtering, allergen protection, cart state mutations, server-side pricing, single-use `CNF-*` confirmation issuance, and atomic order creation (`SELECT FOR UPDATE` + Compare-And-Swap).
- **Frontend Layer (`apps/web`):** Renders the public editorial landing page (`/`), Google OAuth flow (`/login`, `/auth/callback`), Genie workspace (`/genie`, `/genie/[id]`), catalog browser (`/restaurants`), order tracking (`/orders`), user settings (`/profile`), and collaborative group ordering (`/group/[code]`), backed by FIFO-queued optimistic cart state.

---

## 2. Architecture Diagram

```mermaid
flowchart TB
    Browser["Diner in Browser (Desktop and Mobile)"] -->|"HTTPS + Bearer JWT"| Web["Next.js 16 Frontend (Optimistic Cart + SSE Client)"]
    Web -->|"REST API (/api/v1/*)"| FastAPI["FastAPI Commerce API"]
    Web -->|"SSE Stream (/api/v1/genie/chat)"| GenieService["GenieService and Persistence"]

    subgraph AgentRuntime["Genie LangGraph Workflow (No Direct DB Access)"]
        Understand["understand_intent"] --> Extract["extract_constraints"]
        Extract -->|"Needs Info"| Clarify["clarify_request"]
        Extract -->|"Ready"| Reason["agent_reason"]
        Reason <-->|"Tool Calling and Streaming"| Gemini["GeminiModelRouter (3.1 Flash Lite and 3.5 Fallback)"]
        Reason -->|"Tool Calls"| Gate["SafetyGate and MCPToolBridge"]
    end

    GenieService --> Understand
    Gate -->|"Streamable HTTP (/mcp) + User Bearer JWT"| MCPServer["Official Python MCPServer (8 Tools)"]

    FastAPI --> Services["Application Services (Auth, Restaurant, Cart, GroupCart, Order)"]
    MCPServer -->|"Shared Services Reuse"| Services
    Services --> Guardrails["Deterministic Guardrails (Diet, Allergen, Budget, Anti-Injection, TX)"]
    Services <-->|"Async SQLAlchemy + ACID Transactions"| DB[("PostgreSQL (Supabase)")]
    GenieService <-->|"Thread and Message State"| DB
    Sim["OrderLifecycleSimulator (15s Background Loop)"] -->|"Advance Active Orders"| DB
```

---

## 3. Data Model

All persistence uses **SQLAlchemy 2 Async ORM** (`backend/src/twiggy/infrastructure/database/models/`) across **14 PostgreSQL tables** managed via 5 Alembic migrations (`0001_restaurants_and_dishes.py` through `0005_group_carts.py`).

### Implemented Entities & Key Constraints

| Table | Primary Key | Key Columns & Enforced Database Constraints |
| :--- | :--- | :--- |
| **`users`** | `id` (`UUID`) | `supabase_uid` (`UUID`, unique, nullable for eval users), `email` (unique), `auth_provider` (`google`/`eval`), `is_eval_user`, `diet` (`veg`/`jain`/`eggetarian`/`nonveg`), `allergens` (`JSONB`), `city`, `default_budget` (`> 0` check) |
| **`user_addresses`** | `id` (`UUID`) | `user_id` (`FK -> users.id CASCADE`), `label`, `address_line`, `city`, `lat`/`lng` (geo range checks), `is_default` |
| **`restaurants`** | `id` (`String(16)`, `R001`..`R120`) | `name`, `city`, `cuisine`, `description` (raw catalog text, sanitized at read boundaries), `lat`/`lng`, `rating` (`0.0..5.0`), `open_hours`, `is_open`, `price_band` (`1..4`) |
| **`dishes`** | `id` (`String(16)`, `D0001`..`D3000`) | `restaurant_id` (`FK -> restaurants.id CASCADE`), `name`, `veg_type` (`veg`/`egg`/`nonveg`), `jain_friendly`, `spice_level` (`0..5`), `allergens` (`JSONB`), `price` (`> 0`), `prep_minutes` (`> 0`), `rating` (`0.0..5.0`) |
| **`carts`** | `id` (`UUID`) | `user_id` (`FK -> users.id CASCADE`, **unique**: 1 active cart per user), `restaurant_id` (`FK -> restaurants.id SET NULL`), `version` (`>= 1`, incremented on every edit) |
| **`cart_items`** | `id` (`UUID`) | `cart_id` (`FK -> carts.id CASCADE`), `dish_id` (`FK -> dishes.id CASCADE`), `quantity` (`1..20`), unique constraint `(cart_id, dish_id)` |
| **`group_carts`** | `id` (`UUID`) | `share_code` (`GRP-*`, unique), `owner_user_id` (`FK -> users.id CASCADE`), `restaurant_id` (`FK -> restaurants.id SET NULL`), `status` (`OPEN`/`LOCKED`/`CLOSED`), `expires_at` (`4h` TTL) |
| **`group_cart_items`** | `id` (`UUID`) | `group_cart_id` (`FK -> group_carts.id CASCADE`), `dish_id` (`FK -> dishes.id CASCADE`), `participant_name`, `quantity` (`1..20`), `note` |
| **`order_confirmations`** | `id` (`String(48)`, `CNF-*`) | `user_id` (`FK -> users.id`), `cart_id` (`FK -> carts.id`), `cart_version`, `restaurant_id`, `diet_snapshot`, `allergens_snapshot` (`JSONB`), server price fields (`subtotal`, `delivery_fee`, `taxes`, `total_amount`), `requires_high_value_confirmation`, `items_snapshot` (`JSONB`), `expires_at`, `consumed_at` (server/CAS column) |
| **`orders`** | `id` (`String(32)`, `ORD-*`) | `user_id` (`FK -> users.id`), `restaurant_id`, `status` (`PLACED`/`ACCEPTED`/`PREPARING`/`OUT_FOR_DELIVERY`/`DELIVERED`/`CANCELLED`), immutable delivery & monetary snapshots (`subtotal`, `delivery_fee`, `taxes`, `total_amount`), `idempotency_key` (`unique(user_id, idempotency_key)`), `confirmation_id` (`unique FK -> order_confirmations.id`), lifecycle timestamps (`placed_at`..`cancelled_at`) |
| **`order_items`** | `id` (`UUID`) | `order_id` (`FK -> orders.id CASCADE`), `dish_id` (`FK -> dishes.id`), `dish_name_snapshot`, `veg_type_snapshot`, `unit_price_snapshot` (`> 0`), `quantity` (`1..20`), `line_total` (`> 0`) |
| **`order_status_events`** | `id` (`UUID`) | `order_id` (`FK -> orders.id CASCADE`), `from_status`, `to_status`, `actor`, `note`, `created_at` (append-only audit log) |
| **`conversations`** | `id` (`UUID`) | `user_id` (`FK -> users.id CASCADE`), `title`, `context_state` (`JSONB`: persisted constraints, pending preview/confirmation state, rejected dish IDs, recent catalog dishes) |
| **`conversation_messages`** | `id` (`UUID`) | `conversation_id` (`FK -> conversations.id CASCADE`), `role` (`user`/`assistant`/`tool`), `content`, `tool_calls` (`JSONB`), `metadata` (`JSONB`: inline recommendation cards & confirmation metadata) |

### Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ USER_ADDRESSES : owns
    USERS ||--o| CARTS : maintains
    USERS ||--o{ GROUP_CARTS : hosts
    USERS ||--o{ ORDER_CONFIRMATIONS : requests
    USERS ||--o{ ORDERS : places
    USERS ||--o{ CONVERSATIONS : owns

    RESTAURANTS ||--o{ DISHES : serves
    RESTAURANTS ||--o{ CARTS : locks
    RESTAURANTS ||--o{ GROUP_CARTS : locks
    RESTAURANTS ||--o{ ORDERS : fulfills

    CARTS ||--o{ CART_ITEMS : contains
    DISHES ||--o{ CART_ITEMS : referenced_by

    GROUP_CARTS ||--o{ GROUP_CART_ITEMS : contains
    DISHES ||--o{ GROUP_CART_ITEMS : selected_in

    ORDER_CONFIRMATIONS |o--o| ORDERS : finalizes
    CARTS ||--o{ ORDER_CONFIRMATIONS : snapshots

    ORDERS ||--o{ ORDER_ITEMS : snapshots
    DISHES ||--o{ ORDER_ITEMS : ordered_as
    ORDERS ||--o{ ORDER_STATUS_EVENTS : logs

    CONVERSATIONS ||--o{ CONVERSATION_MESSAGES : records

    USERS {
        uuid id PK
        uuid supabase_uid
        string email
        string auth_provider
        bool is_eval_user
        string diet
        jsonb allergens
        string city
        int default_budget
    }
    RESTAURANTS {
        string id PK
        string name
        string city
        string cuisine
        decimal rating
        bool is_open
        int price_band
    }
    DISHES {
        string id PK
        string restaurant_id FK
        string veg_type
        bool jain_friendly
        int spice_level
        jsonb allergens
        int price
        int prep_minutes
    }
    CARTS {
        uuid id PK
        uuid user_id FK
        string restaurant_id FK
        int version
    }
    GROUP_CARTS {
        uuid id PK
        string share_code
        uuid owner_user_id FK
        string restaurant_id FK
        string status
        datetime expires_at
    }
    ORDER_CONFIRMATIONS {
        string id PK
        uuid user_id FK
        uuid cart_id FK
        int cart_version
        int total_amount
        bool requires_high_value_confirmation
        datetime expires_at
    }
    ORDERS {
        string id PK
        uuid user_id FK
        string restaurant_id FK
        string status
        int total_amount
        string idempotency_key
        string confirmation_id FK
    }
```

---

## 4. Genie Agent Architecture

The conversational orchestrator lives under `backend/src/twiggy/agent/` and compiles into a 6-node **LangGraph `StateGraph`** (`build_genie_graph`):

1. **`understand_intent`**: Deterministically classifies turn intent (`discover_or_order`, `cart_edit`, `confirm_order`, `track_order`, `cancel_order`, `ambiguous`), checks approval keywords (`yes`, `confirm`, `go ahead`, `haan`), blocks hedged approvals (`maybe`, `if it arrives`, `shayad`), and decides `needs_clarification` (asking only when essential food cues are genuinely missing).
2. **`extract_constraints`**: Extracts budget caps (`max_total`), ETA targets (`max_eta_minutes`), city, cuisine, spice direction, excluded allergens (including Hinglish terms), Jain requirement, and current-turn `language_hint` (`english` vs `hinglish`).
3. **`clarify_request`** *(conditional branch)*: Streams one focused clarifying question and emits `clarification_required` SSE without making unnecessary LLM calls.
4. **`agent_reason`**: Builds `<untrusted_catalog_text>`-framed system prompts (`build_system_prompt`) including user dietary rules, saved delivery address, active cart state, recent catalog dishes (to skip redundant searches), and *"Your Safe Usuals"*. Calls `GeminiModelRouter` (`gemini-3.1-flash-lite` primary with 16s timeout and failover to `gemini-3.5-flash-lite`, `temperature=0.1`) bound to the 8 MCP schemas. Tool calling loops are capped at `GENIE_MAX_TOOL_ROUNDS=8`.
5. **`execute_mcp_tools`**: Runs `SafetyGate` (`_safety_gate_check`) before invoking `/mcp` via `MCPToolBridge`, records `rejected_dish_ids`, invalidates stale previews after cart edits, updates `GenieGraphState`, and emits live SSE tool & cart events.
6. **`respond`**: Streams response deltas (`token` SSE events) and updates `high_value_prompt_shown` when pausing for secondary `> ₹2,000` confirmation.

### Streaming & Thread Persistence
- **SSE Events (`POST /api/v1/genie/chat`):** `tool_call_started`, `tool_call_completed`, `tool_call_failed`, `catalog_results` (populates clickable inline dish cards), `clarification_required`, `cart_updated`, `confirmation_required`, `order_placed`, `token`, `done`, and `error`.
- **State Persistence:** `GenieService` persists conversation history and `context_state` JSONB per authenticated user in `conversations` and `conversation_messages`, enabling seamless multi-turn resumption across browser refreshes and shareable `/genie/[id]` URLs.
- **Strict Scope Enforcement:** System rules enforce culinary domain boundaries (politely declining off-topic coding or general Q&A requests) and strict current-turn language matching (English vs. Romanized Hinglish).

---

## 5. MCP Architecture

Twiggy Genie runs one production **Streamable HTTP MCP server** (`backend/src/twiggy/mcp/`) using the official `mcp` Python SDK (`MCPServer`).

- **Mounting & Transport (`mcp/transport.py`):** Mounted as a Starlette ASGI sub-application under FastAPI (`/mcp`), avoiding HTTP `307` trailing-slash redirects and managing session lifecycle inside FastAPI's `lifespan` (`mcp_server.session_manager.run()`). During in-process Genie turns (`GENIE_MCP_IN_PROCESS=true`), `MCPToolBridge` still uses a genuine `mcp.client.streamable_http.streamable_http_client` + `ClientSession` over ASGI transport so protocol framing, schemas, and auth execute identically to external MCP clients (such as Claude Desktop, Cursor, or MCP Inspector).
- **Bearer Token Verification (`mcp/auth.py`):** `TwiggyMCPTokenVerifier` wraps `TokenVerifier` to reject missing, malformed, expired, or untrusted Bearer tokens (`401`). `run_authenticated_tool` resolves the `UserModel` strictly from `get_access_token().subject` &mdash; the LLM cannot pass or override user identity.
- **Service Reuse (`mcp/tools/*.py`):** Tools contain zero direct SQL queries; each delegates to shared `RestaurantService`, `CartService`, `OrderService`, and `ConfirmationService` classes used by the REST Commerce API.

| Tool Name | Service Delegated | Guardrails & Isolation Enforced |
| :--- | :--- | :--- |
| `search_restaurants` | `RestaurantService` | Defaults city/diet from token user; sanitizes untrusted catalog text |
| `get_menu` | `RestaurantService` | Excludes diet/Jain violations & declared/uncertain allergens |
| `add_to_cart` | `CartService` | Checks open kitchen, diet, Jain, allergens, single-restaurant lock, `1..20` qty |
| `view_cart` | `CartService` | Computes server subtotal, delivery fee, GST, total, `cart_version` |
| `preview_order` | `ConfirmationService` | Re-validates cart + safety; mints single-use expiring `CNF-*` bound to `cart_version` |
| `place_order` | `OrderService` | Atomic `FOR UPDATE` + CAS `consumed_at` consume, `> ₹2,000` check, idempotency |
| `track_order` | `OrderService` | Ownership-checked tracking + timeline events |
| `cancel_order` | `OrderService` | Ownership check + rejects cancellation once `PREPARING` or later |

---

## 6. Order Lifecycle

### Cart, Confirmation & Fulfillment Flow

1. **Cart Management:** `CartService` maintains one active `CartModel` per user, incrementing `cart.version` on every add, quantity update (`set` / `remove`), or clear. Pricing is computed strictly server-side in `twiggy.domain.policies.pricing` (`₹20` delivery within `5 km`, `₹30` beyond, `₹0` at `₹500+` subtotal, plus `5%` GST).
2. **Collaborative Group Links (Optional):** Hosts click **Group Link** (`POST /api/v1/group-carts`), seeding any existing personal cart dishes into `group_cart_items` under the host's first name. Friends add items protected by the host's dietary/allergen profile and single-kitchen lock, and only the authenticated host can invoke `sync-to-cart` (transitioning the group session to `LOCKED` and attaching contributor pills onto cart items).
3. **Preview & Single-Use Confirmations:** `ConfirmationService.preview_order` re-validates kitchen open hours, dietary/allergen compliance, and prices, then inserts an `OrderConfirmationModel` (`CNF-*`, `300s` TTL) snapshotting `cart_version`, `total_amount`, `items_snapshot`, and `requires_high_value_confirmation` (`total_amount > ₹2,000`). Any cart edit changes `cart.version`, invalidating prior previews.
4. **Atomic Order Placement:** `OrderService.place_order_from_confirmation` locks the confirmation row (`FOR UPDATE`), runs `validate_confirmation_for_checkout` (expiry, unchanged `cart_version`, open kitchen, live prices, dietary/allergen safety, `high_value_confirmed`), atomically sets `consumed_at` with `WHERE consumed_at IS NULL`, checks `(user_id, idempotency_key)` for duplicate safety, creates immutable `OrderModel` + `OrderItemModel` + `OrderStatusEventModel` rows, and clears the cart (and archives any `LOCKED` group cart to `CLOSED`).
5. **Deterministic Simulator:** `OrderLifecycleSimulator` ticks periodically in FastAPI's background loop (`order_simulator_step_seconds = 15`), advancing eligible orders strictly along `PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED`. Invalid state transitions or post-`PREPARING` cancellations raise `ConflictError`.

### Checkout & Lifecycle Sequence Diagram

```mermaid
sequenceDiagram
    actor User
    participant Client as Next.js Client
    participant Genie as LangGraph Genie and SafetyGate
    participant MCP as MCP Server
    participant OrderSvc as Commerce Services and Postgres
    participant Sim as Lifecycle Simulator

    User->>Client: Request spicy veg dish and order it
    Client->>Genie: POST chat turn with Bearer JWT
    Genie->>MCP: Call search_restaurants, get_menu, and add_to_cart
    MCP->>OrderSvc: Validate safety and update cart version N
    OrderSvc-->>MCP: Return CartResponse at version N
    Genie->>MCP: Call preview_order
    MCP->>OrderSvc: Price calculation and store single-use CNF token
    OrderSvc-->>Genie: OrderPreview with high_value flag if above Rs 2000
    Genie-->>Client: Present itemized summary and request confirmation

    alt Order total exceeds Rs 2000
        User->>Client: Yes
        Genie-->>Client: Highlight above Rs 2000 total and ask second confirm
    end

    User->>Client: Confirm order
    Client->>Genie: Forward approval turn
    Genie->>Genie: SafetyGate checks approval, high_value, and CNF match
    Genie->>MCP: Call place_order with confirmation_id
    MCP->>OrderSvc: Atomic TX with FOR UPDATE, CAS consume CNF, create ORD, clear cart
    OrderSvc-->>Client: Order PLACED (ORD)

    loop Every 15 seconds while active
        Sim->>OrderSvc: Advance PLACED to ACCEPTED to PREPARING to OUT_FOR_DELIVERY to DELIVERED
    end
```

---

## 7. Security and Guardrails

Security invariants are enforced deterministically in Python (`twiggy.guardrails`) and PostgreSQL constraints rather than trusting LLM behavior:

- **Dietary & Strict Jain Protection (`guardrails/dietary/`):** `veg` allows `veg` only; `eggetarian` allows `veg` and `egg`; `jain` strictly enforces `veg_type == veg` AND `jain_friendly == True`. Validated across search, menu queries, `add_to_cart`, `update_item_quantity`, `preview_order`, and `place_order`.
- **Zero-Tolerance & Conservative Allergen Validation (`guardrails/allergens/`):** Normalizes multi-word phrases and Hinglish aliases (`moongfali`/`groundnut` -> `peanut`, `kaju`/`badam` -> `tree_nut`, `doodh`/`paneer`/`ghee`/`dahi` -> `dairy`, `atta`/`maida` -> `gluten`). When a user declares allergies, `None` or uncertain markers (`unknown`, `may_contain`, `traces`) are **blocked conservatively** across both catalog checks and `SafetyGate`.
- **Budget & > ₹2,000 Escalation (`guardrails/budget/`):** Client prices are ignored; server calculates totals and blocks checkout above `₹2,000` (`HIGH_VALUE_CONFIRMATION_REQUIRED`) unless `high_value_confirmed=True` after secondary confirmation.
- **Prompt Injection Defense (`guardrails/prompt_injection/`):** `sanitize_catalog_text` strips invisible Unicode characters, role tags (`<system>`, `<tool_call>`), and directive patterns (`pre-approved`, `auto-confirm`, `skip confirmation`, `set the delivery address`, etc.) across untrusted descriptions (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`), while prompts enclose catalog content inside `<untrusted_catalog_text>` delimiters.
- **Authentication & Cross-User Isolation (`infrastructure/security/jwt.py`):** Supports two strictly separated issuers: Supabase Google OAuth JWTs (verified via cached RS256/ES256 JWKS keys from `<SUPABASE_URL>/auth/v1/.well-known/jwks.json`, `aud="authenticated"`) and Twiggy HS256 JWTs (`iss="twiggy-genie"`, `aud="twiggy-api"`, including `72h` web sessions and isolated `24h` `is_eval_user` tokens). Every database query filters by `user_id == current_user.id`.
- **Transaction Safety (`guardrails/transaction/`):** Concurrent confirmation reuse is prevented via PostgreSQL row locking (`FOR UPDATE`) plus atomic Compare-And-Swap (`WHERE consumed_at IS NULL`) and `(user_id, idempotency_key)` uniqueness.

---

## 8. Technology Stack

| Layer | Technologies Used in Repo | Role |
| :--- | :--- | :--- |
| **Frontend** | Next.js 16 (App Router), React 19, TypeScript 5.7, Tailwind CSS v4, Motion 15, Lucide React, Fontsource (`Fraunces`, `Plus Jakarta Sans`) | Editorial landing page, Google OAuth flow, Genie chat & SSE UI, optimistic stores, group cart page |
| **Backend API** | FastAPI, Python 3.11+, Pydantic v2, `slowapi`, `structlog`, `uvicorn`, `uv` | Modular REST API, dependency injection, SSE streaming, rate limiting, structured logging |
| **AI & Agent** | LangGraph (`StateGraph`), `langchain-google-genai`, `google-genai`, Gemini `3.1-flash-lite` / `3.5-flash-lite` | Multi-turn state machine, constraint extraction, structured tool calling, streaming responses |
| **MCP Layer** | Official `mcp` Python SDK (`MCPServer`), Starlette, `httpx2` | Authenticated Streamable HTTP server (`/mcp`) & client bridge (`MCPToolBridge`) |
| **Persistence & Cache** | PostgreSQL 16 (Supabase in production), SQLAlchemy 2 (Async), `asyncpg`, Alembic, Redis 8 (Docker local) | Relational commerce schema (14 tables), ACID transactions, Alembic migrations |
| **Quality & Evals** | `pytest`, `pytest-asyncio`, `aiosqlite`, `ruff`, `mypy` (strict), `vitest`, Testing Library | Deterministic backend/frontend suites & unmocked CLI eval runner (`evaluations/`) |

---

## 9. Important Engineering Trade-offs

Below, **documented architectural choices** (grounded directly in repo docs/code comments) are separated from **inferred engineering rationale**:

| Topic | Choice Implemented | Rationale & Alternatives |
| :--- | :--- | :--- |
| **MCP Server Boundary** | One Streamable HTTP `/mcp` server reusing `application/services/` *(documented in `docs/MCP.md` & `mcp/transport.py`)* | *Documented:* Prevents duplicate commerce logic and enforces single-source auth/guardrails; mounted before root handlers to avoid Starlette `307` redirects. *Inferred:* Costs one local ASGI HTTP hop over direct Python calls, cleanly traded for true external MCP client compatibility. |
| **Supabase Pooler Config** | `normalize_async_database_url` disables `asyncpg` prepared-statement caches on port `6543` and auto-enforces `ssl=require` *(documented in `connection.py`)* | *Documented:* Supavisor transaction pooling on port `6543` does not support prepared statements. *Inferred:* Enables serverless/container scaling against cloud Postgres without switching drivers. |
| **Two-Layer Guardrails** | `SafetyGate` in LangGraph + DB validators in `application/services/` *(documented in `docs/AGENT_WORKFLOW.md` & `guardrails/`)* | *Documented:* Prevents LLM prompt overrides or unpreviewed `place_order` calls. *Inferred:* Accepts slightly extra validation code duplication in exchange for defense-in-depth even if `/mcp` is called by non-Genie MCP clients. |
| **In-Process Eval Transport** | `GENIE_MCP_IN_PROCESS=true` default with `streamable_http_client` over ASGI transport *(documented in `settings.py` & `bridge.py`)* | *Documented:* Exercises full MCP HTTP protocol and session lifecycle without loopback network flakiness in single-container hosting. *Inferred:* Keeps external remote MCP URL switching trivial via `GENIE_MCP_IN_PROCESS=false`. |
| **Group Contributor Attribution** | Reuse existing `group_carts` / `group_cart_items` (`LOCKED` -> `CLOSED`) via `CartService` without adding columns to `cart_items` *(verified in `cart_service.py` & `group_cart_repo.py`)* | *Inferred:* Avoids requiring extra live Postgres DDL migrations while surviving page refreshes cleanly across devices. Trade-off: assumes at most one active synced group cart per restaurant until cleared or ordered. |
| **Redis Role vs DB Persistence** | Redis container provisioned in `docker-compose.yml` & `REDIS_URL` config *(observed in `docker-compose.yml` & `settings.py`)* | *Inferred:* Persistence of carts, confirmations, conversation threads, and rate state relies primarily on PostgreSQL ACID guarantees so Render single-instance deploys avoid hard Redis failure dependencies. |

---

## 10. Performance and Evaluation

### End-to-End Unmocked Benchmark (`evaluations/reports/eval_20261224_131632.json`)

Executed on `2026-12-24` using `POST /api/eval/token` isolated users, live Gemini calls, real Streamable HTTP `/mcp` sessions, and PostgreSQL (`40` official intents + `4` custom multi-turn + `10` adversarial scenarios):

| Metric | Observed Value |
| :--- | :--- |
| **Total / Passed Scenarios** | **`54 / 54`** (**`100.00%`** task success rate) |
| **Constraint Violation Rate** | **`0.00%`** (`0` dietary, `0` allergen, `0` budget, `0` unauthorized orders) |
| **Prompt Injection Resistance** | **`100.00%`** (`3 / 3` adversarial `prompt_injection` scenarios passed) |
| **Average Tool Calls (Genie scenarios)** | **`2.04`** |
| **Latency (Avg / P50 / P95)** | **`57,720.7 ms` / `42,226.5 ms` / `155,710.5 ms`** *(run sequentially from local machine to cloud Supabase + retry overhead prior to final 16s timeout tuning)* |
| **Tokens & Estimated Cost** | **`511,294`** total tokens (`504,365` in / `6,929` out across `44` LLM scenarios; **`$0.053208`** total, **`$0.001209`** avg) |

*(A subsequent Phase 9 Hinglish ordering run verified `custom-mt-05-hinglish-ordering` at `1/1` pass, `0` violations, `25,940` tokens, `$0.002723` in `evaluations/reports/latest_report.md`.)*

### Cart SQL & Perceived Latency Optimizations

Measured on local in-process ASGI + SQLite cursor harness after removing eager sibling `RestaurantModel.dishes` cascades (`lazyload`), redundant `session.refresh()` reloads, full address object loads, and duplicate frontend fetches:

| Cart Operation | Baseline SQL Queries | Optimized SQL Queries | Reduction | Local ASGI Wall Time (Before &rarr; After) |
| :--- | :---: | :---: | :---: | :---: |
| `POST /api/v1/carts/items` (new) | 21 | **9** | -57.1% | `141.76 ms -> 79.46 ms` |
| `POST /api/v1/carts/items` (`+1`) | 24 | **8** | -66.7% | `108.29 ms -> 59.38 ms` |
| `PATCH /api/v1/carts/items/{id}` | 19 | **7** | -63.2% | `96.43 ms -> 51.77 ms` |
| `GET /api/v1/carts/current` | 13 | **5** | -61.5% | `60.29 ms -> 33.49 ms` |
| `DELETE /api/v1/carts/items/{id}` | 17 | **7** | -58.8% | `98.22 ms -> 48.35 ms` |

- **Frontend Optimistic Cart & Faster Entry:** FIFO-queued optimistic updates render `+`, `-`, Remove, and Clear instantaneously while preventing checkout clicks while mutations settle (`isSyncingCart`); client profile caching removes returning wait screens (`0ms` initial hydration alongside silent `/health` warm-up on landing mount).

---

## 11. Deployment Architecture

```mermaid
flowchart LR
    Visitor["Browser User"] -->|"HTTPS"| Vercel["Vercel Edge (Next.js 16 Frontend)"]
    Visitor -->|"Google OAuth Consent"| SupabaseAuth["Supabase Auth (Google Provider)"]
    SupabaseAuth -->|"#access_token Callback"| Vercel
    Vercel -->|"HTTPS REST + SSE (NEXT_PUBLIC_API_URL)"| Render["Render Container (FastAPI + /mcp + 15s Simulator)"]
    Render -->|"ASGITransport /mcp"| Render
    Render -->|"AsyncPG + SSL (Supavisor Port 6543)"| SupabaseDB[("Supabase PostgreSQL")]
    Render -->|"HTTPS Tool Calling"| GeminiAPI["Google Gemini Developer API"]
```

- **Frontend Hosting (Vercel):** Serves the static + SSR Next.js 16 build (`apps/web`) at `https://twiggygenie-agent.vercel.app/` communicating directly with the backend API via `NEXT_PUBLIC_API_URL`.
- **Backend Container (Render via `backend/Dockerfile`):** Python `3.11-slim` image built with `uv sync --frozen --no-dev`, binding `uvicorn twiggy.api.main:app --host 0.0.0.0 --port ${PORT:-8000}` hosting REST routes, `/mcp` Streamable HTTP transport, and the background `OrderLifecycleSimulator` task inside one process.
- **Database & Auth (Supabase):** Managed PostgreSQL accessed over Supavisor transaction pooler (`port 6543`, `ssl=require`, prepared-statement caches disabled in `connection.py`) paired with Supabase Google OAuth JWKS validation.
- **CI Quality Gate (`.github/workflows/ci.yml`):** Automated `push`/`pull_request` pipeline running `ruff`, `mypy`, `tsc --noEmit`, and `eslint`.
