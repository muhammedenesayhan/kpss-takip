"""Kullanıcı profili ve parola güncelleme servis katmanı."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, UnauthorizedError
from app.core.security import hash_password, verify_password
from app.models import REVOKE_REASON_PASSWORD_CHANGED, User, UserSession
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository
from app.schemas.user import AccountDeleteRequest, PasswordChangeRequest, UserProfileUpdateRequest
from app.services.audit_service import AuditService

logger = logging.getLogger(__name__)

SAFE_PROFILE_FIELDS = frozenset({"full_name", "kpss_score_type", "kpss_score", "preferred_city"})


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UserService:
    """Oturum açmış kullanıcının profil ve parola işlemleri."""

    def __init__(self, db: Session) -> None:
        self._db = db
        self._users = UserRepository(db)
        self._sessions = SessionRepository(db)
        self._audit = AuditService(db)

    def update_profile(self, user: User, payload: UserProfileUpdateRequest) -> User:
        fields_to_update = payload.model_fields_set & SAFE_PROFILE_FIELDS
        if fields_to_update:
            if "full_name" in fields_to_update:
                if payload.full_name is None:
                    raise BadRequestError("Ad soyad alanı boş bırakılamaz.")
                user.full_name = payload.full_name
            if "kpss_score_type" in fields_to_update:
                user.kpss_score_type = payload.kpss_score_type
            if "kpss_score" in fields_to_update:
                user.kpss_score = (
                    Decimal(f"{payload.kpss_score:.2f}")
                    if payload.kpss_score is not None
                    else None
                )
            if "preferred_city" in fields_to_update:
                user.preferred_city = payload.preferred_city

            user.updated_at = _utcnow()
            self._db.commit()
            self._db.refresh(user)
            logger.info("Kullanıcı profili güncellendi (user_id=%s).", user.id)
        return user

    def change_password(
        self,
        user: User,
        current_session: UserSession,
        payload: PasswordChangeRequest,
        *,
        ip_address: str | None = None,
    ) -> int:
        if not verify_password(payload.current_password, user.password_hash):
            self._audit.record(
                event_type="password_changed",
                status="denied",
                actor_user_id=str(user.id),
                target_user_id=str(user.id),
                ip_address=ip_address,
                detail_safe="Mevcut parola doğrulaması başarısız.",
            )
            self._db.commit()
            raise UnauthorizedError("Mevcut parola hatalı.")

        if payload.new_password == payload.current_password:
            raise BadRequestError("Yeni parola mevcut paroladan farklı olmalıdır.")

        now = _utcnow()
        user.password_hash = hash_password(payload.new_password)
        user.updated_at = now
        revoked_other = self._sessions.revoke_all_for_user(
            user.id,
            now_utc=now,
            reason=REVOKE_REASON_PASSWORD_CHANGED,
            exclude_family_id=current_session.family_id,
        )
        self._audit.record(
            event_type="password_changed",
            status="success",
            actor_user_id=str(user.id),
            target_user_id=str(user.id),
            ip_address=ip_address,
            detail_safe=f"Parola Argon2id ile güncellendi; diğer oturumlar sonlandırıldı (adet={revoked_other}).",
        )
        self._db.commit()
        self._db.refresh(user)
        logger.info(
            "Kullanıcı parolası güncellendi ve diğer oturumlar sonlandırıldı (user_id=%s, revoked=%d).",
            user.id,
            revoked_other,
        )
        return revoked_other

    def delete_account(
        self,
        user: User,
        payload: AccountDeleteRequest,
        *,
        ip_address: str | None = None,
    ) -> None:
        """KVKK kalıcı hesap silme (cihaz silmeden ayrı; Argon2id doğrulaması zorunlu).

        1. Mevcut parola doğrulanır (hatalıysa 401 + denetim kaydı).
        2. Önce security_audit_logs içine e-posta/parola/token içermeyen kalıcı
           account_deleted denetim kaydı yazılır.
        3. Ardından kullanıcı silinir; ON DELETE CASCADE ile user_sessions,
           user_bookmarks, user_preferences, devices ve push_deliveries tamamen silinir.
        """
        if not verify_password(payload.current_password, user.password_hash):
            self._audit.record(
                event_type="account_deleted",
                status="denied",
                actor_user_id=str(user.id),
                target_user_id=str(user.id),
                ip_address=ip_address,
                detail_safe="Hesap silme için parola doğrulaması başarısız.",
            )
            self._db.commit()
            raise UnauthorizedError("Mevcut parola hatalı.")

        user_id_str = str(user.id)
        self._audit.record(
            event_type="account_deleted",
            status="success",
            actor_user_id=user_id_str,
            target_user_id=user_id_str,
            ip_address=ip_address,
            detail_safe="Kullanıcı kendi hesabını kalıcı olarak sildi.",
        )
        self._users.delete(user)
        self._db.commit()
        logger.info("Kullanıcı hesabı kalıcı olarak silindi (user_id=%s).", user_id_str)
