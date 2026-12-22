from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncGenerator
from typing import Annotated, Any
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import StreamingResponse

from twiggy.agent import format_sse_event
from twiggy.api.dependencies import get_bearer_token, get_current_user, get_genie_service
from twiggy.application.services import GenieService
from twiggy.domain.exceptions import TwiggyDomainError
from twiggy.infrastructure.database.models import UserModel
from twiggy.mcp.context import get_mcp_session_factory
from twiggy.schemas import (
    ConversationDetailDTO,
    ConversationSummaryDTO,
    ErrorResponse,
    GenieChatRequest,
    GenieChatResponse,
)

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/genie", tags=["Genie"])


@router.post(
    "/chat",
    responses={
        200: {"content": {"text/event-stream": {}}},
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Stream a conversational turn with Genie over SSE",
)
async def chat_stream(
    request: Request,
    payload: GenieChatRequest,
    current_user: Annotated[UserModel, Depends(get_current_user)],
    bearer_token: Annotated[str, Depends(get_bearer_token)],
    genie_service: Annotated[GenieService, Depends(get_genie_service)],
) -> StreamingResponse:
    """Execute one Genie turn over authenticated /mcp tools and stream SSE events."""
    conversation_id = await genie_service.prepare_conversation(
        user=current_user,
        conversation_id=payload.conversation_id,
        user_message=payload.message,
    )

    async def event_stream() -> AsyncGenerator[str, None]:
        queue: asyncio.Queue[str | None] = asyncio.Queue()

        async def _emitter(event: dict[str, Any]) -> None:
            await queue.put(format_sse_event(str(event["event"]), dict(event["data"])))

        async def _produce() -> None:
            session_factory = get_mcp_session_factory()
            try:
                async with session_factory() as stream_session:
                    response = await genie_service.run_turn(
                        user=current_user,
                        bearer_token=bearer_token,
                        user_message=payload.message,
                        conversation_id=conversation_id,
                        asgi_app=request.app,
                        event_emitter=_emitter,
                        session_override=stream_session,
                    )
                await queue.put(format_sse_event("done", response.model_dump(mode="json")))
            except TwiggyDomainError as exc:
                await queue.put(
                    format_sse_event("error", {"code": exc.code, "message": exc.message})
                )
            except Exception:
                logger.exception(
                    "genie_sse_stream_failed",
                    conversation_id=str(conversation_id),
                    user_id=str(current_user.id),
                )
                await queue.put(
                    format_sse_event(
                        "error",
                        {
                            "code": "GENIE_STREAM_ERROR",
                            "message": "Unable to complete your request right now.",
                        },
                    )
                )
            finally:
                await queue.put(None)

        producer = asyncio.create_task(_produce())
        try:
            while True:
                frame = await queue.get()
                if frame is None:
                    break
                yield frame
            await producer
        finally:
            if not producer.done():
                producer.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await producer

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post(
    "/chat/sync",
    response_model=GenieChatResponse,
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Execute one Genie turn synchronously and return JSON",
)
async def chat_sync(
    request: Request,
    payload: GenieChatRequest,
    current_user: Annotated[UserModel, Depends(get_current_user)],
    bearer_token: Annotated[str, Depends(get_bearer_token)],
    genie_service: Annotated[GenieService, Depends(get_genie_service)],
) -> GenieChatResponse:
    """Run one synchronous Genie turn using authenticated Streamable HTTP /mcp tools."""
    return await genie_service.run_turn(
        user=current_user,
        bearer_token=bearer_token,
        user_message=payload.message,
        conversation_id=payload.conversation_id,
        asgi_app=request.app,
    )


@router.get(
    "/conversations",
    response_model=list[ConversationSummaryDTO],
    responses={401: {"model": ErrorResponse}},
    summary="List conversations for the authenticated user",
)
async def list_conversations(
    current_user: Annotated[UserModel, Depends(get_current_user)],
    genie_service: Annotated[GenieService, Depends(get_genie_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[ConversationSummaryDTO]:
    """Return recent Genie conversation threads belonging to the current user."""
    return await genie_service.list_conversations(current_user, limit=limit)


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetailDTO,
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
    summary="Get conversation thread history and state",
)
async def get_conversation(
    conversation_id: UUID,
    current_user: Annotated[UserModel, Depends(get_current_user)],
    genie_service: Annotated[GenieService, Depends(get_genie_service)],
) -> ConversationDetailDTO:
    """Return messages and context state for an owned Genie conversation."""
    return await genie_service.get_conversation(current_user, conversation_id)


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
    summary="Delete an owned conversation thread",
)
async def delete_conversation(
    conversation_id: UUID,
    current_user: Annotated[UserModel, Depends(get_current_user)],
    genie_service: Annotated[GenieService, Depends(get_genie_service)],
) -> Response:
    """Delete an owned conversation and return 204 No Content."""
    await genie_service.delete_conversation(current_user, conversation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
