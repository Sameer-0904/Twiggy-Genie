from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Double,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from twiggy.domain.enums.food import VegType
from twiggy.domain.enums.order import OrderStatus
from twiggy.infrastructure.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from twiggy.infrastructure.database.models.restaurant import RestaurantModel
    from twiggy.infrastructure.database.models.user import UserModel


def _utc_now() -> datetime:
    return datetime.now(UTC)


class OrderModel(TimestampMixin, Base):
    """Customer order with server-computed price snapshot and lifecycle timestamps."""

    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("subtotal > 0", name="ck_orders_subtotal_positive"),
        CheckConstraint("delivery_fee >= 0", name="ck_orders_delivery_fee_nonneg"),
        CheckConstraint("taxes >= 0", name="ck_orders_taxes_nonneg"),
        CheckConstraint("total_amount > 0", name="ck_orders_total_positive"),
        CheckConstraint("estimated_eta_minutes > 0", name="ck_orders_eta_positive"),
        CheckConstraint(
            "delivery_lat IS NULL OR (delivery_lat BETWEEN -90.0 AND 90.0)",
            name="ck_orders_lat_range",
        ),
        CheckConstraint(
            "delivery_lng IS NULL OR (delivery_lng BETWEEN -180.0 AND 180.0)",
            name="ck_orders_lng_range",
        ),
        UniqueConstraint("user_id", "idempotency_key", name="uq_orders_user_idempotency_key"),
        Index("ix_orders_user_id_placed_at", "user_id", "placed_at"),
        Index("ix_orders_status", "status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    restaurant_id: Mapped[str] = mapped_column(
        String(16),
        ForeignKey("restaurants.id"),
        nullable=False,
    )
    status: Mapped[OrderStatus] = mapped_column(
        Enum(
            OrderStatus,
            name="order_status_enum",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
        ),
        nullable=False,
        default=OrderStatus.PLACED,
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
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    confirmation_id: Mapped[str | None] = mapped_column(
        String(48),
        ForeignKey("order_confirmations.id"),
        unique=True,
        nullable=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    placed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    preparing_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    out_for_delivery_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped[UserModel] = relationship(back_populates="orders")
    restaurant: Mapped[RestaurantModel] = relationship(lazy="selectin")
    items: Mapped[list[OrderItemModel]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    status_events: Mapped[list[OrderStatusEventModel]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="OrderStatusEventModel.created_at",
    )


class OrderItemModel(Base):
    """Immutable snapshot of a purchased dish at checkout time."""

    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("unit_price_snapshot > 0", name="ck_order_items_price_positive"),
        CheckConstraint("quantity BETWEEN 1 AND 20", name="ck_order_items_quantity_range"),
        CheckConstraint("line_total > 0", name="ck_order_items_line_total_positive"),
        Index("ix_order_items_order_id", "order_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    order_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
    )
    dish_id: Mapped[str] = mapped_column(
        String(16),
        ForeignKey("dishes.id"),
        nullable=False,
    )
    dish_name_snapshot: Mapped[str] = mapped_column(String(200), nullable=False)
    veg_type_snapshot: Mapped[VegType] = mapped_column(
        Enum(
            VegType,
            name="veg_type_enum",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
        ),
        nullable=False,
    )
    unit_price_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    line_total: Mapped[int] = mapped_column(Integer, nullable=False)

    order: Mapped[OrderModel] = relationship(back_populates="items")


class OrderStatusEventModel(Base):
    """Append-only audit trail of order status transitions."""

    __tablename__ = "order_status_events"
    __table_args__ = (Index("ix_order_status_events_order_id", "order_id", "created_at"),)

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    order_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
    )
    from_status: Mapped[OrderStatus | None] = mapped_column(
        Enum(
            OrderStatus,
            name="order_status_enum",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
        ),
        nullable=True,
    )
    to_status: Mapped[OrderStatus] = mapped_column(
        Enum(
            OrderStatus,
            name="order_status_enum",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
        ),
        nullable=False,
    )
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )

    order: Mapped[OrderModel] = relationship(back_populates="status_events")
