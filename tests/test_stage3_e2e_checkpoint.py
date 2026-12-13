"""Aşama 3.4 — Aşama 3 Kapanış E2E, Paylaşımlı Redis Rate Limit, Alembic 0001-0005 ve OpenAPI Testleri.

Kapsam:
1. Tam Aşama 3 yaşam döngüsü E2E testi (SQLite + İzole PostgreSQL 16):
   DistributedScanLock (çift bağlantı PG16) -> _upsert_listing -> yapısal alanlar &
   backfill idempotency -> /api/v1/meta -> /api/v1/listings (şehir/KPSS/puan/delta sync) ->
   /api/v1/listings/{id} -> JWT auth -> /api/v1/bookmarks + /api/v1/preferences + IDOR ->
   ENABLE_LEGACY_NOTIFICATIONS=false (0 dış ağ çağrısı).
2. Çoklu worker paylaşımlı RedisSlidingWindowStore testi (2 ayrı create_app() örneği ortak limit).
3. Redis bağlantı/zaman aşımı hatasında güvenli in-memory fallback + rediss:// parola maskeleme.
4. Alembic 0001 -> 0005 tam zincir doğrulaması (SQLite + PostgreSQL 16).
5. OpenAPI 23+ uç nokta denetimi (legacy SSR ve password_hash/token_hash sızıntısı sıfır).
"""
from __future__ import annotations

import json
import logging
import math
import os
import smtplib
import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
import redis
import requests
from alembic import command
from alembic.config import Config as AlembicConfig
from alembic.runtime.migration import MigrationContext
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text
from sqlalchemy.orm import sessionmaker

from app.config import LEGACY_NOTIFICATIONS_DISABLED_CODE
from app.core.config import clear_settings_cache, get_api_settings
from app.core.database import create_db_engine, get_db, get_db_engine
from app.core.locks import DistributedScanLock, acquire_scan_lock
from app.core.logging import mask_sensitive_text
from app.core.rate_limit import (
    InMemorySlidingWindowStore,
    RedisSlidingWindowStore,
    build_rate_limit_store,
)
from app.classifier import classify_listing
from app.main import create_app
from app.models import ELIGIBLE, INELIGIBLE, Listing, utcnow_naive
from app.pipeline import _upsert_listing, is_scan_running, run_full_scan
from app.schemas import RawListing
from scripts.backfill_listings_structured import run_backfill

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ALEMBIC_INI = PROJECT_ROOT / "alembic.ini"
HEAD_REV = "0008_add_listing_reports"
PREV_REV = "0007_add_auth_action_tokens"
ALL_STAGE3_TABLES = {
    "listings",
    "processed_documents",
    "scan_runs",
    "source_status",
    "email_logs",
    "users",
    "user_sessions",
    "security_audit_logs",
    "user_bookmarks",
    "user_preferences",
    "devices",
    "push_deliveries",
    "auth_action_tokens",
    "listing_reports",
}
TEST_JWT_SECRET = "stage3-4-checkpoint-e2e-jwt-secret-key-99887766554433221100"
_ISTANBUL_TZ = ZoneInfo("Europe/Istanbul")


def _make_alembic_config(db_url: str) -> AlembicConfig:
    cfg = AlembicConfig(str(ALEMBIC_INI))
    cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def _get_pg_test_url() -> str:
    url = os.getenv("TEST_POSTGRES_URL", "").strip()
    if not url:
        pytest.fail("TEST_POSTGRES_URL ortam değişkeni PostgreSQL 16 testleri için zorunludur.")
    return url


def _reset_pg_schema(pg_url: str) -> None:
    eng = create_db_engine(pg_url)
    try:
        with eng.begin() as conn:
            conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
    finally:
        eng.dispose()


def _current_revision(db_url: str) -> str | None:
    eng = create_db_engine(db_url)
    try:
        with eng.connect() as conn:
            return MigrationContext.configure(conn).get_current_revision()
    finally:
        eng.dispose()


