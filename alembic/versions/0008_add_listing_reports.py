"""Add listing_reports table for Stage 5.7 user listing error reports.

Revision ID: 0008_add_listing_reports
Revises: 0007_add_auth_action_tokens
Create Date: 2026-12-13 18:00:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0008_add_listing_reports"
down_revision: Union[str, Sequence[str], None] = "0007_add_auth_action_tokens"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Kullanıcıların hatalı ilan bildirimleri için listing_reports tablosunu ekler."""
    op.create_table(
        "listing_reports",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("listing_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("reason", sa.String(length=32), nullable=False),
        sa.Column("note", sa.String(length=500), nullable=False),
        sa.Column("ip_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["listing_id"],
            ["listings.id"],
            name="fk_listing_reports_listing_id_listings",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_listing_reports_user_id_users",
            ondelete="SET NULL",
        ),
    )
    op.create_index("ix_listing_reports_listing_id", "listing_reports", ["listing_id"], unique=False)
    op.create_index("ix_listing_reports_user_id", "listing_reports", ["user_id"], unique=False)
    op.create_index("ix_listing_reports_reason", "listing_reports", ["reason"], unique=False)
    op.create_index("ix_listing_reports_ip_hash", "listing_reports", ["ip_hash"], unique=False)
    op.create_index("ix_listing_reports_status", "listing_reports", ["status"], unique=False)
    op.create_index("ix_listing_reports_created_at", "listing_reports", ["created_at"], unique=False)


def downgrade() -> None:
    """listing_reports tablosunu mevcut diğer 12 tabloya dokunmadan geri alır."""
    op.drop_index("ix_listing_reports_created_at", table_name="listing_reports")
    op.drop_index("ix_listing_reports_status", table_name="listing_reports")
    op.drop_index("ix_listing_reports_ip_hash", table_name="listing_reports")
    op.drop_index("ix_listing_reports_reason", table_name="listing_reports")
    op.drop_index("ix_listing_reports_user_id", table_name="listing_reports")
    op.drop_index("ix_listing_reports_listing_id", table_name="listing_reports")
    op.drop_table("listing_reports")
