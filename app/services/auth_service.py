"""Kimlik doğrulama, JWT access/refresh token rotation ve oturum yönetimi servisi."""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import ApiSettings
from app.core.exceptions import ConflictError, ForbiddenError, UnauthorizedError
from app.core.security import (
    TOKEN_TYPE_ACCESS,
    TOKEN_TYPE_REFRESH,
    TokenDecodeError,
    create_access_token,
    create_refresh_token,
    decode_jwt_token,
    hash_password,
    hash_session_token,
    needs_rehash,
    normalize_email,
    verify_dummy_password,
    verify_password,
)
from app.models import (
    REVOKE_REASON_EXPIRED,
    REVOKE_REASON_LOGOUT,
    REVOKE_REASON_LOGOUT_ALL,
    REVOKE_REASON_REUSE_DETECTED,
    REVOKE_REASON_ROTATED,
    REVOKE_REASON_USER_DEACTIVATED,
    ROLE_USER,
    User,
    UserSession,
)
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import LoginRequest, RegisterRequest

logger = logging.getLogger(__name__)

INVALID_CREDENTIALS_MSG = "E-posta veya parola hatalı."


@dataclass(frozen=True)
class TokenPairResult:
    """Başarılı giriş veya yenileme sonrası döndürülen JWT çifti ve kullanıcı."""

    user: User
    access_token: str
    refresh_token: str
    access_token_expires_in: int
    access_expires_at: datetime
    refresh_expires_at: datetime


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


def _parse_uuid_claim(value: object, claim_name: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(value))
    except Exception as exc:
        raise UnauthorizedError(f"Geçersiz token kimliği ({claim_name}).") from exc


