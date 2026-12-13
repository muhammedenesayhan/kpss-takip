"""API v1 kullanıcı profili ve parola uç noktaları (/api/v1/users/*)."""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import AuthenticatedContext, get_current_auth
from app.core.config import ApiSettings, get_api_settings
from app.core.database import get_db
from app.core.rate_limit import resolve_client_ip
from app.schemas.user import (
    AccountDeleteRequest,
    AccountDeleteResponse,
    PasswordChangeRequest,
    PasswordChangeResponse,
    UserProfileUpdateRequest,
    UserPublicResponse,
)
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "/me",
    response_model=UserPublicResponse,
    status_code=status.HTTP_200_OK,
    summary="Oturum Açmış Kullanıcı Profili",
    description="Aktif oturuma sahip kullanıcının kendi profilini döndürür (password_hash içermez).",
)
def get_my_profile(
    auth: AuthenticatedContext = Depends(get_current_auth),
) -> UserPublicResponse:
    return UserPublicResponse.model_validate(auth.user)


@router.patch(
    "/me",
    response_model=UserPublicResponse,
    status_code=status.HTTP_200_OK,
    summary="Kullanıcı Profilini Güncelle",
    description=(
        "Yalnızca güvenli profil alanlarını (full_name, kpss_score_type, kpss_score, "
        "preferred_city) günceller. Hassas alanlar reddedilir."
    ),
)
def update_my_profile(
    payload: UserProfileUpdateRequest,
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> UserPublicResponse:
    updated = UserService(db).update_profile(auth.user, payload)
    return UserPublicResponse.model_validate(updated)


@router.post(
    "/me/password",
    response_model=PasswordChangeResponse,
    status_code=status.HTTP_200_OK,
    summary="Parola Değiştir",
    description=(
        "Mevcut parolayı doğrular, yeni parolayı Argon2id ile günceller ve "
        "mevcut cihaz dışındaki tüm aktif oturumları sonlandırır."
    ),
)
def change_my_password(
    payload: PasswordChangeRequest,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> PasswordChangeResponse:
    client_ip = resolve_client_ip(request, api_settings.trusted_proxies)
    revoked_other = UserService(db).change_password(
        auth.user,
        auth.session,
        payload,
        ip_address=client_ip,
    )
    return PasswordChangeResponse(
        message="Parola başarıyla güncellendi ve diğer aktif oturumlar sonlandırıldı.",
        revoked_other_sessions=revoked_other,
    )


@router.delete(
    "/me",
    response_model=AccountDeleteResponse,
    status_code=status.HTTP_200_OK,
    summary="KVKK Kalıcı Hesap Silme",
    description=(
        "Mevcut parolayı Argon2id ile doğrulayarak kullanıcı hesabını ve ilişkili tüm "
        "verileri (oturumlar, favoriler, tercihler, cihazlar, push bildirim geçmişi) "
        "kalıcı olarak siler. Önce kişisel veri içermeyen account_deleted denetim kaydı yazılır."
    ),
)
def delete_my_account(
    request: Request,
    payload: AccountDeleteRequest = Body(...),
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> AccountDeleteResponse:
    client_ip = resolve_client_ip(request, api_settings.trusted_proxies)
    UserService(db).delete_account(
        auth.user,
        payload,
        ip_address=client_ip,
    )
    return AccountDeleteResponse(
        deleted=True,
        message="Hesabınız ve ilişkili tüm kişisel verileriniz kalıcı olarak silindi.",
    )
