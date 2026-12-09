"""Add structured listing filter columns and user_bookmarks / user_preferences tables.

Revision ID: 0005_listings_structured_and_bookmarks
Revises: 0004_security_hardening_and_audit_logs
Create Date: 2026-12-09 22:55:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0005_listings_structured_and_bookmarks"
down_revision: Union[str, Sequence[str], None] = "0004_security_hardening_and_audit_logs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """listings tablosuna 6 eklemeli yapısal alan ile user_bookmarks ve user_preferences tablolarını ekler.

    - Mevcut listings verileri silinmez veya değiştirilmez; yeni NOT NULL alanlar güvenli varsayılanlarla doldurulur.
    - Hem SQLite hem PostgreSQL 16 ile tam uyumludur (alembic check = 0 fark).
    """
    with op.batch_alter_table("listings") as batch_op:
        batch_op.add_column(sa.Column("provinces_json", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("kpss_codes_json", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("education_levels_json", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("min_score_numeric", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("has_special_conditions", sa.Boolean(), nullable=True))
        batch_op.add_column(sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))

    listings_tbl = sa.table(
        "listings",
        sa.column("provinces_json", sa.Text()),
        sa.column("kpss_codes_json", sa.Text()),
        sa.column("education_levels_json", sa.Text()),
        sa.column("has_special_conditions", sa.Boolean()),
    )
    op.execute(
        listings_tbl.update()
        .where(listings_tbl.c.provinces_json.is_(None))
        .values(provinces_json="[]")
    )
    op.execute(
        listings_tbl.update()
        .where(listings_tbl.c.kpss_codes_json.is_(None))
        .values(kpss_codes_json="[]")
    )
    op.execute(
        listings_tbl.update()
        .where(listings_tbl.c.education_levels_json.is_(None))
        .values(education_levels_json="[]")
    )
    op.execute(
        listings_tbl.update()
        .where(listings_tbl.c.has_special_conditions.is_(None))
        .values(has_special_conditions=False)
    )

    with op.batch_alter_table("listings") as batch_op:
        batch_op.alter_column("provinces_json", existing_type=sa.Text(), nullable=False)
        batch_op.alter_column("kpss_codes_json", existing_type=sa.Text(), nullable=False)
        batch_op.alter_column("education_levels_json", existing_type=sa.Text(), nullable=False)
        batch_op.alter_column("has_special_conditions", existing_type=sa.Boolean(), nullable=False)

    op.create_index("ix_listings_min_score_numeric", "listings", ["min_score_numeric"], unique=False)
    op.create_index(
        "ix_listings_has_special_conditions",
        "listings",
        ["has_special_conditions"],
        unique=False,
    )
    op.create_index("ix_listings_updated_at", "listings", ["updated_at"], unique=False)

    op.create_table(
        "user_bookmarks",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("listing_id", sa.Integer(), nullable=False),
        sa.Column("note", sa.String(length=500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_user_bookmarks_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["listing_id"],
            ["listings.id"],
            name="fk_user_bookmarks_listing_id_listings",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("user_id", "listing_id", name="uq_user_bookmarks_user_listing"),
    )
    op.create_index("ix_user_bookmarks_user_id", "user_bookmarks", ["user_id"], unique=False)
    op.create_index("ix_user_bookmarks_listing_id", "user_bookmarks", ["listing_id"], unique=False)

    op.create_table(
        "user_preferences",
        sa.Column("user_id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("cities_json", sa.Text(), nullable=False),
        sa.Column("kpss_types_json", sa.Text(), nullable=False),
        sa.Column("user_kpss_score", sa.Float(), nullable=True),
        sa.Column("include_special_conditions", sa.Boolean(), nullable=False),
        sa.Column("notify_new_listings", sa.Boolean(), nullable=False),
        sa.Column("notify_deadline_3d", sa.Boolean(), nullable=False),
        sa.Column("notify_deadline_1d", sa.Boolean(), nullable=False),
        sa.Column("notify_cancellations", sa.Boolean(), nullable=False),
        sa.Column("digest_hour", sa.Integer(), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_user_preferences_user_id_users",
            ondelete="CASCADE",
        ),
    )


def downgrade() -> None:
    """0005 yapısal ilan sütunlarını ve kullanıcı favori/tercih tablolarını güvenle geri alır."""
    op.drop_table("user_preferences")

    op.drop_index("ix_user_bookmarks_listing_id", table_name="user_bookmarks")
    op.drop_index("ix_user_bookmarks_user_id", table_name="user_bookmarks")
    op.drop_table("user_bookmarks")

    op.drop_index("ix_listings_updated_at", table_name="listings")
    op.drop_index("ix_listings_has_special_conditions", table_name="listings")
    op.drop_index("ix_listings_min_score_numeric", table_name="listings")

    with op.batch_alter_table("listings") as batch_op:
        batch_op.drop_column("updated_at")
        batch_op.drop_column("has_special_conditions")
        batch_op.drop_column("min_score_numeric")
        batch_op.drop_column("education_levels_json")
        batch_op.drop_column("kpss_codes_json")
        batch_op.drop_column("provinces_json")
