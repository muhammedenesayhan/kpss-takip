"""API v1 yönetici (RBAC admin) uç noktaları (/api/v1/admin/*)."""
from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import AuthenticatedContext, require_admin
from app.core.database import get_db
from app.schemas.admin import (
    AdminRoleUpdateRequest,
    AdminStatusUpdateRequest,
    AdminStatusUpdateResponse,
    AdminUserListResponse,
)
from app.schemas.user import UserPublicResponse
from app.services.admin_service import AdminService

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
    auth: AuthenticatedContext = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserPublicResponse:
    updated = AdminService(db).update_user_role(
        actor=auth.user,
        target_user_id=user_id,
        new_role=payload.role,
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
    auth: AuthenticatedContext = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminStatusUpdateResponse:
    updated, revoked = AdminService(db).update_user_status(
        actor=auth.user,
        target_user_id=user_id,
        is_active=payload.is_active,
    )
    return AdminStatusUpdateResponse(
        user=UserPublicResponse.model_validate(updated),
        revoked_sessions=revoked,
    )
