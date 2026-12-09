"""Sağlık kontrolü (health check) Pydantic v2 şemaları.

GÜVENLİK: Bu şemalar asla veritabanı URL'si, parola, host, port veya gizli
ortam değişkeni içermez.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """GET /health yanıt şeması."""

    status: Literal["ok", "degraded"] = "ok"
    service: str = Field(..., examples=["kamu-firsat-api"])
    version: str = Field(..., examples=["2.0.0-alpha.3"])
    environment: str = Field(..., examples=["development"])
    timestamp_utc: datetime


class ApiV1HealthResponse(BaseModel):
    """GET /api/v1/health yanıt şeması."""

    status: Literal["ok", "degraded"] = "ok"
    api_version: str = Field(default="v1", examples=["v1"])
    service: str = Field(..., examples=["kamu-firsat-api"])
    app_version: str = Field(..., examples=["2.0.0-alpha.3"])
    timestamp_utc: datetime


class DatabaseStatusDetail(BaseModel):
    """Veritabanı sağlık ayrıntısı (parola/URL/host içermez)."""

    connected: bool
    engine: str = Field(..., description="Veritabanı motor türü (postgresql / sqlite)")
    latency_ms: float = Field(..., ge=0.0, description="SELECT 1 yanıt süresi (ms)")
    error: str | None = Field(
        default=None,
        description="Bağlantı başarısızsa yalnızca güvenli, genel hata mesajı",
    )


class DatabaseHealthResponse(BaseModel):
    """GET /api/v1/health/database yanıt şeması."""

    status: Literal["ok", "degraded"]
    api_version: str = Field(default="v1")
    database: DatabaseStatusDetail
    timestamp_utc: datetime
