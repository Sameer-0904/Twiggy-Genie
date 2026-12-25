from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from twiggy.api.dependencies import get_contextual_service, get_current_user
from twiggy.application.services import ContextualService
from twiggy.infrastructure.database.models import UserModel
from twiggy.schemas import ContextualRecommendationsResponse, ErrorResponse

router = APIRouter(prefix="/recommendations", tags=["Personalized Recommendations"])


@router.get(
    "/contextual",
    response_model=ContextualRecommendationsResponse,
    responses={401: {"model": ErrorResponse}},
    summary="Get time-of-day, weather-aware, and past-order usual suggestions",
)
async def get_contextual_recommendations(
    current_user: Annotated[UserModel, Depends(get_current_user)],
    contextual_service: Annotated[ContextualService, Depends(get_contextual_service)],
    client_hour: Annotated[int | None, Query(ge=0, le=23)] = None,
    include_weather: bool = True,
    limit: Annotated[int, Query(ge=1, le=20)] = 8,
) -> ContextualRecommendationsResponse:
    """Return personalized safe picks tailored by meal window, city weather, and order history."""
    return await contextual_service.get_contextual_recommendations(
        current_user,
        client_hour=client_hour,
        include_weather=include_weather,
        limit=limit,
    )