def _configure_test_env(monkeypatch: pytest.MonkeyPatch, db_url: str, **overrides: str) -> None:
    clear_settings_cache()
    base = {
        "APP_ENV": "test",
        "DATABASE_URL": db_url,
        "RUN_SCHEDULER": "false",
        "CATCH_UP_MISSED_RUN": "false",
        "ENABLE_LEGACY_NOTIFICATIONS": "false",
        "API_DOCS_ENABLED": "true",
        "JWT_SECRET_KEY": TEST_JWT_SECRET,
        "JWT_ALGORITHM": "HS256",
        "RATE_LIMIT_ENABLED": "true",
        "RATE_LIMIT_LOGIN_PER_MIN": "50",
        "RATE_LIMIT_REGISTER_PER_MIN": "50",
        "RATE_LIMIT_GENERAL_PER_MIN": "500",
        "RATE_LIMIT_REDIS_URL": "",
        "REDIS_URL": "",
        "ADMIN_PASSWORD": "",
    }
    base.update(overrides)
    for k, v in base.items():
        monkeypatch.setenv(k, v)
    clear_settings_cache()


def _make_isolated_app(db_url: str, *, rate_limit_store=None):
    eng = create_db_engine(db_url)
    SessionTesting = sessionmaker(bind=eng, expire_on_commit=False, future=True)
    app = create_app(rate_limit_store=rate_limit_store)

    def _override_get_db():
        s = SessionTesting()
        try:
            yield s
        except Exception:
            s.rollback()
            raise
        finally:
            s.close()

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_db_engine] = lambda: eng
    return app, eng, SessionTesting


