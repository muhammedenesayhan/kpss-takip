"""Hatalı ilan bildirimi (listing reports) ve admin moderasyon Pydantic v2 şemaları.

GÜVENLİK / KVKK: İstemci IP adresi veya SHA-256 özeti (ip_hash) hiçbir API yanıt şemasında
yer almaz.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ReportReason = Literal[
    "broken_link",
    "wrong_deadline",
    "wrong_kpss",
    "cancelled",
    "other",
]
ReportStatus = Literal["open", "reviewed", "resolved", "dismissed"]
AdminUpdatableReportStatus = Literal["reviewed", "resolved", "dismissed"]


class ListingReportCreateRequest(BaseModel):
    """POST /api/v1/listings/{listing_id}/report istek gövdesi."""

    model_config = ConfigDict(extra="forbid")

    reason: ReportReason = Field(..., description="Bildirim nedeni")
    note: str = Field(
        default="",
        max_length=500,
        description="İsteğe bağlı ek açıklama (en fazla 500 karakter)",
    )

    @field_validator("note", mode="before")
    @classmethod
    def _normalize_note(cls, value: Any) -> Any:
        if value is None:
            return ""
        if isinstance(value, str):
            return value.replace("\x00", "").strip()
        return value


class ListingReportCreateResponse(BaseModel):
    """POST /api/v1/listings/{listing_id}/report 201 Created yanıtı (ip_hash/IP içermez)."""

    id: uuid.UUID
    listing_id: int
    reason: ReportReason
    status: ReportStatus
    created_at: datetime
    message: str


class AdminReportItemResponse(BaseModel):
    """Admin bildirim listesi ve güncelleme yanıt öğesi (ip_hash/IP içermez)."""

    id: uuid.UUID
    listing_id: int
    listing_title: str
    listing_institution: str
    user_id: uuid.UUID | None = None
    reason: ReportReason
    note: str
    status: ReportStatus
    created_at: datetime
    reviewed_at: datetime | None = None


class AdminReportListResponse(BaseModel):
    """GET /api/v1/admin/reports sayfalanmış yanıt şeması."""

    items: list[AdminReportItemResponse]
    total: int = Field(..., ge=0)
    page: int = Field(..., ge=1)
    limit: int = Field(..., ge=1)
    pages: int = Field(..., ge=0)
    has_next: bool


class AdminReportUpdateRequest(BaseModel):
    """PATCH /api/v1/admin/reports/{report_id} durum güncelleme isteği."""

    model_config = ConfigDict(extra="forbid")

    status: AdminUpdatableReportStatus = Field(
        ...,
        description="Yeni inceleme durumu: reviewed, resolved veya dismissed",
    )
