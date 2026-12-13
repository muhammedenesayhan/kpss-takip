"""Hatalı ilan bildirimi (listing_reports) veri erişim katmanı."""
from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Listing, ListingReport


class ReportRepository:
    """listing_reports tablosu için CRUD ve sayfalanmış moderasyon sorguları."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def add(self, report: ListingReport) -> ListingReport:
        self._db.add(report)
        return report

    def get_by_id(self, report_id: uuid.UUID) -> ListingReport | None:
        return self._db.get(ListingReport, report_id)

    def get_with_listing(self, report_id: uuid.UUID) -> tuple[ListingReport, Listing] | None:
        stmt = (
            select(ListingReport, Listing)
            .join(Listing, ListingReport.listing_id == Listing.id)
            .where(ListingReport.id == report_id)
        )
        row = self._db.execute(stmt).first()
        if row is None:
            return None
        return row[0], row[1]

    def list_paginated(
        self,
        *,
        page: int = 1,
        limit: int = 20,
        status: str | None = None,
        reason: str | None = None,
    ) -> tuple[list[tuple[ListingReport, Listing]], int]:
        filters = []
        if status is not None:
            filters.append(ListingReport.status == status)
        if reason is not None:
            filters.append(ListingReport.reason == reason)

        count_stmt = select(func.count(ListingReport.id))
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int(self._db.scalar(count_stmt) or 0)

        stmt = (
            select(ListingReport, Listing)
            .join(Listing, ListingReport.listing_id == Listing.id)
            .order_by(ListingReport.created_at.desc(), ListingReport.id.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        )
        if filters:
            stmt = stmt.where(*filters)

        rows = [(r[0], r[1]) for r in self._db.execute(stmt).all()]
        return rows, total
