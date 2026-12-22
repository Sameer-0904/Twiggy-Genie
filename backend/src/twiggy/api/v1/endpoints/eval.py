from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from twiggy.api.dependencies import get_auth_service
from twiggy.application.services import AuthService
from twiggy.schemas import ErrorResponse, EvalTokenRequest, EvalTokenResponse

router = APIRouter(prefix="/api/eval", tags=["Evaluation"])


@router.post(
    "/token",
    response_model=EvalTokenResponse,
    responses={422: {"model": ErrorResponse}},
    summary="Issue an isolated bearer token for automated evaluation",
)
async def create_eval_token(
    payload: EvalTokenRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> EvalTokenResponse:
    """Create a fresh isolated evaluation user with the supplied profile and return a JWT."""
    _, token = await auth_service.create_eval_user_and_token(
        diet_raw=payload.diet,
        allergens=payload.allergens,
        city_raw=payload.city,
        budget=payload.budget,
    )
    return EvalTokenResponse(token=token)
