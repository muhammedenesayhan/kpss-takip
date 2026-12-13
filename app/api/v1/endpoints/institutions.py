"""API v1 kurum bazlı gruplama ve kurum detay uç noktaları (/api/v1/institutions*)."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import AuthenticatedContext, get_optional_auth
from app.api.v1.endpoints.listings import KpssFilter, TabFilter
from app.core.database import get_db
from app.schemas.institution import InstitutionDetailResponse, InstitutionListResponse
from app.services.institution_service import InstitutionService

router = APIRouter(prefix="/institutions", tags=["Institutions"])

InstitutionSortOption = Literal["deadline_asc", "listing_count_desc", "name_asc"]


@router.get(
    "",
    response_model=InstitutionListResponse,
    status_code=status.HTTP_200_OK,
    summary="Kamu Kurumlarını Gruplanmış Olarak Listele",
    description=(
        "Ana ilanları (duplicate_of IS NULL) kurum bazında gruplar; her kurum için aktif "
        "ilan sayısı, pozisyon sayısı, il kapsamı ve en yakın son başvuru özetini döndürür."
    ),
)
def list_institutions(
    tab: TabFilter = Query(default="active", description="İlan sekmesi"),
    city: str | None = Query(default=None, max_length=80, description="81 ilden biri (Türkçe duyarlı)"),
    include_nationwide: bool = Query(
        default=True,
        description="true ise şehir filtresinde TÜRKİYE GENELİ ilanları da dahil edilir",
    ),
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
        description="true ise manuel kontrol gerektiren (uncertain) ilanlar da dahil edilir",
    ),
    q: str | None = Query(default=None, max_length=200, description="Kurum adı, pozisyon veya şehirde arama"),
    sort: InstitutionSortOption = Query(default="deadline_asc", description="Kurum sıralama ölçütü"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
) -> InstitutionListResponse:
    return InstitutionService(db).list_institutions(
        tab=tab,
        city=city,
        include_nationwide=include_nationwide,
        kpss_type=kpss_type,
        max_min_score=max_min_score,
        include_special=include_special,
        include_uncertain=include_uncertain,
        q=q,
        sort=sort,
        page=page,
        limit=limit,
    )


@router.get(
    "/detail",
    response_model=InstitutionDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Kurum Detayı (Ayrı Pozisyonlar ve Ayrı İller)",
    description=(
        "Seçilen kurumun özet bilgilerini, ayrı pozisyon/kadro listesini (positions[]) ve "
        "alım yapılan iller listesini (provinces[]) döndürür. Geçerli Bearer token gönderilirse "
        "is_bookmarked alanı doldurulur."
    ),
)
def get_institution_detail(
    name: str = Query(..., min_length=1, max_length=250, description="Kurum adı"),
    tab: TabFilter = Query(default="active", description="İlan sekmesi"),
    city: str | None = Query(default=None, max_length=80, description="İsteğe bağlı il filtresi"),
    include_nationwide: bool = Query(
        default=True,
        description="true ise şehir filtresinde TÜRKİYE GENELİ ilanları da dahil edilir",
    ),
    kpss_type: KpssFilter | None = Query(default=None, description="KPSS puan türü (P94, P93, P3, NONE)"),
    max_min_score: float | None = Query(
        default=None,
        ge=0.0,
        le=100.0,
        description="Taban puanı üst sınırı",
    ),
    include_special: bool = Query(default=True),
    include_uncertain: bool = Query(default=False),
    auth: AuthenticatedContext | None = Depends(get_optional_auth),
    db: Session = Depends(get_db),
) -> InstitutionDetailResponse:
    return InstitutionService(db).get_institution_detail(
        name=name,
        tab=tab,
        city=city,
        include_nationwide=include_nationwide,
        kpss_type=kpss_type,
        max_min_score=max_min_score,
        include_special=include_special,
        include_uncertain=include_uncertain,
        user_id=auth.user.id if auth is not None else None,
    )
