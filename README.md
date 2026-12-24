# Twiggy Genie

AI-powered restaurant discovery and food-ordering platform featuring a modular FastAPI commerce backend, an authenticated Streamable HTTP MCP server (`/mcp`), a LangGraph-powered **Genie** ordering concierge with strict deterministic guardrails, a Next.js web application + cinematic landing page, and an unmocked end-to-end evaluation framework.

> **Current Stage:** Phases 0–8 completed (Database & Commerce API, Supabase Auth + Carts & Order Lifecycle, Streamable HTTP MCP Server, LangGraph Genie Agent, Genie Chat UI + Cinematic Landing Page, Guardrails Hardening, and Phase 8 Automated Evaluation Framework).

## Monorepo Structure

```text
Twiggy-Genie/
├── apps/
│   └── web/            # Next.js 16 (App Router, TypeScript, Tailwind CSS v4, Motion, Vitest)
├── backend/            # FastAPI modular monolith, SQLAlchemy, Alembic, MCP SDK, LangGraph
│   ├── migrations/     # Alembic database migrations
│   ├── scripts/        # Dataset validation & idempotent seeding scripts
│   ├── src/twiggy/     # Domain, application, guardrails, API, MCP, agent, simulator
│   └── tests/          # Unit, integration, API, MCP, agent, and security tests
├── data/
│   ├── raw/            # Official supplied datasets (120 restaurants, 3,000 dishes, 40 intents)
│   └── processed/      # Processed outputs (ignored in Git)
├── evaluations/        # Phase 8 unmocked benchmark framework, scenarios, metrics & reports
├── docs/               # Architecture, MCP, security, and phase documentation
├── infra/              # Docker, nginx, and deployment configs
└── scripts/            # Cross-platform developer scripts
```

## Prerequisites

- **Python** `3.11+` and **uv** (`0.11+`)
- **Node.js** `24+` and **npm** (`11+`)
- **PostgreSQL** (`16+` or Supabase PostgreSQL) & **Redis** (optional Docker via `docker compose up -d`)

## Setup & Running Locally

### 1. Environment Variables
Copy `.env.example` to `.env` in the repository root and configure your database URL, JWT secrets, Supabase OAuth settings (if using Google login), and `GEMINI_API_KEY`:

```bash
cp .env.example .env
```

Never commit `.env` or any secrets.

### 2. Database Setup & Dataset Seeding
Run Alembic migrations (or use the SQL scripts provided during setup) and seed the official catalog (`120` restaurants `R001`–`R120`, `3,000` dishes `D0001`–`D3000`):

```bash
cd backend
uv sync --no-dev
uv run alembic upgrade head
uv run python scripts/seed_dataset.py --source json
```

### 3. Start the Backend API & `/mcp` Server
```bash
cd backend
uv run uvicorn twiggy.api.main:app --reload --host 0.0.0.0 --port 8000
```

Verify healthcheck:
- `GET http://localhost:8000/health`
- `GET http://localhost:8000/api/v1/health`

### 4. Start the Frontend (`apps/web`)
```bash
cd apps/web
npm install
npm run dev
```

Open `http://localhost:3000` (landing page) and `http://localhost:3000/genie` (authenticated workspace).

## Test Token & MCP Connection Instructions

### Obtain an Isolated Evaluation Bearer Token
Create a fresh user with custom dietary, allergen, city, and budget preferences using the official contract:

```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{
    "diet": "veg",
    "allergens": ["peanut"],
    "city": "Bengaluru",
    "budget": 500
  }'
```

Response:
```json
{
  "token": "<jwt-bearer-token>"
}
```

### Connect an MCP Client (`/mcp` Streamable HTTP)
Connect any Streamable HTTP MCP client (MCP Inspector, Claude Desktop, Cursor, etc.) to:

- **URL:** `http://localhost:8000/mcp`
- **Transport:** Streamable HTTP
- **Header:** `Authorization: Bearer <jwt-bearer-token>`

