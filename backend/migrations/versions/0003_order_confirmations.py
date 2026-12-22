"""Create order_confirmations table and link orders.confirmation_id

Revision ID: 0003_order_confirmations
Revises: 0002_auth_carts_and_orders
Create Date: 2026-12-22 18:30:00
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_order_confirmations"
down_revision: str | Sequence[str] | None = "0002_auth_carts_and_orders"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create order_confirmations table and add unique orders.confirmation_id FK."""
    op.create_table(
        "order_confirmations",
        sa.Column("id", sa.String(length=48), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("cart_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("cart_version", sa.Integer(), nullable=False),
        sa.Column("restaurant_id", sa.String(length=16), nullable=False),
        sa.Column(
            "diet_snapshot",
            postgresql.ENUM(
                "veg",
                "jain",
                "eggetarian",
                "nonveg",
                name="diet_preference_enum",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "allergens_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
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
        sa.Column(
            "requires_high_value_confirmation",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("items_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consumed_idempotency_key", sa.String(length=128), nullable=True),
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
        sa.CheckConstraint("cart_version >= 1", name="ck_confirmations_cart_version_pos"),
        sa.CheckConstraint("subtotal > 0", name="ck_confirmations_subtotal_pos"),
        sa.CheckConstraint("delivery_fee >= 0", name="ck_confirmations_delivery_fee_nonneg"),
        sa.CheckConstraint("taxes >= 0", name="ck_confirmations_taxes_nonneg"),
        sa.CheckConstraint("total_amount > 0", name="ck_confirmations_total_pos"),
        sa.CheckConstraint("estimated_eta_minutes > 0", name="ck_confirmations_eta_pos"),
        sa.CheckConstraint(
            "delivery_lat IS NULL OR (delivery_lat BETWEEN -90.0 AND 90.0)",
            name="ck_confirmations_lat_range",
        ),
        sa.CheckConstraint(
            "delivery_lng IS NULL OR (delivery_lng BETWEEN -180.0 AND 180.0)",
            name="ck_confirmations_lng_range",
        ),
        sa.ForeignKeyConstraint(["cart_id"], ["carts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_order_confirmations_user_id",
        "order_confirmations",
        ["user_id", "created_at"],
    )
    op.create_index("ix_order_confirmations_expires_at", "order_confirmations", ["expires_at"])

    op.add_column(
        "orders",
        sa.Column("confirmation_id", sa.String(length=48), nullable=True),
    )
    op.create_unique_constraint("uq_orders_confirmation_id", "orders", ["confirmation_id"])
    op.create_foreign_key(
        "fk_orders_confirmation_id",
        "orders",
        "order_confirmations",
        ["confirmation_id"],
        ["id"],
    )


def downgrade() -> None:
    """Drop orders.confirmation_id and order_confirmations table."""
    op.drop_constraint("fk_orders_confirmation_id", "orders", type_="foreignkey")
    op.drop_constraint("uq_orders_confirmation_id", "orders", type_="unique")
    op.drop_column("orders", "confirmation_id")
    op.drop_index("ix_order_confirmations_expires_at", table_name="order_confirmations")
    op.drop_index("ix_order_confirmations_user_id", table_name="order_confirmations")
    op.drop_table("order_confirmations")
