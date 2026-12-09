"""Kullanıcı bildirim geçmişi (push_deliveries) veritabanı erişim katmanı."""
from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import PushDelivery


class NotificationRepository:
    """PushDelivery tablosundan yalnızca ilgili kullanıcının bildirim geçmişini okur."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def list_for_user_paginated(
        self,
        user_id: uuid.UUID,
        *,
        page: int = 1,
        limit: int = 20,
    ) -> tuple[list[PushDelivery], int]:
        total = int(
            self._db.execute(
                select(func.count(PushDelivery.id)).where(PushDelivery.user_id == user_id)
            ).scalar_one()
        )
        offset = (page - 1) * limit
        stmt = (
            select(PushDelivery)
            .where(PushDelivery.user_id == user_id)
            .order_by(PushDelivery.claimed_at.desc(), PushDelivery.id.desc())
            .offset(offset)
            .limit(limit)
        )
        items = list(self._db.scalars(stmt).all())
        return items, total