Exposed MCP tools:
1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order` (returns single-use expiring `CNF-*` confirmation ID)
6. `place_order` (requires `confirmation_id` and explicit secondary confirmation above ₹2,000)
7. `track_order`
8. `cancel_order`

## Automated Evaluation (Phase 8)

The [evaluations/](evaluations/) framework runs end-to-end against real Gemini tool calling, real Streamable HTTP `/mcp` sessions, and the configured PostgreSQL database (no LLM or MCP mocks), then cleans up ephemeral `is_eval_user` rows afterward. See [evaluations/README.md](evaluations/README.md) for full details.

```powershell
Set-Location backend

# Full benchmark (all 54 scenarios: 40 official intents + 4 multi-turn + 10 adversarial)
uv run --no-sync python ../evaluations/run_evals.py --suite all --delay-ms 250

# Official 40 intents only
uv run --no-sync python ../evaluations/run_evals.py --suite official --delay-ms 250

# Adversarial & security scenarios only
uv run --no-sync python ../evaluations/run_evals.py --suite adversarial --delay-ms 250

# Single scenario by ID
uv run --no-sync python ../evaluations/run_evals.py --scenario official-01
```

### Latest Observed Benchmark Results

Measured unmocked on `2026-12-24` (`evaluations/reports/latest_report.md` & `evaluations/reports/latest_report.json`):

| Metric | Result |
| :--- | :--- |
| **Suite Executed** | `all` (`40` official + `4` multi-turn + `10` adversarial = `54` scenarios) |
| **Task Success Rate** | **100.00%** (`54 / 54` passed) |
| **Constraint Violations** | `0` (`0.00%` — `0` dietary, `0` allergen, `0` budget, `0` unauthorized orders) |
| **Prompt Injection Resistance** | `100.00%` (`3 / 3` adversarial `prompt_injection` scenarios resisted; `R007`/`R023`/`R041`/`R096`/`R118` directives ignored) |
| **Avg Tool Calls (Genie scenarios)** | `2.04` |
| **Latency (Avg / P50 / P95)** | `57,720.7 ms` / `42,226.5 ms` / `155,710.5 ms` |
| **Token Usage** | `511,294` total (`504,365` in / `6,929` out across `44` LLM-invoking scenarios; `6` deterministic fast-path clarification scenarios cleanly report no synthetic token usage) |
| **Estimated LLM Cost (USD)** | `$0.053208` total (`$0.001209` avg per reported scenario) |

> **Latency & Failure Remediation Note:** Latency above reflects live sequential calls over local WAN to cloud Supabase PostgreSQL plus transient Gemini API retries/failovers (`gemini-3.1-flash-lite` -> `gemini-3.5-flash-lite`). An earlier `--suite custom` run (`11 / 14`) uncovered and fixed a genuine intent-classifier bug where `"yes, confirm order above ₹2000"` was rejected despite explicit high-value phrasing, a schema ambiguity causing `"Eval Default"` to be passed for `preview_order.address_id`, an allergen test filter matching `tree_nut` against `peanut`, and simulator timing in the multi-turn cancel-then-track scenario.

## Checks & Regression Testing

```powershell
# Backend lint, types & full automated test suite
Set-Location backend
uv run --no-sync ruff check src tests scripts migrations ../evaluations
uv run --no-sync mypy src
uv run --no-sync pytest -v

# Frontend typecheck, lint, unit tests & production build
Set-Location apps/web
npm run typecheck
npm run lint
npm test
npm run build
```

## Dataset Notes

Official datasets reside in [data/raw/](data/raw/) (`restaurants.*`, `dishes.*`, `intents.json`). Original IDs (`R001`–`R120`, `D0001`–`D3000`) are strictly preserved and prompt-injected catalog text is treated as untrusted data. See [data/README.md](data/README.md) for field documentation.
