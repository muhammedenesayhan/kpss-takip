"""Yönetici (RBAC admin) uç noktaları için Pydantic v2 şemaları."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.user import UserPublicResponse


class AdminRoleUpdateRequest(BaseModel):
    """PATCH /api/v1/admin/users/{user_id}/role şeması."""

    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "admin"]


class AdminStatusUpdateRequest(BaseModel):
    """PATCH /api/v1/admin/users/{user_id}/status şeması."""

    model_config = ConfigDict(extra="forbid")

    is_active: bool


class AdminUserListResponse(BaseModel):
    """GET /api/v1/admin/users sayfalanmış kullanıcı listesi yanıtı (password_hash hariç)."""

    items: list[UserPublicResponse]
    total: int = Field(..., ge=0)
    page: int = Field(..., ge=1)
    page_size: int = Field(..., ge=1)
    total_pages: int = Field(..., ge=0)


class AdminStatusUpdateResponse(BaseModel):
    """PATCH /api/v1/admin/users/{user_id}/status yanıtı."""

    user: UserPublicResponse
    revoked_sessions: int = Field(..., ge=0)
