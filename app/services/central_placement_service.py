"""ÖSYM KPSS-2026/2 Merkezi Yerleştirme bellek içi indeksli sorgu ve nitelik çözümleme servisi."""
from __future__ import annotations

import json
import math
import re
from collections import defaultdict
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from app.schemas.central_placement import (
    CentralGuideSectionResponse,
    CentralInstitutionListResponse,
    CentralInstitutionSummaryResponse,
    CentralLevelSummaryResponse,
    CentralPlacementOverviewResponse,
    CentralPositionListResponse,
    CentralPositionResponse,
    CentralQualificationDetail,
    CentralQualificationListResponse,
    CentralRequiredDocumentResponse,
)
from app.schemas.listing import INDEPENDENT_APP_DISCLAIMER
from app.services.institution_service import (
    resolve_institution_category,
    resolve_institution_domain_and_logo,
)
from app.utils import tr_lower

DEFAULT_BUNDLE_PATH = (
    Path(__file__).resolve().parent.parent / "data" / "central_placement_kpss_2026_2.json"
)
RESULTS_URL = "https://sonuc.osym.gov.tr"
_ISTANBUL_TZ = ZoneInfo("Europe/Istanbul")
_TR_MONTHS = (
    "",
    "Ocak",
    "Şubat",
    "Mart",
    "Nisan",
    "Mayıs",
    "Haziran",
    "Temmuz",
    "Ağustos",
    "Eylül",
    "Ekim",
    "Kasım",
    "Aralık",
)
BASE_DIPLOMA_DOCUMENT = (
    "Diploma veya Geçici Mezuniyet Belgesi (tercih gönderildiği gün itibarıyla mezuniyet şartı)"
)


def _format_tr_date_range(start_str: str, end_str: str) -> str:
    try:
        sd = datetime.strptime(start_str.strip(), "%Y-%m-%d").date()
        ed = datetime.strptime(end_str.strip(), "%Y-%m-%d").date()
        if sd.year == ed.year and sd.month == ed.month:
            return f"{sd.day}–{ed.day} {_TR_MONTHS[ed.month]} {ed.year}"
        if sd.year == ed.year:
            return f"{sd.day} {_TR_MONTHS[sd.month]} – {ed.day} {_TR_MONTHS[ed.month]} {ed.year}"
        return f"{sd.day} {_TR_MONTHS[sd.month]} {sd.year} – {ed.day} {_TR_MONTHS[ed.month]} {ed.year}"
    except ValueError:
        return f"{start_str} – {end_str}".strip(" –")


def compute_central_period_status(
    start_date: str,
    end_date: str,
    end_time: str = "23:59",
    *,
    now_istanbul: datetime | None = None,
) -> dict[str, Any]:
    """Merkezi yerleştirme tercih döneminin İstanbul saatine göre durumunu hesaplar."""
    now_dt = now_istanbul or datetime.now(_ISTANBUL_TZ)
    if now_dt.tzinfo is None:
        now_dt = now_dt.replace(tzinfo=_ISTANBUL_TZ)
    else:
        now_dt = now_dt.astimezone(_ISTANBUL_TZ)

    clean_time = (end_time or "23:59").strip()
    if not re.fullmatch(r"\d{2}:\d{2}", clean_time):
        clean_time = "23:59"

    date_range_display = _format_tr_date_range(start_date or "", end_date or "")
    try:
        start_dt = datetime.strptime(f"{start_date.strip()} 00:00", "%Y-%m-%d %H:%M").replace(
            tzinfo=_ISTANBUL_TZ
        )
        end_dt = datetime.strptime(f"{end_date.strip()} {clean_time}", "%Y-%m-%d %H:%M").replace(
            tzinfo=_ISTANBUL_TZ
        )
    except ValueError:
        return {
            "period_state": "active",
            "is_period_ended": False,
            "period_status_label": "Kılavuz Bilgisi",
            "days_since_ended": None,
            "results_url": RESULTS_URL,
            "date_range_display": date_range_display,
            "end_time": clean_time,
        }

    if now_dt > end_dt:
        days_since = max(0, (now_dt.date() - end_dt.date()).days)
        return {
            "period_state": "ended",
            "is_period_ended": True,
            "period_status_label": "Tercih Süreci Sona Erdi",
            "days_since_ended": days_since,
            "results_url": RESULTS_URL,
            "date_range_display": date_range_display,
            "end_time": clean_time,
        }
    if now_dt < start_dt:
        return {
            "period_state": "upcoming",
            "is_period_ended": False,
            "period_status_label": "Tercihler Yakında Başlayacak",
            "days_since_ended": None,
            "results_url": RESULTS_URL,
            "date_range_display": date_range_display,
            "end_time": clean_time,
        }
    return {
        "period_state": "active",
        "is_period_ended": False,
        "period_status_label": "Tercihler Devam Ediyor",
        "days_since_ended": None,
        "results_url": RESULTS_URL,
        "date_range_display": date_range_display,
        "end_time": clean_time,
    }


