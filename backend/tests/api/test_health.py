from __future__ import annotations

from httpx import AsyncClient

from twiggy import __version__


async def test_root_health_returns_ok(async_client: AsyncClient) -> None:
    """Verify GET /health returns Phase 0 liveness metadata."""
    response = await async_client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "Twiggy Genie"
    assert payload["version"] == __version__


async def test_v1_health_returns_ok(async_client: AsyncClient) -> None:
    """Verify GET /api/v1/health mirrors the root healthcheck."""
    response = await async_client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
