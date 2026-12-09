"""Yönetici (RBAC admin) kullanıcı yönetimi servis katmanı."""
from __future__ import annotations

import logging
import math
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, NotFoundError
from app.models import (
    ALLOWED_ROLES,
    REVOKE_REASON_USER_DEACTIVATED,
    ROLE_ADMIN,
    User,
)
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository
from app.services.audit_service import AuditService

logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AdminService:
    """Admin rolündeki kullanıcıların yönetim işlemlerini yürütür."""

    def __init__(self, db: Session) -> None:
        self._db = db
        self._users = UserRepository(db)
        self._sessions = SessionRepository(db)
        self._audit = AuditService(db)

    def list_users(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        role: str | None = None,
        is_active: bool | None = None,
    ) -> dict:
        items, total = self._users.list_paginated(
            page=page,
            page_size=page_size,
            role=role,
            is_active=is_active,
        )
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
        }

    def get_user_by_id(self, target_user_id: uuid.UUID) -> User:
        target = self._users.get_by_id(target_user_id)
        if target is None:
            raise NotFoundError("Kullanıcı bulunamadı.")
        return target

    def update_user_role(
        self,
        *,
        actor: User,
        target_user_id: uuid.UUID,
        new_role: str,
        ip_address: str | None = None,
    ) -> User:
        if new_role not in ALLOWED_ROLES:
            raise BadRequestError("Geçersiz rol değeri.")

        target = self._users.get_by_id(target_user_id)
        if target is None:
            raise NotFoundError("Kullanıcı bulunamadı.")

        if target.id == actor.id and new_role != ROLE_ADMIN:
            raise BadRequestError("Yönetici kendi rolünü düşüremez.")

        previous_role = target.role
        target.role = new_role
        target.updated_at = _utcnow()
        self._audit.record(
            event_type="role_changed",
            status="success",
            actor_user_id=str(actor.id),
            target_user_id=str(target.id),
            ip_address=ip_address,
            detail_safe=f"Rol güncellendi: {previous_role} -> {new_role}.",
        )
        self._db.commit()
        self._db.refresh(target)
        logger.info(
            "Kullanıcı rolü güncellendi (actor_id=%s, target_id=%s, role=%s).",
            actor.id,
            target.id,
            new_role,
        )
        return target

    def update_user_status(
        self,
        *,
        actor: User,
        target_user_id: uuid.UUID,
        is_active: bool,
        ip_address: str | None = None,
    ) -> tuple[User, int]:
        target = self._users.get_by_id(target_user_id)
        if target is None:
            raise NotFoundError("Kullanıcı bulunamadı.")

        if target.id == actor.id and not is_active:
            raise BadRequestError("Yönetici kendi hesabını pasife alamaz.")

        now = _utcnow()
        target.is_active = is_active
        target.updated_at = now
        revoked = 0
        if not is_active:
            revoked = self._sessions.revoke_all_for_user(
                target.id,
                now_utc=now,
                reason=REVOKE_REASON_USER_DEACTIVATED,
            )

        self._audit.record(
            event_type="status_changed",
            status="success",
            actor_user_id=str(actor.id),
            target_user_id=str(target.id),
            ip_address=ip_address,
            detail_safe=f"Hesap durumu güncellendi: is_active={is_active}, iptal_oturum={revoked}.",
        )
        self._db.commit()
        self._db.refresh(target)
        logger.info(
            "Kullanıcı hesap durumu güncellendi (actor_id=%s, target_id=%s, is_active=%s, revoked=%d).",
            actor.id,
            target.id,
            is_active,
            revoked,
        )
        return target, revoked
