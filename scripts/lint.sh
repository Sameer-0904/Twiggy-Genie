#!/usr/bin/env bash
set -euo pipefail

(cd backend && uv run ruff check src tests && uv run mypy src)
(cd apps/web && npx tsc --noEmit && npm run lint)
