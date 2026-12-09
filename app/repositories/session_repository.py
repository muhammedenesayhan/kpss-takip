"""Kullanıcı oturumları ve JWT refresh token aileleri (user_sessions) erişim katmanı."""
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

    def get_by_id(self, session_id: uuid.UUID) -> UserSession | None:
        return self._db.get(UserSession, session_id)

    def get_by_token_hash(self, token_hash: str) -> UserSession | None:
        stmt = select(UserSession).where(UserSession.token_hash == token_hash)
        return self._db.scalars(stmt).first()

    def get_active_for_family(
        self,
        user_id: uuid.UUID,
        family_id: uuid.UUID,
    ) -> UserSession | None:
        stmt = (
            select(UserSession)
            .where(
                UserSession.user_id == user_id,
                UserSession.family_id == family_id,
                UserSession.is_revoked.is_(False),
            )
            .order_by(UserSession.created_at.desc())
            .limit(1)
        )
        return self._db.scalars(stmt).first()

    def list_active_for_user(
        self,
        user_id: uuid.UUID,
        *,
        now_utc: datetime,
    ) -> list[UserSession]:
        stmt = (
            select(UserSession)
            .where(
                UserSession.user_id == user_id,
                UserSession.is_revoked.is_(False),
                UserSession.expires_at > now_utc,
            )
            .order_by(UserSession.created_at.desc())
        )
        return list(self._db.scalars(stmt).all())

    def revoke_session(
        self,
        session_obj: UserSession,
        *,
        now_utc: datetime,
        reason: str,
        replaced_by_jti: str | None = None,
    ) -> int:
        if session_obj.is_revoked:
            return 0
        session_obj.is_revoked = True
        session_obj.revoked_at = now_utc
        session_obj.revoked_reason = reason
        if replaced_by_jti is not None:
            session_obj.replaced_by_jti = replaced_by_jti
        return 1

    def revoke_family(
        self,
        family_id: uuid.UUID,
        *,
        now_utc: datetime,
        reason: str,
    ) -> int:
        stmt = (
            update(UserSession)
            .where(UserSession.family_id == family_id, UserSession.is_revoked.is_(False))
            .values(is_revoked=True, revoked_at=now_utc, revoked_reason=reason)
        )
        result = self._db.execute(stmt)
        return int(result.rowcount or 0)

    def revoke_all_for_user(
        self,
        user_id: uuid.UUID,
        *,
        now_utc: datetime,
        reason: str,
        exclude_family_id: uuid.UUID | None = None,
    ) -> int:
        stmt = (
            update(UserSession)
            .where(UserSession.user_id == user_id, UserSession.is_revoked.is_(False))
            .values(is_revoked=True, revoked_at=now_utc, revoked_reason=reason)
        )
        if exclude_family_id is not None:
            stmt = stmt.where(UserSession.family_id != exclude_family_id)
        result = self._db.execute(stmt)
        return int(result.rowcount or 0)
