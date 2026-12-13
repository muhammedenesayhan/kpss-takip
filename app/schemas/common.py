"""Ortak API Pydantic v2 şemaları (kök durum ve standart hata yanıtları)."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ApiEndpointsSummary(BaseModel):
    """Kök endpoint'te sunulan temel API yolları."""

    health: str = Field(..., examples=["/health"])
    api_health: str = Field(..., examples=["/api/v1/health"])
    database_health: str = Field(..., examples=["/api/v1/health/database"])
    docs: str | None = Field(default=None, examples=["/docs"])
    redoc: str | None = Field(default=None, examples=["/redoc"])


class ApiRootResponse(BaseModel):
    """GET / JSON yanıt şeması."""

    service: str = Field(..., description="Uygulama / servis adı")
    status: str = Field(default="running", description="Servis çalışma durumu")
    version: str = Field(..., description="Backend uygulama sürümü")
    api_version: str = Field(default="v1", description="Aktif mobil API sürümü")
    api_prefix: str = Field(default="/api/v1", description="Aktif API temel yolu")
    environment: str = Field(..., description="Çalışma ortamı (development/test/production)")
    endpoints: ApiEndpointsSummary


class ErrorDetail(BaseModel):
    """Standartlaştırılmış güvenli hata gövdesi."""

    code: str
    message: str
    request_id: str
    details: Any = None


class ErrorResponse(BaseModel):
    """Merkezi hata yakalayıcı JSON yanıtı."""

    error: ErrorDetail
    detail: str
