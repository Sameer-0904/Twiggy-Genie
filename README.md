# Twiggy Genie

AI-powered restaurant discovery and food-ordering platform with a FastAPI commerce backend, a Streamable HTTP MCP server (`/mcp`), a LangGraph-powered Genie agent, and a Next.js web application.

> **Current Stage:** Phase 0 — Repository Foundation & Project Setup. Business endpoints, MCP tools, agent workflows, and dataset ingestion will be implemented incrementally starting in Phase 1.

## Monorepo Structure

```text
Twiggy-Genie/
├── apps/
│   └── web/            # Next.js (App Router, TypeScript, Tailwind CSS, Vitest)
├── backend/            # FastAPI modular monolith, SQLAlchemy, Alembic, MCP SDK, LangGraph
│   ├── migrations/     # Alembic database migrations
│   ├── scripts/        # Dataset validation & seeding scripts (Phase 1+)
│   ├── src/twiggy/     # Domain, application, guardrails, API, MCP, agent, simulator
│   └── tests/          # Unit, integration, API, MCP, and security tests
├── data/
│   ├── raw/            # Official supplied datasets (read-only)
│   └── processed/      # Processed outputs (ignored in Git)
├── evaluations/        # Intent loader, runners, metrics, and adversarial scenarios (Phase 5)
├── docs/               # Architecture, API, MCP, security, and deployment docs
├── infra/              # Docker, nginx, and deployment configs
└── scripts/            # Cross-platform developer scripts
```

## Prerequisites

- **Python** `3.11+` and **uv** (`0.11+`)
- **Node.js** `24+` and **npm** (`11+`)
- **Docker** (for local PostgreSQL 16 and Redis 8)

## Quick Start (Local Development)

### 1. Configure Environment Variables
```bash
cp .env.example .env
```
Update `JWT_SECRET_KEY`, database credentials if desired, and `GEMINI_API_KEY` (required later in Phase 4+). Never commit `.env`.

### 2. Start Local Infrastructure
```bash
docker compose up -d
```
Starts PostgreSQL on `localhost:5432` and Redis on `localhost:6379`.

### 3. Run the Backend (FastAPI)
```bash
cd backend
uv sync
uv run uvicorn twiggy.api.main:app --reload --host 0.0.0.0 --port 8000
```
Verify healthcheck: `GET http://localhost:8000/health` (and `GET http://localhost:8000/api/v1/health`).

### 4. Run the Frontend (Next.js)
```bash
cd apps/web
npm install
npm run dev
```
Open `http://localhost:3000`.

## Checks & Testing

- **Backend lint, types & tests:**
  ```bash
  cd backend
  uv run ruff check src tests
  uv run mypy src
  uv run pytest
  ```
- **Frontend typecheck, lint & tests:**
  ```bash
  cd apps/web
  npx tsc --noEmit
  npm run lint
  npm test
  ```
- **Windows helper script:** `.\scripts\dev.ps1 -Task lint` or `.\scripts\dev.ps1 -Task test`.

## Dataset Notes

Official datasets reside in [data/raw/](data/raw/) (`restaurants.*`, `dishes.*`, `intents.json`). See [data/README.md](data/README.md) for schema documentation and the Phase 1 validation/seeding workflow.
