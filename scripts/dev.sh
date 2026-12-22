#!/usr/bin/env bash
set -euo pipefail

docker compose up -d
echo "Infrastructure started (PostgreSQL on :5432, Redis on :6379)."
echo "Run backend: cd backend && uv run uvicorn twiggy.api.main:app --reload --port 8000"
echo "Run web:     cd apps/web && npm run dev"
