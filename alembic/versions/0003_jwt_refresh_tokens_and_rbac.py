"""Extend user_sessions with JWT refresh rotation and reuse detection columns.

Revision ID: 0003_jwt_refresh_tokens_and_rbac
Revises: 0002_add_users_and_sessions
Create Date: 2026-12-09 21:50:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0003_jwt_refresh_tokens_and_rbac"
down_revision: Union[str, Sequence[str], None] = "0002_add_users_and_sessions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """user_sessions tablosuna jti, family_id, replaced_by_jti ve revoked_reason ekler.

    Mevcut oturum satırları varsa veri kaybı olmadan backfill yapılır; mevcut 5 tarama
    tablosuna ve users verilerine dokunulmaz.
    """
    with op.batch_alter_table("user_sessions") as batch_op:
        batch_op.add_column(sa.Column("jti", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("family_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("replaced_by_jti", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("revoked_reason", sa.String(length=40), nullable=True))

    # Varsa mevcut 0002 satırları için güvenli backfill (jti = id metni, family_id = id)
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(
            sa.text(
                "UPDATE user_sessions "
                "SET jti = REPLACE(id::text, '-', ''), family_id = id "
                "WHERE jti IS NULL OR family_id IS NULL"
            )
        )
    else:
        op.execute(
            sa.text(
                "UPDATE user_sessions "
                "SET jti = CAST(id AS TEXT), family_id = id "
                "WHERE jti IS NULL OR family_id IS NULL"
            )
        )

    with op.batch_alter_table("user_sessions") as batch_op:
        batch_op.alter_column("jti", existing_type=sa.String(length=64), nullable=False)
        batch_op.alter_column("family_id", existing_type=sa.Uuid(), nullable=False)
        batch_op.create_index("ix_user_sessions_jti", ["jti"], unique=True)
        batch_op.create_index("ix_user_sessions_family_id", ["family_id"], unique=False)
        batch_op.create_index(
            "ix_user_sessions_family_active",
            ["family_id", "is_revoked"],
            unique=False,
        )


def downgrade() -> None:
    """0003 JWT rotation sütunlarını kaldırır (0002 ve önceki 5 tabloyu korur)."""
    with op.batch_alter_table("user_sessions") as batch_op:
        batch_op.drop_index("ix_user_sessions_family_active")
        batch_op.drop_index("ix_user_sessions_family_id")
        batch_op.drop_index("ix_user_sessions_jti")
        batch_op.drop_column("revoked_reason")
        batch_op.drop_column("replaced_by_jti")
        batch_op.drop_column("family_id")
        batch_op.drop_column("jti")
