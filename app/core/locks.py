"""Dağıtık tarama kilidi (PostgreSQL pg_try_advisory_lock + SQLite yerel fallback).

Çoklu Uvicorn worker, birden fazla sunucu konteyneri veya eşzamanlı GitHub Actions +
APScheduler çalışması durumunda aynı anda iki taramanın çakışmasını önler.

Tasarım:
- PostgreSQL: Dedicated AUTOCOMMIT veritabanı oturumu (Connection) üzerinde
  deterministik 64-bit anahtarla pg_try_advisory_lock(lock_key) alınır;
  işlem sonunda veya herhangi bir istisnada finally bloğunda pg_advisory_unlock
  çalıştırılır ve bağlantı kapatılır (idle-in-transaction oluşmaz).
- SQLite (yerel geliştirme/test): Veritabanı hedefi + kilit adına bağlı thread-safe
  threading.Lock fallback mekanizması kullanılır.
"""
from __future__ import annotations

import hashlib
import logging
import struct
import threading
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

import app.db as db_module

logger = logging.getLogger(__name__)

DEFAULT_SCAN_LOCK_NAME = "kamu_firsat:full_scan_lock"


def compute_advisory_lock_key(lock_name: str) -> int:
    """Kilit adından PostgreSQL bigint aralığında deterministik 64-bit imzalı anahtar üretir."""
    digest = hashlib.sha256(lock_name.encode("utf-8")).digest()
    return struct.unpack(">q", digest[:8])[0]


def split_advisory_lock_key(lock_key: int) -> tuple[int, int]:
    """64-bit advisory lock anahtarını pg_locks (classid, objid) unsigned 32-bit çiftine böler."""
    unsigned = lock_key & 0xFFFFFFFFFFFFFFFF
    return (unsigned >> 32) & 0xFFFFFFFF, unsigned & 0xFFFFFFFF


DEFAULT_SCAN_LOCK_KEY = compute_advisory_lock_key(DEFAULT_SCAN_LOCK_NAME)

_LOCAL_LOCKS_GUARD = threading.Lock()
_LOCAL_LOCKS: dict[tuple[str, str], threading.Lock] = {}


def _get_local_lock(lock_name: str, engine_key: str) -> threading.Lock:
    key = (lock_name, engine_key)
    with _LOCAL_LOCKS_GUARD:
        lock = _LOCAL_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _LOCAL_LOCKS[key] = lock
        return lock


def _resolve_engine(engine: Engine | None) -> Engine:
    return engine if engine is not None else db_module.engine


class LockNotAcquiredError(RuntimeError):
    """Dağıtık tarama kilidi başka bir süreç veya bağlantı tarafından tutulduğunda fırlatılabilir."""


