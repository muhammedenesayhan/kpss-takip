"""Initial baseline schema matching existing 5 tables (SQLite & PostgreSQL).

Revision ID: 0001_initial_baseline
Revises: None
Create Date: 2026-12-09 15:10:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0001_initial_baseline"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Mevcut 5 çekirdek tabloyu ve indeksleri oluşturur."""
    op.create_table(
        "listings",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("uid", sa.String(length=64), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("external_id", sa.String(length=500), nullable=False),
        sa.Column("fingerprint", sa.String(length=200), nullable=True),
        sa.Column("duplicate_of", sa.Integer(), nullable=True),
        sa.Column("institution", sa.String(length=500), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("positions_json", sa.Text(), nullable=False),
        sa.Column("position_summary", sa.Text(), nullable=False),
        sa.Column("total_count", sa.String(length=100), nullable=False),
        sa.Column("locations", sa.Text(), nullable=False),
        sa.Column("education_req", sa.Text(), nullable=False),
        sa.Column("kpss_type", sa.String(length=100), nullable=False),
        sa.Column("min_score", sa.String(length=100), nullable=False),
        sa.Column("kpss_required", sa.String(length=20), nullable=False),
        sa.Column("age_req", sa.Text(), nullable=False),
        sa.Column("special_conditions", sa.Text(), nullable=False),
        sa.Column("application_method", sa.Text(), nullable=False),
        sa.Column("official_url", sa.Text(), nullable=False),
        sa.Column("apply_url", sa.Text(), nullable=False),
        sa.Column("discovered_via", sa.Text(), nullable=False),
        sa.Column("published_date", sa.Date(), nullable=True),
        sa.Column("start_date", sa.DateTime(), nullable=True),
        sa.Column("end_date", sa.DateTime(), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("eligibility", sa.String(length=20), nullable=False),
        sa.Column("eligibility_reasons", sa.Text(), nullable=False),
        sa.Column("verified", sa.Boolean(), nullable=False),
        sa.Column("verification_note", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(), nullable=False),
        sa.Column("last_checked_at", sa.DateTime(), nullable=True),
        sa.Column("updated_content_at", sa.DateTime(), nullable=True),
        sa.Column("notified_new_at", sa.DateTime(), nullable=True),
        sa.Column("reminder3_sent_at", sa.DateTime(), nullable=True),
        sa.Column("reminder1_sent_at", sa.DateTime(), nullable=True),
        sa.Column("status_notified_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["duplicate_of"],
            ["listings.id"],
            name="fk_listings_duplicate_of_listings",
            ondelete="SET NULL",
        ),
    )
    op.create_index("ix_listings_uid", "listings", ["uid"], unique=True)
    op.create_index("ix_listings_source", "listings", ["source"], unique=False)
    op.create_index("ix_listings_fingerprint", "listings", ["fingerprint"], unique=False)
    op.create_index("ix_listings_duplicate_of", "listings", ["duplicate_of"], unique=False)
    op.create_index("ix_listings_end_date", "listings", ["end_date"], unique=False)
    op.create_index("ix_listings_status", "listings", ["status"], unique=False)
    op.create_index("ix_listings_eligibility", "listings", ["eligibility"], unique=False)
    op.create_index("ix_listing_elig_status", "listings", ["eligibility", "status"], unique=False)

    op.create_table(
        "processed_documents",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("url", sa.String(length=1000), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("relevant", sa.Boolean(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("processed_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_processed_documents_url", "processed_documents", ["url"], unique=True)

    op.create_table(
        "scan_runs",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("trigger", sa.String(length=30), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("found_count", sa.Integer(), nullable=False),
        sa.Column("new_count", sa.Integer(), nullable=False),
        sa.Column("new_eligible_count", sa.Integer(), nullable=False),
        sa.Column("error_count", sa.Integer(), nullable=False),
        sa.Column("email_sent", sa.Boolean(), nullable=False),
        sa.Column("log", sa.Text(), nullable=False),
    )

    op.create_table(
        "source_status",
        sa.Column("name", sa.String(length=80), primary_key=True, nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column("last_run_at", sa.DateTime(), nullable=True),
        sa.Column("last_success_at", sa.DateTime(), nullable=True),
        sa.Column("last_status", sa.String(length=30), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=False),
        sa.Column("consecutive_failures", sa.Integer(), nullable=False),
        sa.Column("items_last_run", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
    )

    op.create_table(
        "email_logs",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("sent_at", sa.DateTime(), nullable=False),
        sa.Column("kind", sa.String(length=30), nullable=False),
        sa.Column("recipients", sa.Text(), nullable=False),
        sa.Column("subject", sa.Text(), nullable=False),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("error", sa.Text(), nullable=False),
        sa.Column("counts_json", sa.Text(), nullable=False),
        sa.Column("report_date", sa.Date(), nullable=True),
    )
    op.create_index("ix_email_logs_report_date", "email_logs", ["report_date"], unique=False)


def downgrade() -> None:
    """Başlangıç şemasını güvenli biçimde geri alır."""
    op.drop_index("ix_email_logs_report_date", table_name="email_logs")
    op.drop_table("email_logs")

    op.drop_table("source_status")
    op.drop_table("scan_runs")

    op.drop_index("ix_processed_documents_url", table_name="processed_documents")
    op.drop_table("processed_documents")

    op.drop_index("ix_listing_elig_status", table_name="listings")
    op.drop_index("ix_listings_eligibility", table_name="listings")
    op.drop_index("ix_listings_status", table_name="listings")
    op.drop_index("ix_listings_end_date", table_name="listings")
    op.drop_index("ix_listings_duplicate_of", table_name="listings")
    op.drop_index("ix_listings_fingerprint", table_name="listings")
    op.drop_index("ix_listings_source", table_name="listings")
    op.drop_index("ix_listings_uid", table_name="listings")
    op.drop_table("listings")
