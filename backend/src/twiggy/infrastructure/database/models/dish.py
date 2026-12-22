from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from twiggy.domain.enums.food import VegType
from twiggy.infrastructure.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from twiggy.infrastructure.database.models.restaurant import RestaurantModel


class DishModel(TimestampMixin, Base):
    """ORM model for restaurant dishes (IDs D0001-D3000)."""

    __tablename__ = "dishes"
    __table_args__ = (
        CheckConstraint("spice_level BETWEEN 0 AND 5", name="ck_dishes_spice_level_range"),
        CheckConstraint("price > 0", name="ck_dishes_price_positive"),
        CheckConstraint("prep_minutes > 0", name="ck_dishes_prep_minutes_positive"),
        CheckConstraint("rating >= 0.0 AND rating <= 5.0", name="ck_dishes_rating_range"),
        Index("ix_dishes_restaurant_id", "restaurant_id"),
        Index("ix_dishes_diet_jain", "veg_type", "jain_friendly"),
        Index("ix_dishes_price", "price"),
        Index("ix_dishes_spice_level", "spice_level"),
    )

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(
        String(16),
        ForeignKey("restaurants.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    veg_type: Mapped[VegType] = mapped_column(
        Enum(
            VegType,
            name="veg_type_enum",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
    )
    jain_friendly: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    spice_level: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    allergens: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(astext_type=None), "postgresql"),
        nullable=False,
        default=list,
    )
    price: Mapped[int] = mapped_column(Integer, nullable=False)
    prep_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    rating: Mapped[Decimal] = mapped_column(Numeric(2, 1), nullable=False)

    restaurant: Mapped[RestaurantModel] = relationship(back_populates="dishes")
