from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from twiggy.infrastructure.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from twiggy.infrastructure.database.models.dish import DishModel
    from twiggy.infrastructure.database.models.restaurant import RestaurantModel
    from twiggy.infrastructure.database.models.user import UserModel


class GroupCartModel(TimestampMixin, Base):
    """Shareable multi-participant cart owned by one authenticated Twiggy user."""

    __tablename__ = "group_carts"
    __table_args__ = (
        CheckConstraint("status IN ('OPEN', 'LOCKED', 'CLOSED')", name="ck_group_carts_status"),
        Index("ix_group_carts_owner_user_id", "owner_user_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    share_code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    owner_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    restaurant_id: Mapped[str | None] = mapped_column(
        String(16),
        ForeignKey("restaurants.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False, default="Group Feast")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="OPEN")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    owner: Mapped[UserModel] = relationship(lazy="selectin")
    restaurant: Mapped[RestaurantModel | None] = relationship(lazy="selectin")
    items: Mapped[list[GroupCartItemModel]] = relationship(
        back_populates="group_cart",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="GroupCartItemModel.created_at",
    )


class GroupCartItemModel(TimestampMixin, Base):
    """Dish added by a named participant into a shared group cart."""

    __tablename__ = "group_cart_items"
    __table_args__ = (
        CheckConstraint("quantity BETWEEN 1 AND 20", name="ck_group_cart_items_quantity_range"),
        Index("ix_group_cart_items_group_cart_id", "group_cart_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    group_cart_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("group_carts.id", ondelete="CASCADE"),
        nullable=False,
    )
    dish_id: Mapped[str] = mapped_column(
        String(16),
        ForeignKey("dishes.id", ondelete="CASCADE"),
        nullable=False,
    )
    participant_name: Mapped[str] = mapped_column(String(60), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    note: Mapped[str | None] = mapped_column(String(200), nullable=True)

    group_cart: Mapped[GroupCartModel] = relationship(back_populates="items")
    dish: Mapped[DishModel] = relationship(lazy="selectin")
