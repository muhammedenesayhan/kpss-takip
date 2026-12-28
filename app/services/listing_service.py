"""İlan listeleme, filtreleme, delta senkronizasyon, detay ve meta veri servisi."""
from __future__ import annotations

import math
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models import (
    ATTENTION,
    ST_ACTIVE,
    ST_CANCELLED,
    ST_EXPIRED,
    ST_REMOVED,
    ST_UPCOMING,
    Listing,
)
from app.repositories.bookmark_repository import BookmarkRepository
from app.repositories.listing_repository import ListingRepository
from app.schemas.listing import (
    INDEPENDENT_APP_DISCLAIMER,
    OFFICIAL_SOURCE_UNVERIFIED_NOTICE,
    OFFICIAL_SOURCE_VERIFIED_NOTICE,
    ListingDetailResponse,
    ListingListResponse,
    ListingSummaryResponse,
    MetaCountsResponse,
    MetaLastScanResponse,
    MetaResponse,
    MetaSourcesSummaryResponse,
)
from app.services.institution_names import normalize_institution_name
from app.services.listing_enrichment import TURKIYE_GENELI_LABEL, listing_quota
from app.utils import PROVINCES_81, tr_ascii_key, tr_lower

_ISTANBUL_TZ = ZoneInfo("Europe/Istanbul")
_ACTIVE_STATUSES = frozenset({ST_ACTIVE, ST_UPCOMING})
_PAST_STATUSES = frozenset({ST_EXPIRED, ST_CANCELLED, ST_REMOVED})
_PROVINCE_LOWER_MAP: dict[str, str] = {tr_lower(p): p for p in PROVINCES_81}
_PROVINCE_LOWER_MAP[tr_lower(TURKIYE_GENELI_LABEL)] = TURKIYE_GENELI_LABEL
_PROVINCE_LOWER_MAP["turkiye geneli"] = TURKIYE_GENELI_LABEL


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _effective_updated_at(row: Listing) -> datetime | None:
    return _as_utc(row.updated_at) or _as_utc(row.last_seen_at) or _as_utc(row.first_seen_at)


def _local_time(value: datetime) -> datetime:
    """Kaynaklardaki saat dilimsiz başvuru tarihleri Türkiye saatidir."""
    return value.astimezone(_ISTANBUL_TZ) if value.tzinfo else value.replace(tzinfo=_ISTANBUL_TZ)


def effective_status(row: Listing, *, now_utc: datetime) -> str:
    """Tarama aralarında değişen tarihleri, iptal ve kaldırma bilgisini ezmeden uygula."""
    if row.status not in _ACTIVE_STATUSES:
        return row.status
    if row.end_date and _local_time(row.end_date) < now_utc:
        return ST_EXPIRED
    if row.start_date:
        return ST_UPCOMING if _local_time(row.start_date) > now_utc else ST_ACTIVE
    return row.status


def _compute_days_remaining(row: Listing, *, now_utc: datetime) -> int | None:
    if row.end_date is None or effective_status(row, now_utc=now_utc) not in _ACTIVE_STATUSES:
        return None
    return (_local_time(row.end_date).date() - now_utc.astimezone(_ISTANBUL_TZ).date()).days


def _matches_tab(row: Listing, tab: str, *, now_utc: datetime) -> bool:
    if tab == "all":
        return True
    status = effective_status(row, now_utc=now_utc)
    if tab == "past":
        return status in _PAST_STATUSES
    if status not in _ACTIVE_STATUSES:
        return False
    if tab == "open":
        return status == ST_ACTIVE
    if tab == "upcoming":
        return status == ST_UPCOMING
    if tab == "new":
        first_seen = _as_utc(row.first_seen_at)
        return first_seen is not None and first_seen >= (now_utc - timedelta(hours=48))
    if tab in {"approaching", "urgent"}:
        days = _compute_days_remaining(row, now_utc=now_utc)
        return status == ST_ACTIVE and days is not None and days <= (3 if tab == "approaching" else 1)
    if tab == "nokpss":
        return ("NONE" in row.kpss_codes) or (row.kpss_required == "no")
    if tab == "attention":
        return bool(row.has_special_conditions) or row.eligibility == ATTENTION
    return True


