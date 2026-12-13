"""API v1 kamuya açık (+ opsiyonel Bearer) ilan filtreleme ve detay uç noktaları (/api/v1/listings*)."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Path, Query, Request, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import AuthenticatedContext, get_optional_auth
from app.core.config import ApiSettings, get_api_settings
from app.core.database import get_db
from app.core.rate_limit import resolve_client_ip
from app.schemas.listing import ListingDetailResponse, ListingListResponse
from app.schemas.report import ListingReportCreateRequest, ListingReportCreateResponse
from app.services.listing_service import ListingService
from app.services.report_service import ReportService

router = APIRouter(prefix="/listings", tags=["Listings"])

TabFilter = Literal["active", "new", "approaching", "urgent", "nokpss", "attention", "past", "all"]
KpssFilter = Literal["P94", "P93", "P3", "NONE"]
SortOption = Literal["deadline_asc", "newest", "updated_desc"]


@router.get(
    "",
    response_model=ListingListResponse,
    status_code=status.HTTP_200_OK,
    summary="Kamu İlanlarını Listele ve Filtrele",
    description=(
        "Yalnızca ana ilanları (duplicate_of IS NULL) döndürür; not_job ve ineligible "
        "kayıtlarını dışlar. Giriş yapmadan erişilebilir; geçerli Bearer token gönderilirse "
        "her ilan için is_bookmarked alanı doldurulur."
    ),
)
def list_listings(
    tab: TabFilter = Query(default="active", description="İlan sekmesi"),
    city: str | None = Query(default=None, max_length=80, description="81 ilden biri (Türkçe duyarlı)"),
    include_nationwide: bool = Query(
        default=True,
        description="true ise şehir filtresinde TÜRKİYE GENELİ ilanları da dahil edilir",
    ),
    institution: str | None = Query(default=None, max_length=200, description="Kurum adında kısmi arama"),
    kpss_type: KpssFilter | None = Query(default=None, description="KPSS puan türü (P94, P93, P3, NONE)"),
    max_min_score: float | None = Query(
        default=None,
        ge=0.0,
        le=100.0,
        description="Taban puanı bu değerden küçük/eşit veya puansız ilanlar",
    ),
    include_special: bool = Query(
        default=True,
        description="false ise özel şartlı (has_special_conditions=true) ilanlar gizlenir",
    ),
    include_uncertain: bool = Query(
        default=False,
        description="true ise manuel kontrol gerektiren (uncertain) ilanlar da listelenir",
    ),
    q: str | None = Query(default=None, max_length=200, description="Başlık, kurum, pozisyon ve şehirde arama"),
    updated_since: datetime | None = Query(
        default=None,
        description="ISO-8601 UTC zaman damgası (Android Room delta senkronizasyonu için)",
    ),
    sort: SortOption = Query(default="deadline_asc", description="Sıralama ölçütü"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=50),
    auth: AuthenticatedContext | None = Depends(get_optional_auth),
    db: Session = Depends(get_db),
) -> ListingListResponse:
    return ListingService(db).list_listings(
        tab=tab,
        city=city,
        include_nationwide=include_nationwide,
        institution=institution,
        kpss_type=kpss_type,
        max_min_score=max_min_score,
        include_special=include_special,
        include_uncertain=include_uncertain,
        q=q,
        updated_since=updated_since,
        sort=sort,
        page=page,
        limit=limit,
        user_id=auth.user.id if auth is not None else None,
    )


@router.get(
    "/{listing_id}",
    response_model=ListingDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Kamu İlanı Detayı",
    description=(
        "Seçilen ilanın tüm 18 alanını, alt kadrolarını (positions[]) ve resmî kaynak "
        "doğrulama bilgisini döndürür. Mobil veri tasarrufu için raw_text varsayılan kapalıdır."
    ),
)
def get_listing_detail(
    listing_id: int = Path(..., ge=1),
    include_raw_text: bool = Query(
        default=False,
        description="true verilirse ham ilan metni (raw_text) yanıta eklenir",
    ),
    auth: AuthenticatedContext | None = Depends(get_optional_auth),
    db: Session = Depends(get_db),
) -> ListingDetailResponse:
    return ListingService(db).get_listing_detail(
        listing_id,
        include_raw_text=include_raw_text,
        user_id=auth.user.id if auth is not None else None,
    )


@router.post(
    "/{listing_id}/report",
    response_model=ListingReportCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Hatalı veya Güncel Olmayan İlan Bildir",
    description=(
        "Kırık bağlantı, hatalı son başvuru tarihi, hatalı KPSS bilgisi veya iptal edilen "
        "ilanları bildirmek için kullanılır. Giriş yapmadan erişilebilir (opsiyonel Bearer). "
        "Sıkı hız sınırı uygulanır ve istemci IP adresi yalnızca SHA-256 özetiyle saklanır."
    ),
)
def report_listing(
    payload: ListingReportCreateRequest,
    request: Request,
    listing_id: int = Path(..., ge=1),
    auth: AuthenticatedContext | None = Depends(get_optional_auth),
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> ListingReportCreateResponse:
    client_ip = resolve_client_ip(request, api_settings.trusted_proxies)
    return ReportService(db).create_report(
        listing_id=listing_id,
        reason=payload.reason,
        note=payload.note,
        client_ip=client_ip,
        user_id=auth.user.id if auth is not None else None,
    )
