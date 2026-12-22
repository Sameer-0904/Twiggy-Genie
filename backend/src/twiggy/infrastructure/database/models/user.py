from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from twiggy.domain.enums.food import DietaryPreference
from twiggy.domain.enums.order import AuthProvider
from twiggy.infrastructure.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from twiggy.infrastructure.database.models.cart import CartModel
    from twiggy.infrastructure.database.models.order import OrderModel


class UserModel(TimestampMixin, Base):
    """ORM model for Google OAuth and isolated evaluation users."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "default_budget IS NULL OR default_budget > 0",
            name="ck_users_default_budget_positive",
        ),
        Index("ix_users_supabase_uid", "supabase_uid"),
        Index("ix_users_is_eval_user", "is_eval_user"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    supabase_uid: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        unique=True,
        nullable=True,
    )
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    avatar_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    auth_provider: Mapped[AuthProvider] = mapped_column(
        Enum(
            AuthProvider,
            name="auth_provider_enum",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
        ),
        nullable=False,
    )
    is_eval_user: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    diet: Mapped[DietaryPreference] = mapped_column(
        Enum(
            DietaryPreference,
            name="diet_preference_enum",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
        ),
        nullable=False,
        default=DietaryPreference.VEG,
    )
    allergens: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(astext_type=None), "postgresql"),
        nullable=False,
        default=list,
    )
    city: Mapped[str] = mapped_column(String(80), nullable=False, default="Bengaluru")
    default_budget: Mapped[int | None] = mapped_column(Integer, nullable=True)

    addresses: Mapped[list[UserAddressModel]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    cart: Mapped[CartModel | None] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        uselist=False,
    )
    orders: Mapped[list[OrderModel]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )


class UserAddressModel(TimestampMixin, Base):
    """Saved delivery addresses belonging to a user."""

    __tablename__ = "user_addresses"
    __table_args__ = (
        CheckConstraint("lat IS NULL OR (lat BETWEEN -90.0 AND 90.0)", name="ck_addr_lat_range"),
        CheckConstraint("lng IS NULL OR (lng BETWEEN -180.0 AND 180.0)", name="ck_addr_lng_range"),
        Index("ix_user_addresses_user_id", "user_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    label: Mapped[str] = mapped_column(String(64), nullable=False, default="Home")
    address_line: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    lat: Mapped[float | None] = mapped_column(Double, nullable=True)
    lng: Mapped[float | None] = mapped_column(Double, nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    user: Mapped[UserModel] = relationship(back_populates="addresses")
