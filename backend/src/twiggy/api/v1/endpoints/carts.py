from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from twiggy.api.dependencies import get_cart_service, get_current_user
from twiggy.application.services import CartService
from twiggy.infrastructure.database.models import UserModel
from twiggy.schemas import (
    CartItemAddRequest,
    CartItemUpdateRequest,
    CartResponse,
    ErrorResponse,
)

router = APIRouter(prefix="/carts", tags=["Carts"])


@router.get(
    "/current",
    response_model=CartResponse,
    responses={401: {"model": ErrorResponse}},
    summary="View active shopping cart",
)
async def get_current_cart(
    current_user: Annotated[UserModel, Depends(get_current_user)],
    cart_service: Annotated[CartService, Depends(get_cart_service)],
) -> CartResponse:
    """Return the authenticated user's cart with server-calculated totals."""
    return await cart_service.get_cart(current_user)


@router.post(
    "/items",
    response_model=CartResponse,
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Add a dish to cart",
)
async def add_cart_item(
    payload: CartItemAddRequest,
    current_user: Annotated[UserModel, Depends(get_current_user)],
    cart_service: Annotated[CartService, Depends(get_cart_service)],
) -> CartResponse:
    """Add a dish to the authenticated user's cart."""
    return await cart_service.add_item(
        current_user,
        dish_id=payload.dish_id,
        quantity=payload.quantity,
        replace_restaurant_cart=payload.replace_restaurant_cart,
    )


@router.patch(
    "/items/{item_id}",
    response_model=CartResponse,
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Update cart item quantity",
)
async def update_cart_item(
    item_id: UUID,
    payload: CartItemUpdateRequest,
    current_user: Annotated[UserModel, Depends(get_current_user)],
    cart_service: Annotated[CartService, Depends(get_cart_service)],
) -> CartResponse:
    """Update quantity of an owned cart item (0 removes it)."""
    return await cart_service.update_item_quantity(
        current_user,
        item_id=item_id,
        quantity=payload.quantity,
    )


@router.delete(
    "/items/{item_id}",
    response_model=CartResponse,
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="Remove item from cart",
)
async def remove_cart_item(
    item_id: UUID,
    current_user: Annotated[UserModel, Depends(get_current_user)],
    cart_service: Annotated[CartService, Depends(get_cart_service)],
) -> CartResponse:
    """Remove an owned item from the authenticated user's cart."""
    return await cart_service.remove_item(current_user, item_id=item_id)


@router.delete(
    "",
    response_model=CartResponse,
    responses={401: {"model": ErrorResponse}},
    summary="Clear active cart",
)
async def clear_current_cart(
    current_user: Annotated[UserModel, Depends(get_current_user)],
    cart_service: Annotated[CartService, Depends(get_cart_service)],
) -> CartResponse:
    """Remove all items from the authenticated user's cart."""
    return await cart_service.clear_cart(current_user)
