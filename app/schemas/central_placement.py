"""ÖSYM KPSS Merkezi Yerleştirme (KPSS-2026/2) Pydantic v2 yanıt şemaları."""
from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.listing import INDEPENDENT_APP_DISCLAIMER


class CentralRequiredDocumentResponse(BaseModel):
    """Kılavuzdaki zorunlu veya kadroya bağlı belge rehber maddesi."""

    id: str
    title: str
    description: str
    mandatory: bool = True


class CentralGuideSectionResponse(BaseModel):
    """Kılavuzun özetlenmiş rehber bölümü (Genel Şartlar, Tercih Kuralları, Diğer Hususlar)."""

    id: str
    title: str
    items: list[str] = Field(default_factory=list)


class CentralLevelSummaryResponse(BaseModel):
    """Öğrenim düzeyi (Tablo-1 / Tablo-2 / Tablo-3) özet istatistikleri."""

    code: str
    label: str
    kpss_score_type: str
    table_name: str
    general_code: str
    position_count: int = Field(..., ge=0)
    total_quota: int = Field(..., ge=0)
    institution_count: int = Field(..., ge=0)


class CentralQualificationDetail(BaseModel):
    """Çözümlenmiş ÖSYM nitelik kodu açıklaması ve ilişkili mezuniyet programları."""

    code: str
    category: str
    level: str
    summary: str
    extended_detail: str = ""
    related_programs: list[str] = Field(default_factory=list)
    required_document_hint: str = ""
    position_count: int = Field(default=0, ge=0)


class CentralPlacementOverviewResponse(BaseModel):
    """GET /api/v1/central-placement/overview dönem özeti ve kılavuz rehberi."""

    schema_version: int = 1
    period_code: str
    title: str
    start_date: str
    end_date: str
    end_time: str = "23:59"
    max_preferences: int = 30
    apply_url: str
    guide_url: str
    exam_dates_summary: str = ""
    generated_at: str = ""
    total_positions: int = Field(..., ge=0)
    total_quota: int = Field(..., ge=0)
    total_institutions: int = Field(..., ge=0)
    total_qualifications: int = Field(..., ge=0)
    active_qualifications: int = Field(..., ge=0)
    levels: list[CentralLevelSummaryResponse] = Field(default_factory=list)
    required_documents: list[CentralRequiredDocumentResponse] = Field(default_factory=list)
    guide_sections: list[CentralGuideSectionResponse] = Field(default_factory=list)
    provinces: list[str] = Field(default_factory=list)
    disclaimer: str = INDEPENDENT_APP_DISCLAIMER


class CentralInstitutionSummaryResponse(BaseModel):
    """GET /api/v1/central-placement/institutions kurum bazlı özet kartı."""

    institution: str
    level: str
    levels: list[str] = Field(default_factory=list)
    position_count: int = Field(..., ge=0)
    total_quota: int = Field(..., ge=0)
    provinces: list[str] = Field(default_factory=list)
    sample_titles: list[str] = Field(default_factory=list)
    has_general_education: bool = False
    official_domain: str = ""
    logo_url: str = ""
    institution_category: str = "public"


class CentralInstitutionListResponse(BaseModel):
    """GET /api/v1/central-placement/institutions sayfalanmış yanıtı."""

    items: list[CentralInstitutionSummaryResponse]
    total: int = Field(..., ge=0)
    page: int = Field(..., ge=1)
    page_size: int = Field(..., ge=1)
    pages: int = Field(..., ge=0)
    has_next: bool
    disclaimer: str = INDEPENDENT_APP_DISCLAIMER


class CentralPositionResponse(BaseModel):
    """GET /api/v1/central-placement/positions çözümlenmiş tekil ÖSYM kadrosu."""

    osym_code: str
    sbb_record_no: str
    level: str
    kpss_score_type: str
    institution: str
    employment_type: str
    title: str
    province: str
    district: str
    unit_name: str = ""
    organization: str = ""
    service_class: str = ""
    degree: str = ""
    quota: int = Field(default=1, ge=1)
    qualification_codes: list[str] = Field(default_factory=list)
    is_general_education: bool = False
    has_special_conditions: bool = False
    qualifications: list[CentralQualificationDetail] = Field(default_factory=list)
    required_documents: list[str] = Field(default_factory=list)
    official_domain: str = ""
    logo_url: str = ""
    institution_category: str = "public"


class CentralPositionListResponse(BaseModel):
    """GET /api/v1/central-placement/positions sayfalanmış yanıtı."""

    items: list[CentralPositionResponse]
    total: int = Field(..., ge=0)
    page: int = Field(..., ge=1)
    page_size: int = Field(..., ge=1)
    pages: int = Field(..., ge=0)
    has_next: bool
    disclaimer: str = INDEPENDENT_APP_DISCLAIMER


class CentralQualificationListResponse(BaseModel):
    """GET /api/v1/central-placement/qualifications sayfalanmış nitelik sözlüğü yanıtı."""

    items: list[CentralQualificationDetail]
    total: int = Field(..., ge=0)
    page: int = Field(..., ge=1)
    page_size: int = Field(..., ge=1)
    pages: int = Field(..., ge=0)
    has_next: bool
    disclaimer: str = INDEPENDENT_APP_DISCLAIMER
