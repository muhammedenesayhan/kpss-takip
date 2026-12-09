"""İlan ve tarama meta verileri için veri erişim katmanı (ListingRepository)."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    ATTENTION,
    ELIGIBLE,
    INELIGIBLE,
    NOT_JOB,
    UNCERTAIN,
    Listing,
    ScanRun,
    SourceStatus,
)


class ListingRepository:
    """listings, scan_runs ve source_status tablolarına salt okunur API sorguları."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def list_master_candidates(self, *, include_uncertain: bool = False) -> list[Listing]:
        """Ana ilanları (duplicate_of IS NULL) uygunluk filtresiyle getirir (not_job/ineligible hariç)."""
        allowed = [ELIGIBLE, ATTENTION]
        if include_uncertain:
            allowed.append(UNCERTAIN)
        stmt = select(Listing).where(
            Listing.duplicate_of.is_(None),
            Listing.eligibility.in_(allowed),
        )
        return list(self._db.scalars(stmt).all())

    def get_visible_by_id(
        self,
        listing_id: int,
        *,
        include_uncertain: bool = True,
    ) -> Listing | None:
        """ID ile görünür bir ilanı getirir; not_job ve ineligible kayıtlarını dışlar."""
        row = self._db.get(Listing, listing_id)
        if row is None:
            return None
        if row.eligibility in (NOT_JOB, INELIGIBLE):
            return None
        if not include_uncertain and row.eligibility == UNCERTAIN:
            return None
        return row

    def get_latest_scan_run(self) -> ScanRun | None:
        stmt = select(ScanRun).order_by(ScanRun.id.desc()).limit(1)
        return self._db.scalars(stmt).first()

    def list_source_statuses(self) -> list[SourceStatus]:
        stmt = select(SourceStatus).order_by(SourceStatus.name.asc())
        return list(self._db.scalars(stmt).all())
