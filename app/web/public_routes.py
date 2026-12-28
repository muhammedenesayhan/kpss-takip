"""Halka açık, girişsiz, SEO uyumlu Kamu Fırsat SSR Web Sitesi ve PWA rotaları.

OpenAPI (/openapi.json) şemasına dahil edilmez (include_in_schema=False).
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.core.config import get_api_settings
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.schemas.listing import INDEPENDENT_APP_DISCLAIMER
from app.services.central_min_scores_service import (
    KPSS_2026_2_SUMMARY,
    list_central_min_scores,
    parse_optional_score,
)
from app.services.central_placement_service import (
    CentralPlacementService,
    compute_central_period_status,
    parse_qualification_codes,
)
from app.services.kpss_curriculum_service import get_kpss_curriculum
from app.services.kpss_score_service import export_calculator_config_json
from app.services import institution_service as _institution_service
from app.services.institution_service import (
    InstitutionService,
    resolve_institution_category,
    resolve_institution_domain_and_logo,
)
from app.models import ST_ACTIVE, ST_UPCOMING
from app.services.listing_service import ListingService, _local_time
from app.services.institution_names import normalize_institution_name
from app.utils import BELIRTILMEMIS, PROVINCES_81, tr_lower

WEB_ROOT_DIR = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = WEB_ROOT_DIR / "templates"
STATIC_DIR = WEB_ROOT_DIR / "static"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
public_router = APIRouter(include_in_schema=False)

_CATEGORY_LABELS: dict[str, str] = {
    "education": "Eğitim",
    "certificate": "Sertifika",
    "driver_license": "Sürücü Belgesi",
    "language": "Yabancı Dil",
    "security": "Güvenlik",
    "gender_age": "Cinsiyet / Yaş",
    "special_condition": "Özel Şart",
}

_MONOGRAM_STOPWORDS = frozenset({"T.C.", "TC", "T", "C", "VE", "İLE", "ILE", "GENEL", "MÜDÜRLÜĞÜ", "MUDURLUGU"})


def _tr_upper(text: str) -> str:
    return text.replace("i", "İ").replace("ı", "I").upper()


def _resolve_monogram(name: str) -> str:
    """Kurum monogramını institution_service.resolve_institution_monogram varsa kullanır, yoksa baş harf üretir."""
    fn = getattr(_institution_service, "resolve_institution_monogram", None)
    if callable(fn):
        try:
            result = str(fn(name) or "").strip()
            if result:
                return result
        except Exception:
            pass

    stripped = re.sub(r"\bT\.?\s*C\.?\b", " ", (name or "").strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"[^0-9A-Za-zÇĞİÖŞÜçğıöşü\s]+", " ", stripped)
    tokens = [t for t in cleaned.split() if t and _tr_upper(t) not in _MONOGRAM_STOPWORDS]
    if not tokens:
        fallback = _tr_upper(re.sub(r"\s+", "", stripped or name or ""))
        return fallback[:2] or "KF"
    if len(tokens) == 1:
        single = _tr_upper(tokens[0])
        return single if len(single) <= 4 else single[:3]
    initials = "".join(_tr_upper(t[0]) for t in tokens[:4])
    return initials[:4] if initials else "KF"


templates.env.globals["monogram_for"] = _resolve_monogram


_GENERAL_CODE_LABELS: dict[str, str] = {
    "ortaogretim": "2001 (Düz Lise)",
    "onlisans": "3001 (Herhangi Ön Lisans)",
    "lisans": "4001 (Herhangi Lisans)",
    "all": "2001 / 3001 / 4001",
}


def _safe_http_url(raw: str | None) -> str:
    value = (raw or "").strip()
    if not value:
        return ""
    try:
        parsed = urlparse(value)
    except ValueError:
        return ""
    if (parsed.scheme.lower() in {"http", "https"} and parsed.hostname
            and "@" not in parsed.netloc and "\\" not in value and not re.search(r"\s", value)):
        return value
    return ""


_ADSENSE_CLIENT_ID_RE = re.compile(r"^ca-pub-\d{10,20}$")


def _validated_adsense_client_id(raw: str | None) -> str:
    val = (raw or "").strip()
    return val if _ADSENSE_CLIENT_ID_RE.match(val) else ""


def _common_web_context(
    request: Request,
    *,
    page_title: str,
    meta_description: str,
    active_nav: str,
    canonical_path: str | None = None,
    og_type: str = "website",
) -> dict:
    cfg = get_api_settings()
    base_url = (cfg.site_base_url or "https://kamu-firsat-api.onrender.com").rstrip("/")
    path = canonical_path if canonical_path is not None else request.url.path
    valid_adsense = _validated_adsense_client_id(cfg.adsense_client_id)
    return {
        "page_title": page_title,
        "meta_description": meta_description,
        "active_nav": active_nav,
        "canonical_url": f"{base_url}{path}",
        "og_type": og_type,
        "app_version": cfg.app_version,
        "disclaimer": INDEPENDENT_APP_DISCLAIMER,
        "adsense_client_id": valid_adsense,
        "adsense_slot_home": cfg.adsense_slot_home,
        "adsense_slot_central": cfg.adsense_slot_central,
        "adsense_slot_detail": cfg.adsense_slot_detail,
        "category_labels": _CATEGORY_LABELS,
    }


def render_public_home_html(request: Request, db: Session) -> HTMLResponse:
    """Kök '/' tarayıcı isteğinde halka açık Kamu Fırsat ana sayfasını döndürür."""
    central_svc = CentralPlacementService()
    overview = central_svc.get_overview()
    period_status = compute_central_period_status(
        overview.start_date, overview.end_date, overview.end_time
    )

    try:
        inst_page = InstitutionService(db).list_institutions(tab="active", page=1, limit=12)
        institutions = inst_page.items
        inst_total = inst_page.total
        active_listings_count = ListingService(db).get_meta().counts.active
    except Exception:
        institutions = []
        inst_total = 0
        active_listings_count = 0

    ctx = _common_web_context(
        request,
        page_title="Kamu Fırsat — KPSS Ortaöğretim, Ön Lisans, Lisans İlanları ve Merkezi Atama",
        meta_description=(
            "Türkiye geneli güncel KPSS kamu personeli alım ilanları ve ÖSYM KPSS-2026/2 Merkezi "
            "Atama kadroları, tüm nitelik kodlarının açıklamaları ve gerekli belgeler rehberi."
        ),
        active_nav="home",
        canonical_path="/",
    )
    ctx.update(
        {
            "central_overview": overview,
            "period_status": period_status,
            "kpss_2026_2_summary": KPSS_2026_2_SUMMARY,
            "institutions": institutions,
            "active_institutions_total": inst_total,
            "active_listings_count": active_listings_count,
        }
    )
    return templates.TemplateResponse(request, "web/home.html", ctx)


@public_router.get("/merkezi-atama", response_class=HTMLResponse)
def public_central_placement(
    request: Request,
    level: str = Query("ortaogretim", max_length=24),
    view: str = Query("positions", max_length=24),
    province: str = Query("", max_length=64),
    institution: str = Query("", max_length=160),
    code: str = Query("", max_length=64),
    qual_category: str = Query("", max_length=32),
    general_only: bool = Query(False),
    no_special: bool = Query(False),
    q: str = Query("", max_length=120),
    department: str = Query("", max_length=80),
    period: str = Query("2026/2", max_length=16),
    category: str = Query("all", max_length=16),
    my_score: str = Query("", max_length=16),
    only_eligible: bool = Query(False),
    page: int = Query(1, ge=1, le=500),
) -> HTMLResponse:
    norm_level = (level or "ortaogretim").strip().lower()
    if norm_level not in {"ortaogretim", "onlisans", "lisans", "all"}:
        norm_level = "ortaogretim"
    raw_view = (view or "").strip().lower()
    if raw_view == "min_scores" and "level" not in request.query_params:
        norm_level = "all"
    norm_view = raw_view if raw_view in {"positions", "institutions", "min_scores"} else "positions"
    norm_qual_cat = (qual_category or "").strip().lower()
    if norm_qual_cat not in _CATEGORY_LABELS:
        norm_qual_cat = ""
    selected_codes = parse_qualification_codes(code)
    normalized_code = ",".join(selected_codes)
    parsed_my_score = parse_optional_score(my_score)
    normalized_my_score = f"{parsed_my_score:g}" if parsed_my_score is not None else ""

    svc = CentralPlacementService()
    overview = svc.get_overview()
    period_status = compute_central_period_status(
        overview.start_date, overview.end_date, overview.end_time
    )
    popular_codes, all_level_codes = svc.get_filter_qualification_options(level=norm_level)
    positions_page = svc.list_positions(
        level=norm_level,
        institution=institution or None,
        province=province or None,
        code=normalized_code or None,
        qual_category=norm_qual_cat or None,
        general_only=general_only,
        no_special=no_special,
        q=q or None,
        page=page,
        page_size=20,
    )
    institutions_page = svc.list_institutions(
        level=norm_level,
        province=province or None,
        code=normalized_code or None,
        qual_category=norm_qual_cat or None,
        general_only=general_only,
        no_special=no_special,
        q=q or None,
        page=1,
        page_size=100,
    )
    min_scores_data = list_central_min_scores(
        level=norm_level,
        department=department,
        period=period,
        category=category,
        q=q,
        my_score=parsed_my_score,
        only_eligible=only_eligible,
    )

    ctx = _common_web_context(
        request,
        page_title=f"ÖSYM {overview.period_code} Merkezi Atama Kadroları & Taban Puanları — Kamu Fırsat",
        meta_description=(
            f"ÖSYM {overview.period_code} Ortaöğretim (P94), Ön Lisans (P93) ve Lisans (P3) merkezi "
            "yerleştirme kadroları, geçmiş atama taban puanları, nitelik kodu anlamları ve gerekli belgeler."
        ),
        active_nav="central",
        canonical_path="/merkezi-atama",
    )
    ctx.update(
        {
            "overview": overview,
            "period_status": period_status,
            "level": norm_level,
            "view_mode": norm_view,
            "province": province,
            "institution": institution,
            "code": normalized_code,
            "selected_codes": selected_codes,
            "qual_category": norm_qual_cat,
            "popular_codes": popular_codes,
            "all_level_codes": all_level_codes,
            "general_only": general_only,
            "no_special": no_special,
            "q": q,
            "department": min_scores_data["selected_department"],
            "period": min_scores_data["selected_period"],
            "category": min_scores_data["selected_category"],
            "my_score": normalized_my_score,
            "parsed_my_score": parsed_my_score,
            "only_eligible": only_eligible,
            "min_scores_data": min_scores_data,
            "general_code_label": _GENERAL_CODE_LABELS.get(norm_level, "2001 / 3001 / 4001"),
            "positions_page": positions_page,
            "institutions_page": institutions_page,
        }
    )
    return templates.TemplateResponse(request, "web/central_placement.html", ctx)


@public_router.get("/merkezi-atama/rehber", response_class=HTMLResponse)
def public_central_guide(request: Request) -> HTMLResponse:
    overview = CentralPlacementService().get_overview()
    period_status = compute_central_period_status(
        overview.start_date, overview.end_date, overview.end_time
    )
    ctx = _common_web_context(
        request,
        page_title=f"{overview.period_code} Merkezi Atama Gerekli Belgeler ve Başvuru Rehberi — Kamu Fırsat",
        meta_description=(
            f"{overview.period_code} KPSS merkezi yerleştirme için gerekli belgeler, genel/özel "
            "başvurma şartları, bilgisayar sertifikası (6225) ve ÖSYM AİS tercih adımları."
        ),
        active_nav="guide",
        canonical_path="/merkezi-atama/rehber",
    )
    ctx["overview"] = overview
    ctx["period_status"] = period_status
    return templates.TemplateResponse(request, "web/central_guide.html", ctx)


@public_router.get("/kpss-puan-hesaplama", response_class=HTMLResponse)
def public_kpss_calculator(
    request: Request,
    exam: str = Query("ortaogretim", max_length=24),
) -> HTMLResponse:
    valid_exams = {"ortaogretim", "onlisans", "lisans_b", "egitim", "oabt", "lisans_a", "ekpss"}
    norm_exam = (exam or "ortaogretim").strip().lower()
    if norm_exam not in valid_exams:
        norm_exam = "ortaogretim"

    calc_config = export_calculator_config_json()
    ctx = _common_web_context(
        request,
        page_title="KPSS Puan Hesaplama (P94, P93, P1–P48, P10, P121, EKPSS) — Kamu Fırsat",
        meta_description=(
            "Geçmiş yıllardaki (2020–2026) sınav zorluklarıyla karşılaştırmalı KPSS puan hesaplama: "
            "Ortaöğretim P94, Ön Lisans P93, Lisans B (P1–P3), Eğitim Bilimleri P10, ÖABT P121, "
            "A Grubu P4–P48 ve EKPSS."
        ),
        active_nav="calc",
        canonical_path="/kpss-puan-hesaplama",
    )
    ctx.update(
        {
            "calc_config": calc_config,
            "initial_exam": norm_exam,
        }
    )
    return templates.TemplateResponse(request, "web/kpss_calculator.html", ctx)


@public_router.get("/kpss-konulari", response_class=HTMLResponse)
def public_kpss_curriculum(request: Request) -> HTMLResponse:
    curriculum = get_kpss_curriculum()
    ctx = _common_web_context(
        request,
        page_title="KPSS Konuları ve Müfredatı (Türkçe, Matematik, Tarih, Coğrafya, Eğitim, A Grubu) — Kamu Fırsat",
        meta_description=(
            "Güncel KPSS konuları, ders soru dağılımları ve ücretsiz konu takip çizelgesi: "
            "Genel Yetenek (60), Genel Kültür (60), Eğitim Bilimleri (80) ve Alan Bilgisi (9 ders)."
        ),
        active_nav="curriculum",
        canonical_path="/kpss-konulari",
    )
    ctx["curriculum"] = curriculum
    return templates.TemplateResponse(request, "web/kpss_curriculum.html", ctx)


@public_router.get("/nitelik-kodlari", response_class=HTMLResponse)
def public_qualifications_list(
    request: Request,
    level: str = Query("all", max_length=24),
    category: str = Query("", max_length=32),
    q: str = Query("", max_length=120),
    page: int = Query(1, ge=1, le=500),
) -> HTMLResponse:
    norm_level = (level or "all").strip().lower()
    if norm_level not in {"all", "ortaogretim", "onlisans", "lisans"}:
        norm_level = "all"

    quals_page = CentralPlacementService().list_qualifications(
        level=norm_level,
        category=category or None,
        q=q or None,
        only_used=False,
        page=page,
        page_size=30,
    )
    ctx = _common_web_context(
        request,
        page_title="KPSS-2026/2 Nitelik Kodları ve Anlamları Sözlüğü — Kamu Fırsat",
        meta_description=(
            "ÖSYM KPSS-2026/2 kılavuzundaki 1.223 öğrenim ve özel koşul nitelik kodunun tam Türkçe "
            "açıklaması, sertifika şartları ve karşılık gelen kadrolar."
        ),
        active_nav="quals",
        canonical_path="/nitelik-kodlari",
    )
    ctx.update(
        {
            "quals_page": quals_page,
            "level": norm_level,
            "category": category,
            "q": q,
        }
    )
    return templates.TemplateResponse(request, "web/qualifications.html", ctx)


@public_router.get("/nitelik-kodu/{code}", response_class=HTMLResponse)
def public_qualification_detail(request: Request, code: str) -> HTMLResponse:
    clean_code = (code or "").strip()
    svc = CentralPlacementService()
    raw = svc._quals_raw.get(clean_code)
    if raw is None:
        ctx = _common_web_context(
            request,
            page_title=f"{clean_code} Nitelik Kodu Bulunamadı — Kamu Fırsat",
            meta_description="Aradığınız ÖSYM nitelik kodu bulunamadı.",
            active_nav="quals",
        )
        ctx.update(
            {
                "error_title": f"{clean_code} Nitelik Kodu Bulunamadı",
                "error_message": "Bu koda ait KPSS-2026/2 kaydı bulunamadı. Tüm nitelik kodları sözlüğünde arama yapabilirsiniz.",
            }
        )
        return templates.TemplateResponse(request, "web/public_not_found.html", ctx, status_code=404)

    overview = svc.get_overview()
    qual = svc._hydrate_qualification(clean_code)
    pos_page = svc.list_positions(code=clean_code, page=1, page_size=50)
    ctx = _common_web_context(
        request,
        page_title=f"{qual.code} Nitelik Kodu Nedir? — KPSS-2026/2 Anlamı ve Kadroları",
        meta_description=f"{qual.code} nitelik kodu anlamı: {qual.summary}",
        active_nav="quals",
        canonical_path=f"/nitelik-kodu/{qual.code}",
    )
    ctx.update(
        {
            "qual": qual,
            "positions": pos_page.items,
            "positions_total": pos_page.total,
            "period_status": compute_central_period_status(overview.start_date, overview.end_date, overview.end_time),
        }
    )
    return templates.TemplateResponse(request, "web/qualification_detail.html", ctx)


@public_router.get("/ara")
def public_search(q: str = Query("", max_length=120)) -> RedirectResponse:
    """Kurum/meslek aramasını, nitelik kodunu ve ÖSYM tercih kodunu ayır."""
    term = " ".join(q.split())
    if re.fullmatch(r"[0-9]{4}", term):
        target = "/nitelik-kodlari?" + urlencode({"q": term})
    elif re.fullmatch(r"[0-9]{9}", term):
        target = "/merkezi-atama?" + urlencode({"level": "all", "view": "positions", "q": term})
    else:
        target = "/ilanlar" + ("?" + urlencode({"view": "listings", "q": term}) if term else "")
    return RedirectResponse(target, status_code=303)


def _is_homepage(url: str) -> bool:
    """Genel kurum/portal bağlantısı, tek bir ilanın belgesi gibi sunulmamalı."""
    if not url:
        return False
    parsed = urlparse(url)
    path = re.sub(r"^(tr|en)/", "", parsed.path.strip("/").lower())
    params = {key.lower() for key in parse_qs(parsed.query)}
    if params.intersection({"id", "ilanid", "ilan_id", "ilan_no", "ilanno", "duyuruid"}):
        return False
    return path in {
        "", "tr", "en", "anasayfa", "index.html", "index.php", "default.aspx", "duyurular",
        "ilanlar", "isealimilanlari", "istihdam/acikisilanara.aspx",
    }


def _direct_source(url: str) -> bool:
    safe_url = _safe_http_url(url)
    return bool(safe_url) and not _is_homepage(safe_url)


def _source_label(source: str) -> str:
    return {
        "news_discovery": "Haber taraması",
        "resmigazete": "Resmî Gazete",
        "kariyerkapisi": "Kariyer Kapısı",
        "iskur": "İŞKUR",
        "ilan_gov_tr": "ilan.gov.tr",
    }.get(source, "Kamu ilanı")


def _listing_title(item) -> str:
    title = item.title.strip()
    summary = item.position_summary.strip()
    if summary and summary != BELIRTILMEMIS and (
        tr_lower(title).endswith("çeşitli ilan") or "üniversitemiz bünyesinde" in tr_lower(title)
    ):
        return summary
    return title or summary or "Personel alımı"


def _quota_label(value: str) -> str:
    value = value.strip()
    if tr_lower(value) in {"", "-", tr_lower(BELIRTILMEMIS), "belirtilmemiş"}:
        return ""
    return f"{value} kişi" if value.isdecimal() else value


templates.env.globals.update(
    listing_title=_listing_title,
    quota_label=_quota_label,
    institution_name=normalize_institution_name,
    direct_source=_direct_source,
    local_time=_local_time,
    ST_ACTIVE=ST_ACTIVE,
    ST_UPCOMING=ST_UPCOMING,
    unspecified=BELIRTILMEMIS,
)


_LIST_LIMITS = {
    "q": 120, "tab": 24, "view": 24, "city": 64, "institution": 500,
    "kpss_type": 16, "sort": 24, "score": 16,
}


def _list_url(**params) -> str:
    """Dönüş yalnızca listeye ve doğrulanmış filtrelerle yapılır."""
    values = {}
    for key, limit in _LIST_LIMITS.items():
        value = params.get(key)
        if value and len(value) <= limit:
            values[key] = value
    page = str(params.get("page", ""))
    if re.fullmatch(r"[0-9]{1,3}", page) and 1 <= int(page) <= 500:
        values["page"] = page
    return "/ilanlar" + ("?" + urlencode(values) if values else "")


def _render_listings_page(
    request: Request,
    db: Session,
    *,
    tab: str,
    view_mode: str,
    city: str,
    institution: str,
    kpss_type: str,
    q: str,
    page: int,
    canonical_path: str,
    sort: str,
    score: str,
) -> HTMLResponse:
    tabs = {
        "active": "Güncel", "open": "Başvuru açık", "upcoming": "Yakında",
        "approaching": "Son 3 Gün", "urgent": "Son 1 Gün", "nokpss": "KPSS Şartsız",
        "new": "Yeni", "attention": "Özel Şartlı", "past": "Geçmiş",
    }
    norm_tab = tab if tab in tabs else "active"
    norm_view = "institutions" if view_mode == "institutions" and not institution.strip() else "listings"
    sort_options = {"deadline_asc": "Son tarih yakın"}
    if norm_view == "listings":
        sort_options.update(newest="En yeni", updated_desc="Son güncellenen")
    else:
        sort_options.update(name_asc="Kurum adı", listing_count_desc="En çok ilan")
    if norm_tab == "past" and norm_view == "listings":
        sort_options["deadline_desc"] = "Son kapananlar"
        if not sort:
            sort = "deadline_desc"
    sort = sort if sort in sort_options else "deadline_asc"
    q = q.strip()
    score_value = parse_optional_score(score)
    invalid_score = bool(score.strip()) and (score_value is None or not 0 < score_value <= 100)
    if invalid_score:
        score_value = None
    score = str(score_value).removesuffix(".0") if score_value is not None else ""
    filters = dict(city=city, kpss_type=kpss_type, q=q, max_min_score=score_value)
    service = ListingService(db)
    counts = service.tab_counts(tabs, institution=institution, **filters)
    tab_items = [(key, label, counts[key]) for key, label in tabs.items()]
    institutions_page = InstitutionService(db).list_institutions(
        tab=norm_tab, **filters, sort=sort if norm_view == "institutions" else "deadline_asc",
        page=page if norm_view == "institutions" else 1, limit=20,
    )
    listings_page = service.list_listings(
        tab=norm_tab, **filters, sort=sort if norm_view == "listings" else "deadline_asc",
        institution=institution, exact_institution=True,
        page=page if norm_view == "listings" else 1, limit=20,
    )
    state = dict(tab=norm_tab, view=norm_view, city=city, institution=institution,
                 kpss_type=kpss_type, q=q, score=score, sort=sort)

    def list_url(**changes) -> str:
        return _list_url(**{**state, **changes})

    detail_query = list_url(page=page).partition("?")[2]

    inst_visual_cache: dict[str, dict[str, str]] = {}
    listing_visuals: dict[int, dict[str, str]] = {}
    for item in listings_page.items:
        inst_name = item.institution or ""
        if inst_name not in inst_visual_cache:
            _, item_logo_url = resolve_institution_domain_and_logo(inst_name, [])
            inst_visual_cache[inst_name] = {
                "logo_url": item_logo_url,
                "category": resolve_institution_category(inst_name),
                "monogram": _resolve_monogram(inst_name),
            }
        listing_visuals[item.id] = inst_visual_cache[inst_name]

    ctx = _common_web_context(
        request,
        page_title="Güncel Kamu Personeli Alım İlanları ve Kurumlar (81 İl) — Kamu Fırsat",
        meta_description=(
            "Kariyer Kapısı, İŞKUR, Resmî Gazete ve üniversitelerden doğrulanan güncel KPSS P94, P93, P3 "
            "ve KPSS şartsız kamu personeli alım ilanları."
        ),
        active_nav="listings",
        canonical_path=canonical_path,
    )
    ctx.update(
        {
            "tab": norm_tab,
            "tab_items": tab_items,
            "view_mode": norm_view,
            "city": city,
            "institution": institution,
            "kpss_type": kpss_type,
            "q": q,
            "provinces": list(PROVINCES_81),
            "institutions_page": institutions_page,
            "listings_page": listings_page,
            "listing_visuals": listing_visuals,
            "list_url": list_url,
            "detail_query": detail_query,
            "sort": sort,
            "sort_options": sort_options,
            "score": score,
            "invalid_score": invalid_score,
            "results": institutions_page if norm_view == "institutions" else listings_page,
        }
    )
    return templates.TemplateResponse(request, "web/listings.html", ctx)


@public_router.get("/ilanlar", response_class=HTMLResponse)
def public_listings(
    request: Request,
    tab: str = Query("active", max_length=24),
    view: str = Query("listings", max_length=24),
    city: str = Query("", max_length=64),
    institution: str = Query("", max_length=500),
    kpss_type: str = Query("", max_length=16),
    q: str = Query("", max_length=120),
    sort: str = Query("", max_length=24),
    score: str = Query("", max_length=16),
    page: int = Query(1, ge=1, le=500),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    return _render_listings_page(
        request,
        db,
        tab=tab,
        view_mode=view,
        city=city,
        institution=institution,
        kpss_type=kpss_type,
        q=q,
        page=page,
        sort=sort,
        score=score,
        canonical_path="/ilanlar",
    )


@public_router.get("/kurumlar", response_class=HTMLResponse)
def public_institutions(
    request: Request,
    tab: str = Query("active", max_length=24),
    city: str = Query("", max_length=64),
    kpss_type: str = Query("", max_length=16),
    q: str = Query("", max_length=120),
    sort: str = Query("", max_length=24),
    score: str = Query("", max_length=16),
    page: int = Query(1, ge=1, le=500),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    return _render_listings_page(
        request,
        db,
        tab=tab,
        view_mode="institutions",
        city=city,
        institution="",
        kpss_type=kpss_type,
        q=q,
        page=page,
        sort=sort,
        score=score,
        canonical_path="/kurumlar",
    )


@public_router.get("/ilan/{listing_id}", response_class=HTMLResponse)
def public_listing_detail(
    request: Request,
    listing_id: int,
    db: Session = Depends(get_db),
) -> HTMLResponse:
    try:
        listing = ListingService(db).get_listing_detail(listing_id, include_raw_text=False)
    except NotFoundError:
        ctx = _common_web_context(
            request,
            page_title="İlan Bulunamadı — Kamu Fırsat",
            meta_description="İstediğiniz kamu ilanı yayından kaldırılmış veya bulunamamış olabilir.",
            active_nav="listings",
        )
        ctx.update(
            {
                "error_title": "İlan Bulunamadı",
                "error_message": "Bu ilan kaldırılmış veya arşivlenmiş olabilir. Güncel ilanlara göz atabilirsiniz.",
            }
        )
        return templates.TemplateResponse(request, "web/public_not_found.html", ctx, status_code=404)

    _, logo_url = resolve_institution_domain_and_logo(listing.institution, [])
    safe_official_url = _safe_http_url(listing.official_url)
    safe_apply_url = _safe_http_url(listing.apply_url)

    source_home = _is_homepage(safe_official_url)
    if listing.status != ST_ACTIVE:
        safe_apply_url = ""

    job_posting_ld = {
        "@context": "https://schema.org",
        "@type": "JobPosting",
        "title": _listing_title(listing),
        "description": listing.position_summary or listing.special_conditions or listing.title,
        "hiringOrganization": {
            "@type": "Organization",
            "name": listing.institution,
        },
        "jobLocation": {
            "@type": "Place",
            "address": {
                "@type": "PostalAddress",
                "addressLocality": listing.locations or ", ".join(listing.provinces) or "Türkiye Geneli",
                "addressCountry": "TR",
            },
        },
    }
    if listing.published_date:
        job_posting_ld["datePosted"] = listing.published_date.isoformat()
    if listing.end_date:
        job_posting_ld["validThrough"] = _local_time(listing.end_date).date().isoformat()
    if safe_official_url and not source_home:
        job_posting_ld["url"] = safe_official_url

    ctx = _common_web_context(
        request,
        page_title=f"{listing.title} — {listing.institution} | Kamu Fırsat",
        meta_description=f"{listing.institution}: {listing.title} ({listing.locations or 'Türkiye Geneli'})",
        active_nav="listings",
        canonical_path=f"/ilan/{listing.id}",
        og_type="article",
    )
    ctx.update(
        {
            "listing": listing,
            "logo_url": logo_url,
            "safe_official_url": safe_official_url,
            "safe_apply_url": safe_apply_url,
            "source_home": source_home,
            "apply_home": _is_homepage(safe_apply_url),
            "source_label": _source_label(listing.source),
            "back_url": _list_url(**dict(request.query_params)),
            "job_posting_ld": job_posting_ld,
        }
    )
    return templates.TemplateResponse(request, "web/listing_public_detail.html", ctx)


@public_router.get("/sitemap.xml")
def sitemap_xml(db: Session = Depends(get_db)) -> Response:
    cfg = get_api_settings()
    base = (cfg.site_base_url or "https://kamu-firsat-api.onrender.com").rstrip("/")

    urlset = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")

    def _add_url(path: str, priority: str = "0.7") -> None:
        url_el = ET.SubElement(urlset, "url")
        loc_el = ET.SubElement(url_el, "loc")
        loc_el.text = f"{base}{path}"
        pri_el = ET.SubElement(url_el, "priority")
        pri_el.text = priority

    for static_path, prio in (
        ("/", "1.0"),
        ("/merkezi-atama", "0.95"),
        ("/kpss-puan-hesaplama", "0.95"),
        ("/kpss-konulari", "0.90"),
        ("/merkezi-atama/rehber", "0.85"),
        ("/ilanlar", "0.9"),
        ("/kurumlar", "0.85"),
        ("/nitelik-kodlari", "0.85"),
        ("/legal/privacy", "0.3"),
        ("/legal/kvkk", "0.3"),
    ):
        _add_url(static_path, prio)

    # Aktif KPSS-2026/2 nitelik kodları (arama motoru indekslemesi için)
    central_svc = CentralPlacementService()
    for code, raw in central_svc._quals_raw.items():
        if int(raw.get("position_count") or 0) > 0:
            _add_url(f"/nitelik-kodu/{code}", "0.7")

    # Aktif kamu ilanları
    try:
        listings_page = ListingService(db).list_listings(tab="active", page=1, limit=200)
        for item in listings_page.items:
            _add_url(f"/ilan/{item.id}", "0.8")
    except Exception:
        pass

    xml_bytes = ET.tostring(urlset, encoding="utf-8", xml_declaration=True)
    return Response(
        content=xml_bytes,
        media_type="application/xml; charset=utf-8",
        headers={"Cache-Control": "public, max-age=3600"},
    )


@public_router.get("/robots.txt", response_class=PlainTextResponse)
def robots_txt() -> PlainTextResponse:
    base = (get_api_settings().site_base_url or "https://kamu-firsat-api.onrender.com").rstrip("/")
    body = (
        "User-agent: Mediapartners-Google\n"
        "Allow: /\n\n"
        "User-agent: AdsBot-Google\n"
        "Allow: /\n\n"
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /dashboard\n"
        "Disallow: /sources\n"
        "Disallow: /actions/\n"
        "Disallow: /api/\n"
        f"Sitemap: {base}/sitemap.xml\n"
    )
    return PlainTextResponse(
        content=body,
        status_code=200,
        headers={"Cache-Control": "public, max-age=3600"},
    )


@public_router.get("/.well-known/security.txt", response_class=PlainTextResponse)
def security_txt() -> PlainTextResponse:
    base = (get_api_settings().site_base_url or "https://kamu-firsat-api.onrender.com").rstrip("/")
    body = (
        "Contact: https://github.com/muhammedenesayhan/kpss-takip/security/advisories\n"
        "Preferred-Languages: tr, en\n"
        f"Canonical: {base}/.well-known/security.txt\n"
        "Expires: 2027-12-31T23:59:59Z\n"
    )
    return PlainTextResponse(
        content=body,
        status_code=200,
        headers={"Cache-Control": "public, max-age=86400"},
    )


@public_router.get("/manifest.webmanifest")
def web_manifest() -> FileResponse:
    return FileResponse(
        path=str(STATIC_DIR / "manifest.webmanifest"),
        media_type="application/manifest+json; charset=utf-8",
        headers={"Cache-Control": "public, max-age=3600"},
    )


@public_router.get("/sw.js")
def service_worker() -> FileResponse:
    return FileResponse(
        path=str(STATIC_DIR / "sw.js"),
        media_type="application/javascript; charset=utf-8",
        headers={
            "Cache-Control": "no-cache",
            "Service-Worker-Allowed": "/",
        },
    )
