"""Kullanıcı favorileri (bookmarks) iş mantığı servisi — JWT + IDOR korumalı."""
from __future__ import annotations

import math
import uuid
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.repositories.bookmark_repository import BookmarkRepository
from app.repositories.listing_repository import ListingRepository
from app.schemas.bookmark import (
    BookmarkDeleteResponse,
    BookmarkItemResponse,
    BookmarkListResponse,
)
from app.services.listing_service import serialize_listing_summary


class BookmarkService:
    """Tüm işlemler yalnızca oturum açmış user_id sahipliğinde yürütülür."""

    def __init__(self, db: Session) -> None:
        self._db = db
        self._bookmarks = BookmarkRepository(db)
        self._listings = ListingRepository(db)

    def list_bookmarks(
        self,
        *,
        user_id: uuid.UUID,
        page: int = 1,
        limit: int = 20,
    ) -> BookmarkListResponse:
        now_utc = datetime.now(timezone.utc)
        offset = (page - 1) * limit
        rows, total = self._bookmarks.list_for_user(user_id, offset=offset, limit=limit)
        pages = math.ceil(total / limit) if total > 0 else 0

        items = [
            BookmarkItemResponse(
                id=bm.id,
                listing_id=bm.listing_id,
                note=bm.note,
                created_at=bm.created_at,
                listing=serialize_listing_summary(lst, now_utc=now_utc, is_bookmarked=True),
            )
            for bm, lst in rows
        ]
        return BookmarkListResponse(
            items=items,
            total=total,
            page=page,
            limit=limit,
            pages=pages,
            has_next=(page < pages),
        )

    def create_bookmark(
        self,
        *,
        user_id: uuid.UUID,
        listing_id: int,
        note: str = "",
    ) -> BookmarkItemResponse:
        listing = self._listings.get_visible_by_id(listing_id, include_uncertain=True)
        if listing is None:
            raise NotFoundError("Favorilenmek istenen ilan bulunamadı.")

        existing = self._bookmarks.get_by_user_and_listing(user_id, listing_id)
        if existing is not None:
            raise ConflictError("Bu ilan zaten favorilerinizde bulunuyor.")

        try:
            bm = self._bookmarks.create(user_id=user_id, listing_id=listing_id, note=note)
            self._db.commit()
        except IntegrityError as exc:
            self._db.rollback()
            raise ConflictError("Bu ilan zaten favorilerinizde bulunuyor.") from exc

        now_utc = datetime.now(timezone.utc)
        return BookmarkItemResponse(
            id=bm.id,
            listing_id=bm.listing_id,
            note=bm.note,
            created_at=bm.created_at,
            listing=serialize_listing_summary(listing, now_utc=now_utc, is_bookmarked=True),
        )

    def update_bookmark(
        self,
        *,
        user_id: uuid.UUID,
        listing_id: int,
        note: str,
    ) -> BookmarkItemResponse:
        bm = self._bookmarks.get_by_user_and_listing(user_id, listing_id)
        if bm is None:
            raise NotFoundError("Güncellenmek istenen favori kaydı bulunamadı.")

        bm.note = note
        self._db.commit()
        listing = bm.listing
        now_utc = datetime.now(timezone.utc)
        return BookmarkItemResponse(
            id=bm.id,
            listing_id=bm.listing_id,
            note=bm.note,
            created_at=bm.created_at,
            listing=serialize_listing_summary(listing, now_utc=now_utc, is_bookmarked=True),
        )

    def delete_bookmark(
        self,
        *,
        user_id: uuid.UUID,
        listing_id: int,
    ) -> BookmarkDeleteResponse:
        bm = self._bookmarks.get_by_user_and_listing(user_id, listing_id)
        if bm is None:
            raise NotFoundError("Silinmek istenen favori kaydı bulunamadı.")

        self._bookmarks.delete(bm)
        self._db.commit()
        return BookmarkDeleteResponse(
            message="İlan favorilerden kaldırıldı.",
            listing_id=listing_id,
        )
