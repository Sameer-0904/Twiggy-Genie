.PHONY: help up down logs backend-install backend-dev backend-test backend-lint web-install web-dev web-test web-lint

help:
	@echo "Twiggy Genie Monorepo Commands:"
	@echo "  make up              - Start local PostgreSQL & Redis containers"
	@echo "  make down            - Stop local infrastructure containers"
	@echo "  make logs            - Tail container logs"
	@echo "  make backend-install - Install & sync backend Python deps via uv"
	@echo "  make backend-dev     - Run FastAPI dev server on :8000"
	@echo "  make backend-lint    - Run ruff & mypy in backend"
	@echo "  make backend-test    - Run pytest in backend"
	@echo "  make web-install     - Install frontend npm deps"
	@echo "  make web-dev         - Run Next.js dev server on :3000"
	@echo "  make web-lint        - Run TypeScript check & ESLint in apps/web"
	@echo "  make web-test        - Run Vitest in apps/web"

up:
	docker compose up -d

down:
	docker compose down

logs:
	docker compose logs -f

backend-install:
	cd backend && uv sync

backend-dev:
	cd backend && uv run uvicorn twiggy.api.main:app --reload --host 0.0.0.0 --port 8000

backend-lint:
	cd backend && uv run ruff check src tests && uv run mypy src

backend-test:
	cd backend && uv run pytest

web-install:
	cd apps/web && npm install

web-dev:
	cd apps/web && npm run dev

web-lint:
	cd apps/web && npx tsc --noEmit && npm run lint

web-test:
	cd apps/web && npm test
