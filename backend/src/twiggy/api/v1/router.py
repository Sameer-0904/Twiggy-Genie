from __future__ import annotations

from fastapi import APIRouter

from twiggy.api.v1.endpoints.health import router as health_router
from twiggy.api.v1.endpoints.restaurants import router as restaurants_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health_router)
api_v1_router.include_router(restaurants_router)
