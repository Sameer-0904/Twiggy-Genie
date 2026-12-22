from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Double,
    Index,
    Numeric,
    SmallInteger,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from twiggy.infrastructure.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from twiggy.infrastructure.database.models.dish import DishModel


class RestaurantModel(TimestampMixin, Base):
    """ORM model for Twiggy partner restaurants (IDs R001-R120)."""

    __tablename__ = "restaurants"
    __table_args__ = (
        CheckConstraint("lat BETWEEN -90.0 AND 90.0", name="ck_restaurants_lat_range"),
        CheckConstraint("lng BETWEEN -180.0 AND 180.0", name="ck_restaurants_lng_range"),
        CheckConstraint("rating >= 0.0 AND rating <= 5.0", name="ck_restaurants_rating_range"),
        CheckConstraint("price_band BETWEEN 1 AND 4", name="ck_restaurants_price_band_range"),
        Index("ix_restaurants_city_open", "city", "is_open"),
        Index("ix_restaurants_city_cuisine", "city", "cuisine"),
        Index("ix_restaurants_rating", "rating"),
        Index("ix_restaurants_price_band", "price_band"),
    )

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    cuisine: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    lat: Mapped[float] = mapped_column(Double, nullable=False)
    lng: Mapped[float] = mapped_column(Double, nullable=False)
    rating: Mapped[Decimal] = mapped_column(Numeric(2, 1), nullable=False)
    open_hours: Mapped[str] = mapped_column(String(32), nullable=False)
    is_open: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    price_band: Mapped[int] = mapped_column(SmallInteger, nullable=False)

    dishes: Mapped[list[DishModel]] = relationship(
        back_populates="restaurant",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
