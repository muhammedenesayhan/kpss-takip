"""API v1 kimlik doğrulama, JWT refresh rotation ve oturum uç noktaları (/api/v1/auth/*)."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import AuthenticatedContext, get_current_auth
from app.core.config import ApiSettings, get_api_settings
from app.core.database import get_db
from app.core.rate_limit import resolve_client_ip
from app.schemas.auth import (
    AuthActionResponse,
    EmailVerificationConfirmRequest,
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RefreshTokenRequest,
    RegisterRequest,
    RegisterResponse,
    SessionItemResponse,
    SessionListResponse,
)
from app.schemas.user import UserPublicResponse
from app.services.auth_mail_service import AuthMailTransport, build_auth_mail_transport
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Auth"])


def get_auth_mail_transport(
    api_settings: ApiSettings = Depends(get_api_settings),
) -> AuthMailTransport:
    """Testlerde override edilebilen hesap kurtarma/doğrulama e-posta sağlayıcısı."""
    return build_auth_mail_transport(api_settings)


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Yeni Kullanıcı Kaydı",
    description=(
        "E-posta adresini küçük harfe normalize eder, güçlü parola politikasını doğrular, "
        "parolayı Argon2id ile hashler ve rolü sunucu tarafından daima 'user' atar."
    ),
)
def register_user(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> RegisterResponse:
    user = AuthService(db, api_settings).register(payload)
    return RegisterResponse(user=UserPublicResponse.model_validate(user))


@router.post(
    "/login",
    response_model=LoginResponse,
    status_code=status.HTTP_200_OK,
    summary="Kullanıcı Girişi (JWT Access + Refresh Token)",
    description=(
        "E-posta ve Argon2id parolasını doğrular, brute-force hesap kilitleme uygular ve "
        "kısa ömürlü JWT access + döndürülebilir JWT refresh token üretir."
    ),
)
def login_user(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> LoginResponse:
    client_ip = resolve_client_ip(request, api_settings.trusted_proxies)
    pair = AuthService(db, api_settings).login(
        payload,
        user_agent=request.headers.get("user-agent"),
        ip_address=client_ip,
    )
    return LoginResponse(
        token_type="Bearer",
        access_token=pair.access_token,
        refresh_token=pair.refresh_token,
        access_token_expires_in=pair.access_token_expires_in,
        access_expires_at=pair.access_expires_at,
        refresh_expires_at=pair.refresh_expires_at,
        user=UserPublicResponse.model_validate(pair.user),
    )


@router.post(
    "/refresh",
    response_model=LoginResponse,
    status_code=status.HTTP_200_OK,
    summary="JWT Token Yenileme (Refresh Token Rotation)",
    description=(
        "Geçerli refresh token'ı iptal ederek (rotated) aynı oturum ailesi altında "
        "yeni access + refresh token çifti üretir. İptal edilmiş token tekrar "
        "gönderilirse tüm oturum ailesi güvenlik nedeniyle iptal edilir (401)."
    ),
)
def refresh_tokens(
    payload: RefreshTokenRequest,
    request: Request,
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> LoginResponse:
    client_ip = resolve_client_ip(request, api_settings.trusted_proxies)
    pair = AuthService(db, api_settings).refresh(
        payload.refresh_token,
        user_agent=request.headers.get("user-agent"),
        ip_address=client_ip,
    )
    return LoginResponse(
        token_type="Bearer",
        access_token=pair.access_token,
        refresh_token=pair.refresh_token,
        access_token_expires_in=pair.access_token_expires_in,
        access_expires_at=pair.access_expires_at,
        refresh_expires_at=pair.refresh_expires_at,
        user=UserPublicResponse.model_validate(pair.user),
    )


@router.post(
    "/logout",
    response_model=LogoutResponse,
    status_code=status.HTTP_200_OK,
    summary="Mevcut Oturumdan Çıkış",
    description="Mevcut JWT oturum ailesini iptal eder; hem access hem refresh token geçersizleşir.",
)
def logout_current_session(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> LogoutResponse:
    client_ip = resolve_client_ip(request, api_settings.trusted_proxies)
    revoked = AuthService(db, api_settings).logout(auth.session, ip_address=client_ip)
    return LogoutResponse(message="Oturum başarıyla sonlandırıldı.", revoked_sessions=revoked)


@router.post(
    "/logout-all",
    response_model=LogoutResponse,
    status_code=status.HTTP_200_OK,
    summary="Tüm Oturumlardan Çıkış",
    description="Oturum açmış kullanıcının tüm aktif oturum ve refresh token ailelerini iptal eder.",
)
def logout_all_sessions(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> LogoutResponse:
    client_ip = resolve_client_ip(request, api_settings.trusted_proxies)
    revoked = AuthService(db, api_settings).logout_all(auth.user, ip_address=client_ip)
    return LogoutResponse(
        message="Tüm aktif oturumlar başarıyla sonlandırıldı.",
        revoked_sessions=revoked,
    )


@router.get(
    "/sessions",
    response_model=SessionListResponse,
    status_code=status.HTTP_200_OK,
    summary="Aktif Oturumları Listele",
    description=(
        "Oturum açmış kullanıcının yalnızca kendine ait aktif oturumlarını listeler. "
        "token_hash veya ham token asla döndürülmez."
    ),
)
def list_my_sessions(
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> SessionListResponse:
    rows = AuthService(db, api_settings).list_active_sessions(auth.user, auth.session)
    items = [SessionItemResponse(**row) for row in rows]
    return SessionListResponse(sessions=items, total=len(items))


@router.delete(
    "/sessions/{session_id}",
    response_model=LogoutResponse,
    status_code=status.HTTP_200_OK,
    summary="Belirli Bir Oturumu Sonlandır (IDOR Korumalı)",
    description=(
        "Giriş yapmış kullanıcının yalnızca KENDİNE ait bir oturumu sonlandırmasına izin verir. "
        "Başka kullanıcıya ait session_id gönderilirse 403 Forbidden döner ve denetim günlüğüne kaydedilir."
    ),
)
def revoke_my_session(
    session_id: uuid.UUID,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> LogoutResponse:
    client_ip = resolve_client_ip(request, api_settings.trusted_proxies)
    revoked = AuthService(db, api_settings).revoke_session_by_id(
        actor=auth.user,
        session_id=session_id,
        ip_address=client_ip,
    )
    return LogoutResponse(message="Seçilen oturum başarıyla sonlandırıldı.", revoked_sessions=revoked)


@router.post(
    "/password-reset/request",
    response_model=AuthActionResponse,
    status_code=status.HTTP_200_OK,
    summary="Şifre Sıfırlama Talebi (User Enumeration Engelli)",
    description=(
        "E-posta sistemde kayıtlı olsun ya da olmasın daima aynı genel 200 OK yanıtını döndürür. "
        "Aktif kullanıcı için tek kullanımlık SHA-256 kod üretilir."
    ),
)
def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
    mail_transport: AuthMailTransport = Depends(get_auth_mail_transport),
) -> AuthActionResponse:
    client_ip = resolve_client_ip(request, api_settings.trusted_proxies)
    msg = AuthService(db, api_settings, mail_transport=mail_transport).request_password_reset(
        payload.email,
        ip_address=client_ip,
    )
    return AuthActionResponse(message=msg)


@router.post(
    "/password-reset/confirm",
    response_model=AuthActionResponse,
    status_code=status.HTTP_200_OK,
    summary="Şifre Sıfırlama Onayı",
    description=(
        "Tek kullanımlık sıfırlama kodunu doğrular, yeni güçlü parolayı Argon2id ile kaydeder, "
        "tüm mevcut oturumları iptal eder ve brute-force kilitlerini temizler."
    ),
)
def confirm_password_reset(
    payload: PasswordResetConfirmRequest,
    request: Request,
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> AuthActionResponse:
    client_ip = resolve_client_ip(request, api_settings.trusted_proxies)
    revoked = AuthService(db, api_settings).confirm_password_reset(
        token=payload.token,
        new_password=payload.new_password,
        ip_address=client_ip,
    )
    return AuthActionResponse(
        message="Parolanız başarıyla güncellendi. Yeni parolanızla giriş yapabilirsiniz.",
        revoked_sessions=revoked,
    )


@router.post(
    "/email-verification/request",
    response_model=AuthActionResponse,
    status_code=status.HTTP_200_OK,
    summary="E-posta Doğrulama Kodu İste",
    description=(
        "Oturum açmış kullanıcı için tek kullanımlık SHA-256 doğrulama kodu üretir. "
        "E-posta zaten doğrulanmışsa idempotent yanıt döndürür."
    ),
)
def request_email_verification(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
    mail_transport: AuthMailTransport = Depends(get_auth_mail_transport),
) -> AuthActionResponse:
    client_ip = resolve_client_ip(request, api_settings.trusted_proxies)
    already_verified, msg = AuthService(
        db, api_settings, mail_transport=mail_transport
    ).request_email_verification(auth.user, ip_address=client_ip)
    return AuthActionResponse(message=msg, already_verified=already_verified)


@router.post(
    "/email-verification/confirm",
    response_model=AuthActionResponse,
    status_code=status.HTTP_200_OK,
    summary="E-posta Doğrulama Onayı",
    description="Tek kullanımlık doğrulama kodunu tüketerek kullanıcının e-posta adresini doğrular.",
)
def confirm_email_verification(
    payload: EmailVerificationConfirmRequest,
    request: Request,
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> AuthActionResponse:
    client_ip = resolve_client_ip(request, api_settings.trusted_proxies)
    AuthService(db, api_settings).confirm_email_verification(
        token=payload.token,
        ip_address=client_ip,
    )
    return AuthActionResponse(
        message="E-posta adresiniz başarıyla doğrulandı.",
        already_verified=True,
    )
