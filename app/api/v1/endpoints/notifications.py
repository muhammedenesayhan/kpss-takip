"""API v1 uygulama içi bildirim geçmişi uç noktası (/api/v1/notifications)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import AuthenticatedContext, get_current_auth
from app.core.database import get_db
from app.schemas.notification import NotificationListResponse
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get(
    "",
    response_model=NotificationListResponse,
    status_code=status.HTTP_200_OK,
    summary="Bildirim Geçmişimi Listele",
    description=(
        "Yalnızca oturum açmış kullanıcıya ait push teslimat geçmişini sayfalanmış "
        "olarak döndürür (fcm_token ve dahili hata detaylarını içermez)."
    ),
)
def list_my_notifications(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=50),
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> NotificationListResponse:
    return NotificationService(db).list_notifications(
        user_id=auth.user.id,
        page=page,
        limit=limit,
    )
