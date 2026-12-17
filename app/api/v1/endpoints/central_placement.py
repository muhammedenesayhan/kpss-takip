"""API v1 kamuya açık ÖSYM KPSS-2026/2 Merkezi Yerleştirme uç noktaları (/api/v1/central-placement/*)."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Query, status

from app.schemas.central_placement import (
    CentralInstitutionListResponse,
    CentralPlacementOverviewResponse,
    CentralPositionListResponse,
    CentralQualificationListResponse,
)
from app.services.central_placement_service import CentralPlacementService

router = APIRouter(prefix="/central-placement", tags=["Central Placement"])

LevelFilter = Literal["all", "ortaogretim", "onlisans", "lisans"]
QualificationCategoryFilter = Literal[
    "education",
    "certificate",
    "driver_license",
    "language",
    "security",
    "gender_age",
    "special_condition",
]


@router.get(
    "/overview",
    response_model=CentralPlacementOverviewResponse,
    status_code=status.HTTP_200_OK,
    summary="ÖSYM Merkezi Yerleştirme Dönem Özeti ve Kılavuz Rehberi",
    description=(
        "KPSS-2026/2 tercih tarihleri, öğrenim düzeylerine göre Tablo-1/2/3 kadro ve kontenjan "
        "istatistikleri, gerekli belgeler listesi ve başvuru kılavuzu özetini döndürür."
    ),
)
def get_central_placement_overview() -> CentralPlacementOverviewResponse:
    return CentralPlacementService().get_overview()


@router.get(
    "/institutions",
    response_model=CentralInstitutionListResponse,
    status_code=status.HTTP_200_OK,
    summary="Merkezi Yerleştirme Kurum Listesi",
    description=(
        "KPSS-2026/2 kadrolarını kurum bazında gruplar, doğrulanmış kurum logosu ve kategorisiyle "
        "toplam kontenjana göre sıralayarak sayfalanmış biçimde döndürür."
    ),
)
def list_central_placement_institutions(
    level: LevelFilter | None = Query(default=None, description="Öğrenim düzeyi (ortaogretim, onlisans, lisans)"),
    province: str | None = Query(default=None, max_length=80, description="İl filtresi"),
    code: str | None = Query(default=None, max_length=10, description="4 haneli ÖSYM nitelik kodu"),
    general_only: bool = Query(default=False, description="true ise yalnızca 2001/3001/4001 düz kadrolar"),
    no_special: bool = Query(default=False, description="true ise 6xxx/7xxx/1xxx özel koşulsuz kadrolar"),
    q: str | None = Query(default=None, max_length=200, description="Kurum, kadro, il veya nitelik araması"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> CentralInstitutionListResponse:
    return CentralPlacementService().list_institutions(
        level=level,
        province=province,
        code=code,
        general_only=general_only,
        no_special=no_special,
        q=q,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/positions",
    response_model=CentralPositionListResponse,
    status_code=status.HTTP_200_OK,
    summary="Merkezi Yerleştirme Kadro ve Pozisyonları (Çözümlenmiş Nitelik Kodlarıyla)",
    description=(
        "Tablo-1, Tablo-2 ve Tablo-3 içindeki 9 haneli ÖSYM kadrolarını çözümlenmiş nitelik kodları, "
        "gerekli belgeler ve kurum logosu ile döndürür."
    ),
)
def list_central_placement_positions(
    level: LevelFilter | None = Query(default=None, description="Öğrenim düzeyi (ortaogretim, onlisans, lisans)"),
    institution: str | None = Query(default=None, max_length=200, description="Kurum adında kısmi arama"),
    province: str | None = Query(default=None, max_length=80, description="İl filtresi"),
    code: str | None = Query(default=None, max_length=10, description="4 haneli ÖSYM nitelik kodu"),
    general_only: bool = Query(default=False, description="true ise yalnızca 2001/3001/4001 düz kadrolar"),
    no_special: bool = Query(default=False, description="true ise 6xxx/7xxx/1xxx özel koşulsuz kadrolar"),
    q: str | None = Query(default=None, max_length=200, description="ÖSYM kodu, kurum, ünvan, il veya nitelik araması"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> CentralPositionListResponse:
    return CentralPlacementService().list_positions(
        level=level,
        institution=institution,
        province=province,
        code=code,
        general_only=general_only,
        no_special=no_special,
        q=q,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/qualifications",
    response_model=CentralQualificationListResponse,
    status_code=status.HTTP_200_OK,
    summary="ÖSYM Nitelik Kodları Sözlüğü (2xxx / 3xxx / 4xxx / 6xxx / 7xxx)",
    description=(
        "Tüm KPSS-2026/2 nitelik kodlarını, kılavuzdaki genişletilmiş özel şart metinlerini ve "
        "ilgili mezuniyet programlarını arayarak sayfalanmış biçimde döndürür."
    ),
)
def list_central_placement_qualifications(
    level: LevelFilter | None = Query(default=None, description="Öğrenim düzeyi (ortaogretim, onlisans, lisans)"),
    category: QualificationCategoryFilter | None = Query(default=None, description="Nitelik kategorisi"),
    q: str | None = Query(default=None, max_length=200, description="Kod, açıklama veya bölüm adı araması"),
    only_used: bool = Query(default=False, description="true ise yalnızca KPSS-2026/2 kadrolarında kullanılan kodlar"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
) -> CentralQualificationListResponse:
    return CentralPlacementService().list_qualifications(
        level=level,
        category=category,
        q=q,
        only_used=only_used,
        page=page,
        page_size=page_size,
    )