class _FakeSharedRedisClient:
    """Çoklu worker testleri için Redis Lua sliding-window davranışını birebir simüle eder."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._zsets: dict[str, list[tuple[int, str]]] = {}

    def eval(
        self,
        script: str,
        numkeys: int,
        key: str,
        now_ms: int,
        window_ms: int,
        limit: int,
        member: str,
    ) -> list[int]:
        assert numkeys == 1 and "ZREMRANGEBYSCORE" in script
        cutoff = now_ms - window_ms
        with self._lock:
            entries = [(ts, m) for ts, m in self._zsets.get(key, []) if ts > cutoff]
            if len(entries) >= limit:
                oldest_ms = entries[0][0] if entries else now_ms
                retry_ms = max(1000, (oldest_ms + window_ms) - now_ms)
                self._zsets[key] = entries
                return [0, 0, math.ceil(retry_ms / 1000)]

            entries.append((now_ms, member))
            entries.sort(key=lambda item: item[0])
            self._zsets[key] = entries
            remaining = max(0, limit - len(entries))
            oldest_ms = entries[0][0]
            reset_ms = max(1000, (oldest_ms + window_ms) - now_ms)
            return [1, remaining, math.ceil(reset_ms / 1000)]

    def scan_iter(self, match: str = "*"):
        prefix = match.rstrip("*")
        with self._lock:
            return [k for k in list(self._zsets.keys()) if k.startswith(prefix)]

    def delete(self, *keys: str) -> int:
        deleted = 0
        with self._lock:
            for k in keys:
                if k in self._zsets:
                    del self._zsets[k]
                    deleted += 1
        return deleted


class _FailingRedisClient:
    """Bağlantı ve zaman aşımı hatalarını (parolalı URL mesajıyla) simüle eder."""

    def __init__(self, secret_url: str) -> None:
        self._secret_url = secret_url
        self._calls = 0

    def eval(self, *args, **kwargs):
        self._calls += 1
        if self._calls % 2 == 1:
            raise redis.exceptions.ConnectionError(
                f"Connection refused for {self._secret_url}"
            )
        raise redis.exceptions.TimeoutError(
            f"Timeout connecting to {self._secret_url}"
        )


# ---------------------------------------------------------------------------
# 1. Tam Aşama 3 Yaşam Döngüsü E2E Testi (SQLite + PostgreSQL 16)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_stage3_full_lifecycle_e2e(
    backend: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    if backend == "sqlite":
        db_url = f"sqlite:///{(tmp_path / 'stage3_e2e.db').as_posix()}"
    else:
        db_url = _get_pg_test_url()
        _reset_pg_schema(db_url)

    command.upgrade(_make_alembic_config(db_url), "head")
    _configure_test_env(
        monkeypatch,
        db_url,
        SMTP_USER="legacy@example.net",
        SMTP_PASSWORD="fake-password",
        MAIL_TO="dest@example.net",
        TELEGRAM_BOT_TOKEN="000000:SAHTE_TEST_TOKEN",
        TELEGRAM_CHAT_ID="123456",
    )

    eng_w1 = create_db_engine(db_url)
    eng_w2 = create_db_engine(db_url)
    app, app_eng, SessionTesting = _make_isolated_app(db_url)

    try:
        # 1) Dağıtık kilit (PG16 çift bağlantı / SQLite fallback)
        with acquire_scan_lock(engine=eng_w1) as lock_1:
            assert lock_1.acquired is True
            assert is_scan_running(target_engine=eng_w2) is True
            assert DistributedScanLock(engine=eng_w2).acquire() is False
            skip_res = run_full_scan(
                trigger="schedule",
                send_email=False,
                send_telegram=False,
                only_sources={"nonexistent_source"},
                target_engine=eng_w2,
            )
            assert skip_res["status"] == "skipped_locked"
            assert skip_res["already_running"] is True
        assert is_scan_running(target_engine=eng_w2) is False

        # 2) _upsert_listing ile ilan kaydı -> yapısal alanlar otomatik dolar + backfill idempotent
        now_local = datetime.now(_ISTANBUL_TZ)
        today_tr = now_local.date()
        with SessionTesting() as s:
            r_p94 = RawListing(
                source="kariyerkapisi",
                external_id="e2e3-p94",
                institution="SAĞLIK BAKANLIĞI",
                title="Şanlıurfa ve Düzce Sözleşmeli Destek Personeli Alımı",
                official_url="https://kariyerkapisi.gov.tr/e2e3-p94",
                published_date=today_tr,
                end_date=datetime.combine(today_tr + timedelta(days=1), datetime.min.time()).replace(hour=17),
                raw_text="Ortaöğretim kurumlarının herhangi bir alanından mezun olmak. KPSS P94 en az 60 puan. Şanlıurfa ve Düzce.",
            )
            r_nokpss = RawListing(
                source="iskur",
                external_id="e2e3-nokpss",
                institution="DEVLET SU İŞLERİ",
                title="Türkiye Geneli Sürekli İşçi Alımı",
                official_url="https://esube.iskur.gov.tr/e2e3-nokpss",
                kpss_required_hint="no",
                published_date=today_tr,
                raw_text="Lise mezunu. KPSS şartı aranmamaktadır. Türkiye Geneli noter kurası ile sürekli işçi.",
            )
            r_p3 = RawListing(
                source="resmigazete",
                external_id="e2e3-p3",
                institution="HAZİNE VE MALİYE BAKANLIĞI",
                title="Sözleşmeli Personel Alımı (Mühendis - Lisans P3)",
                official_url="https://www.resmigazete.gov.tr/e2e3-p3",
                published_date=today_tr,
                raw_text="Sözleşmeli personel alımı ilanı. 4 yıllık lisans mezunu olmak. KPSS P3 en az 75 puan.",
            )
            row_p94, _ = _upsert_listing(s, r_p94, classify_listing(r_p94, now_local=now_local), utcnow_naive())
            row_nk, _ = _upsert_listing(s, r_nokpss, classify_listing(r_nokpss, now_local=now_local), utcnow_naive())
            row_p3, _ = _upsert_listing(s, r_p3, classify_listing(r_p3, now_local=now_local), utcnow_naive())
            s.commit()

            assert row_p94.eligibility == ELIGIBLE
            assert set(row_p94.provinces) == {"Şanlıurfa", "Düzce"}
            assert row_p94.kpss_codes == ["P94"]
            assert row_p94.min_score_numeric == 60.0
            assert row_p94.updated_at is not None
            assert row_nk.kpss_codes == ["NONE"]
            assert row_p3.eligibility == INELIGIBLE
            p94_id, nk_id, p3_id = row_p94.id, row_nk.id, row_p3.id

        # Backfill idempotency kontrolü (zaten dolu olduğu için 0 satır değişmeli)
        bf = run_backfill(engine=app_eng)
        assert bf["total_rows"] == 3
        assert bf["updated_rows"] == 0

        # 3) REST API (/meta, /listings, /listings/{id}, JWT, /bookmarks, /preferences, IDOR)
        with TestClient(app) as client:
            meta = client.get("/api/v1/meta")
            assert meta.status_code == 200
            assert len(meta.json()["provinces"]) == 81
            assert meta.json()["counts"]["active"] == 2
            assert meta.json()["counts"]["nokpss"] == 1

            # Şehir + KPSS + max_min_score + delta sync (P3 kesinlikle görünmez)
            r_list = client.get(
                "/api/v1/listings",
                params={"city": "şanlıurfa", "include_nationwide": "false", "kpss_type": "P94", "max_min_score": "65"},
            )
            assert r_list.status_code == 200
            assert [i["id"] for i in r_list.json()["items"]] == [p94_id]

            since = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
            r_delta = client.get("/api/v1/listings", params={"updated_since": since})
            assert {i["id"] for i in r_delta.json()["items"]} == {p94_id, nk_id}
            assert p3_id not in {i["id"] for i in r_delta.json()["items"]}

            # Detay + P3 404
            assert client.get(f"/api/v1/listings/{p94_id}").status_code == 200
            assert client.get(f"/api/v1/listings/{p3_id}").status_code == 404

            # JWT kullanıcı kaydı & girişi (User A & User B)
            assert client.post(
                "/api/v1/auth/register",
                json={"email": "s3a@example.com", "password": "GucluParola123", "full_name": "Aday A"},
            ).status_code == 201
            assert client.post(
                "/api/v1/auth/register",
                json={"email": "s3b@example.com", "password": "GucluParola456", "full_name": "Aday B"},
            ).status_code == 201
            tok_a = client.post("/api/v1/auth/login", json={"email": "s3a@example.com", "password": "GucluParola123"}).json()["access_token"]
            tok_b = client.post("/api/v1/auth/login", json={"email": "s3b@example.com", "password": "GucluParola456"}).json()["access_token"]
            hdr_a = {"Authorization": f"Bearer {tok_a}"}
            hdr_b = {"Authorization": f"Bearer {tok_b}"}

            # Favori CRUD + IDOR izolasyonu
            assert client.post(f"/api/v1/bookmarks/{p94_id}", headers=hdr_a, json={"note": "Takip"}).status_code == 201
            assert client.get(f"/api/v1/listings/{p94_id}", headers=hdr_a).json()["is_bookmarked"] is True
            assert client.get(f"/api/v1/listings/{p94_id}", headers=hdr_b).json()["is_bookmarked"] is False
            assert client.patch(f"/api/v1/bookmarks/{p94_id}", headers=hdr_b, json={"note": "idor"}).status_code == 404
            assert client.delete(f"/api/v1/bookmarks/{p94_id}", headers=hdr_b).status_code == 404
            assert client.patch(f"/api/v1/bookmarks/{p94_id}", headers=hdr_a, json={"note": "Hazır"}).status_code == 200
            assert client.delete(f"/api/v1/bookmarks/{p94_id}", headers=hdr_a).status_code == 200

            # Tercihler + izolasyon
            r_pref = client.put(
                "/api/v1/preferences",
                headers=hdr_a,
                json={"cities": ["Şanlıurfa", "Düzce"], "kpss_types": ["P94", "NONE"], "user_kpss_score": 76.5},
            )
            assert r_pref.status_code == 200
            assert client.get("/api/v1/preferences", headers=hdr_a).json()["cities"] == ["Şanlıurfa", "Düzce"]
            assert client.get("/api/v1/preferences", headers=hdr_b).json()["cities"] == []

        # 4) ENABLE_LEGACY_NOTIFICATIONS=false -> 0 dış ağ çağrısı
        def _forbid(*args, **kwargs):
            raise AssertionError("ENABLE_LEGACY_NOTIFICATIONS=false iken dış SMTP/Telegram çağrısı yapılamaz!")

        monkeypatch.setattr(smtplib, "SMTP", _forbid)
        monkeypatch.setattr(smtplib, "SMTP_SSL", _forbid)
        monkeypatch.setattr(requests, "post", _forbid)

        scan_res = run_full_scan(
            trigger="schedule",
            send_email=True,
            send_telegram=True,
            only_sources={"nonexistent_source"},
            target_engine=eng_w1,
        )
        assert scan_res["status"] == "ok"
        assert scan_res["email"]["reason"] == LEGACY_NOTIFICATIONS_DISABLED_CODE
        assert scan_res["telegram"]["reason"] == LEGACY_NOTIFICATIONS_DISABLED_CODE
    finally:
        eng_w1.dispose()
        eng_w2.dispose()
        app_eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 2. Çoklu Worker Paylaşımlı RedisSlidingWindowStore Testi
# ---------------------------------------------------------------------------
def test_redis_sliding_window_multi_worker_shared_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_url = f"sqlite:///{(tmp_path / 'redis_shared.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")

    # Boş RATE_LIMIT_REDIS_URL -> InMemorySlidingWindowStore
    _configure_test_env(monkeypatch, db_url, RATE_LIMIT_LOGIN_PER_MIN="3", RATE_LIMIT_REDIS_URL="")
    assert isinstance(build_rate_limit_store(get_api_settings()), InMemorySlidingWindowStore)

    # Dolu RATE_LIMIT_REDIS_URL -> RedisSlidingWindowStore
    _configure_test_env(
        monkeypatch,
        db_url,
        RATE_LIMIT_LOGIN_PER_MIN="3",
        RATE_LIMIT_REDIS_URL="rediss://default:TestPass123!@cache.example.internal:6379/0",
        RATE_LIMIT_REDIS_PREFIX="kamu_firsat:test_rl",
    )
    cfg = get_api_settings()
    assert "TestPass123!" not in repr(cfg)
    built = build_rate_limit_store(cfg)
    assert isinstance(built, RedisSlidingWindowStore)
    assert "TestPass123!" not in built.masked_url

    # İki ayrı FastAPI worker uygulaması ortak Redis deposu üzerinden toplam 3/dk limiti paylaşmalı
    shared_redis = _FakeSharedRedisClient()
    store_w1 = build_rate_limit_store(cfg, redis_client=shared_redis)
    store_w2 = build_rate_limit_store(cfg, redis_client=shared_redis)

    app_w1, eng_w1, _ = _make_isolated_app(db_url, rate_limit_store=store_w1)
    app_w2, eng_w2, _ = _make_isolated_app(db_url, rate_limit_store=store_w2)
    try:
        with TestClient(app_w1) as c1, TestClient(app_w2) as c2:
            # Worker 1 -> 1. ve 2. istek geçer
            r1 = c1.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "WrongPassword1"})
            assert r1.status_code == 401 and r1.headers["x-ratelimit-remaining"] == "2"

            r2 = c1.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "WrongPassword1"})
            assert r2.status_code == 401 and r2.headers["x-ratelimit-remaining"] == "1"

            # Worker 2 -> 3. istek geçer (ortak kalan: 0)
            r3 = c2.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "WrongPassword1"})
            assert r3.status_code == 401 and r3.headers["x-ratelimit-remaining"] == "0"

            # Worker 1 -> 4. istek ortak limiti aştığı için 429 döner!
            r4 = c1.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "WrongPassword1"})
            assert r4.status_code == 429
            assert r4.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
            assert int(r4.headers["retry-after"]) >= 1

            # Worker 2 -> 5. istek de 429 döner!
            r5 = c2.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "WrongPassword1"})
            assert r5.status_code == 429

            # Sağlık uçları her iki worker'da da muaf
            assert c1.get("/api/v1/health").status_code == 200
            assert c2.get("/api/v1/health").status_code == 200

        store_w1.reset()
        assert list(shared_redis.scan_iter(match="kamu_firsat:test_rl:*")) == []
    finally:
        eng_w1.dispose()
        eng_w2.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 3. Redis Hata Fallback & rediss:// Parola Maskeleme Testi
# ---------------------------------------------------------------------------
def test_redis_rate_limit_failure_fallback_and_password_masking(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
):
    secret_pw = "ULTRA_SECRET_REDIS_PASS_99"
    secret_url = f"rediss://rluser:{secret_pw}@redis.prod.internal:6379/0"
    secret_url_nouser = f"redis://:{secret_pw}@redis.prod.internal:6379/1"

    # Log maskeleme birim kontrolü (hem kullanıcı+parola hem :parola biçimi)
    assert secret_pw not in mask_sensitive_text(f"connect failed: {secret_url}")
    assert secret_pw not in mask_sensitive_text(f"connect failed: {secret_url_nouser}")
    assert "rediss://rluser:***@redis.prod.internal:6379/0" in mask_sensitive_text(secret_url)
    assert "redis://:***@redis.prod.internal:6379/1" in mask_sensitive_text(secret_url_nouser)

    db_url = f"sqlite:///{(tmp_path / 'redis_fallback.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")
    _configure_test_env(
        monkeypatch,
        db_url,
        RATE_LIMIT_LOGIN_PER_MIN="2",
        RATE_LIMIT_REDIS_URL=secret_url,
    )

    failing_store = RedisSlidingWindowStore(
        redis_url=secret_url,
        prefix="kamu_firsat:rl",
        client=_FailingRedisClient(secret_url),
    )

    # build_rate_limit_store() boş URL ile InMemory, dolu URL ile Redis store üretir
    clear_settings_cache()
    s_with_redis = get_api_settings()
    built_redis = build_rate_limit_store(s_with_redis)
    assert isinstance(built_redis, RedisSlidingWindowStore)
    assert secret_pw not in built_redis.masked_url
    assert "rediss://rluser:***@redis.prod.internal:6379/0" == built_redis.masked_url

    # Alembic fileConfig kök handler'larını yenileyebildiği için doğrudan logger'a
    # geçici bellek yakalayıcı bağlayarak uyarı loglarını deterministik doğrula.
    captured_records: list[logging.LogRecord] = []

    class _ListHandler(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            captured_records.append(record)

    rl_logger = logging.getLogger("app.core.rate_limit")
    list_handler = _ListHandler(level=logging.WARNING)
    rl_logger.addHandler(list_handler)

    app, eng, _ = _make_isolated_app(db_url, rate_limit_store=failing_store)
    try:
        with TestClient(app) as client:
            r1 = client.post("/api/v1/auth/login", json={"email": "fb@example.com", "password": "BadPassword1"})
            r2 = client.post("/api/v1/auth/login", json={"email": "fb@example.com", "password": "BadPassword1"})
            r3 = client.post("/api/v1/auth/login", json={"email": "fb@example.com", "password": "BadPassword1"})

            assert r1.status_code == 401
            assert r2.status_code == 401
            assert r3.status_code == 429
            assert r3.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
            assert failing_store.fallback_count == 3

            for resp in (r1, r2, r3):
                assert secret_pw not in resp.text

        assert len(captured_records) == 3
        assert any("yerel bellek fallback" in rec.getMessage() for rec in captured_records)
        assert any("rediss://rluser:***@redis.prod.internal:6379/0" in rec.getMessage() for rec in captured_records)
        for rec in captured_records:
            assert secret_pw not in rec.getMessage()
    finally:
        rl_logger.removeHandler(list_handler)
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 4. Alembic 0001 -> 0005 Tam Zincir Testi (SQLite + PostgreSQL 16)
# ---------------------------------------------------------------------------
def test_alembic_0001_to_0005_full_chain_sqlite_and_postgres(tmp_path: Path):
    sqlite_url = f"sqlite:///{(tmp_path / 'alembic_0005_chain.db').as_posix()}"
    pg_url = _get_pg_test_url()
    _reset_pg_schema(pg_url)

    for db_url in (sqlite_url, pg_url):
        cfg = _make_alembic_config(db_url)

        command.upgrade(cfg, "head")
        assert _current_revision(db_url) == HEAD_REV
        command.check(cfg)

        eng = create_db_engine(db_url)
        try:
            assert ALL_STAGE3_TABLES.issubset(set(inspect(eng).get_table_names()))
        finally:
            eng.dispose()

        command.downgrade(cfg, "-1")
        assert _current_revision(db_url) == PREV_REV

        command.downgrade(cfg, "base")
        assert _current_revision(db_url) is None

        eng = create_db_engine(db_url)
        try:
            assert (set(inspect(eng).get_table_names()) - {"alembic_version"}) == set()
        finally:
            eng.dispose()

        command.upgrade(cfg, "head")
        assert _current_revision(db_url) == HEAD_REV
        command.check(cfg)


# ---------------------------------------------------------------------------
# 5. OpenAPI 23+ Uç Nokta Tam Şema Denetimi
# ---------------------------------------------------------------------------
def test_stage3_openapi_schema_full_audit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_url = f"sqlite:///{(tmp_path / 'openapi_stage3.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")
    _configure_test_env(monkeypatch, db_url, API_DOCS_ENABLED="true")

    app, eng, _ = _make_isolated_app(db_url)
    try:
        with TestClient(app) as client:
            resp = client.get("/openapi.json")
            assert resp.status_code == 200
            spec = resp.json()

        assert spec["info"]["version"] == get_api_settings().app_version
        paths = spec["paths"]
        assert len(paths) >= 23

        expected = {
            "/": {"get"},
            "/health": {"get"},
            "/api/v1/health": {"get"},
            "/api/v1/health/database": {"get"},
            "/api/v1/auth/register": {"post"},
            "/api/v1/auth/login": {"post"},
            "/api/v1/auth/refresh": {"post"},
            "/api/v1/auth/logout": {"post"},
            "/api/v1/auth/logout-all": {"post"},
            "/api/v1/auth/sessions": {"get"},
            "/api/v1/auth/sessions/{session_id}": {"delete"},
            "/api/v1/users/me": {"get", "patch"},
            "/api/v1/users/me/password": {"post"},
            "/api/v1/admin/users": {"get"},
            "/api/v1/admin/users/{user_id}": {"get"},
            "/api/v1/admin/users/{user_id}/role": {"patch"},
            "/api/v1/admin/users/{user_id}/status": {"patch"},
            "/api/v1/listings": {"get"},
            "/api/v1/listings/{listing_id}": {"get"},
            "/api/v1/meta": {"get"},
            "/api/v1/bookmarks": {"get"},
            "/api/v1/bookmarks/{listing_id}": {"post", "patch", "delete"},
            "/api/v1/preferences": {"get", "put"},
        }
        for path, methods in expected.items():
            assert path in paths, f"OpenAPI yolunda eksik endpoint: {path}"
            assert methods.issubset({m.lower() for m in paths[path].keys()})

        for legacy in ("/dashboard", "/sources", "/actions/scan", "/actions/send-email", "/actions/send-telegram", "/email-preview", "/healthz"):
            assert legacy not in paths

        raw_schemas = json.dumps(spec.get("components", {}).get("schemas", {}))
        assert '"password_hash"' not in raw_schemas
        assert '"token_hash"' not in raw_schemas
    finally:
        eng.dispose()
        clear_settings_cache()