class DistributedScanLock:
    """PostgreSQL advisory lock + SQLite threading.Lock uyumlu dağıtık kilit."""

    def __init__(
        self,
        engine: Engine | None = None,
        *,
        lock_name: str = DEFAULT_SCAN_LOCK_NAME,
        lock_key: int | None = None,
    ) -> None:
        self._explicit_engine = engine
        self.lock_name = lock_name
        self.lock_key = lock_key if lock_key is not None else compute_advisory_lock_key(lock_name)
        self._acquired: bool = False
        self._backend: str = "unknown"
        self._pg_conn: Connection | None = None
        self._local_lock: threading.Lock | None = None

    @property
    def acquired(self) -> bool:
        return self._acquired

    @property
    def backend(self) -> str:
        return self._backend

    def acquire(self) -> bool:
        """Kilidi bloklamadan almaya çalışır; alınamazsa False döner."""
        if self._acquired:
            return True

        target_engine = _resolve_engine(self._explicit_engine)
        dialect_name = (target_engine.dialect.name or "").lower()

        if dialect_name == "postgresql":
            self._backend = "postgresql"
            conn = target_engine.connect().execution_options(isolation_level="AUTOCOMMIT")
            try:
                got_lock = bool(
                    conn.execute(
                        text("SELECT pg_try_advisory_lock(:lock_key)"),
                        {"lock_key": self.lock_key},
                    ).scalar()
                )
            except Exception:
                conn.close()
                raise

            if got_lock:
                self._pg_conn = conn
                self._acquired = True
                logger.debug(
                    "PostgreSQL dağıtık tarama kilidi alındı (lock_name=%s, lock_key=%s).",
                    self.lock_name,
                    self.lock_key,
                )
                return True

            conn.close()
            logger.info(
                "PostgreSQL dağıtık tarama kilidi başka bir oturumda aktif (lock_name=%s, lock_key=%s).",
                self.lock_name,
                self.lock_key,
            )
            return False

        # SQLite ve diğer tek süreçli yerel geliştirme/test motorları için fallback
        self._backend = dialect_name or "sqlite"
        engine_key = str(target_engine.url)
        local_lock = _get_local_lock(self.lock_name, engine_key)
        if local_lock.acquire(blocking=False):
            self._local_lock = local_lock
            self._acquired = True
            logger.debug(
                "Yerel süreç tarama kilidi alındı (backend=%s, lock_name=%s).",
                self._backend,
                self.lock_name,
            )
            return True

        logger.info(
            "Yerel süreç tarama kilidi zaten aktif (backend=%s, lock_name=%s).",
            self._backend,
            self.lock_name,
        )
        return False

    def release(self) -> None:
        """Kilidi güvenli ve idempotent biçimde serbest bırakır (bağlantı sızıntısı yapmaz)."""
        if not self._acquired:
            return

        if self._pg_conn is not None:
            conn = self._pg_conn
            self._pg_conn = None
            self._acquired = False
            try:
                unlocked = bool(
                    conn.execute(
                        text("SELECT pg_advisory_unlock(:lock_key)"),
                        {"lock_key": self.lock_key},
                    ).scalar()
                )
                logger.debug(
                    "PostgreSQL dağıtık tarama kilidi bırakıldı (lock_key=%s, unlocked=%s).",
                    self.lock_key,
                    unlocked,
                )
            except Exception:
                logger.exception(
                    "pg_advisory_unlock çağrısında hata oluştu; bağlantı kapatılarak kilit düşürülüyor (lock_key=%s).",
                    self.lock_key,
                )
            finally:
                try:
                    conn.close()
                except Exception:
                    pass
            return

        if self._local_lock is not None:
            local_lock = self._local_lock
            self._local_lock = None
            self._acquired = False
            try:
                local_lock.release()
            except RuntimeError:
                pass
            logger.debug(
                "Yerel süreç tarama kilidi bırakıldı (backend=%s, lock_name=%s).",
                self._backend,
                self.lock_name,
            )
            return

        self._acquired = False

    def __enter__(self) -> DistributedScanLock:
        self.acquire()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.release()


@contextmanager
def acquire_scan_lock(
    engine: Engine | None = None,
    *,
    lock_name: str = DEFAULT_SCAN_LOCK_NAME,
    lock_key: int | None = None,
) -> Iterator[DistributedScanLock]:
    """Dağıtık tarama kilidi için context manager (hata durumunda da mutlaka serbest bırakır)."""
    lock = DistributedScanLock(engine=engine, lock_name=lock_name, lock_key=lock_key)
    lock.acquire()
    try:
        yield lock
    finally:
        lock.release()


def is_scan_lock_held(
    engine: Engine | None = None,
    *,
    lock_name: str = DEFAULT_SCAN_LOCK_NAME,
    lock_key: int | None = None,
) -> bool:
    """Tarama kilidinin (PostgreSQL pg_locks veya SQLite yerel kilit) şu an tutulup tutulmadığını kontrol eder."""
    target_engine = _resolve_engine(engine)
    dialect_name = (target_engine.dialect.name or "").lower()
    resolved_key = lock_key if lock_key is not None else compute_advisory_lock_key(lock_name)

    if dialect_name == "postgresql":
        classid, objid = split_advisory_lock_key(resolved_key)
        try:
            with target_engine.connect() as conn:
                return bool(
                    conn.execute(
                        text(
                            "SELECT EXISTS ("
                            "  SELECT 1 FROM pg_locks "
                            "  WHERE locktype = 'advisory' "
                            "    AND database = (SELECT oid FROM pg_database WHERE datname = current_database()) "
                            "    AND objsubid = 1 "
                            "    AND classid = CAST(:classid AS oid) "
                            "    AND objid = CAST(:objid AS oid) "
                            "    AND granted = true"
                            ")"
                        ),
                        {"classid": classid, "objid": objid},
                    ).scalar()
                )
        except Exception:
            logger.warning("PostgreSQL kilit durumu sorgulanamadı; False dönülüyor.", exc_info=True)
            return False

    local_lock = _get_local_lock(lock_name, str(target_engine.url))
    return local_lock.locked()
