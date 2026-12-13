"""Kimlik doğrulama, JWT access/refresh token rotation, brute-force kilit ve oturum yönetimi servisi."""
from __future__ import annotations

import logging
import math
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import ApiSettings
from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    TooManyRequestsError,
    UnauthorizedError,
)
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
    AUTH_ACTION_EMAIL_VERIFY,
    AUTH_ACTION_PASSWORD_RESET,
    REVOKE_REASON_EXPIRED,
    REVOKE_REASON_LOGOUT,
    REVOKE_REASON_LOGOUT_ALL,
    REVOKE_REASON_PASSWORD_RESET,
    REVOKE_REASON_REUSE_DETECTED,
    REVOKE_REASON_ROTATED,
    REVOKE_REASON_USER_DEACTIVATED,
    ROLE_USER,
    AuthActionToken,
    User,
    UserSession,
)
from app.repositories.auth_action_token_repository import AuthActionTokenRepository
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import LoginRequest, RegisterRequest
from app.services.audit_service import AuditService
from app.services.auth_mail_service import AuthMailTransport, build_auth_mail_transport

logger = logging.getLogger(__name__)

INVALID_CREDENTIALS_MSG = "E-posta veya parola hatalı."
ACCOUNT_LOCKED_MSG = "Çok fazla başarısız giriş denemesi. Hesabınız geçici olarak kilitlendi."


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
    """Kullanıcı kayıt, Argon2id giriş, brute-force kilitleme, JWT rotation ve çıkış iş mantığı."""

    def __init__(
        self,
        db: Session,
        api_settings: ApiSettings,
        *,
        mail_transport: AuthMailTransport | None = None,
    ) -> None:
        self._db = db
        self._settings = api_settings
        self._users = UserRepository(db)
        self._sessions = SessionRepository(db)
        self._action_tokens = AuthActionTokenRepository(db)
        self._audit = AuditService(db)
        self._mail = mail_transport or build_auth_mail_transport(api_settings)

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
            role=ROLE_USER,
            kpss_score_type=payload.kpss_score_type,
            kpss_score=_to_decimal_score(payload.kpss_score),
            preferred_city=payload.preferred_city,
            is_active=True,
            is_verified=False,
            failed_login_attempts=0,
            locked_until=None,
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
        now = _utcnow()

        if user is None:
            # Bilinmeyen e-posta denemelerinde zamanlama farkını azalt
            verify_dummy_password(payload.password)
            self._audit.record(
                event_type="login_failed",
                status="denied",
                ip_address=ip_address,
                detail_safe="Kimlik doğrulama başarısız.",
            )
            self._db.commit()
            raise UnauthorizedError(INVALID_CREDENTIALS_MSG)

        # Brute-force geçici kilit kontrolü (kilitliyken doğru parolayla bile giriş reddedilir)
        if user.locked_until is not None:
            locked_until_utc = _as_utc(user.locked_until)
            if locked_until_utc > now:
                retry_after = max(1, math.ceil((locked_until_utc - now).total_seconds()))
                self._audit.record(
                    event_type="account_locked",
                    status="denied",
                    actor_user_id=str(user.id),
                    target_user_id=str(user.id),
                    ip_address=ip_address,
                    detail_safe="Geçici olarak kilitli hesaba giriş denemesi reddedildi.",
                )
                self._db.commit()
                raise TooManyRequestsError(
                    ACCOUNT_LOCKED_MSG,
                    code="ACCOUNT_LOCKED",
                    retry_after=retry_after,
                )
            # Kilit süresi doldu: sayacı temizle ve normal doğrulamaya devam et
            user.failed_login_attempts = 0
            user.locked_until = None

        if not verify_password(payload.password, user.password_hash):
            attempts = int(user.failed_login_attempts or 0) + 1
            user.failed_login_attempts = attempts
            user.updated_at = now
            if attempts >= self._settings.login_max_failed_attempts:
                lock_seconds = self._settings.login_lockout_minutes * 60
                user.locked_until = now + timedelta(minutes=self._settings.login_lockout_minutes)
                self._audit.record(
                    event_type="account_locked",
                    status="denied",
                    actor_user_id=str(user.id),
                    target_user_id=str(user.id),
                    ip_address=ip_address,
                    detail_safe=f"Hesap {attempts} başarısız deneme sonrası geçici kilitlendi.",
                )
                self._db.commit()
                logger.warning(
                    "Brute-force koruması: kullanıcı hesabı geçici kilitlendi (user_id=%s, attempts=%d).",
                    user.id,
                    attempts,
                )
                raise TooManyRequestsError(
                    ACCOUNT_LOCKED_MSG,
                    code="ACCOUNT_LOCKED",
                    retry_after=lock_seconds,
                )

            self._audit.record(
                event_type="login_failed",
                status="denied",
                actor_user_id=str(user.id),
                target_user_id=str(user.id),
                ip_address=ip_address,
                detail_safe=f"Hatalı parola denemesi ({attempts}/{self._settings.login_max_failed_attempts}).",
            )
            self._db.commit()
            raise UnauthorizedError(INVALID_CREDENTIALS_MSG)

        if not user.is_active:
            self._audit.record(
                event_type="login_failed",
                status="denied",
                actor_user_id=str(user.id),
                target_user_id=str(user.id),
                ip_address=ip_address,
                detail_safe="Pasif hesap giriş denemesi engellendi.",
            )
            self._db.commit()
            raise ForbiddenError("Hesabınız pasif durumdadır. Giriş yapılamaz.")

        # Başarılı giriş: brute-force sayacını sıfırla
        user.failed_login_attempts = 0
        user.locked_until = None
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
        self._audit.record(
            event_type="login_success",
            status="success",
            actor_user_id=str(user.id),
            target_user_id=str(user.id),
            ip_address=ip_address,
            detail_safe="JWT oturumu başarıyla açıldı.",
        )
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

        if session_obj.is_revoked:
            revoked_count = self._sessions.revoke_family(
                session_obj.family_id,
                now_utc=now,
                reason=REVOKE_REASON_REUSE_DETECTED,
            )
            self._audit.record(
                event_type="token_reuse_detected",
                status="denied",
                actor_user_id=str(session_obj.user_id),
                target_user_id=str(session_obj.user_id),
                ip_address=ip_address,
                detail_safe=f"Yenileme anahtarı tekrar kullanımı tespit edildi; aile iptal edildi (adet={revoked_count}).",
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
        return pair

    def logout(self, session_obj: UserSession, *, ip_address: str | None = None) -> int:
        now = _utcnow()
        revoked = self._sessions.revoke_family(
            session_obj.family_id,
            now_utc=now,
            reason=REVOKE_REASON_LOGOUT,
        )
        self._audit.record(
            event_type="session_revoked",
            status="success",
            actor_user_id=str(session_obj.user_id),
            target_user_id=str(session_obj.user_id),
            ip_address=ip_address,
            detail_safe=f"Mevcut oturum ailesi sonlandırıldı (adet={revoked}).",
        )
        self._db.commit()
        return revoked

    def logout_all(self, user: User, *, ip_address: str | None = None) -> int:
        now = _utcnow()
        revoked = self._sessions.revoke_all_for_user(
            user.id,
            now_utc=now,
            reason=REVOKE_REASON_LOGOUT_ALL,
        )
        self._audit.record(
            event_type="session_revoked",
            status="success",
            actor_user_id=str(user.id),
            target_user_id=str(user.id),
            ip_address=ip_address,
            detail_safe=f"Tüm kullanıcı oturumları sonlandırıldı (adet={revoked}).",
        )
        self._db.commit()
        return revoked

    def revoke_session_by_id(
        self,
        *,
        actor: User,
        session_id: uuid.UUID,
        ip_address: str | None = None,
    ) -> int:
        """IDOR/BOLA korumalı tekil oturum iptali: yalnızca oturum sahibine izin verir."""
        target_session = self._sessions.get_by_id(session_id)
        if target_session is None:
            raise NotFoundError("Oturum bulunamadı.")

        if target_session.user_id != actor.id:
            self._audit.record(
                event_type="idor_denied",
                status="denied",
                actor_user_id=str(actor.id),
                target_user_id=str(target_session.user_id),
                ip_address=ip_address,
                detail_safe="Başka bir kullanıcıya ait oturum iptali IDOR koruması ile engellendi.",
            )
            self._db.commit()
            logger.warning(
                "IDOR girişimi engellendi (actor_id=%s, target_owner=%s, session_id=%s).",
                actor.id,
                target_session.user_id,
                session_id,
            )
            raise ForbiddenError("Bu oturumu sonlandırma yetkiniz bulunmamaktadır.")

        now = _utcnow()
        revoked = self._sessions.revoke_family(
            target_session.family_id,
            now_utc=now,
            reason=REVOKE_REASON_LOGOUT,
        )
        self._audit.record(
            event_type="session_revoked",
            status="success",
            actor_user_id=str(actor.id),
            target_user_id=str(actor.id),
            ip_address=ip_address,
            detail_safe=f"Tekil oturum iptal edildi (session_id={session_id}, adet={revoked}).",
        )
        self._db.commit()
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

    # ------------------------------------------------------------------
    # Şifremi Unuttum (Password Reset) ve E-posta Doğrulama (Aşama 5.5)
    # ------------------------------------------------------------------

    def request_password_reset(
        self,
        email: str,
        *,
        ip_address: str | None = None,
    ) -> str:
        """User enumeration engelli şifre sıfırlama isteği.

        Kayıtlı, pasif veya var olmayan e-posta için DAİMA aynı genel mesajı döndürür.
        """
        generic_msg = (
            "Eğer bu e-posta adresi sistemde kayıtlıysa, şifre sıfırlama talimatları gönderilmiştir."
        )
        normalized = normalize_email(email)
        user = self._users.get_by_email(normalized)
        if user is None or not user.is_active:
            return generic_msg

        now = _utcnow()
        expire_minutes = self._settings.password_reset_token_expire_minutes
        raw_token = secrets.token_urlsafe(24)
        token_hash = hash_session_token(raw_token)

        self._action_tokens.invalidate_active_for_user(
            user_id=user.id,
            purpose=AUTH_ACTION_PASSWORD_RESET,
            now=now,
        )
        self._action_tokens.add(
            AuthActionToken(
                user_id=user.id,
                purpose=AUTH_ACTION_PASSWORD_RESET,
                token_hash=token_hash,
                expires_at=now + timedelta(minutes=expire_minutes),
                request_ip=(ip_address or "").strip()[:64] or None,
                created_at=now,
            )
        )
        self._audit.record(
            event_type="password_reset_requested",
            status="success",
            actor_user_id=str(user.id),
            target_user_id=str(user.id),
            ip_address=ip_address,
            detail_safe="Şifre sıfırlama kodu oluşturuldu.",
        )
        self._db.commit()

        self._mail.send_password_reset(
            to_email=user.email,
            full_name=user.full_name,
            token=raw_token,
            expire_minutes=expire_minutes,
        )
        return generic_msg

    def confirm_password_reset(
        self,
        *,
        token: str,
        new_password: str,
        ip_address: str | None = None,
    ) -> int:
        """Tek kullanımlık SHA-256 token ile parolayı sıfırlar ve tüm oturumları iptal eder."""
        now = _utcnow()
        token_hash = hash_session_token(token.strip())
        row = self._action_tokens.get_by_token_hash(
            token_hash=token_hash,
            purpose=AUTH_ACTION_PASSWORD_RESET,
        )
        if row is None or row.used_at is not None or _as_utc(row.expires_at) <= now:
            self._audit.record(
                event_type="password_reset_failed",
                status="denied",
                actor_user_id=str(row.user_id) if row is not None else None,
                target_user_id=str(row.user_id) if row is not None else None,
                ip_address=ip_address,
                detail_safe="Geçersiz, kullanılmış veya süresi dolmuş şifre sıfırlama kodu.",
            )
            self._db.commit()
            raise BadRequestError("Şifre sıfırlama kodu geçersiz veya süresi dolmuş.")

        user = self._users.get_by_id(row.user_id)
        if user is None or not user.is_active:
            raise BadRequestError("Şifre sıfırlama kodu geçersiz veya süresi dolmuş.")

        user.password_hash = hash_password(new_password)
        user.failed_login_attempts = 0
        user.locked_until = None
        user.updated_at = now

        self._action_tokens.mark_used(row, now=now)
        self._action_tokens.invalidate_active_for_user(
            user_id=user.id,
            purpose=AUTH_ACTION_PASSWORD_RESET,
            now=now,
        )
        revoked = self._sessions.revoke_all_for_user(
            user.id,
            now_utc=now,
            reason=REVOKE_REASON_PASSWORD_RESET,
        )
        self._audit.record(
            event_type="password_reset_completed",
            status="success",
            actor_user_id=str(user.id),
            target_user_id=str(user.id),
            ip_address=ip_address,
            detail_safe=f"Parola sıfırlandı ve tüm oturumlar iptal edildi (adet={revoked}).",
        )
        self._db.commit()
        return revoked

    def request_email_verification(
        self,
        user: User,
        *,
        ip_address: str | None = None,
    ) -> tuple[bool, str]:
        """Oturum açmış kullanıcı için e-posta doğrulama kodu üretir (doğrulanmışsa idempotent)."""
        if user.is_verified:
            return True, "E-posta adresiniz zaten doğrulanmış."

        now = _utcnow()
        expire_hours = self._settings.email_verify_token_expire_hours
        raw_token = secrets.token_urlsafe(24)
        token_hash = hash_session_token(raw_token)

        self._action_tokens.invalidate_active_for_user(
            user_id=user.id,
            purpose=AUTH_ACTION_EMAIL_VERIFY,
            now=now,
        )
        self._action_tokens.add(
            AuthActionToken(
                user_id=user.id,
                purpose=AUTH_ACTION_EMAIL_VERIFY,
                token_hash=token_hash,
                expires_at=now + timedelta(hours=expire_hours),
                request_ip=(ip_address or "").strip()[:64] or None,
                created_at=now,
            )
        )
        self._audit.record(
            event_type="email_verification_requested",
            status="success",
            actor_user_id=str(user.id),
            target_user_id=str(user.id),
            ip_address=ip_address,
            detail_safe="E-posta doğrulama kodu oluşturuldu.",
        )
        self._db.commit()

        self._mail.send_email_verification(
            to_email=user.email,
            full_name=user.full_name,
            token=raw_token,
            expire_hours=expire_hours,
        )
        return False, "E-posta doğrulama talimatları gönderildi."

    def confirm_email_verification(
        self,
        *,
        token: str,
        ip_address: str | None = None,
    ) -> User:
        """Tek kullanımlık SHA-256 token ile kullanıcının e-posta adresini doğrular."""
        now = _utcnow()
        token_hash = hash_session_token(token.strip())
        row = self._action_tokens.get_by_token_hash(
            token_hash=token_hash,
            purpose=AUTH_ACTION_EMAIL_VERIFY,
        )
        if row is None or row.used_at is not None or _as_utc(row.expires_at) <= now:
            self._audit.record(
                event_type="email_verification_failed",
                status="denied",
                actor_user_id=str(row.user_id) if row is not None else None,
                target_user_id=str(row.user_id) if row is not None else None,
                ip_address=ip_address,
                detail_safe="Geçersiz, kullanılmış veya süresi dolmuş e-posta doğrulama kodu.",
            )
            self._db.commit()
            raise BadRequestError("E-posta doğrulama kodu geçersiz veya süresi dolmuş.")

        user = self._users.get_by_id(row.user_id)
        if user is None or not user.is_active:
            raise BadRequestError("E-posta doğrulama kodu geçersiz veya süresi dolmuş.")

        user.is_verified = True
        user.updated_at = now
        self._action_tokens.mark_used(row, now=now)
        self._action_tokens.invalidate_active_for_user(
            user_id=user.id,
            purpose=AUTH_ACTION_EMAIL_VERIFY,
            now=now,
        )
        self._audit.record(
            event_type="email_verified",
            status="success",
            actor_user_id=str(user.id),
            target_user_id=str(user.id),
            ip_address=ip_address,
            detail_safe="Kullanıcı e-posta adresi doğrulandı.",
        )
        self._db.commit()
        return user
