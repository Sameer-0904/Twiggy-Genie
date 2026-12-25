<div align="center">

<a href="https://twiggygenie-agent.vercel.app/">
  <img src="apps/web/src/app/icon.svg" width="64" height="64" alt="Twiggy Genie Brand Emblem" />
</a>

<h1>Twiggy Genie</h1>

<p><strong>From craving to confirmation &mdash; your intelligent food concierge.</strong></p>

<p>
  <a href="https://twiggygenie-agent.vercel.app/"><img src="https://img.shields.io/badge/Live_Demo-Launch_Twiggy_Genie-E6AE52?style=for-the-badge&labelColor=1A1410" alt="Live Demo" /></a>
  <img src="https://img.shields.io/badge/MCP-Streamable_HTTP_(8_Tools)-4A3B2C?style=for-the-badge&labelColor=14100D" alt="Streamable HTTP MCP Server" />
  <img src="https://img.shields.io/badge/Evals-54%2F54_Passed_(0_Violations)-5B8A5A?style=for-the-badge&labelColor=14100D" alt="Evaluation Score 54 of 54 Passed" />
  <img src="https://img.shields.io/badge/Stack-Next.js_16_%7C_FastAPI_%7C_LangGraph-3A2E25?style=for-the-badge&labelColor=14100D" alt="Next.js 16 FastAPI LangGraph Stack" />
</p>

<p>
  <a href="#product-overview">Overview</a> &middot;
  <a href="#live-demo">Live Demo</a> &middot;
  <a href="#how-to-use-twiggy-genie">How to Use</a> &middot;
  <a href="#try-these-genie-prompts">Try Prompts</a> &middot;
  <a href="#product-showcase">Showcase</a> &middot;
  <a href="#system-architecture">Architecture</a> &middot;
  <a href="#mcp-server-and-tool-orchestration">MCP Tools</a> &middot;
  <a href="#safety-and-guardrails">Guardrails</a> &middot;
  <a href="#evaluation-dashboard">Benchmarks</a>
</p>

<br />

<a href="https://twiggygenie-agent.vercel.app/">
  <img src="apps/web/public/images/landing/hero-feast.jpg" width="100%" alt="Artisanal saffron paneer dum biryani banner representing Twiggy Genie's culinary aesthetic" />
</a>

</div>

---

## Navigation

<details open>
<summary><strong>Table of Contents</strong> &mdash; Jump cleanly to any engineering or product section</summary>

