"""Veritabanı sağlık kontrolü repository katmanı."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import mask_database_url

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DatabasePingResult:
    """SELECT 1 sağlık yoklaması sonucu (hassas bilgi içermez)."""

    connected: bool
    engine_name: str
    latency_ms: float


class HealthRepository:
    """Veritabanına salt okunur bağlantı doğrulama sorguları çalıştırır."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def ping(self) -> DatabasePingResult:
        started = time.perf_counter()
        dialect_name = self._engine.dialect.name
        try:
            with self._engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
            return DatabasePingResult(
                connected=True,
                engine_name=dialect_name,
                latency_ms=elapsed_ms,
            )
        except (SQLAlchemyError, Exception) as exc:
            elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
            safe_url = mask_database_url(str(self._engine.url))
            logger.error(
                "Veritabanı sağlık kontrolü başarısız (%s): %s",
                safe_url,
                exc.__class__.__name__,
            )
            return DatabasePingResult(
                connected=False,
                engine_name=dialect_name,
                latency_ms=elapsed_ms,
            )
