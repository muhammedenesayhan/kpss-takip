"""Kullanıcı oturumları (user_sessions) tablosu veritabanı erişim katmanı."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import UserSession


class SessionRepository:
    """UserSession ORM modeli üzerinde veritabanı işlemlerini yürütür."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def add(self, session_obj: UserSession) -> UserSession:
        self._db.add(session_obj)
        return session_obj

    def get_by_token_hash(self, token_hash: str) -> UserSession | None:
        stmt = select(UserSession).where(UserSession.token_hash == token_hash)
        return self._db.scalars(stmt).first()

    def revoke_session(self, session_obj: UserSession, *, now_utc: datetime) -> int:
        if session_obj.is_revoked:
            return 0
        session_obj.is_revoked = True
        session_obj.revoked_at = now_utc
        return 1

    def revoke_all_for_user(
        self,
        user_id: uuid.UUID,
        *,
        now_utc: datetime,
        exclude_session_id: uuid.UUID | None = None,
    ) -> int:
        stmt = (
            update(UserSession)
            .where(UserSession.user_id == user_id, UserSession.is_revoked.is_(False))
            .values(is_revoked=True, revoked_at=now_utc)
        )
        if exclude_session_id is not None:
            stmt = stmt.where(UserSession.id != exclude_session_id)
        result = self._db.execute(stmt)
        return int(result.rowcount or 0)
