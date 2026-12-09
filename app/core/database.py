"""FastAPI veritabanı oturum ve bağlantı bağımlılıkları.

Aşama 1'de oluşturulan app.db motoru ve havuz yapılandırmasını yeniden yazmadan
FastAPI Depends() enjeksiyonuna uygun biçimde dışa aktarır.
"""
from __future__ import annotations

from collections.abc import Generator

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app import db as _db_module
from app.db import (
    CORE_TABLES,
    Base,
    DatabaseConnectionError,
    check_db_connection,
    configure_database,
    create_db_engine,
    init_db,
    is_postgres_url,
    is_sqlite_url,
    session_scope,
    verify_schema_ready,
)


def get_db_engine() -> Engine:
    """Aktif SQLAlchemy Engine nesnesini döndürür (testlerde override edilebilir)."""
    return _db_module.engine


def get_db() -> Generator[Session, None, None]:
    """Her API isteği için izole SQLAlchemy Session sağlar ve çıkışta kapatır."""
    session = _db_module.SessionLocal()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


__all__ = [
    "Base",
    "CORE_TABLES",
    "DatabaseConnectionError",
    "check_db_connection",
    "configure_database",
    "create_db_engine",
    "get_db",
    "get_db_engine",
    "init_db",
    "is_postgres_url",
    "is_sqlite_url",
    "session_scope",
    "verify_schema_ready",
]
