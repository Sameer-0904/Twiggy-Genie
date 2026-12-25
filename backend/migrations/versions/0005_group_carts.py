"""Create group_carts and group_cart_items tables for collaborative group ordering

Revision ID: 0005_group_carts
Revises: 0004_genie_conversations
Create Date: 2026-12-24 19:20:00
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_group_carts"
down_revision: str | Sequence[str] | None = "0004_genie_conversations"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create Phase 9 group ordering tables."""
    op.create_table(
        "group_carts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("share_code", sa.String(length=24), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("restaurant_id", sa.String(length=16), nullable=True),
        sa.Column(
            "title",
            sa.String(length=120),
            nullable=False,
            server_default="Group Feast",
        ),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="OPEN"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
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
        sa.CheckConstraint("status IN ('OPEN', 'LOCKED', 'CLOSED')", name="ck_group_carts_status"),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("share_code"),
    )
    op.create_index("ix_group_carts_share_code", "group_carts", ["share_code"], unique=True)
    op.create_index(
        "ix_group_carts_owner_user_id",
        "group_carts",
        ["owner_user_id", "created_at"],
    )

    op.create_table(
        "group_cart_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("group_cart_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dish_id", sa.String(length=16), nullable=False),
        sa.Column("participant_name", sa.String(length=60), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("note", sa.String(length=200), nullable=True),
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
        sa.CheckConstraint(
            "quantity BETWEEN 1 AND 20",
            name="ck_group_cart_items_quantity_range",
        ),
        sa.ForeignKeyConstraint(["group_cart_id"], ["group_carts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["dish_id"], ["dishes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_group_cart_items_group_cart_id",
        "group_cart_items",
        ["group_cart_id"],
    )


def downgrade() -> None:
    """Drop Phase 9 group ordering tables."""
    op.drop_index("ix_group_cart_items_group_cart_id", table_name="group_cart_items")
    op.drop_table("group_cart_items")
    op.drop_index("ix_group_carts_owner_user_id", table_name="group_carts")
    op.drop_index("ix_group_carts_share_code", table_name="group_carts")
    op.drop_table("group_carts")
