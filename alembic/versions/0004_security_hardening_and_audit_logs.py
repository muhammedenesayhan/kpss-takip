"""Add brute-force lockout columns to users and create security_audit_logs table.

Revision ID: 0004_security_hardening_and_audit_logs
Revises: 0003_jwt_refresh_tokens_and_rbac
Create Date: 2026-12-09 22:00:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0004_security_hardening_and_audit_logs"
down_revision: Union[str, Sequence[str], None] = "0003_jwt_refresh_tokens_and_rbac"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """users brute-force kilit sütunlarını ve security_audit_logs tablosunu ekler.

    Mevcut 5 tarama tablosuna ve kayıtlı verilere dokunulmaz.
    """
    # Alembic varsayılan version_num VARCHAR(32) sınırını PostgreSQL'de 128'e genişlet
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(sa.text("ALTER TABLE alembic_version ALTER COLUMN version_num TYPE VARCHAR(128)"))

    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("failed_login_attempts", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True))

    op.execute(
        sa.text(
            "UPDATE users SET failed_login_attempts = 0 WHERE failed_login_attempts IS NULL"
        )
    )

    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column(
            "failed_login_attempts",
            existing_type=sa.Integer(),
            nullable=False,
        )

    op.create_table(
        "security_audit_logs",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("actor_user_id", sa.String(length=36), nullable=True),
        sa.Column("target_user_id", sa.String(length=36), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("detail_safe", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_security_audit_logs_event_type", "security_audit_logs", ["event_type"], unique=False)
    op.create_index("ix_security_audit_logs_actor_user_id", "security_audit_logs", ["actor_user_id"], unique=False)
    op.create_index("ix_security_audit_logs_target_user_id", "security_audit_logs", ["target_user_id"], unique=False)
    op.create_index("ix_security_audit_logs_request_id", "security_audit_logs", ["request_id"], unique=False)
    op.create_index("ix_security_audit_logs_created_at", "security_audit_logs", ["created_at"], unique=False)


def downgrade() -> None:
    """0004 güvenlik sütunlarını ve denetim tablosunu kaldırır (tüm mevcut veriler korunur)."""
    op.drop_index("ix_security_audit_logs_created_at", table_name="security_audit_logs")
    op.drop_index("ix_security_audit_logs_request_id", table_name="security_audit_logs")
    op.drop_index("ix_security_audit_logs_target_user_id", table_name="security_audit_logs")
    op.drop_index("ix_security_audit_logs_actor_user_id", table_name="security_audit_logs")
    op.drop_index("ix_security_audit_logs_event_type", table_name="security_audit_logs")
    op.drop_table("security_audit_logs")

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("locked_until")
        batch_op.drop_column("failed_login_attempts")
