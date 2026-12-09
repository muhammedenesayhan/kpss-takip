"""API v1 kimlik doğrulama, JWT refresh rotation ve oturum uç noktaları (/api/v1/auth/*)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import AuthenticatedContext, get_current_auth
from app.core.config import ApiSettings, get_api_settings
from app.core.database import get_db
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    RefreshTokenRequest,
    RegisterRequest,
    RegisterResponse,
    SessionItemResponse,
    SessionListResponse,
)
from app.schemas.user import UserPublicResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Auth"])


def _extract_client_ip(request: Request) -> str | None:
    forwarded = (request.headers.get("x-forwarded-for") or "").strip()
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return None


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
        "E-posta ve Argon2id parolasını doğrular, kısa ömürlü JWT access token ile "
        "döndürülebilir JWT refresh token üretir (DB'de yalnızca SHA-256 özeti saklanır)."
    ),
)
def login_user(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> LoginResponse:
    pair = AuthService(db, api_settings).login(
        payload,
        user_agent=request.headers.get("user-agent"),
        ip_address=_extract_client_ip(request),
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
    pair = AuthService(db, api_settings).refresh(
        payload.refresh_token,
        user_agent=request.headers.get("user-agent"),
        ip_address=_extract_client_ip(request),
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
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> LogoutResponse:
    revoked = AuthService(db, api_settings).logout(auth.session)
    return LogoutResponse(message="Oturum başarıyla sonlandırıldı.", revoked_sessions=revoked)


@router.post(
    "/logout-all",
    response_model=LogoutResponse,
    status_code=status.HTTP_200_OK,
    summary="Tüm Oturumlardan Çıkış",
    description="Oturum açmış kullanıcının tüm aktif oturum ve refresh token ailelerini iptal eder.",
)
def logout_all_sessions(
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> LogoutResponse:
    revoked = AuthService(db, api_settings).logout_all(auth.user)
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
        "Oturum açmış kullanıcının aktif oturumlarını listeler. "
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