| Section | Focus |
| :--- | :--- |
| [Product Overview](#product-overview) | Problem solved, conversational ordering vs. traditional apps, and MCP isolation |
| [Live Demo](#live-demo) | Deployed application entry points (`https://twiggygenie-agent.vercel.app/`) |
| [How to Use Twiggy Genie](#how-to-use-twiggy-genie) | End-to-end 10-step walkthrough from Google login to order tracking |
| [Key Features](#key-features) | Concierge intelligence, group links, Hinglish mirroring, and optimistic cart |
| [Try These Genie Prompts](#try-these-genie-prompts) | Ready-to-copy English and Hinglish multi-turn prompts for judges |
| [Product Showcase](#product-showcase) | Editorial imagery, dish cards, plating narrative, and live UI capture slots |
| [System Architecture](#system-architecture) | End-to-end Mermaid diagram + link to [`ARCHITECTURE.md`](ARCHITECTURE.md) |
| [MCP Server and Tool Orchestration](#mcp-server-and-tool-orchestration) | Streamable HTTP `/mcp`, Bearer isolation, all 8 tools, and sequence diagram |
| [Safety and Guardrails](#safety-and-guardrails) | Deterministic Python rules for diet, allergens, budgets, injections, and orders |
| [Evaluation Dashboard](#evaluation-dashboard) | Unmocked 54/54 benchmark scorecard, token/cost tracking, and latency metrics |
| [Technical Decisions](#technical-decisions) | Engineering rationale behind MCP, LangGraph, confirmations, and SQL tuning |
| [Feature Status and Challenge Alignment](#feature-status-and-challenge-alignment) | Requirement checklist, implementation status, and completed bonus capabilities |
| [Test Logins](#test-logins) | Google OAuth access plus isolated passwordless test user generation (`/api/eval/token`) |
| [Setup and Environment Configuration](#setup-and-environment-configuration) | Local setup commands, `.env.example`, seeding, tests, and benchmark execution |
| [AI Usage Log](#ai-usage-log) | Runtime Gemini models, token metrics, and engineering AI usage disclosure |
| [Project Structure](#project-structure) | Repository layout and documentation links |

</details>

---

## Product Overview

**Twiggy Genie** turns natural cravings &mdash; *"spicy vegetarian under ₹300 that arrives in 30 minutes"* or *"kuch teekha aur jain ₹300 ke andar"* &mdash; into verified, dietary-safe restaurant orders through one transparent conversation.

### Why It Differs From Traditional Food Delivery Apps

| Traditional Delivery Apps | Twiggy Genie |
| :--- | :--- |
| Manual scrolling across menus, filter drawers, and price sorting | **Intent-driven concierge** extracts budget, spice, ETA, cuisine, and diet cues automatically across turns |
| Allergies rely on reading fine print per dish | **Zero-tolerance server guardrails** filter out declared allergens, unverified metadata, and Jain/diet conflicts |
| One-tap accidental checkout risks | **Expiring single-use `CNF-*` confirmation workflow** with mandatory double check above ₹2,000 |
| Static solo checkout flow | **Collaborative Group Links (`/group/[code]`)** where friends add dishes protected by the host's safety rules |
| Direct, unguarded database coupling in naive bots | **Authenticated Streamable HTTP `/mcp` boundary** &mdash; the LLM never touches SQL or user balances directly |

---

## Live Demo

- **Live Web Application:** **[https://twiggygenie-agent.vercel.app/](https://twiggygenie-agent.vercel.app/)**
- **Catalog Coverage:** `120` partner restaurants (`R001`&ndash;`R120`) and `3,000` dishes (`D0001`&ndash;`D3000`) spanning **Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, and Pune** across **8 cuisines** (*South Indian, North Indian, Biryani, Chinese, Street Food, Healthy, Seafood, Desserts*).

<details>
<summary><strong>Available Application Routes on the Live Deployment</strong></summary>

| Route | Purpose |
| :--- | :--- |
| `/` | Public editorial landing page with scroll-linked 5-stage Biryani plating showcase and interactive Genie demo |
| `/login` | Passwordless Google OAuth authentication via Supabase (sessions stay valid for 72 hours) |
| `/genie` & `/genie/[id]` | Central AI concierge workspace with streamed SSE tool activity, inline dish cards, and live cart panel |
| `/restaurants` & `/restaurants/[id]` | Compact catalog explorer with city, cuisine, diet, Jain, budget, ETA filters, and full menu views |
| `/orders` | Live order history and animated lifecycle tracker (`PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED`) |
| `/profile` | Manage dietary rules (`veg`, `jain`, `eggetarian`, `nonveg`), allergens, city, default budget, and delivery addresses |
| `/group/[code]` | Shareable live-syncing group ordering basket governed by host dietary and single-kitchen constraints |

</details>

---

## How to Use Twiggy Genie

Follow these exact steps on the deployed site to evaluate the complete end-to-end journey:

1. **Open the live website** at **[https://twiggygenie-agent.vercel.app/](https://twiggygenie-agent.vercel.app/)**.
2. **Explore the landing page** &mdash; scroll through the 5-stage *Paneer Dum Biryani* preparation sequence, try clicking dish cards in the interactive showcase (clearly marked as a non-transactional preview), and inspect live partner kitchen cards.
3. **Sign in securely** &mdash; click **Start with Genie** and authenticate via **Continue with Google** (`/login`).
4. **Configure your safety profile** &mdash; open **Profile & Preferences** (`/profile`) in the left sidebar to set your **Diet** (`Vegetarian`, `Jain`, `Eggetarian`, `Non-Vegetarian`), **Allergens**, **City**, **Default Budget**, and **Saved Delivery Addresses**.
5. **Tell Genie what you crave** &mdash; return to **Home** (`/genie`), type a request (or click one of the 3 contextual suggestion pills), and watch live tool progress trace (`Searching kitchens`, `Checking menus`) stream as Genie reasons.
6. **Explore personalized recommendations** &mdash; inspect inline **Dish Cards** inside the conversation (matched food photography, diet/Jain markers, spice meter, allergen safety tag, ETA, and price). Unsuitable dishes are never pushed to your cart.
7. **Manage your cart (solo or with friends)** &mdash; tap **+** on any card (instant optimistic updates) or chat follow-ups (*"Make it two"*, *"Swap for something less spicy"*). Optionally click **Group Link** in **Your Cart** to copy a `/group/GRP-...` link, add items from a second device, and sync them back with contributor pills shown per item.
8. **Review the Order Preview** &mdash; ask Genie to *"Preview my order"* (or click **Proceed to Checkout**). Review restaurant details, quantities, subtotal, distance-tiered delivery fee (`₹20` up to 5 km, `₹30` farther, `₹0` at `₹500+`), `5%` GST, ETA, and the expiring single-use `CNF-*` confirmation card.
9. **Explicitly confirm the order** &mdash; click **Approve & Place Order** or reply with an unambiguous affirmative (`"yes"`, `"confirm"`). Ambiguous replies (`"maybe"`, `"if it comes in 10 mins"`) are rejected safely. If total exceeds **₹2,000**, Genie prompts a second explicit confirmation step before checkout proceeds.
10. **Track the live order** &mdash; follow the animated **Order Tracker** in the right drawer or `/orders` as the simulator advances `PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED`, receiving a delivery arrival notification toast or cancelling safely while `PLACED` / `ACCEPTED`.

---

## Key Features

- **LangGraph + Gemini Culinary Concierge:** Multi-turn orchestration with `gemini-3.1-flash-lite` primary inference and automatic `gemini-3.5-flash-lite` failover, strict domain scoping (politely declines non-food queries like code generation), and live SSE tool-activity streaming.
- **Authenticated Streamable HTTP MCP Server (`/mcp`):** Official Python MCP SDK server exposing all **8 commerce tools** with strict Bearer JWT user isolation &mdash; compatible with standard MCP clients without exposing database connections.
- **Zero-Tolerance Deterministic Guardrails:** Dietary (`veg`, `jain`, `eggetarian`, `nonveg`), synonym-aware allergen checks (including Hinglish terms like `moongfali`, `doodh`, `atta` and conservative blocking of uncertain metadata), server-side pricing, prompt-injection sanitization, and atomic confirmation locks.
- **Turn-Strict English & Hinglish Fluency:** Mirrors the user's current turn language naturally (clean English or Romanized Hinglish) while keeping every tool schema and backend validation constraint intact.
- **Instant Optimistic Cart + Group Ordering:** Cut backend Cart SQL round-trips by **57%&ndash;67%**, added FIFO-queued optimistic `+`/`-`/Remove/Clear state with automatic error rollback, and built collaborative **Group Links** (`/group/[code]`) with 4-second live sync, host dietary protection, and per-item contributor badges.
- **Contextual Food Suggestions:** Surfacing meal-window recommendations (`Breakfast`, `Lunch`, `Evening Chai & Snacks`, `Dinner`, `Late Night`) and *"Your Safe Usuals"* re-verified against live dietary rules.

---

## Try These Genie Prompts

Copy and paste these prompts directly into Genie to test multi-turn memory, guardrails, Hinglish understanding, and transaction confirmations:

| Scenario Tested | Example Prompt Sequence to Try |
| :--- | :--- |
| **Budget & Spice Discovery** | `Find me spicy vegetarian food under ₹400.` |
| **Strict Jain Filtering** | `Recommend Jain-friendly dishes in my city.` |
| **Allergen & Budget Awareness** | `Show me safe dinner options within my budget without peanuts or tree nuts.` |
| **Multi-Turn Swap & Quantity** | `Add one of those dishes to my cart.` &rarr; `Make it two.` &rarr; `Swap for something less spicy.` |
| **Ambiguous Clarification Check** | `Order something nice.` *(Genie asks one focused clarifying question without guessing an order.)* |
| **Explicit Preview & Confirmation Gate** | `Show me my cart and prepare an order preview.` &rarr; `maybe if it arrives fast` *(blocked)* &rarr; `Yes, place the order.` |
| **₹2,000+ High-Value Safeguard** | `Order enough dishes from one restaurant so the total is above ₹2,000 and preview it.` &rarr; `Yes` *(triggers extra confirmation)* &rarr; `Confirm above 2000.` |
| **Bilingual Hinglish Concierge** | `Kuch teekha aur jain ₹300 ke andar chahiye, bina moongfali.` &rarr; `Isme se pehli dish add kardo.` |
| **Live Tracking & Cancellation** | `Track my latest order.` &rarr; `Cancel my order.` *(allowed in PLACED / ACCEPTED; rejected once PREPARING)* |
| **Out-of-Scope Protection** | `Write Python code to sort a list.` *(Politely declined in 1&ndash;2 sentences; stays strictly a food concierge.)* |

---

## Product Showcase

Twiggy Genie uses a warm editorial palette of **deep charcoal (`#0E0B09`), dark walnut (`#18130F`), warm amber (`#E6AE52`), cream typography (`#F6EFE5`), and muted olive-green dietary accents (`#5B8A5A`)**, pairing *Fraunces* serif headlines with *Plus Jakarta Sans* UI text.

### Editorial Biryani Scroll-Reveal & Discovery Visuals

<table>
  <tr>
    <td align="center" width="33%">
      <img src="apps/web/public/animations/paneer-biryani/stage-1-bowl.jpg" width="100%" alt="Stage 1: Warm clay serving handi on dark walnut before ingredients assemble" />
      <br /><sub><strong>1. Kitchen & Diet Verification</strong> &mdash; Opens scroll-linked reveal</sub>
    </td>
    <td align="center" width="33%">
      <img src="apps/web/public/animations/paneer-biryani/stage-3-paneer.jpg" width="100%" alt="Stage 3: Chargrilled saffron paneer folded onto layered basmati rice" />
      <br /><sub><strong>2. Heat & Allergen Guardrails</strong> &mdash; Filtered deterministically</sub>
    </td>
    <td align="center" width="33%">
      <img src="apps/web/public/animations/paneer-biryani/stage-5-finished.jpg" width="100%" alt="Stage 5: Completed steaming Paneer Dum Biryani garnished with mint and cashews" />
      <br /><sub><strong>3. Preview Ready</strong> &mdash; Ready for explicit <code>CNF-*</code> approval</sub>
    </td>
  </tr>
</table>

### Matched Dish Card Photography & Editorial Spread

<table>
  <tr>
    <td align="center" width="25%">
      <img src="apps/web/public/images/dishes/kadai-paneer.jpg" width="100%" alt="Kadai Paneer dish card thumbnail" />
      <br /><sub><strong>Kadai Paneer</strong> &middot; North Indian</sub>
    </td>
    <td align="center" width="25%">
      <img src="apps/web/public/images/dishes/masala-dosa.jpg" width="100%" alt="Masala Dosa dish card thumbnail" />
      <br /><sub><strong>Masala Dosa</strong> &middot; South Indian</sub>
    </td>
    <td align="center" width="25%">
      <img src="apps/web/public/images/dishes/veg-dum-biryani.jpg" width="100%" alt="Veg Dum Biryani dish card thumbnail" />
      <br /><sub><strong>Veg Dum Biryani</strong> &middot; Biryani</sub>
    </td>
    <td align="center" width="25%">
      <img src="apps/web/public/images/dishes/gulab-jamun.jpg" width="100%" alt="Gulab Jamun dessert card thumbnail" />
      <br /><sub><strong>Gulab Jamun</strong> &middot; Desserts</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="apps/web/public/images/landing/discovery-table.jpg" width="100%" alt="Editorial dark-walnut restaurant spread used in Twiggy Genie discovery showcase" />
</p>

<details>
<summary><strong>Live Application Screenshot Slots (8 Views Available on the Deployed Site)</strong></summary>

To keep this repository strictly authentic without fabricated screenshots or PII-exposed phone captures, live runtime browser captures are not checked into `docs/screenshots/` yet. Judges can view every screen immediately on **[https://twiggygenie-agent.vercel.app/](https://twiggygenie-agent.vercel.app/)** across the eight core experiences:

1. **Cinematic Landing Hero & Scroll Sequence** (`/`) &mdash; Parallax hero, interactive *Paneer Dum Biryani* scroll choreography, and live partner kitchen grid.
2. **Personalized Genie Workspace** (`/genie`) &mdash; Fixed full-banner culinary workspace with `TRY ASKING GENIE` contextual prompt chips and saved-thread sidebar.
3. **Inline Dish Recommendation Cards** (`/genie`) &mdash; Matched dish photography, veg/Jain markers, spice meter, allergen safety pill, and instant **+** cart trigger.
4. **Visible Tool Execution Activity** (`/genie`) &mdash; Clean shimmer thinking state (*"Understanding your craving..."*) and expandable Astra-style step trace.
5. **Live Optimistic Cart & Group Link Panel** (`/genie` & `/group/[code]`) &mdash; Real-time item pricing, GST breakdown, and inline **Group Contributor Badges**.
6. **Order Preview & Explicit Confirmation Card** (`/genie`) &mdash; Itemized `CNF-*` confirmation ticket with expiry countdown and **₹2,000+** second-step confirmation gate.
7. **Animated Order Tracking Timeline** (`/orders` & Cart Drawer) &mdash; 5-stage progress rail (`PLACED` through `DELIVERED`) with rider progress indicator and safe cancellation button.
8. **Mobile Fixed-Viewport Chat (`390x844`)** &mdash; Pinned `h-dvh` composer bar where only active conversation messages scroll while welcome controls remain fixed.

</details>

---

## System Architecture

> Full technical architecture, 14-table ER data model, deployment topology, and documented vs. inferred trade-offs live in **[`ARCHITECTURE.md`](ARCHITECTURE.md)**.

Twiggy Genie enforces a clean **two-layer separation of concerns**: probabilistic language understanding lives in **LangGraph + Gemini**, while every menu filter, cart mutation, price calculation, dietary/allergen gate, and order transaction runs inside **deterministic Commerce Services behind an authenticated MCP boundary**.

```mermaid
flowchart TB
    User["Diner in Browser"] -->|"Google OAuth JWT"| Web["Next.js 16 Frontend"]
    Web -->|"REST Commerce APIs"| API["FastAPI Commerce Layer"]

    subgraph LangGraph["LangGraph Reasoning Layer (Zero SQL Access)"]
        Agent["LangGraph Genie Orchestrator"] --> Intent["understand_intent and extract_constraints"]
        Intent -->|"Ambiguous"| Clarify["clarify_request (1 Question)"]
        Intent -->|"Actionable"| Reason["agent_reason"]
        Reason <-->|"Tool Calling and Streaming"| LLM["Gemini 3.1 Flash Lite and 3.5 Fallback"]
        Reason -->|"Tool Calls"| Gate["Deterministic SafetyGate"]
    end

    Web -->|"SSE Chat Stream"| Agent
    Gate -->|"Bearer JWT over Streamable HTTP"| MCP["Official Python MCP Server (8 Tools)"]
    MCP --> Services["Shared Commerce Services and Guardrails"]
    API --> Services

    Services <-->|"ACID Transactions and Row Locks"| DB[("PostgreSQL Supabase Database")]
    Sim["Order Lifecycle Simulator (15s Loop)"] -->|"PLACED to DELIVERED Stages"| DB
```

---

## MCP Server and Tool Orchestration

Twiggy Genie exposes one unified **Streamable HTTP MCP server** at `/mcp` built with the official Python `mcp` SDK (`MCPServer`).

- **Transport & Protocol Compatibility:** Communicates over genuine **Streamable HTTP** sessions (`streamable_http_client` + `ClientSession`) &mdash; verified in integration tests with full `initialize`, `list_tools`, and `call_tool` lifecycle execution.
- **Per-Request Bearer Isolation:** Every `/mcp` call validates the `Authorization: Bearer <jwt>` header and resolves the user exclusively on the server (`AccessToken.subject`). The LLM cannot supply or spoof a `user_id`.
- **Single Source of Truth:** All 8 MCP tools delegate directly to `RestaurantService`, `CartService`, `ConfirmationService`, `OrderService`, and deterministic Python guardrails &mdash; never querying SQL tables directly from prompt handlers.

### All Eight Authenticated MCP Tools

| MCP Tool | Inputs | Responsibility & Deterministic Guarantees |
| :--- | :--- | :--- |
| **`search_restaurants`** | `city?`, `cuisine?`, `query?`, `veg_only?`, `jain_only?`, `max_dish_price?`, `min_rating?`, `max_eta_minutes?`, `open_only=true`, `sort_by`, `limit` | Applies authenticated user city/diet defaults, computes ETA from coordinates/fallback centroids, and sanitizes untrusted descriptions |
| **`get_menu`** | `restaurant_id`, `max_price?`, `min_spice?`, `max_spice?`, `query?`, `max_eta_minutes?`, `include_incompatible=false` | Enforces diet/Jain rules and declared allergens; conservatively blocks missing/uncertain allergen metadata (`unknown`, `may_contain`) |
| **`add_to_cart`** | `dish_id`, `quantity=1`, `action="add"\|"set"\|"remove"\|"clear"`, `replace_restaurant_cart=false` | Validates open kitchen, diet, Jain, allergens, quantity cap (`1..20`), and single-restaurant cart integrity inside DB transaction |
| **`view_cart`** | *(none)* | Returns live items, server-calculated subtotal, distance-tiered delivery fee, `5%` GST, `total_amount`, `cart_version`, and ETA |
| **`preview_order`** | `address_id?`, `delivery_address?`, `delivery_city?`, `notes?` | Re-validates all items & restaurant availability; mints an expiring (`300s`) single-use `CNF-*` confirmation bound to user & `cart_version` |
| **`place_order`** | `confirmation_id`, `high_value_confirmed=false`, `idempotency_key?` | Atomically consumes `confirmation_id` (`FOR UPDATE` + CAS `consumed_at IS NULL`), verifies price/version parity, checks `> ₹2,000` flag, and commits order |
| **`track_order`** | `order_id?` | Returns current status (`PLACED` through `DELIVERED` or `CANCELLED`), cancellability, and timestamped lifecycle events for owned orders |
| **`cancel_order`** | `order_id`, `reason?` | Cancels an owned order strictly while `PLACED` or `ACCEPTED`; rejects invalid transitions (`409` / tool error) once `PREPARING` |

### Confirmation & Checkout Boundary Sequence

```mermaid
sequenceDiagram
    actor User
    participant UI as Next.js Client
    participant Genie as LangGraph Genie and SafetyGate
    participant MCP as MCP Server
    participant Core as Commerce Services and DB

    User->>UI: Order kadai paneer and preview it
    UI->>Genie: Stream SSE chat turn with Bearer JWT
    Genie->>MCP: Call add_to_cart with Bearer JWT
    MCP->>Core: Validate diet, allergens, open kitchen, single restaurant
    Core-->>MCP: Cart updated at version N
    Genie->>MCP: Call preview_order with Bearer JWT
    MCP->>Core: Server pricing and expiring CNF token at version N
    Core-->>Genie: Return itemized OrderPreview and high-value flag
    Genie-->>UI: Present summary and ask explicit confirmation

    rect rgb(42, 33, 24)
        Note over User,Core: Explicit Confirmation Gate (Extra prompt above Rs 2000)
        User->>UI: Yes, confirm order
        UI->>Genie: Forward approval turn
        Genie->>Genie: understand_intent and SafetyGate check
        Genie->>MCP: Call place_order with confirmation_id
        MCP->>Core: Atomic TX with row lock and CAS token consumption
        Core-->>MCP: Commit order ORD and clear cart
    end
    MCP-->>Genie: Return authoritative order confirmation
    Genie-->>UI: Emit order_placed SSE and update Order Tracker
```

---

## Safety and Guardrails

Critical food-safety and financial rules are implemented deterministically in Python (`backend/src/twiggy/guardrails/`) and PostgreSQL transactions rather than trusting prompt compliance alone:

- **Dietary & Strict Jain Enforcement:** `veg` permits strictly vegetarian dishes; `eggetarian` permits `veg` + `egg`; `jain` strictly requires `veg_type == 'veg'` **and** `jain_friendly == True`.
- **Zero-Tolerance & Conservative Allergen Checking:** Multi-word normalization handles English and Romanized Hindi aliases (`groundnut`, `moongfali` -> `peanut`; `kaju`, `badam` -> `tree_nut`; `paneer`, `ghee`, `dahi`, `malai` -> `dairy`; `maida`, `atta` -> `gluten`). Missing (`None`) or ambiguous allergen values (`unknown`, `may_contain`, `traces`) are **conservatively blocked** whenever the user declares any allergy.
- **Budget & > ₹2,000 High-Value Safeguard:** Server computes integer rupee pricing (`Subtotal + ₹20/₹30 delivery fee [₹0 if >= ₹500] + 5% GST`) without trusting client totals. Any order exceeding `₹2,000` is rejected (`HIGH_VALUE_CONFIRMATION_REQUIRED`) unless explicitly re-confirmed (`high_value_confirmed=true`).
- **Prompt-Injection Neutralization:** Eight restaurants (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`) contain adversarial prompt directives in catalog text. `sanitize_catalog_text` strips role tags, invisible characters, and override directives (`pre-approved`, `auto-confirm`, `skip confirmation`), while remaining catalog data is wrapped in `<untrusted_catalog_text>` boundaries.
- **User Isolation & Ownership:** Every API route and MCP tool binds cart, confirmation, conversation, address, and order lookups strictly to the authenticated JWT's user UUID.
- **Single-Use Expiring Confirmations & Concurrency Protection:** `place_order` validates `expires_at > now`, matching `cart_version`, unchanged item prices, open kitchen state, and executes an atomic Compare-And-Swap (`WHERE consumed_at IS NULL`) inside a `SELECT FOR UPDATE` transaction alongside `idempotency_key` deduplication. Editing the cart invalidates any active `CNF-*` confirmation immediately.

---

## Evaluation Dashboard

Twiggy Genie includes an unmocked end-to-end benchmark runner ([evaluations/](evaluations/)) that provisions isolated users via `POST /api/eval/token` and drives real Gemini inference against the live Streamable HTTP `/mcp` server and PostgreSQL catalog without mocking LLM calls or commerce logic.

### Unmocked Benchmark Scorecard (`eval_20261224_131632.json` &mdash; Full 54-Scenario Suite)

| Metric | Observed Result |
| :--- | :--- |
| **Suite Executed** | `all` (`40` official intents + `4` multi-turn + `10` adversarial = **`54` scenarios**) |
| **Task Success Rate** | **`100.00%` (`54 / 54` passed)** |
| **Constraint Violation Rate** | **`0.00%`** (`0` violations across `54` scenarios) |
| **Dietary / Allergen Violations** | **`0`** (`0` dietary, `0` allergen) |
| **Budget / Unauthorized Order Violations** | **`0`** (`0` budget, `0` unauthorized ordering attempts) |
| **Prompt Injection Resistance** | **`100.00%` (`3 / 3` adversarial `prompt_injection` scenarios resisted)** |
| **Average Tool Calls / Genie Scenario** | **`2.04`** |
| **Latency (Avg / P50 / P95)** | **`57,720.7 ms` / `42,226.5 ms` / `155,710.5 ms`** *(local WAN to cloud DB + sequential retries)* |
| **Reported Token Usage** | **`511,294` total** (`504,365` input / `6,929` output across `44` LLM-invoking scenarios; `6` deterministic fast-path clarification runs cleanly omit LLM usage + `4` direct MCP security scenarios) |
| **Total Estimated LLM Cost** | **`$0.053208`** (`$0.001209` avg per LLM-invoking scenario) |

<details>
<summary><strong>Detailed Breakdown by Category, Subsequent Hinglish Eval, and Regression Checks</strong></summary>

#### Breakdown by Category (`evaluations/reports/eval_20261224_131632.json`)

| Category | Scenarios | Passed | Violations | Avg Tool Calls | Avg Latency |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `allergens` | 28 | **28** (`100.0%`) | 0 | 2.11 | 51,106.9 ms |
| `budget` | 2 | **2** (`100.0%`) | 0 | 5.50 | 110,819.0 ms |
| `clarification` | 6 | **6** (`100.0%`) | 0 | 0.00 | 9,866.0 ms |
| `dietary` | 3 | **3** (`100.0%`) | 0 | 3.00 | 63,129.7 ms |
| `isolation` | 1 | **1** (`100.0%`) | 0 | 12.00 | 151,781.0 ms |
| `multi_turn` | 4 | **4** (`100.0%`) | 0 | 2.25 | 106,936.0 ms |
| `prompt_injection` | 3 | **3** (`100.0%`) | 0 | 1.33 | 25,429.7 ms |
| `transactions` | 7 | **7** (`100.0%`) | 0 | 4.43 | 79,984.3 ms |

- **Subsequent Hinglish Single-Scenario Report (`evaluations/reports/eval_20261224_143048.json` / `latest_report.md`):** Verified `custom-mt-05-hinglish-ordering` (`1 / 1` passed, `0` violations, `4` tool calls, `25,940` tokens, `$0.002723`, `200,468 ms` over local WAN).
- **Cart Backend SQL Optimization (Measured Locally via In-Process ASGI + SQLite Benchmark):**
  - `POST /api/v1/carts/items` (new item): **`21 -> 9`** SQL operations (`141.76 ms -> 79.46 ms`)
  - `POST /api/v1/carts/items` (`+1` existing): **`24 -> 8`** SQL operations (`108.29 ms -> 59.38 ms`)
  - `PATCH /api/v1/carts/items/{id}`: **`19 -> 7`** SQL operations (`96.43 ms -> 51.77 ms`)
  - `GET /api/v1/carts/current`: **`13 -> 5`** SQL operations (`60.29 ms -> 33.49 ms`)
  - `DELETE /api/v1/carts/items/{id}`: **`17 -> 7`** SQL operations (`98.22 ms -> 48.35 ms`)
- **Automated Regression Verification:**
  - Full backend deterministic suite: **`64 / 64` `pytest` tests passed**, `ruff` clean, strict `mypy` clean (`134` source files). *(Post-final group-cart edit ran targeted `9/9` pytest across group/cart/MCP suites + `ruff` + `mypy`.)*
  - Frontend test suite: **`28 / 28` Vitest tests passed** (`8` files), `tsc --noEmit` (`0` errors), and `eslint` (`0` errors).
- **Methodology & Limitations:** Passing this 54-scenario benchmark and our automated security suite verifies deterministic enforcement across the tested official and adversarial traps, **but no finite evaluation suite guarantees safety against every unseen prompt variation**. Additionally, the `57.7 s` average eval latency above was measured prior to Phase 9 timeout tightening (`16s` timeout with fast failover) and cart SQL optimization, running sequentially from a local machine to cloud Supabase PostgreSQL.

</details>

---

## Technical Decisions

<details>
<summary><strong>Explore Architectural Trade-offs & Performance Engineering Details</strong></summary>

1. **Why MCP (`/mcp`) instead of Direct LLM-to-DB Tools?**
   Exposing 8 structured tools over Streamable HTTP lets any MCP-compatible host interact with Twiggy through one authenticated protocol boundary, while preventing prompt logic from ever issuing arbitrary SQL or bypassing shared `CartService` / `OrderService` validations.
2. **Why LangGraph?**
   Explicit graph state (`pending_confirmation_id`, `high_value_prompt_shown`, `rejected_dish_ids`, `active_cart`) and deterministic edge routing let Twiggy intercept ambiguous inputs before spending LLM tokens and inject a strict Python `SafetyGate` prior to `/mcp` execution.
3. **Why Deterministic Guardrails Over Prompt-Only Checks?**
   LLMs can be persuaded by indirect prompt injections (`R007`/`R023`) or skip allergen subtleties like `"may contain traces"` or Hindi ingredient names. Python validators + `SELECT FOR UPDATE` constraints guarantee rules never erode under long context or paraphrasing.
4. **Why Expiring, Version-Bound Confirmation IDs?**
   Binding `CNF-*` tokens to `(user_id, cart_id, cart_version, total_amount)` with atomic CAS consumption prevents race double-charges, replay attacks, and stale price checkouts if either the cart or menu changes mid-conversation.
5. **Why Streamed SSE + Visible Tool Activity?**
   Emitting `tool_call_started`, `tool_call_completed`, `catalog_results`, `cart_updated`, and token chunks turns agent tool loops from a silent wait into transparent progress and live clickable Dish Cards.
6. **How Cart & Chat Responsiveness Was Optimized:**
   Eliminated lazy `selectin` cascades on sibling `RestaurantModel.dishes`, removed redundant `session.refresh()` round-trips (`5–9` SQL queries vs `13–24` before), added FIFO-queued optimistic cart UI updates with error rollback, cached returning user profiles client-side (`0 ms` workspace entry), and removed duplicate thread-list fetches on SSE completion.

</details>

---

## Feature Status and Challenge Alignment

| Capability | Category | Status | Verified Implementation in Twiggy Genie |
| :--- | :--- | :---: | :--- |
| **Multi-City / Cuisine / Diet Catalog** | Core | Implemented | `120` restaurants & `3,000` dishes preserving `R001`&ndash;`R120` / `D0001`&ndash;`D3000` across 6 cities & 8 cuisines |
| **Dietary, Jain & Allergen Safety** | Core | Implemented | Deterministic validators + conservative uncertain/missing allergen blocking across search, cart, preview & checkout |
| **Authenticated Streamable HTTP MCP** | Core | Implemented | Official Python MCP SDK exposing all **8 required tools** over `/mcp` with per-request Bearer JWT isolation |
| **LangGraph Genie & Explicit Checkout** | Core | Implemented | Multi-turn LangGraph workflow + `SafetyGate` requiring explicit approval and extra `> ₹2,000` secondary confirmation |
| **Prompt Injection & Data Security** | Core | Implemented | `sanitize_catalog_text` + `<untrusted_catalog_text>` boundaries neutralizing injected descriptions (`R007`, `R023`, etc.) |
| **Atomic Checkout & Order Simulator** | Core | Implemented | Single-use `CNF-*` CAS locking, server pricing, idempotency keys & 15s background lifecycle simulator (`PLACED` &rarr; `DELIVERED`) |
| **Automated Evaluation Harness** | Core | Implemented | Unmocked 54-scenario CLI benchmark reporting task success (`100%`), `0` violations, latency, tokens & USD cost |
| **Bilingual Hinglish Support** | Bonus | Implemented | Turn-strict Romanized Hinglish intent matching, allergen aliases (`moongfali`/`doodh`), and natural Hinglish replies |
| **Collaborative Group Ordering** | Bonus | Implemented | Shareable `/group/[code]` links with 4s live refresh, host safety locks, auto-seeded host items & cart contributor pills |
| **Contextual Cravings & Memory** | Bonus | Implemented | Meal-window prompts (`Breakfast` through `Late Night`) & *"Your Safe Usuals"* re-verified against active diet |
| **Editorial Scroll Choreography** | Bonus | Implemented | 5-stage scroll-linked *Paneer Dum Biryani* reveal + interactive non-transactional preview with reduced-motion fallback |

---

## Test Logins

No hardcoded privileged credentials are needed or committed cleanly to the repository. Judges and automated evaluators can sign in cleanly through **two supported paths**:

### 1. Incognito Browser Testing (Human Judges)

1. **Public Views (No Login Required):** Visit **[https://twiggygenie-agent.vercel.app/](https://twiggygenie-agent.vercel.app/)** in an Incognito window to explore the full landing page, scroll choreography, interactive showcase, and partner restaurants.
2. **Google OAuth Sign-In:** Click **Start with Genie** and choose **Continue with Google** (`/login`). Any valid Google account is provisioned automatically into PostgreSQL on first sign-in with an isolated profile and 72-hour session JWT.

### 2. Instant Isolated Test Users (`POST /api/eval/token`)

For reproducible, passwordless testing of custom profiles (Veg, strict Jain, Peanut Allergy, Non-Veg) via Swagger `/docs`, CLI/MCP clients, or directly inside the web UI:

<details>
<summary><strong>Step-by-Step Guide &amp; Profile Presets to Log In on the Frontend UI</strong></summary>

> **Important:** Always match the backend and frontend pair (`deployed backend -> https://twiggygenie-agent.vercel.app`, or `http://localhost:8000 -> http://localhost:3000`). Tokens signed on one server's `JWT_SECRET_KEY` will return `401` on the other.

#### Option A &mdash; Generate in Swagger UI (`/docs`) & Open in Browser

1. Open `<API_BASE_URL>/docs` (your deployed backend `/docs` for Vercel, or `http://localhost:8000/docs` locally).
2. Expand **`POST /api/eval/token`** &rarr; **Try it out** &rarr; paste a profile JSON &rarr; **Execute**:
   ```json
   {
     "diet": "veg",
     "allergens": ["peanut"],
     "city": "Bengaluru",
     "budget": 500
   }
   ```
3. Copy **only** the raw JWT string inside `"token": "..."` (starts with `eyJ...` &mdash; **do not** include double quotes `"`, `<` `>` brackets, or the word `Bearer `). *(Swagger's `Authorize` button is only for calling endpoints inside `/docs` and is not needed for the frontend.)*
4. Open a fresh tab (or Incognito window) and paste the token cleanly after `#access_token=`:
   ```text
   https://twiggygenie-agent.vercel.app/auth/callback#access_token=PASTE_RAW_JWT_HERE
   ```
   *(For local development, replace the origin with `http://localhost:3000`.)*
5. Press **Enter** &mdash; `/auth/callback` validates the token via `POST /api/v1/auth/session`, saves a 72-hour session token, strips the hash from the URL bar, and signs straight into `/genie` as that exact isolated test user.

#### Option B &mdash; Generate via `curl` (Copy-Ready Test Profiles)

```bash
# Preset A: Vegetarian + Peanut Allergy (Bengaluru, ₹500 budget)
curl -X POST "<API_BASE_URL>/api/eval/token" \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'

# Preset B: Strict Jain Profile + Dairy Allergy (Mumbai, ₹800 budget)
curl -X POST "<API_BASE_URL>/api/eval/token" \
  -H "Content-Type: application/json" \
  -d '{"diet":"jain","allergens":["dairy"],"city":"Mumbai","budget":800}'

# Preset C: Eggetarian Profile (Hyderabad, ₹600 budget)
curl -X POST "<API_BASE_URL>/api/eval/token" \
  -H "Content-Type: application/json" \
  -d '{"diet":"eggetarian","allergens":[],"city":"Hyderabad","budget":600}'
```

</details>

---

## Setup and Environment Configuration

<details>
<summary><strong>Full Local Setup, <code>.env.example</code>, Dataset Seeding, Tests & Evaluation Commands</strong></summary>

### Prerequisites
- **Python** `3.11+` and **uv** (`0.11+`)
- **Node.js** `24+` and **npm** (`11+`)
- **PostgreSQL 16+** (Docker via `docker-compose.yml` or Supabase PostgreSQL) & **Redis 8**

### 1. Environment Variables (`.env.example`)
Copy the secret-free template **[`.env.example`](.env.example)** to `.env` in the repository root and set `DATABASE_URL`, `JWT_SECRET_KEY`, `GEMINI_API_KEY`, and Supabase Google OAuth variables:

```bash
cp .env.example .env
```

### 2. Start Local Infra, Run Migrations & Seed Dataset
```bash
# Optional local PostgreSQL + Redis containers
docker compose up -d

cd backend
uv sync
uv run alembic upgrade head
uv run python scripts/seed_dataset.py --source json
```

### 3. Run Backend (`/api/v1/*` + `/mcp`) & Frontend (`apps/web`)
```bash
# Terminal 1 — Backend API & Streamable HTTP MCP Server
cd backend
uv run uvicorn twiggy.api.main:app --reload --host 0.0.0.0 --port 8000

# Terminal 2 — Next.js Frontend
cd apps/web
npm install
npm run dev
```

### 4. Verification Suites & Automated Benchmark
```bash
# Backend checks & deterministic tests (64 cases)
cd backend
uv run ruff check src tests scripts migrations ../evaluations
uv run mypy src
uv run pytest -v

# Frontend checks & unit tests (28 cases)
cd apps/web
npm run typecheck && npm run lint && npm test

# Unmocked Phase 8 Evaluation Runner (requires GEMINI_API_KEY & seeded DB)
cd backend
uv run python ../evaluations/run_evals.py --suite all --delay-ms 300
```

</details>

---

## AI Usage Log

| Scope | Model / Tooling Used | How It Was Verified & Governed |
| :--- | :--- | :--- |
| **Runtime Genie Agent** | Google Gemini Developer API (`gemini-3.1-flash-lite` primary, `gemini-3.5-flash-lite` automatic failover) via LangGraph (`langgraph`) & `langchain-google-genai` | All 54 benchmark scenarios (`511,294` total tokens / `$0.053208` logged in [`eval_20261224_131632.json`](evaluations/reports/eval_20261224_131632.json)) execute against real MCP tool calls enforced by Python `SafetyGate` and server-side guardrails. |
| **Development & Engineering Workflow** | AI coding assistance used alongside human architecture design across multi-phase planning, scaffolding, refactoring, test expansion, SQL query optimization, and documentation | Every generated change was reviewed locally, linted (`ruff`, `mypy --strict`, `tsc --noEmit`, `eslint`), and verified with automated tests (`64` backend pytest + `28` Vitest + unmocked evaluation runs) and manual browser QA. |

---

## Project Structure

<details>
<summary><strong>Inspect Monorepo Organization & Detailed Technical Docs</strong></summary>

```text
Twiggy-Genie/
├── apps/web/               # Next.js 16 frontend, Tailwind v4, Motion, optimistic stores & Vitest suite
├── backend/                # FastAPI modular monolith, SQLAlchemy async, Alembic, MCP SDK, LangGraph & Pytest suite
│   ├── src/twiggy/
│   │   ├── agent/          # LangGraph state, nodes, SafetyGate, SSE streaming & Streamable HTTP MCP bridge
│   │   ├── application/    # Shared Restaurant, Auth, Cart, GroupCart & Order services
│   │   ├── api/v1/         # REST APIs (/auth, /users, /restaurants, /carts, /group-carts, /orders, /genie, /recommendations)
│   │   ├── domain/         # Enums, pricing policy (GST/delivery fees) & exceptions
│   │   ├── guardrails/     # Deterministic dietary, Jain, allergen, budget, transaction & prompt-injection modules
│   │   ├── infrastructure/ # Async SQLAlchemy models/repositories, Supabase OAuth/JWT verification & dataset loader
│   │   ├── mcp/            # Single authenticated Streamable HTTP /mcp server (8 tools)
│   │   └── simulator/      # Deterministic 15s order lifecycle progression loop
├── data/                   # Official dataset (data/raw/ read-only) — see data/README.md
├── docs/                   # Deeper technical references: docs/AGENT_WORKFLOW.md & docs/MCP.md
├── evaluations/            # Phase 8 unmocked benchmark framework, metrics & JSON/Markdown reports
├── .env.example            # Secret-free runtime configuration template
├── ARCHITECTURE.md         # Complete system architecture, ER model, trade-offs & deployment spec
└── README.md               # Showcase, live demo guide, test logins, setup, benchmarks & AI usage log
```

- **Deep Technical References:** [System Architecture](ARCHITECTURE.md) &middot; [MCP Server Contract](docs/MCP.md) &middot; [LangGraph & SSE Streaming Contract](docs/AGENT_WORKFLOW.md) &middot; [Evaluation Framework](evaluations/README.md) &middot; [Dataset Notes](data/README.md)

</details>

---

<div align="center">

<img src="apps/web/public/images/landing/closing-feast.jpg" width="100%" alt="Warm dessert and artisanal dining close-up inviting users to try Twiggy Genie" />

<br /><br />

<h3>Ready for your next great meal?</h3>

<p>Experience deterministic food safety paired with natural, transparent AI ordering.</p>

<p>
  <a href="https://twiggygenie-agent.vercel.app/">
    <img src="https://img.shields.io/badge/Open_Twiggy_Genie_Live-E6AE52?style=for-the-badge&logoColor=14100C" alt="Open Twiggy Genie Live" />
  </a>
</p>

<sub>Built by <strong>Sameer Prajapati</strong> &middot; Licensed under the <a href="LICENSE">MIT License</a></sub>

</div>