def serialize_listing_summary(
    row: Listing,
    *,
    now_utc: datetime | None = None,
    is_bookmarked: bool = False,
) -> ListingSummaryResponse:
    """Listing ORM satırını standart özet şemasına dönüştürür."""
    ref_now = now_utc or datetime.now(timezone.utc)
    return ListingSummaryResponse(
        id=row.id,
        uid=row.uid,
        source=row.source,
        institution=row.institution,
        title=row.title,
        position_summary=row.position_summary,
        total_count=listing_quota(row),
        locations=row.locations,
        provinces=row.provinces,
        kpss_type=row.kpss_type,
        kpss_codes=row.kpss_codes,
        education_levels=row.education_levels,
        min_score=row.min_score,
        min_score_numeric=row.min_score_numeric,
        kpss_required=row.kpss_required,
        has_special_conditions=bool(row.has_special_conditions),
        status=effective_status(row, now_utc=ref_now),
        eligibility=row.eligibility,
        eligibility_label=row.eligibility_label,
        verified=bool(row.verified),
        published_date=row.published_date,
        start_date=row.start_date,
        end_date=row.end_date,
        days_remaining=_compute_days_remaining(row, now_utc=ref_now),
        official_url=row.official_url,
        apply_url=row.apply_url,
        updated_at=_as_utc(row.updated_at),
        is_bookmarked=is_bookmarked,
    )


def filter_listing_rows(
    *,
    rows: list[Listing],
    now_utc: datetime,
    tab: str,
    city: str | None,
    include_nationwide: bool,
    kpss_type: str | None,
    max_min_score: float | None,
    include_special: bool,
    q: str | None,
    institution: str | None = None,
    exact_institution: bool = False,
    updated_since: datetime | None = None,
) -> list[Listing]:
    """Liste ve kurum görünümlerinin aynı adayları seçmesini sağlar."""
    city_low: str | None = None
    city_canonical: str | None = None
    if city and city.strip():
        city_low = tr_lower(city.strip())
        city_canonical = _PROVINCE_LOWER_MAP.get(city_low)

    inst_low = tr_lower(institution.strip()) if institution and institution.strip() else None
    if exact_institution and inst_low:
        inst_low = tr_lower(normalize_institution_name(institution))
    kpss_code = kpss_type.strip().upper() if kpss_type and kpss_type.strip() else None
    q_low = tr_ascii_key(q) or tr_lower((q or "").strip())
    since_utc = _as_utc(updated_since)

    filtered: list[Listing] = []
    for row in rows:
        if not _matches_tab(row, tab, now_utc=now_utc):
            continue

        if city_low is not None:
            provs = row.provinces
            provs_low = {tr_lower(p) for p in provs}
            is_nationwide = TURKIYE_GENELI_LABEL in provs or tr_lower(TURKIYE_GENELI_LABEL) in provs_low
            matched_city = (
                (city_canonical is not None and city_canonical in provs)
                or city_low in provs_low
                or city_low in tr_lower(row.locations or "")
            )
            if not matched_city:
                if not (include_nationwide and is_nationwide):
                    continue

        if inst_low is not None:
            canonical = tr_lower(normalize_institution_name(row.institution))
            if exact_institution:
                if inst_low != canonical:
                    continue
            elif inst_low not in canonical and inst_low not in tr_lower(row.institution):
                continue

        if kpss_code is not None:
            codes = row.kpss_codes
            if kpss_code == "NONE":
                if "NONE" not in codes and row.kpss_required != "no":
                    continue
            elif kpss_code not in codes:
                continue

        if max_min_score is not None and row.kpss_required != "no" and "NONE" not in row.kpss_codes:
            if row.min_score_numeric is not None and row.min_score_numeric > max_min_score:
                continue

        if not include_special:
            if row.has_special_conditions or row.eligibility == ATTENTION:
                continue

        if q_low:
            fields = [
                row.title, row.institution, normalize_institution_name(row.institution),
                row.position_summary, row.locations, *row.provinces,
            ]
            for position in row.positions:
                if isinstance(position, dict):
                    fields.extend(str(position.get(key) or "") for key in
                                  ("title", "position", "unvan", "kadro", "name", "pozisyon"))
            if not any(q_low in tr_ascii_key(field) or q_low in tr_lower(field) for field in fields):
                continue

        if since_utc is not None:
            eff_upd = _effective_updated_at(row)
            if eff_upd is None or eff_upd < since_utc:
                continue

        filtered.append(row)

    return filtered


