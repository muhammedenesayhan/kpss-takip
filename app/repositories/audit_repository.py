"""Güvenlik denetim kayıtları (security_audit_logs) veritabanı erişim katmanı."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import SecurityAuditLog


class AuditRepository:
    """SecurityAuditLog kayıtlarını veritabanına ekler."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def add(self, entry: SecurityAuditLog) -> SecurityAuditLog:
        self._db.add(entry)
        return entry
