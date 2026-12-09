"""Kullanıcı favori (bookmarks) uç noktaları için Pydantic v2 şemaları."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.listing import ListingSummaryResponse


class BookmarkCreateRequest(BaseModel):
    """POST /api/v1/bookmarks/{listing_id} opsiyonel not gövdesi."""

    model_config = ConfigDict(extra="forbid")

    note: str = Field(default="", max_length=500)

    @field_validator("note", mode="before")
    @classmethod
    def _clean_note(cls, v: object) -> object:
        if v is None:
            return ""
        if isinstance(v, str):
            return v.strip()
        return v


class BookmarkUpdateRequest(BaseModel):
    """PATCH /api/v1/bookmarks/{listing_id} favori notu güncelleme gövdesi."""

    model_config = ConfigDict(extra="forbid")

    note: str = Field(..., max_length=500)

    @field_validator("note", mode="before")
    @classmethod
    def _clean_note(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip()
        return v


class BookmarkItemResponse(BaseModel):
    """Tekil kullanıcı favorisi yanıtı (ilan özeti + kişisel not)."""

    id: uuid.UUID
    listing_id: int
    note: str
    created_at: datetime
    listing: ListingSummaryResponse


class BookmarkListResponse(BaseModel):
    """GET /api/v1/bookmarks sayfalanmış kullanıcı favorileri yanıtı."""

    items: list[BookmarkItemResponse]
    total: int = Field(..., ge=0)
    page: int = Field(..., ge=1)
    limit: int = Field(..., ge=1)
    pages: int = Field(..., ge=0)
    has_next: bool


class BookmarkDeleteResponse(BaseModel):
    """DELETE /api/v1/bookmarks/{listing_id} yanıtı."""

    message: str = "İlan favorilerden kaldırıldı."
    listing_id: int
