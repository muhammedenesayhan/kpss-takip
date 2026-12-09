"""Kalıcı güvenlik denetim günlüğü (audit log) servis katmanı.

Hiçbir denetim kaydına parola, Argon2 hash, JWT, refresh token veya gizli anahtar yazılmaz.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.logging import mask_sensitive_text, request_id_ctx
from app.models import SecurityAuditLog
from app.repositories.audit_repository import AuditRepository


class AuditService:
    """Kritik güvenlik olaylarını maskelenmiş ve yapısal biçimde kaydeder."""

    def __init__(self, db: Session) -> None:
        self._repo = AuditRepository(db)

    def record(
        self,
        *,
        event_type: str,
        status: str,
        actor_user_id: str | None = None,
        target_user_id: str | None = None,
        ip_address: str | None = None,
        detail_safe: str = "",
    ) -> SecurityAuditLog:
        sanitized_detail = mask_sensitive_text(detail_safe or "").strip()[:255]
        safe_ip = (ip_address or "").strip()[:64] or None
        req_id = (request_id_ctx.get("-") or "-")[:64]

        entry = SecurityAuditLog(
            event_type=event_type[:64],
            actor_user_id=str(actor_user_id)[:36] if actor_user_id else None,
            target_user_id=str(target_user_id)[:36] if target_user_id else None,
            ip_address=safe_ip,
            request_id=req_id,
            status=status[:20],
            detail_safe=sanitized_detail,
            created_at=datetime.now(timezone.utc),
        )
        return self._repo.add(entry)
