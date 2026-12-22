from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Double,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from twiggy.domain.enums.food import DietaryPreference
from twiggy.infrastructure.database.base import Base, TimestampMixin


class OrderConfirmationModel(TimestampMixin, Base):
    """Expiring single-use checkout confirmation bound to user and cart version."""

    __tablename__ = "order_confirmations"
    __table_args__ = (
        CheckConstraint("cart_version >= 1", name="ck_confirmations_cart_version_pos"),
        CheckConstraint("subtotal > 0", name="ck_confirmations_subtotal_pos"),
        CheckConstraint("delivery_fee >= 0", name="ck_confirmations_delivery_fee_nonneg"),
        CheckConstraint("taxes >= 0", name="ck_confirmations_taxes_nonneg"),
        CheckConstraint("total_amount > 0", name="ck_confirmations_total_pos"),
        CheckConstraint("estimated_eta_minutes > 0", name="ck_confirmations_eta_pos"),
        CheckConstraint(
            "delivery_lat IS NULL OR (delivery_lat BETWEEN -90.0 AND 90.0)",
            name="ck_confirmations_lat_range",
        ),
        CheckConstraint(
            "delivery_lng IS NULL OR (delivery_lng BETWEEN -180.0 AND 180.0)",
            name="ck_confirmations_lng_range",
        ),
        Index("ix_order_confirmations_user_id", "user_id", "created_at"),
        Index("ix_order_confirmations_expires_at", "expires_at"),
    )

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    cart_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("carts.id", ondelete="CASCADE"),
        nullable=False,
    )
    cart_version: Mapped[int] = mapped_column(Integer, nullable=False)
    restaurant_id: Mapped[str] = mapped_column(
        String(16),
        ForeignKey("restaurants.id"),
        nullable=False,
    )
    diet_snapshot: Mapped[DietaryPreference] = mapped_column(
        Enum(
            DietaryPreference,
            name="diet_preference_enum",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
        ),
        nullable=False,
    )
    allergens_snapshot: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(astext_type=None), "postgresql"),
        nullable=False,
        default=list,
    )
    delivery_address: Mapped[str] = mapped_column(Text, nullable=False)
    delivery_city: Mapped[str] = mapped_column(String(80), nullable=False)
    delivery_lat: Mapped[float | None] = mapped_column(Double, nullable=True)
    delivery_lng: Mapped[float | None] = mapped_column(Double, nullable=True)
    subtotal: Mapped[int] = mapped_column(Integer, nullable=False)
    delivery_fee: Mapped[int] = mapped_column(Integer, nullable=False)
    taxes: Mapped[int] = mapped_column(Integer, nullable=False)
    total_amount: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_eta_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    requires_high_value_confirmation: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )
    items_snapshot: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB(astext_type=None), "postgresql"),
        nullable=False,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    consumed_idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