class ListingService:
    """İlan filtreleme, detay ve meta iş mantığı."""

    def __init__(self, db: Session) -> None:
        self._repo = ListingRepository(db)
        self._bookmarks = BookmarkRepository(db)

    def list_listings(
        self,
        *,
        tab: str = "active",
        city: str | None = None,
        include_nationwide: bool = True,
        institution: str | None = None,
        exact_institution: bool = False,
        kpss_type: str | None = None,
        max_min_score: float | None = None,
        include_special: bool = True,
        include_uncertain: bool = False,
        q: str | None = None,
        updated_since: datetime | None = None,
        sort: str = "deadline_asc",
        page: int = 1,
        limit: int = 20,
        user_id: uuid.UUID | None = None,
    ) -> ListingListResponse:
        now_utc = datetime.now(timezone.utc)
        rows = self._repo.list_master_candidates(include_uncertain=include_uncertain)

        filtered = filter_listing_rows(
            rows=rows, now_utc=now_utc, tab=tab, city=city, include_nationwide=include_nationwide,
            kpss_type=kpss_type, max_min_score=max_min_score, include_special=include_special,
            institution=institution, exact_institution=exact_institution, q=q, updated_since=updated_since,
        )

        if sort == "deadline_desc":
            filtered.sort(key=lambda r: (
                _local_time(r.end_date).timestamp() if r.end_date else float("-inf"), r.id
            ), reverse=True)
        elif sort == "newest":
            filtered.sort(
                key=lambda r: (
                    _as_utc(r.first_seen_at).timestamp() if r.first_seen_at else 0.0,
                    r.id,
                ),
                reverse=True,
            )
        elif sort == "updated_desc":
            filtered.sort(
                key=lambda r: (
                    _effective_updated_at(r).timestamp() if _effective_updated_at(r) else 0.0,
                    r.id,
                ),
                reverse=True,
            )
        else:
            # deadline_asc (varsayılan): en yakın son başvuru üstte, end_date NULL olanlar sonda
            filtered.sort(
                key=lambda r: (
                    r.end_date is None,
                    _local_time(r.end_date).timestamp() if r.end_date else float("inf"),
                    -(_as_utc(r.first_seen_at).timestamp() if r.first_seen_at else 0.0),
                    -r.id,
                )
            )

        total = len(filtered)
        pages = math.ceil(total / limit) if total > 0 else 0
        start = (page - 1) * limit
        page_rows = filtered[start : start + limit]

        bookmarked_ids: set[int] = set()
        if user_id is not None and page_rows:
            bookmarked_ids = self._bookmarks.get_bookmarked_listing_ids(
                user_id,
                [r.id for r in page_rows],
            )

        items = [
            serialize_listing_summary(
                r,
                now_utc=now_utc,
                is_bookmarked=(r.id in bookmarked_ids),
            )
            for r in page_rows
        ]
        return ListingListResponse(
            items=items,
            total=total,
            page=page,
            limit=limit,
            pages=pages,
            has_next=(page < pages),
            server_time_utc=now_utc,
            disclaimer=INDEPENDENT_APP_DISCLAIMER,
        )

    def tab_counts(
        self, tabs: dict[str, str], *, institution: str, city: str, q: str,
        kpss_type: str, max_min_score: float | None,
    ) -> dict[str, int]:
        """Sekme sayılarını seçili filtrelerle, sayfalamadan önce hesapla."""
        now = datetime.now(timezone.utc)
        rows = filter_listing_rows(
            rows=self._repo.list_master_candidates(), now_utc=now, tab="all",
            institution=institution, exact_institution=True, city=city, include_nationwide=True,
            q=q, kpss_type=kpss_type, max_min_score=max_min_score, include_special=True,
        )
        return {tab: sum(_matches_tab(row, tab, now_utc=now) for row in rows) for tab in tabs}

    def get_listing_detail(
        self,
        listing_id: int,
        *,
        include_raw_text: bool = False,
        user_id: uuid.UUID | None = None,
    ) -> ListingDetailResponse:
        row = self._repo.get_visible_by_id(listing_id, include_uncertain=True)
        if row is None:
            raise NotFoundError("İstenen ilan bulunamadı.")

        now_utc = datetime.now(timezone.utc)
        is_bm = False
        if user_id is not None:
            is_bm = self._bookmarks.get_by_user_and_listing(user_id, row.id) is not None

        summary = serialize_listing_summary(row, now_utc=now_utc, is_bookmarked=is_bm)
        notice = (
            OFFICIAL_SOURCE_VERIFIED_NOTICE
            if row.verified and row.official_url
            else OFFICIAL_SOURCE_UNVERIFIED_NOTICE
        )
        return ListingDetailResponse(
            **summary.model_dump(),
            education_req=row.education_req,
            age_req=row.age_req,
            special_conditions=row.special_conditions,
            application_method=row.application_method,
            discovered_via=row.discovered_via,
            eligibility_reasons=row.eligibility_reasons,
            verification_note=row.verification_note,
            positions=row.positions,
            first_seen_at=_as_utc(row.first_seen_at),
            last_seen_at=_as_utc(row.last_seen_at),
            raw_text=row.raw_text if include_raw_text else None,
            disclaimer=INDEPENDENT_APP_DISCLAIMER,
            official_source_notice=notice,
        )

    def get_meta(self) -> MetaResponse:
        now_utc = datetime.now(timezone.utc)
        rows = self._repo.list_master_candidates(include_uncertain=False)

        counts = MetaCountsResponse(
            active=sum(1 for r in rows if _matches_tab(r, "active", now_utc=now_utc)),
            new=sum(1 for r in rows if _matches_tab(r, "new", now_utc=now_utc)),
            approaching=sum(1 for r in rows if _matches_tab(r, "approaching", now_utc=now_utc)),
            urgent=sum(1 for r in rows if _matches_tab(r, "urgent", now_utc=now_utc)),
            nokpss=sum(1 for r in rows if _matches_tab(r, "nokpss", now_utc=now_utc)),
            attention=sum(1 for r in rows if _matches_tab(r, "attention", now_utc=now_utc)),
            past=sum(1 for r in rows if _matches_tab(r, "past", now_utc=now_utc)),
        )

        inst_set = {
            (r.institution or "").strip()
            for r in rows
            if effective_status(r, now_utc=now_utc) in _ACTIVE_STATUSES and (r.institution or "").strip()
        }
        institutions = sorted(inst_set, key=tr_lower)

        latest = self._repo.get_latest_scan_run()
        last_scan = (
            MetaLastScanResponse(
                id=latest.id,
                trigger=latest.trigger,
                status=latest.status,
                started_at=_as_utc(latest.started_at),
                finished_at=_as_utc(latest.finished_at),
                found_count=latest.found_count,
                new_count=latest.new_count,
                new_eligible_count=latest.new_eligible_count,
            )
            if latest is not None
            else None
        )

        sources = self._repo.list_source_statuses()
        healthy = sum(1 for s in sources if s.last_status == "ok")
        failing = sum(1 for s in sources if s.last_status in ("error", "blocked"))
        other = len(sources) - healthy - failing

        return MetaResponse(
            provinces=list(PROVINCES_81),
            kpss_types=["P94", "P93", "P3", "NONE"],
            institutions=institutions,
            counts=counts,
            last_scan=last_scan,
            sources_summary=MetaSourcesSummaryResponse(
                total=len(sources),
                healthy=healthy,
                failing=failing,
                other=other,
            ),
            server_time_utc=now_utc,
            disclaimer=INDEPENDENT_APP_DISCLAIMER,
        )
