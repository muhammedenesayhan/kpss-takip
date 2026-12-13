"""Veritabanı bağlantısı (PostgreSQL üretim + SQLite geliştirme/test).

- Üretimde (APP_ENV=production) PostgreSQL bağlantısı havuzlu (connection pooling)
  olarak yapılandırılır ve Base.metadata.create_all() otomatik şema oluşturma
  amacıyla KULLANILMAZ; şema yönetimi Alembic ile yapılır.
- Hata mesajlarında veritabanı parolası maskelenir.
"""
from __future__ import annotations

import logging
from contextlib import contextmanager

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import StaticPool

from .config import (
    DatabaseConfigurationError,
    Settings,
    get_settings,
    mask_database_url,
    resolve_database_url,
)

logger = logging.getLogger(__name__)

CORE_TABLES: tuple[str, ...] = (
    "listings",
    "processed_documents",
    "scan_runs",
    "source_status",
    "email_logs",
)


class DatabaseConnectionError(RuntimeError):
    """Veritabanı sunucusuna bağlanılamadığında güvenli (parolasız) hata fırlatır."""


class Base(DeclarativeBase):
    pass


def is_sqlite_url(url: str) -> bool:
    return (url or "").strip().lower().startswith("sqlite")


def is_postgres_url(url: str) -> bool:
    return (url or "").strip().lower().startswith("postgresql")


def create_db_engine(
    database_url: str | None = None,
    *,
    settings: Settings | None = None,
) -> Engine:
    """SQLite veya PostgreSQL için uygun havuz ve bağlantı ayarlarıyla SQLAlchemy Engine üretir."""
    cfg = settings or get_settings()
    if database_url is not None:
        url = resolve_database_url(database_url, app_env=cfg.app_env)
    else:
        url = cfg.database_url

    if is_sqlite_url(url):
        is_memory = url in {"sqlite:///:memory:", "sqlite://"}
        kwargs: dict = {
            "future": True,
            "echo": cfg.db_echo,
            "pool_pre_ping": True,
            "connect_args": {"check_same_thread": False, "timeout": 30},
        }
        if is_memory:
            kwargs["poolclass"] = StaticPool
        eng = create_engine(url, **kwargs)

        @event.listens_for(eng, "connect")
        def _sqlite_pragmas(dbapi_conn, _):  # pragma: no cover
            cur = dbapi_conn.cursor()
            if not is_memory:
                cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

        return eng

    if is_postgres_url(url):
        return create_engine(
            url,
            future=True,
            echo=cfg.db_echo,
            pool_pre_ping=True,
            pool_size=cfg.db_pool_size,
            max_overflow=cfg.db_max_overflow,
            pool_timeout=cfg.db_pool_timeout,
            pool_recycle=cfg.db_pool_recycle,
            connect_args={"connect_timeout": cfg.db_connect_timeout},
        )

    raise DatabaseConfigurationError(
        f"Desteklenmeyen veritabanı sürücüsü: {mask_database_url(url)}"
    )


def check_db_connection(target_engine: Engine | None = None) -> tuple[bool, str]:
    """Veritabanı bağlantısını doğrular; hata durumunda parolayı gizleyerek mesaj döndürür."""
    eng = target_engine or engine
    safe_url = mask_database_url(str(eng.url))
    try:
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, eng.dialect.name
    except SQLAlchemyError as exc:
        msg = f"Veritabanı bağlantısı başarısız ({safe_url}): {exc.__class__.__name__}"
        logger.error(msg)
        return False, msg
    except Exception as exc:  # pragma: no cover - savunmacı koruma
        msg = f"Beklenmeyen veritabanı bağlantı hatası ({safe_url}): {exc.__class__.__name__}"
        logger.error(msg)
        return False, msg


def verify_schema_ready(
    target_engine: Engine | None = None,
    *,
    require_alembic: bool = False,
) -> tuple[bool, list[str]]:
    """Beklenen temel tabloların (ve üretimde alembic_version tablosunun) varlığını kontrol eder."""
    eng = target_engine or engine
    existing = set(inspect(eng).get_table_names())
    required = list(CORE_TABLES)
    if require_alembic:
        required.append("alembic_version")
    missing = [t for t in required if t not in existing]
    return len(missing) == 0, missing


engine = create_db_engine()
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, future=True)


def configure_database(
    database_url: str | None = None,
    *,
    settings: Settings | None = None,
) -> Engine:
    """Aktif modül engine ve SessionLocal nesnelerini yeni veritabanına yeniden bağlar."""
    global engine, SessionLocal
    try:
        engine.dispose()
    except Exception:
        pass
    engine = create_db_engine(database_url=database_url, settings=settings)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    return engine


def init_db(
    target_engine: Engine | None = None,
    *,
    settings: Settings | None = None,
) -> None:
    """Veritabanını başlangıçta doğrular.

    - Üretim ortamında (APP_ENV=production) veya AUTO_CREATE_TABLES=false iken
      Base.metadata.create_all() ÇAĞRILMAZ; bağlantıyı ve Alembic şema durumunu
      doğrular, şema eksikse açık hata fırlatır.
    - Geliştirme/test ortamında (AUTO_CREATE_TABLES=true) geriye dönük uyumluluk
      için eksik tabloları oluşturur.
    """
    from . import models  # noqa: F401  (ORM metadata kaydı)

    cfg = settings or get_settings()
    eng = target_engine or engine

    ok, detail = check_db_connection(eng)
    if not ok:
        raise DatabaseConnectionError(detail)

    if cfg.is_production or not cfg.auto_create_tables:
        ready, missing = verify_schema_ready(eng, require_alembic=cfg.is_production)
        if not ready:
            raise RuntimeError(
                "Veritabanı şeması hazır değil (eksik tablolar: "
                + ", ".join(missing)
                + "). Üretim ortamında Base.metadata.create_all() kullanılmaz; "
                + "lütfen önce 'alembic upgrade head' komutunu çalıştırın."
            )
        logger.info(
            "Veritabanı bağlantısı ve Alembic şeması doğrulandı (%s).",
            mask_database_url(str(eng.url)),
        )
        return

    Base.metadata.create_all(eng)


@contextmanager
def session_scope(target_engine: Engine | None = None):
    if target_engine is not None:
        s = sessionmaker(bind=target_engine, expire_on_commit=False, future=True)()
    else:
        s = SessionLocal()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()
