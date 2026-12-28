"""Kurum bazlı gruplama ve kurum detay (pozisyonlar + iller) Pydantic v2 şemaları."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.listing import INDEPENDENT_APP_DISCLAIMER, ListingSummaryResponse


class InstitutionSummaryResponse(BaseModel):
    """GET /api/v1/institutions içindeki tekil kurum kartı özeti."""

    institution: str
    listing_count: int = Field(..., ge=0)
    upcoming_only: bool = Field(default=False, exclude=True)
    position_count: int = Field(..., ge=0)
    total_quota_summary: str = ""
    provinces: list[str] = Field(default_factory=list)
    province_count: int = Field(..., ge=0)
    is_nationwide: bool = False
    kpss_codes: list[str] = Field(default_factory=list)
    min_score_numeric: float | None = None
    earliest_end_date: datetime | None = None
    days_remaining: int | None = None
    has_special_conditions: bool = False
    sample_positions: list[str] = Field(default_factory=list)
    verified_all: bool = False
    official_domain: str = ""
    logo_url: str = ""
    institution_category: str = "public"


class InstitutionListResponse(BaseModel):
    """GET /api/v1/institutions sayfalanmış kurum listesi yanıtı."""

    items: list[InstitutionSummaryResponse]
    total: int = Field(..., ge=0)
    page: int = Field(..., ge=1)
    limit: int = Field(..., ge=1)
    pages: int = Field(..., ge=0)
    has_next: bool
    server_time_utc: datetime
    disclaimer: str = INDEPENDENT_APP_DISCLAIMER


class InstitutionPositionItem(BaseModel):
    """Kurum detay ekranında ayrı listelenen her bir pozisyon / kadro satırı."""

    listing_id: int
    position_title: str
    listing_title: str
    quota: str = ""
    kpss_type: str = ""
    kpss_codes: list[str] = Field(default_factory=list)
    min_score: str = ""
    min_score_numeric: float | None = None
    provinces: list[str] = Field(default_factory=list)
    locations: str = ""
    has_special_conditions: bool = False
    status: str = ""
    end_date: datetime | None = None
    days_remaining: int | None = None
    verified: bool = False
    official_url: str = ""
    is_bookmarked: bool = False


class InstitutionProvinceItem(BaseModel):
    """Kurum detay ekranında ayrı listelenen il kapsamı ve kadro sayısı."""

    province: str
    listing_count: int = Field(..., ge=0)
    position_count: int = Field(..., ge=0)
    is_nationwide: bool = False


class InstitutionDetailResponse(BaseModel):
    """GET /api/v1/institutions/detail kurum özet + ayrı pozisyonlar + ayrı iller yanıtı."""

    summary: InstitutionSummaryResponse
    positions: list[InstitutionPositionItem]
    provinces: list[InstitutionProvinceItem]
    listings: list[ListingSummaryResponse]
    server_time_utc: datetime
    disclaimer: str = INDEPENDENT_APP_DISCLAIMER
