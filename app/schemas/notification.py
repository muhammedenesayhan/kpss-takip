"""Uygulama içi bildirim geçmişi (push_deliveries) Pydantic v2 şemaları.

GÜVENLİK:
- fcm_token, fcm_message_id, dedup_key ve dahili hata metinleri istemciye döndürülmez.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class NotificationItemResponse(BaseModel):
    """Tekil bildirim geçmişi öğesi (hassas/dahili alanlar hariç)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    listing_id: int | None = None
    event_type: str
    title: str
    body: str
    status: str
    sent_at: datetime | None = None
    claimed_at: datetime


class NotificationListResponse(BaseModel):
    """GET /api/v1/notifications sayfalanmış yanıt şeması."""

    items: list[NotificationItemResponse]
    total: int = Field(..., ge=0)
    page: int = Field(..., ge=1)
    limit: int = Field(..., ge=1, le=50)
    pages: int = Field(..., ge=0)
    has_next: bool
