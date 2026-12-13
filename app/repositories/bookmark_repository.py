"""Kullanıcı favorileri (user_bookmarks) için sahiplik-kısıtlı veri erişim katmanı."""
from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Listing, UserBookmark


class BookmarkRepository:
    """Tüm sorgular kesinlikle user_id ile sınırlandırılır (IDOR koruması)."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_bookmarked_listing_ids(
        self,
        user_id: uuid.UUID,
        listing_ids: Sequence[int] | None = None,
    ) -> set[int]:
        stmt = select(UserBookmark.listing_id).where(UserBookmark.user_id == user_id)
        if listing_ids is not None:
            if not listing_ids:
                return set()
            stmt = stmt.where(UserBookmark.listing_id.in_(list(listing_ids)))
        return set(self._db.scalars(stmt).all())

    def get_by_user_and_listing(
        self,
        user_id: uuid.UUID,
        listing_id: int,
    ) -> UserBookmark | None:
        stmt = select(UserBookmark).where(
            UserBookmark.user_id == user_id,
            UserBookmark.listing_id == listing_id,
        )
        return self._db.scalars(stmt).first()

    def list_for_user(
        self,
        user_id: uuid.UUID,
        *,
        offset: int,
        limit: int,
    ) -> tuple[list[tuple[UserBookmark, Listing]], int]:
        total = (
            self._db.scalar(
                select(func.count(UserBookmark.id)).where(UserBookmark.user_id == user_id)
            )
            or 0
        )
        stmt = (
            select(UserBookmark, Listing)
            .join(Listing, UserBookmark.listing_id == Listing.id)
            .where(UserBookmark.user_id == user_id)
            .order_by(UserBookmark.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        rows = [(bm, lst) for bm, lst in self._db.execute(stmt).all()]
        return rows, int(total)

    def create(
        self,
        *,
        user_id: uuid.UUID,
        listing_id: int,
        note: str,
    ) -> UserBookmark:
        bm = UserBookmark(
            user_id=user_id,
            listing_id=listing_id,
            note=note,
        )
        self._db.add(bm)
        self._db.flush()
        return bm

    def delete(self, bookmark: UserBookmark) -> None:
        self._db.delete(bookmark)
        self._db.flush()
