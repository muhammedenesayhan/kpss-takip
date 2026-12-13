"""Hatalı ilan bildirimi oluşturma ve admin moderasyon servis katmanı."""
from __future__ import annotations

import hashlib
import math
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, NotFoundError
from app.models import (
    ADMIN_UPDATABLE_REPORT_STATUSES,
    ALLOWED_REPORT_REASONS,
    REPORT_STATUS_OPEN,
    Listing,
    ListingReport,
    User,
)
from app.repositories.listing_repository import ListingRepository
from app.repositories.report_repository import ReportRepository
from app.schemas.report import (
    AdminReportItemResponse,
    AdminReportListResponse,
    ListingReportCreateResponse,
)
from app.services.audit_service import AuditService

REPORT_CREATED_MESSAGE = "Bildiriminiz alındı. İnceleme için teşekkür ederiz."


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def hash_client_ip(client_ip: str | None) -> str:
    """İstemci IP adresini veritabanında saklamak için geri döndürülemez SHA-256 özetine çevirir."""
    normalized = (client_ip or "unknown").strip() or "unknown"
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _serialize_admin_report(report: ListingReport, listing: Listing) -> AdminReportItemResponse:
    created_utc = _as_utc(report.created_at) or _utcnow()
    return AdminReportItemResponse(
        id=report.id,
        listing_id=report.listing_id,
        listing_title=listing.title or "",
        listing_institution=listing.institution or "",
        user_id=report.user_id,
        reason=report.reason,  # type: ignore[arg-type]
        note=report.note or "",
        status=report.status,  # type: ignore[arg-type]
        created_at=created_utc,
        reviewed_at=_as_utc(report.reviewed_at),
    )


class ReportService:
    """Kullanıcı ilan hata bildirimleri ve yönetici inceleme iş mantığı."""

    def __init__(self, db: Session) -> None:
        self._db = db
        self._listings = ListingRepository(db)
        self._reports = ReportRepository(db)
        self._audit = AuditService(db)

    def create_report(
        self,
        *,
        listing_id: int,
        reason: str,
        note: str = "",
        client_ip: str = "unknown",
        user_id: uuid.UUID | None = None,
    ) -> ListingReportCreateResponse:
        if reason not in ALLOWED_REPORT_REASONS:
            raise BadRequestError("Geçersiz bildirim nedeni.")

        listing = self._listings.get_visible_by_id(listing_id, include_uncertain=True)
        if listing is None:
            raise NotFoundError("İstenen ilan bulunamadı.")

        now = _utcnow()
        clean_note = (note or "").replace("\x00", "").strip()[:500]
        report = ListingReport(
            listing_id=listing.id,
            user_id=user_id,
            reason=reason,
            note=clean_note,
            ip_hash=hash_client_ip(client_ip),
            status=REPORT_STATUS_OPEN,
            created_at=now,
        )
        self._reports.add(report)
        self._db.flush()

        # KVKK / PII-free denetim kaydı: ham IP, e-posta veya serbest metin not yazılmaz
        self._audit.record(
            event_type="listing_reported",
            status="success",
            actor_user_id=str(user_id) if user_id is not None else None,
            ip_address=None,
            detail_safe=f"listing_id={listing.id} reason={reason} report_id={report.id}",
        )
        self._db.commit()
        self._db.refresh(report)

        return ListingReportCreateResponse(
            id=report.id,
            listing_id=report.listing_id,
            reason=report.reason,  # type: ignore[arg-type]
            status=report.status,  # type: ignore[arg-type]
            created_at=_as_utc(report.created_at) or now,
            message=REPORT_CREATED_MESSAGE,
        )

    def list_reports(
        self,
        *,
        page: int = 1,
        limit: int = 20,
        status: str | None = None,
        reason: str | None = None,
    ) -> AdminReportListResponse:
        rows, total = self._reports.list_paginated(
            page=page,
            limit=limit,
            status=status,
            reason=reason,
        )
        pages = math.ceil(total / limit) if total > 0 else 0
        items = [_serialize_admin_report(report, listing) for report, listing in rows]
        return AdminReportListResponse(
            items=items,
            total=total,
            page=page,
            limit=limit,
            pages=pages,
            has_next=(page < pages),
        )

    def update_report_status(
        self,
        *,
        actor: User,
        report_id: uuid.UUID,
        new_status: str,
    ) -> AdminReportItemResponse:
        if new_status not in ADMIN_UPDATABLE_REPORT_STATUSES:
            raise BadRequestError("Geçersiz bildirim durumu.")

        pair = self._reports.get_with_listing(report_id)
        if pair is None:
            raise NotFoundError("İstenen bildirim bulunamadı.")

        report, listing = pair
        old_status = report.status
        report.status = new_status
        report.reviewed_at = _utcnow()

        self._audit.record(
            event_type="listing_report_updated",
            status="success",
            actor_user_id=str(actor.id),
            ip_address=None,
            detail_safe=(
                f"report_id={report.id} listing_id={report.listing_id} "
                f"status={old_status}->{new_status}"
            ),
        )
        self._db.commit()
        self._db.refresh(report)
        return _serialize_admin_report(report, listing)
