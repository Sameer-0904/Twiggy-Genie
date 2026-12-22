from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status

from twiggy.api.dependencies import get_current_user, get_user_service
from twiggy.application.services import UserService
from twiggy.infrastructure.database.models import UserModel
from twiggy.schemas import (
    ErrorResponse,
    UserAddressCreateRequest,
    UserAddressResponse,
    UserAddressUpdateRequest,
    UserProfileResponse,
    UserProfileUpdateRequest,
)

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "/me",
    response_model=UserProfileResponse,
    responses={401: {"model": ErrorResponse}},
    summary="Get authenticated user profile and addresses",
)
async def get_my_profile(
    current_user: Annotated[UserModel, Depends(get_current_user)],
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> UserProfileResponse:
    """Return the authenticated user's profile, preferences, and saved addresses."""
    return await user_service.get_profile(current_user)


@router.patch(
    "/me",
    response_model=UserProfileResponse,
    responses={401: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Update dietary preferences, allergens, city, or budget",
)
async def update_my_profile(
    payload: UserProfileUpdateRequest,
    current_user: Annotated[UserModel, Depends(get_current_user)],
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> UserProfileResponse:
    """Update the authenticated user's dietary preferences and profile metadata."""
    return await user_service.update_profile(current_user, payload)


@router.get(
    "/me/addresses",
    response_model=list[UserAddressResponse],
    responses={401: {"model": ErrorResponse}},
    summary="List saved delivery addresses",
)
async def list_my_addresses(
    current_user: Annotated[UserModel, Depends(get_current_user)],
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> list[UserAddressResponse]:
    """List delivery addresses owned by the authenticated user."""
    return await user_service.list_addresses(current_user.id)


@router.post(
    "/me/addresses",
    response_model=UserAddressResponse,
    status_code=status.HTTP_201_CREATED,
    responses={401: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Create a saved delivery address",
)
async def create_my_address(
    payload: UserAddressCreateRequest,
    current_user: Annotated[UserModel, Depends(get_current_user)],
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> UserAddressResponse:
    """Add a delivery address owned by the authenticated user."""
    return await user_service.create_address(current_user.id, payload)


@router.patch(
    "/me/addresses/{address_id}",
    response_model=UserAddressResponse,
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Update an owned delivery address",
)
async def update_my_address(
    address_id: UUID,
    payload: UserAddressUpdateRequest,
    current_user: Annotated[UserModel, Depends(get_current_user)],
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> UserAddressResponse:
    """Modify a delivery address owned by the authenticated user."""
    return await user_service.update_address(current_user.id, address_id, payload)


@router.delete(
    "/me/addresses/{address_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="Delete an owned delivery address",
)
async def delete_my_address(
    address_id: UUID,
    current_user: Annotated[UserModel, Depends(get_current_user)],
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> Response:
    """Delete a delivery address owned by the authenticated user."""
    await user_service.delete_address(current_user.id, address_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
