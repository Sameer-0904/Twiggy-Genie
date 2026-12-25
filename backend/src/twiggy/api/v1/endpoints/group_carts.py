from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from fastapi.security import HTTPAuthorizationCredentials

from twiggy.api.dependencies import (
    bearer_scheme,
    get_auth_service,
    get_current_user,
    get_group_cart_service,
)
from twiggy.application.services import AuthService, GroupCartService
from twiggy.infrastructure.database.models import UserModel
from twiggy.schemas import (
    CartResponse,
    ErrorResponse,
    GroupCartCreateRequest,
    GroupCartItemAddRequest,
    GroupCartResponse,
)

router = APIRouter(prefix="/group-carts", tags=["Group Ordering"])


async def _optional_viewer_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> UUID | None:
    if credentials is None or credentials.scheme.lower() != "bearer":
        return None
    try:
        user = await auth_service.authenticate_bearer_token(credentials.credentials)
        return user.id
    except Exception:
        return None


@router.post(
    "",
    response_model=GroupCartResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
    summary="Create a shareable group-ordering cart link owned by the authenticated user",
)
async def create_group_cart(
    payload: GroupCartCreateRequest,
    current_user: Annotated[UserModel, Depends(get_current_user)],
    group_service: Annotated[GroupCartService, Depends(get_group_cart_service)],
) -> GroupCartResponse:
    """Start a collaborative group order session."""
    return await group_service.create_group_cart(current_user, payload)


@router.get(
    "/{share_code}",
    response_model=GroupCartResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Retrieve a shared group cart by share code",
)
async def get_group_cart(
    share_code: str,
    viewer_id: Annotated[UUID | None, Depends(_optional_viewer_id)],
    group_service: Annotated[GroupCartService, Depends(get_group_cart_service)],
) -> GroupCartResponse:
    """View a shared group cart's host-safe dishes and contributors."""
    return await group_service.get_group_cart(share_code, viewer_user_id=viewer_id)


@router.post(
    "/{share_code}/items",
    response_model=GroupCartResponse,
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Add a dish as a participant using the group share code",
)
async def add_group_cart_item(
    share_code: str,
    payload: GroupCartItemAddRequest,
    viewer_id: Annotated[UUID | None, Depends(_optional_viewer_id)],
    group_service: Annotated[GroupCartService, Depends(get_group_cart_service)],
) -> GroupCartResponse:
    """Add a participant dish validated against host safety rules and single-kitchen lock."""
    return await group_service.add_participant_item(
        share_code,
        payload,
        viewer_user_id=viewer_id,
    )


@router.delete(
    "/{share_code}/items/{item_id}",
    response_model=GroupCartResponse,
    responses={
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
    summary="Remove an item from an open group cart",
)
async def delete_group_cart_item(
    share_code: str,
    item_id: UUID,
    viewer_id: Annotated[UUID | None, Depends(_optional_viewer_id)],
    group_service: Annotated[GroupCartService, Depends(get_group_cart_service)],
    participant_name: Annotated[str | None, Query(max_length=60)] = None,
) -> GroupCartResponse:
    """Remove an item as the host or matching participant."""
    return await group_service.remove_participant_item(
        share_code,
        item_id=item_id,
        viewer_user_id=viewer_id,
        participant_name=participant_name,
    )


@router.post(
    "/{share_code}/sync-to-cart",
    response_model=CartResponse,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
    summary="Lock group cart and load items into the owner's checkout cart",
)
async def sync_group_cart_to_owner(
    share_code: str,
    current_user: Annotated[UserModel, Depends(get_current_user)],
    group_service: Annotated[GroupCartService, Depends(get_group_cart_service)],
) -> CartResponse:
    """Allow only the authenticated host to convert group items into their checkout cart."""
    return await group_service.sync_to_owner_cart(current_user, share_code)
