from __future__ import annotations

from fastapi import APIRouter

from twiggy.api.v1.endpoints.auth import router as auth_router
from twiggy.api.v1.endpoints.carts import router as carts_router
from twiggy.api.v1.endpoints.genie import router as genie_router
from twiggy.api.v1.endpoints.group_carts import router as group_carts_router
from twiggy.api.v1.endpoints.health import router as health_router
from twiggy.api.v1.endpoints.orders import router as orders_router
from twiggy.api.v1.endpoints.recommendations import router as recommendations_router
from twiggy.api.v1.endpoints.restaurants import router as restaurants_router
from twiggy.api.v1.endpoints.users import router as users_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(restaurants_router)
api_v1_router.include_router(recommendations_router)
api_v1_router.include_router(carts_router)
api_v1_router.include_router(group_carts_router)
api_v1_router.include_router(orders_router)
api_v1_router.include_router(genie_router)
