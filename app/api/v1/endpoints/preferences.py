"""API v1 kullanıcı filtre ve bildirim tercihleri uç noktaları (/api/v1/preferences)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import AuthenticatedContext, get_current_auth
from app.core.database import get_db
from app.schemas.preference import UserPreferenceResponse, UserPreferenceUpdateRequest
from app.services.preference_service import PreferenceService

router = APIRouter(prefix="/preferences", tags=["Preferences"])


@router.get(
    "",
    response_model=UserPreferenceResponse,
    status_code=status.HTTP_200_OK,
    summary="Kullanıcı Tercihlerini Getir",
    description="Oturum açmış kullanıcının kayıtlı tercihlerini (henüz yoksa güvenli varsayılanları) döndürür.",
)
def get_my_preferences(
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> UserPreferenceResponse:
    return PreferenceService(db).get_preferences(user_id=auth.user.id)


@router.put(
    "",
    response_model=UserPreferenceResponse,
    status_code=status.HTTP_200_OK,
    summary="Kullanıcı Tercihlerini Oluştur / Güncelle",
    description=(
        "Şehirler (81 il / TÜRKİYE GENELİ), KPSS puan türleri, puan, özel şart, "
        "bildirim bayrakları, özet saati (0–23) ve IANA zaman dilimini doğrulayarak kaydeder."
    ),
)
def put_my_preferences(
    payload: UserPreferenceUpdateRequest,
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> UserPreferenceResponse:
    return PreferenceService(db).update_preferences(user_id=auth.user.id, payload=payload)
