from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, status

from twiggy.api.dependencies import (
    get_confirmation_service,
    get_current_user,
    get_order_service,
)
from twiggy.application.services import ConfirmationService, OrderService
from twiggy.infrastructure.database.models import UserModel
from twiggy.schemas import (
    ConfirmOrderRequest,
    ErrorResponse,
    OrderCancelRequest,
    OrderCreateRequest,
    OrderListResponse,
    OrderPreviewRequest,
    OrderPreviewResponse,
    OrderResponse,
    OrderTrackResponse,
)

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.post(
    "/preview",
    response_model=OrderPreviewResponse,
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Preview cart and create expiring confirmation_id",
)
async def preview_order(
    current_user: Annotated[UserModel, Depends(get_current_user)],
    confirmation_service: Annotated[ConfirmationService, Depends(get_confirmation_service)],
    payload: OrderPreviewRequest | None = None,
) -> OrderPreviewResponse:
    """Validate cart and issue a single-use expiring confirmation_id."""
    return await confirmation_service.preview_order(
        current_user,
        payload or OrderPreviewRequest(),
    )


@router.post(
    "/confirm",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Place an order using an unexpired confirmation_id",
)
async def confirm_order(
    payload: ConfirmOrderRequest,
    current_user: Annotated[UserModel, Depends(get_current_user)],
    confirmation_service: Annotated[ConfirmationService, Depends(get_confirmation_service)],
    idempotency_key_header: Annotated[
        str | None, Header(alias="Idempotency-Key")
    ] = None,
) -> OrderResponse:
    """Place an order atomically using a validated single-use confirmation_id."""
    effective = payload
    if payload.idempotency_key is None and idempotency_key_header:
        effective = payload.model_copy(update={"idempotency_key": idempotency_key_header})
    return await confirmation_service.place_order_with_confirmation(current_user, effective)


@router.post(
    "",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Place an order from the active cart",
)
async def create_order(
    payload: OrderCreateRequest,
    current_user: Annotated[UserModel, Depends(get_current_user)],
    order_service: Annotated[OrderService, Depends(get_order_service)],
    idempotency_key_header: Annotated[
        str | None, Header(alias="Idempotency-Key")
    ] = None,
) -> OrderResponse:
    """Atomically create an order from the user's cart with idempotent replay support."""
    effective_payload = payload
    if payload.idempotency_key is None and idempotency_key_header:
        effective_payload = payload.model_copy(
            update={"idempotency_key": idempotency_key_header}
        )
    return await order_service.create_order(current_user, effective_payload)


@router.get(
    "",
    response_model=OrderListResponse,
    responses={401: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="List authenticated user's order history",
)
async def list_orders(
    current_user: Annotated[UserModel, Depends(get_current_user)],
    order_service: Annotated[OrderService, Depends(get_order_service)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> OrderListResponse:
    """Return paginated order history owned by the authenticated user."""
    return await order_service.list_orders(
        current_user.id,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{order_id}",
    response_model=OrderResponse,
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="Get owned order details",
)
async def get_order_detail(
    order_id: str,
    current_user: Annotated[UserModel, Depends(get_current_user)],
    order_service: Annotated[OrderService, Depends(get_order_service)],
) -> OrderResponse:
    """Retrieve order details and snapshots owned by the authenticated user."""
    return await order_service.get_order(current_user.id, order_id)


@router.get(
    "/{order_id}/track",
    response_model=OrderTrackResponse,
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="Track order status and timeline",
)
async def track_order(
    order_id: str,
    current_user: Annotated[UserModel, Depends(get_current_user)],
    order_service: Annotated[OrderService, Depends(get_order_service)],
) -> OrderTrackResponse:
    """Return current status, timestamps, and lifecycle timeline for an owned order."""
    return await order_service.track_order(current_user.id, order_id)


@router.post(
    "/{order_id}/cancel",
    response_model=OrderResponse,
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
    summary="Cancel an eligible order",
)
async def cancel_order(
    order_id: str,
    current_user: Annotated[UserModel, Depends(get_current_user)],
    order_service: Annotated[OrderService, Depends(get_order_service)],
    payload: OrderCancelRequest | None = None,
) -> OrderResponse:
    """Cancel an owned order if it is still in PLACED or ACCEPTED status."""
    reason = payload.reason if payload is not None else None
    return await order_service.cancel_order(current_user.id, order_id, reason=reason)