@lru_cache(maxsize=1)
def load_central_placement_bundle(path_str: str | None = None) -> dict[str, Any]:
    """Derlenmiş KPSS-2026/2 JSON veri setini bellek içi önbellekle yükler."""
    target = Path(path_str) if path_str else DEFAULT_BUNDLE_PATH
    with target.open("r", encoding="utf-8") as fh:
        return json.load(fh)


@lru_cache(maxsize=512)
def _resolve_institution_visuals(institution_name: str) -> tuple[str, str, str]:
    domain, logo_url = resolve_institution_domain_and_logo(institution_name, [])
    category = resolve_institution_category(institution_name)
    return domain, logo_url, category


_CODE_SPLIT_RE = re.compile(r"[\s,;]+")


def parse_qualification_codes(code: str | None) -> list[str]:
    """Virgül veya boşlukla ayrılmış nitelik kodlarını sırayı koruyarak tekilleştirir."""
    raw = (code or "").strip()
    if not raw:
        return []
    result: list[str] = []
    seen: set[str] = set()
    for token in _CODE_SPLIT_RE.split(raw):
        cleaned = token.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            result.append(cleaned)
    return result


class CentralPlacementService:
    """Merkezi yerleştirme kadro, kurum ve nitelik kodu çözümleme iş mantığı."""

    def __init__(self, bundle: dict[str, Any] | None = None) -> None:
        self._bundle = bundle if bundle is not None else load_central_placement_bundle()
        self._quals_raw: dict[str, dict[str, Any]] = self._bundle.get("qualifications", {})
        self._positions_raw: list[dict[str, Any]] = self._bundle.get("positions", [])

    def _hydrate_qualification(self, code: str) -> CentralQualificationDetail:
        raw = self._quals_raw.get(code)
        if raw is None:
            return CentralQualificationDetail(
                code=code,
                category="special_condition",
                level="all",
                summary=f"ÖSYM Nitelik Kodu ({code}) — ayrıntılar için resmî kılavuzu inceleyiniz.",
            )
        return CentralQualificationDetail(**raw)

    def _hydrate_position(self, raw: dict[str, Any]) -> CentralPositionResponse:
        q_codes: list[str] = list(raw.get("qualification_codes") or [])
        hydrated_quals = [self._hydrate_qualification(code) for code in q_codes]

        required_docs: list[str] = [BASE_DIPLOMA_DOCUMENT]
        for q in hydrated_quals:
            hint = (q.required_document_hint or "").strip()
            if hint and hint not in required_docs:
                required_docs.append(hint)

        domain, logo_url, category = _resolve_institution_visuals(raw.get("institution", ""))
        return CentralPositionResponse(
            **raw,
            qualifications=hydrated_quals,
            required_documents=required_docs,
            official_domain=domain,
            logo_url=logo_url,
            institution_category=category,
        )

    def _filter_raw_positions(
        self,
        *,
        level: str | None = None,
        institution: str | None = None,
        province: str | None = None,
        code: str | None = None,
        qual_category: str | None = None,
        general_only: bool = False,
        no_special: bool = False,
        q: str | None = None,
    ) -> list[dict[str, Any]]:
        level_norm = (level or "").strip().lower() or None
        inst_low = tr_lower(institution.strip()) if institution and institution.strip() else None
        prov_low = tr_lower(province.strip()) if province and province.strip() else None
        required_codes = parse_qualification_codes(code)
        cat_norm = (qual_category or "").strip().lower() or None
        q_low = tr_lower(q.strip()) if q and q.strip() else None

        matched: list[dict[str, Any]] = []
        for pos in self._positions_raw:
            if level_norm and level_norm != "all" and pos.get("level") != level_norm:
                continue
            if inst_low and inst_low not in tr_lower(pos.get("institution", "")):
                continue
            if prov_low and tr_lower(pos.get("province", "")) != prov_low:
                continue
            q_codes = pos.get("qualification_codes") or []
            if required_codes and not all(c in q_codes for c in required_codes):
                continue
            if cat_norm and not any(
                self._quals_raw.get(c, {}).get("category") == cat_norm for c in q_codes
            ):
                continue
            if general_only and not pos.get("is_general_education"):
                continue
            if no_special and pos.get("has_special_conditions"):
                continue
            if q_low:
                qual_summaries = " ".join(
                    tr_lower(self._quals_raw.get(c, {}).get("summary", "")) for c in q_codes
                )
                haystack = " ".join(
                    [
                        pos.get("osym_code", ""),
                        tr_lower(pos.get("institution", "")),
                        tr_lower(pos.get("title", "")),
                        tr_lower(pos.get("province", "")),
                        tr_lower(pos.get("district", "")),
                        tr_lower(pos.get("unit_name", "")),
                        " ".join(q_codes),
                        qual_summaries,
                    ]
                )
                if q_low not in haystack:
                    continue
            matched.append(pos)
        return matched

    def get_overview(self) -> CentralPlacementOverviewResponse:
        levels = [CentralLevelSummaryResponse(**lv) for lv in self._bundle.get("levels", [])]
        total_positions = len(self._positions_raw)
        total_quota = sum(int(p.get("quota") or 0) for p in self._positions_raw)
        total_institutions = len({p.get("institution", "") for p in self._positions_raw if p.get("institution")})
        total_quals = len(self._quals_raw)
        active_quals = sum(1 for q in self._quals_raw.values() if int(q.get("position_count") or 0) > 0)
        provinces = sorted(
            {p.get("province", "") for p in self._positions_raw if p.get("province")},
            key=tr_lower,
        )

        return CentralPlacementOverviewResponse(
            schema_version=int(self._bundle.get("schema_version") or 1),
            period_code=self._bundle.get("period_code", "KPSS-2026/2"),
            title=self._bundle.get("title", "KPSS-2026/2 Merkezi Yerleştirme Kılavuzu"),
            start_date=self._bundle.get("start_date", ""),
            end_date=self._bundle.get("end_date", ""),
            end_time=self._bundle.get("end_time", "23:59"),
            max_preferences=int(self._bundle.get("max_preferences") or 30),
            apply_url=self._bundle.get("apply_url", "https://ais.osym.gov.tr"),
            guide_url=self._bundle.get("guide_url", "https://www.osym.gov.tr"),
            exam_dates_summary=self._bundle.get("exam_dates_summary", ""),
            generated_at=self._bundle.get("generated_at", ""),
            total_positions=total_positions,
            total_quota=total_quota,
            total_institutions=total_institutions,
            total_qualifications=total_quals,
            active_qualifications=active_quals,
            levels=levels,
            required_documents=[
                CentralRequiredDocumentResponse(**doc)
                for doc in self._bundle.get("required_documents", [])
            ],
            guide_sections=[
                CentralGuideSectionResponse(**sec)
                for sec in self._bundle.get("guide_sections", [])
            ],
            provinces=provinces,
            disclaimer=self._bundle.get("disclaimer") or INDEPENDENT_APP_DISCLAIMER,
        )

    def get_filter_qualification_options(
        self,
        level: str = "all",
    ) -> tuple[list[CentralQualificationDetail], list[CentralQualificationDetail]]:
        """Seçili eğitim düzeyinde fiilen kullanılan nitelik kodlarını döndürür.

        Dönüş: (popular_codes_top_12, all_level_codes) — (-position_count, code) sıralı.
        """
        level_norm = (level or "all").strip().lower() or "all"
        level_counts: dict[str, int] = defaultdict(int)
        for pos in self._positions_raw:
            if level_norm != "all" and pos.get("level") != level_norm:
                continue
            for c in set(pos.get("qualification_codes") or []):
                if c:
                    level_counts[c] += 1

        details: list[CentralQualificationDetail] = []
        for code, count_in_level in level_counts.items():
            if count_in_level <= 0:
                continue
            raw = self._quals_raw.get(code)
            if raw is None:
                continue
            if int(raw.get("position_count") or 0) <= 0:
                continue
            details.append(CentralQualificationDetail(**raw))

        details.sort(key=lambda item: (-item.position_count, item.code))
        return details[:12], details

    def list_institutions(
        self,
        *,
        level: str | None = None,
        province: str | None = None,
        code: str | None = None,
        qual_category: str | None = None,
        general_only: bool = False,
        no_special: bool = False,
        q: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> CentralInstitutionListResponse:
        filtered = self._filter_raw_positions(
            level=level,
            province=province,
            code=code,
            qual_category=qual_category,
            general_only=general_only,
            no_special=no_special,
            q=q,
        )

        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for pos in filtered:
            grouped[pos.get("institution", "")].append(pos)

        summaries: list[CentralInstitutionSummaryResponse] = []
        level_label = (level or "").strip().lower() or "all"
        level_order = {"ortaogretim": 0, "onlisans": 1, "lisans": 2}

        for inst_name, rows in grouped.items():
            total_quota = sum(int(r.get("quota") or 0) for r in rows)
            provs = sorted({r.get("province", "") for r in rows if r.get("province")}, key=tr_lower)
            inst_levels = sorted(
                {r.get("level", "") for r in rows if r.get("level")},
                key=lambda lv: level_order.get(lv, 99),
            )
            sample_titles: list[str] = []
            seen_titles: set[str] = set()
            for r in rows:
                t = (r.get("title") or "").strip()
                tl = tr_lower(t)
                if t and tl not in seen_titles:
                    seen_titles.add(tl)
                    sample_titles.append(t)
                if len(sample_titles) >= 3:
                    break

            domain, logo_url, category = _resolve_institution_visuals(inst_name)
            summaries.append(
                CentralInstitutionSummaryResponse(
                    institution=inst_name,
                    level=level_label if level_label != "all" else (inst_levels[0] if len(inst_levels) == 1 else "all"),
                    levels=inst_levels,
                    position_count=len(rows),
                    total_quota=total_quota,
                    provinces=provs,
                    sample_titles=sample_titles,
                    has_general_education=any(bool(r.get("is_general_education")) for r in rows),
                    official_domain=domain,
                    logo_url=logo_url,
                    institution_category=category,
                )
            )

        summaries.sort(key=lambda s: (-s.total_quota, -s.position_count, tr_lower(s.institution)))
        total = len(summaries)
        pages = math.ceil(total / page_size) if total > 0 else 0
        offset = (page - 1) * page_size
        page_items = summaries[offset : offset + page_size]

        return CentralInstitutionListResponse(
            items=page_items,
            total=total,
            page=page,
            page_size=page_size,
            pages=pages,
            has_next=(offset + page_size) < total,
            disclaimer=self._bundle.get("disclaimer") or INDEPENDENT_APP_DISCLAIMER,
        )

    def list_positions(
        self,
        *,
        level: str | None = None,
        institution: str | None = None,
        province: str | None = None,
        code: str | None = None,
        qual_category: str | None = None,
        general_only: bool = False,
        no_special: bool = False,
        q: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> CentralPositionListResponse:
        filtered = self._filter_raw_positions(
            level=level,
            institution=institution,
            province=province,
            code=code,
            qual_category=qual_category,
            general_only=general_only,
            no_special=no_special,
            q=q,
        )

        total = len(filtered)
        pages = math.ceil(total / page_size) if total > 0 else 0
        offset = (page - 1) * page_size
        page_rows = filtered[offset : offset + page_size]
        items = [self._hydrate_position(r) for r in page_rows]

        return CentralPositionListResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            pages=pages,
            has_next=(offset + page_size) < total,
            disclaimer=self._bundle.get("disclaimer") or INDEPENDENT_APP_DISCLAIMER,
        )

    def list_qualifications(
        self,
        *,
        level: str | None = None,
        category: str | None = None,
        q: str | None = None,
        only_used: bool = False,
        page: int = 1,
        page_size: int = 30,
    ) -> CentralQualificationListResponse:
        level_norm = (level or "").strip().lower() or None
        cat_norm = (category or "").strip().lower() or None
        q_low = tr_lower(q.strip()) if q and q.strip() else None

        matched: list[CentralQualificationDetail] = []
        for raw in self._quals_raw.values():
            if only_used and int(raw.get("position_count") or 0) <= 0:
                continue
            if level_norm and level_norm != "all":
                if raw.get("level") not in {level_norm, "all"}:
                    continue
            if cat_norm and raw.get("category") != cat_norm:
                continue
            if q_low:
                haystack = " ".join(
                    [
                        raw.get("code", ""),
                        tr_lower(raw.get("summary", "")),
                        tr_lower(raw.get("extended_detail", "")),
                        " ".join(tr_lower(p) for p in (raw.get("related_programs") or [])),
                    ]
                )
                if q_low not in haystack:
                    continue
            matched.append(CentralQualificationDetail(**raw))

        matched.sort(key=lambda item: (-item.position_count, item.code))
        total = len(matched)
        pages = math.ceil(total / page_size) if total > 0 else 0
        offset = (page - 1) * page_size
        page_items = matched[offset : offset + page_size]

        return CentralQualificationListResponse(
            items=page_items,
            total=total,
            page=page,
            page_size=page_size,
            pages=pages,
            has_next=(offset + page_size) < total,
            disclaimer=self._bundle.get("disclaimer") or INDEPENDENT_APP_DISCLAIMER,
        )
