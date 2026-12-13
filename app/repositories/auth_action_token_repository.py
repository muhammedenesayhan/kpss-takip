"""Şifre sıfırlama ve e-posta doğrulama token'ları için veri erişim katmanı."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import AuthActionToken


class AuthActionTokenRepository:
    """auth_action_tokens tablosu üzerinde güvenli CRUD işlemleri."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def add(self, token_row: AuthActionToken) -> AuthActionToken:
        self._db.add(token_row)
        self._db.flush()
        return token_row

    def invalidate_active_for_user(
        self,
        *,
        user_id: uuid.UUID,
        purpose: str,
        now: datetime,
    ) -> int:
        stmt = (
            update(AuthActionToken)
            .where(
                AuthActionToken.user_id == user_id,
                AuthActionToken.purpose == purpose,
                AuthActionToken.used_at.is_(None),
            )
            .values(used_at=now)
        )
        res = self._db.execute(stmt)
        self._db.flush()
        return int(res.rowcount or 0)

    def get_by_token_hash(
        self,
        *,
        token_hash: str,
        purpose: str,
    ) -> AuthActionToken | None:
        stmt = select(AuthActionToken).where(
            AuthActionToken.token_hash == token_hash,
            AuthActionToken.purpose == purpose,
        )
        return self._db.scalars(stmt).first()

    def mark_used(self, token_row: AuthActionToken, *, now: datetime) -> AuthActionToken:
        token_row.used_at = now
        self._db.flush()
        return token_row
