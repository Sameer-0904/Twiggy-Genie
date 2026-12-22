"""Create users, addresses, carts, and orders tables

Revision ID: 0002_auth_carts_and_orders
Revises: 0001_restaurants_and_dishes
Create Date: 2026-12-22 18:00:00
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_auth_carts_and_orders"
down_revision: str | Sequence[str] | None = "0001_restaurants_and_dishes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _ts_col(name: str) -> sa.Column[sa.DateTime]:
    return sa.Column(
        name,
        sa.DateTime(timezone=True),
        server_default=sa.text("now()"),
        nullable=False,
    )


def upgrade() -> None:
    """Create Phase 2 enums, user/profile/address tables, carts, and orders."""
    bind = op.get_bind()
    diet_enum = postgresql.ENUM(
        "veg", "jain", "eggetarian", "nonveg", name="diet_preference_enum"
    )
    provider_enum = postgresql.ENUM("google", "eval", name="auth_provider_enum")
    order_status_enum = postgresql.ENUM(
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED",
        "CANCELLED",
        name="order_status_enum",
    )
    diet_enum.create(bind, checkfirst=True)
    provider_enum.create(bind, checkfirst=True)
    order_status_enum.create(bind, checkfirst=True)

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("supabase_uid", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("full_name", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("avatar_url", sa.Text(), nullable=True),
        sa.Column(
            "auth_provider",
            postgresql.ENUM("google", "eval", name="auth_provider_enum", create_type=False),
            nullable=False,
        ),
        sa.Column("is_eval_user", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "diet",
            postgresql.ENUM(
                "veg",
                "jain",
                "eggetarian",
                "nonveg",
                name="diet_preference_enum",
                create_type=False,
            ),
            nullable=False,
            server_default="veg",
        ),
        sa.Column(
            "allergens",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("city", sa.String(length=80), nullable=False, server_default="Bengaluru"),
        sa.Column("default_budget", sa.Integer(), nullable=True),
        _ts_col("created_at"),
        _ts_col("updated_at"),
        sa.CheckConstraint(
            "default_budget IS NULL OR default_budget > 0",
            name="ck_users_default_budget_positive",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
        sa.UniqueConstraint("supabase_uid"),
    )
    op.create_index("ix_users_supabase_uid", "users", ["supabase_uid"])
    op.create_index("ix_users_is_eval_user", "users", ["is_eval_user"])

    op.create_table(
        "user_addresses",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("label", sa.String(length=64), nullable=False, server_default="Home"),
        sa.Column("address_line", sa.Text(), nullable=False),
        sa.Column("city", sa.String(length=80), nullable=False),
        sa.Column("lat", sa.Double(), nullable=True),
        sa.Column("lng", sa.Double(), nullable=True),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        _ts_col("created_at"),
        _ts_col("updated_at"),
        sa.CheckConstraint("lat IS NULL OR (lat BETWEEN -90.0 AND 90.0)", name="ck_addr_lat_range"),
        sa.CheckConstraint(
            "lng IS NULL OR (lng BETWEEN -180.0 AND 180.0)", name="ck_addr_lng_range"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_user_addresses_user_id", "user_addresses", ["user_id"])
    op.create_index(
        "uq_user_addresses_one_default",
        "user_addresses",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("is_default = true"),
    )

    op.create_table(
        "carts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("restaurant_id", sa.String(length=16), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        _ts_col("created_at"),
        _ts_col("updated_at"),
        sa.CheckConstraint("version >= 1", name="ck_carts_version_positive"),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )

    op.create_table(
        "cart_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("cart_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dish_id", sa.String(length=16), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        _ts_col("created_at"),
        _ts_col("updated_at"),
        sa.CheckConstraint("quantity BETWEEN 1 AND 20", name="ck_cart_items_quantity_range"),
        sa.ForeignKeyConstraint(["cart_id"], ["carts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["dish_id"], ["dishes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("cart_id", "dish_id", name="uq_cart_items_cart_dish"),
    )
    op.create_index("ix_cart_items_cart_id", "cart_items", ["cart_id"])

    op.create_table(
        "orders",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("restaurant_id", sa.String(length=16), nullable=False),
        sa.Column(
            "status",
            postgresql.ENUM(
                "PLACED",
                "ACCEPTED",
                "PREPARING",
                "OUT_FOR_DELIVERY",
                "DELIVERED",
                "CANCELLED",
                name="order_status_enum",
                create_type=False,
            ),
            nullable=False,
            server_default="PLACED",
        ),
        sa.Column("delivery_address", sa.Text(), nullable=False),
        sa.Column("delivery_city", sa.String(length=80), nullable=False),
        sa.Column("delivery_lat", sa.Double(), nullable=True),
        sa.Column("delivery_lng", sa.Double(), nullable=True),
        sa.Column("subtotal", sa.Integer(), nullable=False),
        sa.Column("delivery_fee", sa.Integer(), nullable=False),
        sa.Column("taxes", sa.Integer(), nullable=False),
        sa.Column("total_amount", sa.Integer(), nullable=False),
        sa.Column("estimated_eta_minutes", sa.Integer(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
        _ts_col("placed_at"),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("preparing_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("out_for_delivery_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        _ts_col("created_at"),
        _ts_col("updated_at"),
        sa.CheckConstraint("subtotal > 0", name="ck_orders_subtotal_positive"),
        sa.CheckConstraint("delivery_fee >= 0", name="ck_orders_delivery_fee_nonneg"),
        sa.CheckConstraint("taxes >= 0", name="ck_orders_taxes_nonneg"),
        sa.CheckConstraint("total_amount > 0", name="ck_orders_total_positive"),
        sa.CheckConstraint("estimated_eta_minutes > 0", name="ck_orders_eta_positive"),
        sa.CheckConstraint(
            "delivery_lat IS NULL OR (delivery_lat BETWEEN -90.0 AND 90.0)",
            name="ck_orders_lat_range",
        ),
        sa.CheckConstraint(
            "delivery_lng IS NULL OR (delivery_lng BETWEEN -180.0 AND 180.0)",
            name="ck_orders_lng_range",
        ),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "idempotency_key", name="uq_orders_user_idempotency_key"),
    )
    op.create_index("ix_orders_user_id_placed_at", "orders", ["user_id", "placed_at"])
    op.create_index("ix_orders_status", "orders", ["status"])

    op.create_table(
        "order_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_id", sa.String(length=32), nullable=False),
        sa.Column("dish_id", sa.String(length=16), nullable=False),
        sa.Column("dish_name_snapshot", sa.String(length=200), nullable=False),
        sa.Column(
            "veg_type_snapshot",
            postgresql.ENUM("veg", "egg", "nonveg", name="veg_type_enum", create_type=False),
            nullable=False,
        ),
        sa.Column("unit_price_snapshot", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("line_total", sa.Integer(), nullable=False),
        sa.CheckConstraint("unit_price_snapshot > 0", name="ck_order_items_price_positive"),
        sa.CheckConstraint("quantity BETWEEN 1 AND 20", name="ck_order_items_quantity_range"),
        sa.CheckConstraint("line_total > 0", name="ck_order_items_line_total_positive"),
        sa.ForeignKeyConstraint(["dish_id"], ["dishes.id"]),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_order_items_order_id", "order_items", ["order_id"])

    op.create_table(
        "order_status_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_id", sa.String(length=32), nullable=False),
        sa.Column(
            "from_status",
            postgresql.ENUM(
                "PLACED",
                "ACCEPTED",
                "PREPARING",
                "OUT_FOR_DELIVERY",
                "DELIVERED",
                "CANCELLED",
                name="order_status_enum",
                create_type=False,
            ),
            nullable=True,
        ),
        sa.Column(
            "to_status",
            postgresql.ENUM(
                "PLACED",
                "ACCEPTED",
                "PREPARING",
                "OUT_FOR_DELIVERY",
                "DELIVERED",
                "CANCELLED",
                name="order_status_enum",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column("actor", sa.String(length=64), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        _ts_col("created_at"),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_order_status_events_order_id",
        "order_status_events",
        ["order_id", "created_at"],
    )


def downgrade() -> None:
    """Drop Phase 2 tables and enums."""
    op.drop_index("ix_order_status_events_order_id", table_name="order_status_events")
    op.drop_table("order_status_events")
    op.drop_index("ix_order_items_order_id", table_name="order_items")
    op.drop_table("order_items")
    op.drop_index("ix_orders_status", table_name="orders")
    op.drop_index("ix_orders_user_id_placed_at", table_name="orders")
    op.drop_table("orders")
    op.drop_index("ix_cart_items_cart_id", table_name="cart_items")
    op.drop_table("cart_items")
    op.drop_table("carts")
    op.drop_index("uq_user_addresses_one_default", table_name="user_addresses")
    op.drop_index("ix_user_addresses_user_id", table_name="user_addresses")
    op.drop_table("user_addresses")
    op.drop_index("ix_users_is_eval_user", table_name="users")
    op.drop_index("ix_users_supabase_uid", table_name="users")
    op.drop_table("users")

    bind = op.get_bind()
    postgresql.ENUM(name="order_status_enum").drop(bind, checkfirst=True)
    postgresql.ENUM(name="auth_provider_enum").drop(bind, checkfirst=True)
    postgresql.ENUM(name="diet_preference_enum").drop(bind, checkfirst=True)
