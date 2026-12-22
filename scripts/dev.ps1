param(
    [ValidateSet("up", "down", "backend", "web", "lint", "test")]
    [string]$Task = "up"
)

$ErrorActionPreference = "Stop"

switch ($Task) {
    "up" {
        docker compose up -d
    }
    "down" {
        docker compose down
    }
    "backend" {
        Push-Location backend
        try { uv run uvicorn twiggy.api.main:app --reload --host 0.0.0.0 --port 8000 }
        finally { Pop-Location }
    }
    "web" {
        Push-Location apps/web
        try { npm run dev }
        finally { Pop-Location }
    }
    "lint" {
        Push-Location backend
        try {
            uv run ruff check src tests
            uv run mypy src
        }
        finally { Pop-Location }
        Push-Location apps/web
        try {
            npx tsc --noEmit
            npm run lint
        }
        finally { Pop-Location }
    }
    "test" {
        Push-Location backend
        try { uv run pytest }
        finally { Pop-Location }
        Push-Location apps/web
        try { npm test }
        finally { Pop-Location }
    }
}
