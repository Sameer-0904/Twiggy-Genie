"""Create restaurants and dishes tables

Revision ID: 0001_restaurants_and_dishes
Revises:
Create Date: 2026-12-22 17:00:00
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_restaurants_and_dishes"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create veg_type_enum, restaurants, dishes, and query indexes."""
    veg_type_enum = postgresql.ENUM("veg", "egg", "nonveg", name="veg_type_enum")
    veg_type_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "restaurants",
        sa.Column("id", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("city", sa.String(length=80), nullable=False),
        sa.Column("cuisine", sa.String(length=80), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("lat", sa.Double(), nullable=False),
        sa.Column("lng", sa.Double(), nullable=False),
        sa.Column("rating", sa.Numeric(precision=2, scale=1), nullable=False),
        sa.Column("open_hours", sa.String(length=32), nullable=False),
        sa.Column("is_open", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("price_band", sa.SmallInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("lat BETWEEN -90.0 AND 90.0", name="ck_restaurants_lat_range"),
        sa.CheckConstraint("lng BETWEEN -180.0 AND 180.0", name="ck_restaurants_lng_range"),
        sa.CheckConstraint("rating >= 0.0 AND rating <= 5.0", name="ck_restaurants_rating_range"),
        sa.CheckConstraint("price_band BETWEEN 1 AND 4", name="ck_restaurants_price_band_range"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_restaurants_city_open", "restaurants", ["city", "is_open"])
    op.create_index("ix_restaurants_city_cuisine", "restaurants", ["city", "cuisine"])
    op.create_index("ix_restaurants_rating", "restaurants", ["rating"])
    op.create_index("ix_restaurants_price_band", "restaurants", ["price_band"])

    op.create_table(
        "dishes",
        sa.Column("id", sa.String(length=16), nullable=False),
        sa.Column("restaurant_id", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column(
            "veg_type",
            postgresql.ENUM("veg", "egg", "nonveg", name="veg_type_enum", create_type=False),
            nullable=False,
        ),
        sa.Column("jain_friendly", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("spice_level", sa.SmallInteger(), nullable=False),
        sa.Column(
            "allergens",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("price", sa.Integer(), nullable=False),
        sa.Column("prep_minutes", sa.Integer(), nullable=False),
        sa.Column("rating", sa.Numeric(precision=2, scale=1), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("spice_level BETWEEN 0 AND 5", name="ck_dishes_spice_level_range"),
        sa.CheckConstraint("price > 0", name="ck_dishes_price_positive"),
        sa.CheckConstraint("prep_minutes > 0", name="ck_dishes_prep_minutes_positive"),
        sa.CheckConstraint("rating >= 0.0 AND rating <= 5.0", name="ck_dishes_rating_range"),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_dishes_restaurant_id", "dishes", ["restaurant_id"])
    op.create_index("ix_dishes_diet_jain", "dishes", ["veg_type", "jain_friendly"])
    op.create_index("ix_dishes_price", "dishes", ["price"])
    op.create_index("ix_dishes_spice_level", "dishes", ["spice_level"])
    op.create_index(
        "ix_dishes_allergens_gin",
        "dishes",
        ["allergens"],
        postgresql_using="gin",
        postgresql_ops={"allergens": "jsonb_path_ops"},
    )


def downgrade() -> None:
    """Drop dishes, restaurants, and veg_type_enum."""
    op.drop_index("ix_dishes_allergens_gin", table_name="dishes")
    op.drop_index("ix_dishes_spice_level", table_name="dishes")
    op.drop_index("ix_dishes_price", table_name="dishes")
    op.drop_index("ix_dishes_diet_jain", table_name="dishes")
    op.drop_index("ix_dishes_restaurant_id", table_name="dishes")
    op.drop_table("dishes")

    op.drop_index("ix_restaurants_price_band", table_name="restaurants")
    op.drop_index("ix_restaurants_rating", table_name="restaurants")
    op.drop_index("ix_restaurants_city_cuisine", table_name="restaurants")
    op.drop_index("ix_restaurants_city_open", table_name="restaurants")
    op.drop_table("restaurants")

    postgresql.ENUM("veg", "egg", "nonveg", name="veg_type_enum").drop(
        op.get_bind(), checkfirst=True
    )
