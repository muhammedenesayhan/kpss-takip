"""API v1 yönetici (RBAC admin) uç noktaları (/api/v1/admin/*)."""
from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import AuthenticatedContext, require_admin
from app.core.config import ApiSettings, get_api_settings
from app.core.database import get_db
from app.core.rate_limit import resolve_client_ip
from app.schemas.admin import (
    AdminRoleUpdateRequest,
    AdminStatusUpdateRequest,
    AdminStatusUpdateResponse,
    AdminUserListResponse,
)
from app.schemas.report import (
    AdminReportItemResponse,
    AdminReportListResponse,
    AdminReportUpdateRequest,
    ReportReason,
    ReportStatus,
)
from app.schemas.user import UserPublicResponse
from app.services.admin_service import AdminService
from app.services.report_service import ReportService

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get(
    "/users",
    response_model=AdminUserListResponse,
    status_code=status.HTTP_200_OK,
    summary="Kullanıcıları Listele (Admin)",
    description="Sayfalanmış kullanıcı listesini döndürür (password_hash asla yer almaz).",
)
def admin_list_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    role: Literal["user", "admin"] | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    _: AuthenticatedContext = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminUserListResponse:
    result = AdminService(db).list_users(
        page=page,
        page_size=page_size,
        role=role,
        is_active=is_active,
    )
    return AdminUserListResponse(
        items=[UserPublicResponse.model_validate(u) for u in result["items"]],
        total=result["total"],
        page=result["page"],
        page_size=result["page_size"],
        total_pages=result["total_pages"],
    )


@router.get(
    "/users/{user_id}",
    response_model=UserPublicResponse,
    status_code=status.HTTP_200_OK,
    summary="Tekil Kullanıcı Detayı (Admin)",
    description="Yalnızca admin rolüne açıktır (normal kullanıcı 403 alır; password_hash dönmez).",
)
def admin_get_user(
    user_id: uuid.UUID,
    _: AuthenticatedContext = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserPublicResponse:
    target = AdminService(db).get_user_by_id(user_id)
    return UserPublicResponse.model_validate(target)


@router.patch(
    "/users/{user_id}/role",
    response_model=UserPublicResponse,
    status_code=status.HTTP_200_OK,
    summary="Kullanıcı Rolünü Güncelle (Admin)",
    description="Kullanıcı rolünü 'user' veya 'admin' yapar. Yönetici kendi rolünü düşüremez (400).",
)
def admin_update_user_role(
    user_id: uuid.UUID,
    payload: AdminRoleUpdateRequest,
    request: Request,
    auth: AuthenticatedContext = Depends(require_admin),
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> UserPublicResponse:
    client_ip = resolve_client_ip(request, api_settings.trusted_proxies)
    updated = AdminService(db).update_user_role(
        actor=auth.user,
        target_user_id=user_id,
        new_role=payload.role,
        ip_address=client_ip,
    )
    return UserPublicResponse.model_validate(updated)


@router.patch(
    "/users/{user_id}/status",
    response_model=AdminStatusUpdateResponse,
    status_code=status.HTTP_200_OK,
    summary="Kullanıcı Hesap Durumunu Güncelle (Admin)",
    description=(
        "Kullanıcıyı aktif/pasif yapar. Pasife alınan kullanıcının tüm aktif oturum ve "
        "refresh token'ları anında iptal edilir. Yönetici kendi hesabını pasife alamaz (400)."
    ),
)
def admin_update_user_status(
    user_id: uuid.UUID,
    payload: AdminStatusUpdateRequest,
    request: Request,
    auth: AuthenticatedContext = Depends(require_admin),
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> AdminStatusUpdateResponse:
    client_ip = resolve_client_ip(request, api_settings.trusted_proxies)
    updated, revoked = AdminService(db).update_user_status(
        actor=auth.user,
        target_user_id=user_id,
        is_active=payload.is_active,
        ip_address=client_ip,
    )
    return AdminStatusUpdateResponse(
        user=UserPublicResponse.model_validate(updated),
        revoked_sessions=revoked,
    )


@router.get(
    "/reports",
    response_model=AdminReportListResponse,
    status_code=status.HTTP_200_OK,
    summary="Hatalı İlan Bildirimlerini Listele (Admin)",
    description=(
        "Sayfalanmış hatalı ilan bildirimlerini ilan başlığı ve kurum bilgisiyle döndürür "
        "(ip_hash veya ham IP adresi asla döndürülmez)."
    ),
)
def admin_list_reports(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    report_status: ReportStatus | None = Query(default=None, alias="status"),
    reason: ReportReason | None = Query(default=None),
    _: AuthenticatedContext = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminReportListResponse:
    return ReportService(db).list_reports(
        page=page,
        limit=limit,
        status=report_status,
        reason=reason,
    )


@router.patch(
    "/reports/{report_id}",
    response_model=AdminReportItemResponse,
    status_code=status.HTTP_200_OK,
    summary="Hatalı İlan Bildirimi Durumunu Güncelle (Admin)",
    description=(
        "Bildirim durumunu 'reviewed', 'resolved' veya 'dismissed' olarak günceller, "
        "reviewed_at zaman damgasını işler ve denetim kaydı oluşturur."
    ),
)
def admin_update_report_status(
    report_id: uuid.UUID,
    payload: AdminReportUpdateRequest,
    auth: AuthenticatedContext = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminReportItemResponse:
    return ReportService(db).update_report_status(
        actor=auth.user,
        report_id=report_id,
        new_status=payload.status,
    )
