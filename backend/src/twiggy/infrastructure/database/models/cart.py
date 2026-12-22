from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from twiggy.infrastructure.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from twiggy.infrastructure.database.models.dish import DishModel
    from twiggy.infrastructure.database.models.restaurant import RestaurantModel
    from twiggy.infrastructure.database.models.user import UserModel


class CartModel(TimestampMixin, Base):
    """Per-user active shopping cart (strictly one active cart per user)."""

    __tablename__ = "carts"
    __table_args__ = (CheckConstraint("version >= 1", name="ck_carts_version_positive"),)

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    restaurant_id: Mapped[str | None] = mapped_column(
        String(16),
        ForeignKey("restaurants.id", ondelete="SET NULL"),
        nullable=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    user: Mapped[UserModel] = relationship(back_populates="cart")
    restaurant: Mapped[RestaurantModel | None] = relationship(lazy="selectin")
    items: Mapped[list[CartItemModel]] = relationship(
        back_populates="cart",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="CartItemModel.created_at",
    )


class CartItemModel(TimestampMixin, Base):
    """Individual dish entry inside a user's cart."""

    __tablename__ = "cart_items"
    __table_args__ = (
        CheckConstraint("quantity BETWEEN 1 AND 20", name="ck_cart_items_quantity_range"),
        UniqueConstraint("cart_id", "dish_id", name="uq_cart_items_cart_dish"),
        Index("ix_cart_items_cart_id", "cart_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    cart_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("carts.id", ondelete="CASCADE"),
        nullable=False,
    )
    dish_id: Mapped[str] = mapped_column(
        String(16),
        ForeignKey("dishes.id", ondelete="CASCADE"),
        nullable=False,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)

    cart: Mapped[CartModel] = relationship(back_populates="items")
    dish: Mapped[DishModel] = relationship(lazy="selectin")