class AuthService:
    """Kullanıcı kayıt, Argon2id giriş, JWT access/refresh rotation ve çıkış iş mantığı."""

    def __init__(self, db: Session, api_settings: ApiSettings) -> None:
        self._db = db
        self._settings = api_settings
        self._users = UserRepository(db)
        self._sessions = SessionRepository(db)

    def _issue_token_pair(
        self,
        *,
        user: User,
        family_id: uuid.UUID,
        now: datetime,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> tuple[TokenPairResult, UserSession]:
        refresh_token, refresh_jti, refresh_exp = create_refresh_token(
            user_id=user.id,
            family_id=family_id,
            secret_key=self._settings.jwt_secret_key,
            algorithm=self._settings.jwt_algorithm,
            issuer=self._settings.jwt_issuer,
            audience=self._settings.jwt_audience,
            expire_days=self._settings.jwt_refresh_token_expire_days,
            now_utc=now,
        )
        access_token, _, access_exp = create_access_token(
            user_id=user.id,
            role=user.role,
            family_id=family_id,
            secret_key=self._settings.jwt_secret_key,
            algorithm=self._settings.jwt_algorithm,
            issuer=self._settings.jwt_issuer,
            audience=self._settings.jwt_audience,
            expire_minutes=self._settings.jwt_access_token_expire_minutes,
            now_utc=now,
        )

        safe_ua = (user_agent or "").strip()[:512] or None
        safe_ip = (ip_address or "").strip()[:64] or None

        session_obj = UserSession(
            user_id=user.id,
            jti=refresh_jti,
            family_id=family_id,
            # Ham refresh token veritabanında ASLA saklanmaz; yalnızca SHA-256 özeti tutulur
            token_hash=hash_session_token(refresh_token),
            is_revoked=False,
            expires_at=refresh_exp,
            created_at=now,
            last_used_at=now,
            user_agent=safe_ua,
            ip_address=safe_ip,
        )
        self._sessions.add(session_obj)

        pair = TokenPairResult(
            user=user,
            access_token=access_token,
            refresh_token=refresh_token,
            access_token_expires_in=self._settings.jwt_access_token_expire_minutes * 60,
            access_expires_at=access_exp,
            refresh_expires_at=refresh_exp,
        )
        return pair, session_obj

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
    ) -> TokenPairResult:
        email = normalize_email(str(payload.email))
        user = self._users.get_by_email(email)

        if user is None:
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

        family_id = uuid.uuid4()
        pair, session_obj = self._issue_token_pair(
            user=user,
            family_id=family_id,
            now=now,
            user_agent=user_agent,
            ip_address=ip_address,
        )
        user.last_login_at = now
        self._db.commit()
        self._db.refresh(user)
        logger.info(
            "Kullanıcı JWT oturumu açıldı (user_id=%s, family_id=%s, session_id=%s).",
            user.id,
            family_id,
            session_obj.id,
        )
        return pair

    def authenticate_access_token(self, raw_token: str) -> tuple[User, UserSession]:
        """JWT access token'ı ve bağlı oturum ailesinin (sid) aktifliğini doğrular."""
        try:
            claims = decode_jwt_token(
                raw_token,
                expected_type=TOKEN_TYPE_ACCESS,
                secret_key=self._settings.jwt_secret_key,
                algorithm=self._settings.jwt_algorithm,
                issuer=self._settings.jwt_issuer,
                audience=self._settings.jwt_audience,
            )
        except TokenDecodeError as exc:
            raise UnauthorizedError(str(exc)) from exc

        user_id = _parse_uuid_claim(claims.get("sub"), "sub")
        family_id = _parse_uuid_claim(claims.get("sid"), "sid")

        user = self._users.get_by_id(user_id)
        if user is None:
            raise UnauthorizedError("Oturum geçersiz.")
        if not user.is_active:
            raise ForbiddenError("Hesabınız pasif durumdadır.")

        session_obj = self._sessions.get_active_for_family(user.id, family_id)
        if session_obj is None:
            raise UnauthorizedError("Oturum sonlandırılmış veya geçersiz.")

        now = _utcnow()
        if _as_utc(session_obj.expires_at) <= now:
            self._sessions.revoke_session(session_obj, now_utc=now, reason=REVOKE_REASON_EXPIRED)
            self._db.commit()
            raise UnauthorizedError("Oturum süresi dolmuş. Lütfen tekrar giriş yapın.")

        session_obj.last_used_at = now
        self._db.commit()
        return user, session_obj

    def refresh(
        self,
        raw_refresh_token: str,
        *,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> TokenPairResult:
        """Refresh token rotation ve tekrar kullanım (reuse detection) koruması uygular."""
        try:
            claims = decode_jwt_token(
                raw_refresh_token,
                expected_type=TOKEN_TYPE_REFRESH,
                secret_key=self._settings.jwt_secret_key,
                algorithm=self._settings.jwt_algorithm,
                issuer=self._settings.jwt_issuer,
                audience=self._settings.jwt_audience,
            )
        except TokenDecodeError as exc:
            raise UnauthorizedError(str(exc)) from exc

        user_id = _parse_uuid_claim(claims.get("sub"), "sub")
        family_id = _parse_uuid_claim(claims.get("sid"), "sid")
        token_jti = str(claims.get("jti") or "")

        token_digest = hash_session_token(raw_refresh_token.strip())
        session_obj = self._sessions.get_by_token_hash(token_digest)
        if (
            session_obj is None
            or session_obj.jti != token_jti
            or session_obj.family_id != family_id
            or session_obj.user_id != user_id
        ):
            raise UnauthorizedError("Geçersiz yenileme anahtarı.")

        now = _utcnow()

        # Tekrar kullanım koruması (Reuse Detection):
        # Daha önce rotate edilmiş veya iptal edilmiş refresh token tekrar gönderilirse
        # aynı family_id altındaki TÜM aktif oturumlar/token'lar anında iptal edilir.
        if session_obj.is_revoked:
            revoked_count = self._sessions.revoke_family(
                session_obj.family_id,
                now_utc=now,
                reason=REVOKE_REASON_REUSE_DETECTED,
            )
            self._db.commit()
            logger.warning(
                "Refresh token tekrar kullanımı tespit edildi; oturum ailesi sonlandırıldı "
                "(user_id=%s, family_id=%s, revoked=%d).",
                session_obj.user_id,
                session_obj.family_id,
                revoked_count,
            )
            raise UnauthorizedError(
                "Yenileme anahtarı tekrar kullanımı tespit edildi; oturum güvenlik nedeniyle sonlandırıldı."
            )

        if _as_utc(session_obj.expires_at) <= now:
            self._sessions.revoke_session(session_obj, now_utc=now, reason=REVOKE_REASON_EXPIRED)
            self._db.commit()
            raise UnauthorizedError("Yenileme anahtarının süresi dolmuş. Lütfen tekrar giriş yapın.")

        user = self._users.get_by_id(session_obj.user_id)
        if user is None:
            raise UnauthorizedError("Oturum geçersiz.")
        if not user.is_active:
            self._sessions.revoke_all_for_user(
                user.id, now_utc=now, reason=REVOKE_REASON_USER_DEACTIVATED
            )
            self._db.commit()
            raise ForbiddenError("Hesabınız pasif durumdadır.")

        # Rotation: yeni çift üret, eski refresh token'ı rotated + replaced_by_jti ile iptal et
        pair, new_session = self._issue_token_pair(
            user=user,
            family_id=session_obj.family_id,
            now=now,
            user_agent=user_agent or session_obj.user_agent,
            ip_address=ip_address or session_obj.ip_address,
        )
        self._sessions.revoke_session(
            session_obj,
            now_utc=now,
            reason=REVOKE_REASON_ROTATED,
            replaced_by_jti=new_session.jti,
        )
        self._db.commit()
        logger.info(
            "Refresh token yenilendi (user_id=%s, family_id=%s).",
            user.id,
            session_obj.family_id,
        )
        return pair

    def logout(self, session_obj: UserSession) -> int:
        now = _utcnow()
        revoked = self._sessions.revoke_family(
            session_obj.family_id,
            now_utc=now,
            reason=REVOKE_REASON_LOGOUT,
        )
        self._db.commit()
        logger.info("Kullanıcı oturum ailesi sonlandırıldı (family_id=%s).", session_obj.family_id)
        return revoked

    def logout_all(self, user: User) -> int:
        now = _utcnow()
        revoked = self._sessions.revoke_all_for_user(
            user.id,
            now_utc=now,
            reason=REVOKE_REASON_LOGOUT_ALL,
        )
        self._db.commit()
        logger.info(
            "Kullanıcının tüm oturum aileleri sonlandırıldı (user_id=%s, count=%d).",
            user.id,
            revoked,
        )
        return revoked

    def list_active_sessions(self, user: User, current_session: UserSession) -> list[dict]:
        now = _utcnow()
        active = self._sessions.list_active_for_user(user.id, now_utc=now)
        return [
            {
                "id": s.id,
                "created_at": s.created_at,
                "last_used_at": s.last_used_at,
                "expires_at": s.expires_at,
                "user_agent": s.user_agent,
                "ip_address": s.ip_address,
                "is_current": s.family_id == current_session.family_id,
            }
            for s in active
        ]
