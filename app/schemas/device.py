"""Android cihaz kaydı, FCM token güncelleme ve KVKK cihaz silme Pydantic v2 şemaları.

GÜVENLİK:
- Tüm istek şemalarında extra="forbid" uygulanır.
- Hiçbir yanıt şeması ham fcm_token veya fcm_token_hash döndürmez; yalnızca
  has_fcm_token ve maskeli fcm_token_preview döner.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DeviceRegisterRequest(BaseModel):
    """POST /api/v1/devices/register istek şeması."""

    model_config = ConfigDict(extra="forbid")

    device_install_id: str = Field(..., min_length=8, max_length=128)
    fcm_token: str | None = Field(default=None, min_length=20, max_length=4096)
    platform: Literal["android"] = Field(default="android")
    app_version: str = Field(default="", max_length=40)
    os_version: str = Field(default="", max_length=40)

    @field_validator("device_install_id", mode="before")
    @classmethod
    def _clean_install_id(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip()
        return v

    @field_validator("fcm_token", mode="before")
    @classmethod
    def _clean_fcm_token(cls, v: object) -> object:
        if v is None:
            return None
        if isinstance(v, str):
            cleaned = v.strip()
            return cleaned or None
        return v

    @field_validator("platform", mode="before")
    @classmethod
    def _clean_platform(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip().lower()
        return v

    @field_validator("app_version", "os_version", mode="before")
    @classmethod
    def _clean_versions(cls, v: object) -> object:
        if v is None:
            return ""
        if isinstance(v, str):
            return v.strip()
        return v


class DeviceFcmTokenUpdateRequest(BaseModel):
    """PUT /api/v1/devices/fcm-token istek şeması."""

    model_config = ConfigDict(extra="forbid")

    device_install_id: str = Field(..., min_length=8, max_length=128)
    fcm_token: str = Field(..., min_length=20, max_length=4096)

    @field_validator("device_install_id", "fcm_token", mode="before")
    @classmethod
    def _strip_str(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip()
        return v


class DevicePublicResponse(BaseModel):
    """Ham fcm_token sızdırmayan güvenli cihaz yanıt şeması."""

    id: uuid.UUID
    device_install_id: str
    platform: str
    app_version: str
    os_version: str
    is_active: bool
    has_fcm_token: bool
    fcm_token_preview: str | None = None
    created_at: datetime
    updated_at: datetime
    last_seen_at: datetime


class DeviceListResponse(BaseModel):
    """GET /api/v1/devices yanıt şeması."""

    items: list[DevicePublicResponse]
    total: int = Field(..., ge=0)


class DeviceDeleteResponse(BaseModel):
    """DELETE /api/v1/devices/me KVKK cihaz/push silme yanıt şeması."""

    deleted_devices: int = Field(..., ge=0)
    deleted_deliveries: int = Field(..., ge=0)
    account_preserved: bool = True
    message: str
