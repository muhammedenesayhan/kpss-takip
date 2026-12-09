"""Uygulama içi bildirim geçmişi (push_deliveries) servis katmanı."""
from __future__ import annotations

import math
import uuid

from sqlalchemy.orm import Session

from app.repositories.notification_repository import NotificationRepository
from app.schemas.notification import NotificationItemResponse, NotificationListResponse


class NotificationService:
    """Kullanıcıya özel sayfalanmış bildirim geçmişi okuma servisi."""

    def __init__(self, db: Session) -> None:
        self._repo = NotificationRepository(db)

    def list_notifications(
        self,
        user_id: uuid.UUID,
        *,
        page: int = 1,
        limit: int = 20,
    ) -> NotificationListResponse:
        rows, total = self._repo.list_for_user_paginated(user_id, page=page, limit=limit)
        pages = math.ceil(total / limit) if total > 0 else 0
        items = [NotificationItemResponse.model_validate(r) for r in rows]
        return NotificationListResponse(
            items=items,
            total=total,
            page=page,
            limit=limit,
            pages=pages,
            has_next=page < pages,
        )
