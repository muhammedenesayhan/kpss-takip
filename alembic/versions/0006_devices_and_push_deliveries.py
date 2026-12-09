"""Add devices and push_deliveries tables for Stage 4.1 FCM registration and KVKK.

Revision ID: 0006_devices_and_push_deliveries
Revises: 0005_listings_structured_and_bookmarks
Create Date: 2026-12-10 00:45:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0006_devices_and_push_deliveries"
down_revision: Union[str, Sequence[str], None] = "0005_listings_structured_and_bookmarks"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Android cihaz (devices) ve çift bildirim engelli push teslimat (push_deliveries) tablolarını ekler.

    - Mevcut 5 tarama tablosuna ve Aşama 2–3 tablolarına/verilerine dokunulmaz.
    - Hem SQLite hem PostgreSQL 16 ile tam uyumludur (alembic check = 0 fark).
    """
    op.create_table(
        "devices",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("device_install_id", sa.String(length=128), nullable=False),
        sa.Column("fcm_token", sa.Text(), nullable=True),
        sa.Column("fcm_token_hash", sa.String(length=64), nullable=True),
        sa.Column("platform", sa.String(length=20), nullable=False),
        sa.Column("app_version", sa.String(length=40), nullable=False),
        sa.Column("os_version", sa.String(length=40), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_devices_user_id_users",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_devices_user_id", "devices", ["user_id"], unique=False)
    op.create_index("ix_devices_device_install_id", "devices", ["device_install_id"], unique=True)
    op.create_index("ix_devices_fcm_token_hash", "devices", ["fcm_token_hash"], unique=False)
    op.create_index("ix_devices_is_active", "devices", ["is_active"], unique=False)
    op.create_index("ix_devices_user_active", "devices", ["user_id", "is_active"], unique=False)

    op.create_table(
        "push_deliveries",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("device_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("listing_id", sa.Integer(), nullable=True),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("event_key", sa.String(length=80), nullable=False),
        sa.Column("dedup_key", sa.String(length=180), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("body", sa.String(length=500), nullable=False),
        sa.Column("fcm_message_id", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("error", sa.String(length=255), nullable=False),
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["device_id"],
            ["devices.id"],
            name="fk_push_deliveries_device_id_devices",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_push_deliveries_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["listing_id"],
            ["listings.id"],
            name="fk_push_deliveries_listing_id_listings",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "device_id",
            "listing_id",
            "event_type",
            "event_key",
            name="uq_push_deliveries_event",
        ),
    )
    op.create_index("ix_push_deliveries_device_id", "push_deliveries", ["device_id"], unique=False)
    op.create_index("ix_push_deliveries_user_id", "push_deliveries", ["user_id"], unique=False)
    op.create_index("ix_push_deliveries_listing_id", "push_deliveries", ["listing_id"], unique=False)
    op.create_index("ix_push_deliveries_event_type", "push_deliveries", ["event_type"], unique=False)
    op.create_index("ix_push_deliveries_dedup_key", "push_deliveries", ["dedup_key"], unique=True)
    op.create_index("ix_push_deliveries_status", "push_deliveries", ["status"], unique=False)
    op.create_index(
        "ix_push_deliveries_user_claimed",
        "push_deliveries",
        ["user_id", "claimed_at"],
        unique=False,
    )


def downgrade() -> None:
    """push_deliveries ve devices tablolarını mevcut tablolara dokunmadan geri alır."""
    op.drop_index("ix_push_deliveries_user_claimed", table_name="push_deliveries")
    op.drop_index("ix_push_deliveries_status", table_name="push_deliveries")
    op.drop_index("ix_push_deliveries_dedup_key", table_name="push_deliveries")
    op.drop_index("ix_push_deliveries_event_type", table_name="push_deliveries")
    op.drop_index("ix_push_deliveries_listing_id", table_name="push_deliveries")
    op.drop_index("ix_push_deliveries_user_id", table_name="push_deliveries")
    op.drop_index("ix_push_deliveries_device_id", table_name="push_deliveries")
    op.drop_table("push_deliveries")

    op.drop_index("ix_devices_user_active", table_name="devices")
    op.drop_index("ix_devices_is_active", table_name="devices")
    op.drop_index("ix_devices_fcm_token_hash", table_name="devices")
    op.drop_index("ix_devices_device_install_id", table_name="devices")
    op.drop_index("ix_devices_user_id", table_name="devices")
    op.drop_table("devices")
