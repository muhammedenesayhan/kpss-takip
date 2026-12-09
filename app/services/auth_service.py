"""Kimlik doğrulama (kayıt, giriş, oturum doğrulama ve çıkış) servis katmanı."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import ApiSettings
from app.core.exceptions import ConflictError, ForbiddenError, UnauthorizedError
from app.core.security import (
    generate_session_token,
    hash_password,
    hash_session_token,
    needs_rehash,
    normalize_email,
    verify_dummy_password,
    verify_password,
)
from app.models import ROLE_USER, User, UserSession
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import LoginRequest, RegisterRequest

logger = logging.getLogger(__name__)

INVALID_CREDENTIALS_MSG = "E-posta veya parola hatalı."


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    """SQLite (naive UTC) ve PostgreSQL (aware UTC) zaman damgalarını eşitler."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _to_decimal_score(score: float | None) -> Decimal | None:
    if score is None:
        return None
    return Decimal(f"{score:.2f}")


class AuthService:
    """Kullanıcı kayıt, Argon2id giriş, sunucu oturum token'ı ve çıkış iş mantığı."""

    def __init__(self, db: Session, api_settings: ApiSettings) -> None:
        self._db = db
        self._settings = api_settings
        self._users = UserRepository(db)
        self._sessions = SessionRepository(db)

    def register(self, payload: RegisterRequest) -> User:
        email = normalize_email(str(payload.email))
        if self._users.get_by_email(email) is not None:
            raise ConflictError("Bu e-posta adresi ile kayıtlı bir kullanıcı zaten mevcut.")

        now = _utcnow()
        user = User(
            email=email,
            password_hash=hash_password(payload.password),
            full_name=payload.full_name,
            # Güvenlik: Rol ve durum alanları daima sunucu tarafından belirlenir
            role=ROLE_USER,
            kpss_score_type=payload.kpss_score_type,
            kpss_score=_to_decimal_score(payload.kpss_score),
            preferred_city=payload.preferred_city,
            is_active=True,
            is_verified=False,
            created_at=now,
            updated_at=now,
        )
        self._users.add(user)
        try:
            self._db.commit()
        except IntegrityError as exc:
            self._db.rollback()
            raise ConflictError(
                "Bu e-posta adresi ile kayıtlı bir kullanıcı zaten mevcut."
            ) from exc
        self._db.refresh(user)
        logger.info("Yeni kullanıcı kaydı oluşturuldu (user_id=%s).", user.id)
        return user

    def login(
        self,
        payload: LoginRequest,
        *,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> tuple[User, str, datetime]:
        email = normalize_email(str(payload.email))
        user = self._users.get_by_email(email)

        if user is None:
            # Bilinmeyen e-posta denemelerinde zamanlama farkını azalt
            verify_dummy_password(payload.password)
            raise UnauthorizedError(INVALID_CREDENTIALS_MSG)

        if not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError(INVALID_CREDENTIALS_MSG)

        if not user.is_active:
            raise ForbiddenError("Hesabınız pasif durumdadır. Giriş yapılamaz.")

        now = _utcnow()
        if needs_rehash(user.password_hash):
            user.password_hash = hash_password(payload.password)
            user.updated_at = now

        raw_token = generate_session_token()
        token_digest = hash_session_token(raw_token)
        expires_at = now + timedelta(hours=self._settings.session_ttl_hours)

        safe_ua = (user_agent or "").strip()[:512] or None
        safe_ip = (ip_address or "").strip()[:64] or None

        session_obj = UserSession(
            user_id=user.id,
            token_hash=token_digest,
            is_revoked=False,
            expires_at=expires_at,
            created_at=now,
            last_used_at=now,
            user_agent=safe_ua,
            ip_address=safe_ip,
        )
        user.last_login_at = now
        self._sessions.add(session_obj)
        self._db.commit()
        self._db.refresh(user)
        logger.info("Kullanıcı oturumu açıldı (user_id=%s, session_id=%s).", user.id, session_obj.id)
        return user, raw_token, expires_at

    def authenticate_token(self, raw_token: str) -> tuple[User, UserSession]:
        token = (raw_token or "").strip()
        if not token:
            raise UnauthorizedError("Geçerli bir oturum anahtarı gereklidir.")

        token_digest = hash_session_token(token)
        session_obj = self._sessions.get_by_token_hash(token_digest)
        if session_obj is None or session_obj.is_revoked:
            raise UnauthorizedError("Oturum geçersiz veya sonlandırılmış.")

        now = _utcnow()
        if _as_utc(session_obj.expires_at) <= now:
            raise UnauthorizedError("Oturum süresi dolmuş. Lütfen tekrar giriş yapın.")

        user = self._users.get_by_id(session_obj.user_id)
        if user is None:
            raise UnauthorizedError("Oturum geçersiz.")
        if not user.is_active:
            raise ForbiddenError("Hesabınız pasif durumdadır.")

        session_obj.last_used_at = now
        self._db.commit()
        return user, session_obj

    def logout(self, session_obj: UserSession) -> int:
        now = _utcnow()
        revoked = self._sessions.revoke_session(session_obj, now_utc=now)
        self._db.commit()
        logger.info("Kullanıcı oturumu sonlandırıldı (session_id=%s).", session_obj.id)
        return revoked

    def logout_all(self, user: User) -> int:
        now = _utcnow()
        revoked = self._sessions.revoke_all_for_user(user.id, now_utc=now)
        self._db.commit()
        logger.info(
            "Kullanıcının tüm aktif oturumları sonlandırıldı (user_id=%s, count=%d).",
            user.id,
            revoked,
        )
        return revoked
