"""İlan listeleme, detay ve meta uç noktaları için Pydantic v2 şemaları."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field

INDEPENDENT_APP_DISCLAIMER = (
    "Kamu Fırsat bağımsız bir bilgilendirme uygulamasıdır; hiçbir kamu kurumuyla resmî "
    "bağlantısı veya temsil yetkisi bulunmamaktadır. İlanlar kamuya açık resmî kaynaklardan "
    "derlenmekte olup başvuru öncesinde mutlaka ilgili kurumun resmî ilanını doğrulayınız."
)

OFFICIAL_SOURCE_VERIFIED_NOTICE = (
    "Bu ilanın resmî kaynak bağlantısı doğrulanmıştır. Başvuru işlemlerinizi yalnızca "
    "ilgili kamu kurumunun resmî duyuru/başvuru sayfası üzerinden gerçekleştiriniz."
)

OFFICIAL_SOURCE_UNVERIFIED_NOTICE = (
    "Bu ilanın resmî kaynak doğrulaması tamamlanmamıştır; başvuru öncesinde ilgili kurumun "
    "resmî duyuru sayfasını bizzat kontrol ediniz."
)


class ListingSummaryResponse(BaseModel):
    """GET /api/v1/listings ve favoriler içindeki standart ilan özet şeması."""

    id: int
    uid: str
    source: str
    institution: str
    title: str
    position_summary: str
    total_count: str
    locations: str
    provinces: list[str]
    kpss_type: str
    kpss_codes: list[str]
    education_levels: list[str]
    min_score: str
    min_score_numeric: float | None = None
    kpss_required: str
    has_special_conditions: bool
    status: str
    eligibility: str
    eligibility_label: str
    verified: bool
    published_date: date | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    days_remaining: int | None = None
    official_url: str
    apply_url: str
    updated_at: datetime | None = None
    is_bookmarked: bool = False


class ListingDetailResponse(ListingSummaryResponse):
    """GET /api/v1/listings/{listing_id} tam ilan detay şeması."""

    education_req: str
    age_req: str
    special_conditions: str
    application_method: str
    discovered_via: str
    eligibility_reasons: str
    verification_note: str
    positions: list[dict[str, Any]]
    first_seen_at: datetime | None = None
    last_seen_at: datetime | None = None
    raw_text: str | None = None
    disclaimer: str = INDEPENDENT_APP_DISCLAIMER
    official_source_notice: str


class ListingListResponse(BaseModel):
    """GET /api/v1/listings sayfalanmış yanıt şeması."""

    items: list[ListingSummaryResponse]
    total: int = Field(..., ge=0)
    page: int = Field(..., ge=1)
    limit: int = Field(..., ge=1)
    pages: int = Field(..., ge=0)
    has_next: bool
    server_time_utc: datetime
    disclaimer: str = INDEPENDENT_APP_DISCLAIMER


class MetaCountsResponse(BaseModel):
    """GET /api/v1/meta sekme bazlı ilan sayaçları."""

    active: int = Field(..., ge=0)
    new: int = Field(..., ge=0)
    approaching: int = Field(..., ge=0)
    urgent: int = Field(..., ge=0)
    nokpss: int = Field(..., ge=0)
    attention: int = Field(..., ge=0)
    past: int = Field(..., ge=0)


class MetaLastScanResponse(BaseModel):
    """Son tarama özeti (dahili log veya hata izi sızdırmaz)."""

    id: int
    trigger: str
    status: str
    started_at: datetime | None = None
    finished_at: datetime | None = None
    found_count: int = Field(..., ge=0)
    new_count: int = Field(..., ge=0)
    new_eligible_count: int = Field(..., ge=0)


class MetaSourcesSummaryResponse(BaseModel):
    """Taranan resmî kaynakların genel sağlık özeti."""

    total: int = Field(..., ge=0)
    healthy: int = Field(..., ge=0)
    failing: int = Field(..., ge=0)
    other: int = Field(..., ge=0)


class MetaResponse(BaseModel):
    """GET /api/v1/meta kamuya açık uygulama meta verisi."""

    provinces: list[str]
    kpss_types: list[str]
    institutions: list[str]
    counts: MetaCountsResponse
    last_scan: MetaLastScanResponse | None = None
    sources_summary: MetaSourcesSummaryResponse
    server_time_utc: datetime
    disclaimer: str = INDEPENDENT_APP_DISCLAIMER
