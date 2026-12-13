"""Kimlik doğrulama (kayıt, JWT giriş, refresh rotation, oturumlar ve çıkış) Pydantic v2 şemaları."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import normalize_email, validate_password_strength
from app.schemas.user import (
    KpssScoreType,
    UserPublicResponse,
    _normalize_optional_city,
    _normalize_optional_kpss_type,
)


class RegisterRequest(BaseModel):
    """POST /api/v1/auth/register kullanıcı kayıt şeması.

    Mass-assignment koruması: role, is_active, is_verified gibi fazladan alanlar
    extra="forbid" ile reddedilir; rol sunucu tarafından daima 'user' atanır.
    """

    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(..., max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=150)
    kpss_score_type: KpssScoreType | None = Field(default=None)
    kpss_score: float | None = Field(default=None, ge=0.0, le=100.0)
    preferred_city: str | None = Field(default=None, max_length=80)

    @field_validator("email", mode="before")
    @classmethod
    def _clean_email(cls, v: object) -> object:
        if isinstance(v, str):
            return normalize_email(v)
        return v

    @field_validator("full_name", mode="before")
    @classmethod
    def _clean_full_name(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip()
        return v

    @field_validator("password")
    @classmethod
    def _check_password_strength(cls, v: str) -> str:
        return validate_password_strength(v)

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


class RegisterResponse(BaseModel):
    """POST /api/v1/auth/register yanıtı (201 Created)."""

    message: str = "Kullanıcı kaydı başarıyla oluşturuldu."
    user: UserPublicResponse


class LoginRequest(BaseModel):
    """POST /api/v1/auth/login giriş şeması."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(..., max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def _clean_email(cls, v: object) -> object:
        if isinstance(v, str):
            return normalize_email(v)
        return v


class LoginResponse(BaseModel):
    """POST /api/v1/auth/login ve POST /api/v1/auth/refresh JWT çift yanıtı."""

    token_type: Literal["Bearer"] = "Bearer"
    access_token: str = Field(..., description="Kısa ömürlü imzalı JWT access token")
    refresh_token: str = Field(..., description="Döndürülebilir (rotation) imzalı JWT refresh token")
    access_token_expires_in: int = Field(..., ge=1, description="Access token geçerlilik süresi (saniye)")
    access_expires_at: datetime
    refresh_expires_at: datetime
    user: UserPublicResponse


class RefreshTokenRequest(BaseModel):
    """POST /api/v1/auth/refresh istek şeması."""

    model_config = ConfigDict(extra="forbid")

    refresh_token: str = Field(..., min_length=20, max_length=2048)


class LogoutResponse(BaseModel):
    """POST /api/v1/auth/logout ve /logout-all yanıtı."""

    message: str
    revoked_sessions: int = Field(..., ge=0)


class SessionItemResponse(BaseModel):
    """Aktif kullanıcı oturumu özet şeması (token_hash veya ham token ASLA içermez)."""

    id: uuid.UUID
    created_at: datetime
    last_used_at: datetime | None = None
    expires_at: datetime
    user_agent: str | None = None
    ip_address: str | None = None
    is_current: bool


class SessionListResponse(BaseModel):
    """GET /api/v1/auth/sessions yanıtı."""

    sessions: list[SessionItemResponse]
    total: int = Field(..., ge=0)


class PasswordResetRequest(BaseModel):
    """POST /api/v1/auth/password-reset/request şeması."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(..., max_length=255)

    @field_validator("email", mode="before")
    @classmethod
    def _clean_email(cls, v: object) -> object:
        if isinstance(v, str):
            return normalize_email(v)
        return v


class PasswordResetConfirmRequest(BaseModel):
    """POST /api/v1/auth/password-reset/confirm şeması."""

    model_config = ConfigDict(extra="forbid")

    token: str = Field(..., min_length=6, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("token", mode="before")
    @classmethod
    def _clean_token(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip()
        return v

    @field_validator("new_password")
    @classmethod
    def _check_new_password_strength(cls, v: str) -> str:
        return validate_password_strength(v)


class EmailVerificationConfirmRequest(BaseModel):
    """POST /api/v1/auth/email-verification/confirm şeması."""

    model_config = ConfigDict(extra="forbid")

    token: str = Field(..., min_length=6, max_length=128)

    @field_validator("token", mode="before")
    @classmethod
    def _clean_token(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip()
        return v


class AuthActionResponse(BaseModel):
    """Şifre sıfırlama ve e-posta doğrulama yanıt şeması (ham token ASLA içermez)."""

    message: str
    already_verified: bool | None = None
    revoked_sessions: int | None = Field(default=None, ge=0)
