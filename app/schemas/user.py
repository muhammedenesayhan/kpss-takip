"""Kullanıcı profili ve parola güncelleme Pydantic v2 şemaları.

GÜVENLİK:
- Tüm girdi şemalarında extra="forbid" ile mass-assignment saldırıları engellenir.
- Çıktı şemalarında password_hash asla yer almaz.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import validate_password_strength

KpssScoreType = Literal["P94", "P93", "P3", "NONE"]


def _normalize_optional_city(val: str | None) -> str | None:
    if val is None:
        return None
    cleaned = val.strip()
    return cleaned or None


def _normalize_optional_kpss_type(val: str | None) -> str | None:
    if val is None:
        return None
    cleaned = val.strip().upper()
    return cleaned or None


class UserPublicResponse(BaseModel):
    """Dışarıya dönülen güvenli kullanıcı profili (password_hash içermez)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str
    kpss_score_type: str | None = None
    kpss_score: float | None = None
    preferred_city: str | None = None
    is_active: bool
    is_verified: bool
    created_at: datetime
    updated_at: datetime
    last_login_at: datetime | None = None


class UserProfileUpdateRequest(BaseModel):
    """PATCH /api/v1/users/me güvenli profil güncelleme şeması.

    role, is_active, is_verified, email, password_hash gibi hassas alanlar
    extra="forbid" nedeniyle otomatik reddedilir.
    """

    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    kpss_score_type: KpssScoreType | None = Field(default=None)
    kpss_score: float | None = Field(default=None, ge=0.0, le=100.0)
    preferred_city: str | None = Field(default=None, max_length=80)

    @field_validator("full_name", mode="before")
    @classmethod
    def _clean_full_name(cls, v: object) -> object:
        if v is None:
            return None
        if isinstance(v, str):
            return v.strip()
        return v

    @field_validator("kpss_score_type", mode="before")
    @classmethod
    def _clean_kpss_type(cls, v: object) -> object:
        if isinstance(v, str):
            return _normalize_optional_kpss_type(v)
        return v

    @field_validator("preferred_city", mode="before")
    @classmethod
    def _clean_city(cls, v: object) -> object:
        if isinstance(v, str):
            return _normalize_optional_city(v)
        return v


class PasswordChangeRequest(BaseModel):
    """POST /api/v1/users/me/password parola değiştirme şeması."""

    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def _check_new_password(cls, v: str) -> str:
        return validate_password_strength(v)


class PasswordChangeResponse(BaseModel):
    """Parola değişikliği başarı yanıtı."""

    message: str
    revoked_other_sessions: int = Field(..., ge=0)


class AccountDeleteRequest(BaseModel):
    """DELETE /api/v1/users/me KVKK kalıcı hesap silme doğrulama şeması."""

    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(..., min_length=1, max_length=128)


class AccountDeleteResponse(BaseModel):
    """DELETE /api/v1/users/me kalıcı hesap silme başarı yanıtı."""

    deleted: bool = True
    message: str
