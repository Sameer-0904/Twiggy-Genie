from __future__ import annotations

from typing import Annotated
from uuid import UUID

from mcp.server.mcpserver import MCPServer
from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.application.services import ConfirmationService
from twiggy.config.settings import Settings
from twiggy.domain.exceptions import DomainValidationError
from twiggy.infrastructure.database.models import UserModel
from twiggy.mcp.context import run_authenticated_tool
from twiggy.schemas.confirmation import OrderPreviewRequest
from twiggy.schemas.mcp import MCPPreviewOrderOutput


def register_preview_order(mcp: MCPServer) -> None:
    """Register the preview_order MCP tool."""

    @mcp.tool(
        name="preview_order",
        description=(
            "Validate cart items, availability, diet, allergens, and server pricing, then "
            "generate an expiring single-use confirmation_id required by place_order."
        ),
    )
    async def preview_order(
        address_id: Annotated[
            str | None,
            Field(
                description=(
                    "Optional saved address UUID (36-char hex string). Omit completely unless "
                    "passing an exact UUID; never pass labels like 'default' or 'Eval Default'."
                )
            ),
        ] = None,
        delivery_address: Annotated[str | None, Field(min_length=3, max_length=500)] = None,
        delivery_city: Annotated[str | None, Field(min_length=2, max_length=80)] = None,
        notes: Annotated[str | None, Field(max_length=500)] = None,
    ) -> MCPPreviewOrderOutput:
        async def _run(
            session: AsyncSession,
            user: UserModel,
            settings: Settings,
        ) -> MCPPreviewOrderOutput:
            parsed_addr_id: UUID | None = None
            if address_id is not None:
                try:
                    parsed_addr_id = UUID(address_id)
                except ValueError as exc:
                    raise DomainValidationError("Invalid 'address_id' UUID format.") from exc

            preview = await ConfirmationService(session, settings).preview_order(
                user,
                OrderPreviewRequest(
                    address_id=parsed_addr_id,
                    delivery_address=delivery_address,
                    delivery_city=delivery_city,
                    notes=notes,
                ),
            )
            budget_note = (
                f" Note: total ₹{preview.total_amount} exceeds your saved ₹{user.default_budget} "
                "budget preference."
                if preview.budget_exceeded and user.default_budget is not None
                else ""
            )
            if preview.requires_high_value_confirmation:
                note = (
                    f"Order total ₹{preview.total_amount} exceeds "
                    f"₹{settings.high_value_threshold_inr}. Confirm explicitly with the user "
                    "and pass high_value_confirmed=true to place_order."
                    f"{budget_note}"
                )
            else:
                note = (
                    "Present this summary to the user and obtain explicit confirmation "
                    f"before calling place_order.{budget_note}"
                )
            return MCPPreviewOrderOutput(
                confirmation_id=preview.confirmation_id,
                expires_at=preview.expires_at,
                cart_version=preview.cart_version,
                restaurant_id=preview.restaurant_id,
                restaurant_name=preview.restaurant_name,
                delivery_address=preview.delivery_address,
                delivery_city=preview.delivery_city,
                subtotal=preview.subtotal,
                delivery_fee=preview.delivery_fee,
                taxes=preview.taxes,
                total_amount=preview.total_amount,
                estimated_eta_minutes=preview.estimated_eta_minutes,
                budget_exceeded=preview.budget_exceeded,
                requires_high_value_confirmation=preview.requires_high_value_confirmation,
                items=preview.items,
                confirmation_note=note,
            )

        return await run_authenticated_tool(_run)
