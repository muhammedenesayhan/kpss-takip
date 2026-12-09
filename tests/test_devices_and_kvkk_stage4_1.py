"""Aşama 4.1 — Cihaz Kaydı, push_deliveries (UNIQUE) Şeması (Alembic 0006) ve KVKK Veri Silme Testleri.

Kapsam:
1. Alembic 0006 upgrade / check (0 fark) / downgrade -1 / re-upgrade (SQLite + İzole PostgreSQL 16).
2. push_deliveries UNIQUE(dedup_key) ve UNIQUE(device_id, listing_id, event_type, event_key)
   kısıtları — hem listing_id dolu (new_listing) hem listing_id=NULL (daily_digest) için
   veritabanı düzeyinde IntegrityError engeli (SQLite + PostgreSQL 16).
3. POST /api/v1/devices/register (201/200 idempotent), PUT /api/v1/devices/fcm-token,
   GET /api/v1/devices (ham fcm_token sızıntısı 0) ve cihaz el değiştirme izolasyonu.
4. IDOR/BOLA koruması: başka kullanıcının cihazında token güncelleme veya silme -> 403 + idor_denied audit.
5. KVKK ayrımı:
   - DELETE /api/v1/devices/me -> cihaz + push_deliveries silinir, hesap ve oturum korunur.
   - DELETE /api/v1/users/me -> parola doğrulama (yanlış: 401), doğru parolada tüm ilişkili
     veriler (sessions/bookmarks/preferences/devices/push_deliveries) CASCADE silinir,
     eski JWT anında 401 döner ve security_audit_logs içinde account_deleted oluşur.
6. GET /api/v1/notifications sayfalama, kullanıcı izolasyonu ve dahili alan gizliliği.
7. Log maskeleme (fcm_token + Firebase private_key/private_key_id), DELETE /users/me rate limit
   ve OpenAPI şema denetimi.
"""
from __future__ import annotations

import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.core.config import clear_settings_cache, get_api_settings
from app.core.database import create_db_engine, get_db, get_db_engine
from app.core.logging import SecretMaskingFilter, mask_sensitive_text
from app.main import create_app
from app.models import (
    Device,
    Listing,
    PUSH_EVENT_DAILY_DIGEST,
    PUSH_EVENT_NEW_LISTING,
    PUSH_STATUS_CLAIMED,
    PUSH_STATUS_SENT,
    PushDelivery,
    SecurityAuditLog,
    User,
    UserBookmark,
    UserPreference,
    UserSession,
    build_push_dedup_key,
    utcnow_naive,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ALEMBIC_INI = PROJECT_ROOT / "alembic.ini"
REV_0005 = "0005_listings_structured_and_bookmarks"
REV_0006 = "0006_devices_and_push_deliveries"
TEST_JWT_SECRET = "stage4-1-devices-kvkk-jwt-secret-key-998877665544332211"
CORE_TABLES = {"listings", "processed_documents", "scan_runs", "source_status", "email_logs"}


def _make_alembic_config(db_url: str) -> AlembicConfig:
    cfg = AlembicConfig(str(ALEMBIC_INI))
    cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def _get_pg_test_url() -> str:
    url = os.getenv("TEST_POSTGRES_URL", "").strip()
    if not url:
        pytest.fail("TEST_POSTGRES_URL ortam değişkeni izole PostgreSQL 16 testleri için zorunludur.")
    return url


def _reset_pg_schema(pg_url: str) -> None:
    eng = create_db_engine(pg_url)
    try:
        with eng.begin() as conn:
            conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
    finally:
        eng.dispose()


def _configure_test_env(monkeypatch: pytest.MonkeyPatch, db_url: str, **extra: str) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("CATCH_UP_MISSED_RUN", "false")
    monkeypatch.setenv("ENABLE_LEGACY_NOTIFICATIONS", "false")
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET)
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_REDIS_URL", "")
    monkeypatch.setenv("REDIS_URL", "")
    monkeypatch.setenv("RATE_LIMIT_LOGIN_PER_MIN", "100")
    monkeypatch.setenv("RATE_LIMIT_REGISTER_PER_MIN", "100")
    monkeypatch.setenv("RATE_LIMIT_REFRESH_PER_MIN", "100")
    monkeypatch.setenv("RATE_LIMIT_PASSWORD_PER_MIN", "100")
    monkeypatch.setenv("RATE_LIMIT_GENERAL_PER_MIN", "500")
    for k, v in extra.items():
        monkeypatch.setenv(k, v)
    clear_settings_cache()


def _make_isolated_app(db_url: str):
    eng = create_db_engine(db_url)
    SessionTesting = sessionmaker(bind=eng, autoflush=False, autocommit=False, expire_on_commit=False)
    app = create_app(get_api_settings())

    def _override_get_db():
        db = SessionTesting()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_db_engine] = lambda: eng
    return app, eng, SessionTesting


def _register_and_login(
    client: TestClient,
    *,
    email: str,
    password: str = "GucluParola2026!",
    full_name: str = "Test Aday",
) -> dict:
    r_reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )
    assert r_reg.status_code == 201, r_reg.text
    r_log = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert r_log.status_code == 200, r_log.text
    body = r_log.json()
    return {
        "user_id": uuid.UUID(body["user"]["id"]),
        "access_token": body["access_token"],
        "refresh_token": body["refresh_token"],
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
    }


def _seed_listing(session, *, uid: str = "st41-listing-1") -> Listing:
    now_naive = utcnow_naive()
    row = Listing(
        uid=uid,
        source="kariyerkapisi",
        external_id=f"ext-{uid}",
        institution="SAĞLIK BAKANLIĞI",
        title="Ortaöğretim Destek Personeli Alımı",
        locations="Ankara",
        kpss_type="KPSS P94",
        min_score="60",
        kpss_required="yes",
        official_url=f"https://kariyerkapisi.gov.tr/{uid}",
        status="aktif",
        eligibility="eligible",
        verified=True,
        first_seen_at=now_naive,
        last_seen_at=now_naive,
        provinces_json='["Ankara"]',
        kpss_codes_json='["P94"]',
        education_levels_json='["lise"]',
        min_score_numeric=60.0,
        has_special_conditions=False,
        updated_at=datetime.now(timezone.utc),
    )
    session.add(row)
    session.flush()
    return row


# ---------------------------------------------------------------------------
# 1. Alembic 0006 upgrade / check / downgrade -1 / re-upgrade (SQLite + PG16)
# ---------------------------------------------------------------------------
def test_alembic_0006_upgrade_check_downgrade_reupgrade_sqlite_and_postgres(tmp_path: Path):
    sqlite_url = f"sqlite:///{(tmp_path / 'alembic_0006.db').as_posix()}"
    pg_url = _get_pg_test_url()
    _reset_pg_schema(pg_url)

    for db_url in (sqlite_url, pg_url):
        cfg = _make_alembic_config(db_url)
        command.upgrade(cfg, REV_0005)

        eng = create_db_engine(db_url)
        SessionLocal = sessionmaker(bind=eng, autoflush=False, autocommit=False)
        try:
            # 0005 üzerinde mevcut kullanıcı ve ilan verisi ekle
            with SessionLocal() as s:
                u = User(
                    email="pre0006@example.com",
                    password_hash="$argon2id$stub",
                    full_name="Önceki Aday",
                    role="user",
                    is_active=True,
                    is_verified=False,
                )
                s.add(u)
                lst = _seed_listing(s, uid="pre-0006-listing")
                s.flush()
                s.add(UserBookmark(user_id=u.id, listing_id=lst.id, note="Korunmalı"))
                s.add(UserPreference(user_id=u.id))
                s.commit()

            # Upgrade -> 0006 + alembic check (0 fark)
            command.upgrade(cfg, "head")
            command.check(cfg)

            insp = inspect(eng)
            tables = set(insp.get_table_names())
            assert CORE_TABLES.issubset(tables)
            assert {
                "users",
                "user_sessions",
                "security_audit_logs",
                "user_bookmarks",
                "user_preferences",
                "devices",
                "push_deliveries",
            }.issubset(tables)

            dev_indexes = {ix["name"] for ix in insp.get_indexes("devices")}
            assert {"ix_devices_device_install_id", "ix_devices_user_active", "ix_devices_fcm_token_hash"}.issubset(
                dev_indexes
            )
            pd_indexes = {ix["name"] for ix in insp.get_indexes("push_deliveries")}
            assert {"ix_push_deliveries_dedup_key", "ix_push_deliveries_user_claimed"}.issubset(pd_indexes)
            pd_uniques = {uc["name"] for uc in insp.get_unique_constraints("push_deliveries")}
            assert "uq_push_deliveries_event" in pd_uniques

            with eng.connect() as conn:
                assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar() == REV_0006

            # Downgrade -1 -> 0005 (tüm önceki tablolar ve veriler korunmalı)
            command.downgrade(cfg, "-1")
            tables_down = set(inspect(eng).get_table_names())
            assert "devices" not in tables_down
            assert "push_deliveries" not in tables_down
            assert CORE_TABLES.issubset(tables_down)
            assert {"users", "user_sessions", "user_bookmarks", "user_preferences"}.issubset(tables_down)

            with eng.connect() as conn:
                assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar() == REV_0005
                assert conn.execute(text("SELECT COUNT(*) FROM users WHERE email='pre0006@example.com'")).scalar() == 1
                assert conn.execute(text("SELECT COUNT(*) FROM listings WHERE uid='pre-0006-listing'")).scalar() == 1
                assert conn.execute(text("SELECT COUNT(*) FROM user_bookmarks")).scalar() == 1
                assert conn.execute(text("SELECT COUNT(*) FROM user_preferences")).scalar() == 1

            # Re-upgrade -> 0006 + alembic check (0 fark)
            command.upgrade(cfg, "head")
            command.check(cfg)
        finally:
            eng.dispose()


# ---------------------------------------------------------------------------
# 2. push_deliveries UNIQUE kısıtları (listing_id dolu + listing_id=NULL)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_push_deliveries_unique_constraints_listing_and_null_daily_digest(
    backend: str,
    tmp_path: Path,
):
    if backend == "sqlite":
        db_url = f"sqlite:///{(tmp_path / 'pd_unique.db').as_posix()}"
    else:
        db_url = _get_pg_test_url()
        _reset_pg_schema(db_url)

    command.upgrade(_make_alembic_config(db_url), "head")
    eng = create_db_engine(db_url)
    SessionLocal = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    try:
        with SessionLocal() as s:
            user = User(
                email="uniq-test@example.com",
                password_hash="$argon2id$stub",
                full_name="Benzersiz Test",
                role="user",
                is_active=True,
                is_verified=False,
            )
            s.add(user)
            listing = _seed_listing(s, uid="uniq-listing-1")
            s.flush()

            dev = Device(
                user_id=user.id,
                device_install_id="android-install-unique-001",
                fcm_token="fcm_sample_token_0123456789abcdef",
                fcm_token_hash="a" * 64,
            )
            s.add(dev)
            s.commit()

            # A) listing_id DOLU (new_listing) -> ilk kayıt başarılı
            dk_listing = build_push_dedup_key(dev.id, listing.id, PUSH_EVENT_NEW_LISTING, "v1")
            s.add(
                PushDelivery(
                    device_id=dev.id,
                    user_id=user.id,
                    listing_id=listing.id,
                    event_type=PUSH_EVENT_NEW_LISTING,
                    event_key="v1",
                    dedup_key=dk_listing,
                    title="Yeni P94 İlanı",
                    body="Sağlık Bakanlığı ilanı yayımlandı.",
                    status=PUSH_STATUS_CLAIMED,
                )
            )
            s.commit()

            # A.1) Aynı dedup_key ile çift kayıt -> IntegrityError
            s.add(
                PushDelivery(
                    device_id=dev.id,
                    user_id=user.id,
                    listing_id=listing.id,
                    event_type=PUSH_EVENT_NEW_LISTING,
                    event_key="v1",
                    dedup_key=dk_listing,
                    title="Mükerrer",
                    body="Mükerrer",
                    status=PUSH_STATUS_CLAIMED,
                )
            )
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()

            # A.2) Farklı dedup_key ama aynı (device_id, listing_id, event_type, event_key) -> uq_push_deliveries_event IntegrityError
            s.add(
                PushDelivery(
                    device_id=dev.id,
                    user_id=user.id,
                    listing_id=listing.id,
                    event_type=PUSH_EVENT_NEW_LISTING,
                    event_key="v1",
                    dedup_key="farkli-dedup-key-ama-ayni-event",
                    title="Mükerrer Event",
                    body="Mükerrer Event",
                    status=PUSH_STATUS_CLAIMED,
                )
            )
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()

            # B) listing_id = NULL (daily_digest) -> ilk kayıt başarılı
            dk_digest = build_push_dedup_key(dev.id, None, PUSH_EVENT_DAILY_DIGEST, "2026-12-10")
            s.add(
                PushDelivery(
                    device_id=dev.id,
                    user_id=user.id,
                    listing_id=None,
                    event_type=PUSH_EVENT_DAILY_DIGEST,
                    event_key="2026-12-10",
                    dedup_key=dk_digest,
                    title="Günlük Kamu İlanları Özeti",
                    body="Bugün 3 yeni P94 ilanı bulundu.",
                    status=PUSH_STATUS_SENT,
                    sent_at=datetime.now(timezone.utc),
                )
            )
            s.commit()

            # B.1) listing_id=NULL için aynı gün ikinci daily_digest -> dedup_key UNIQUE IntegrityError
            s.add(
                PushDelivery(
                    device_id=dev.id,
                    user_id=user.id,
                    listing_id=None,
                    event_type=PUSH_EVENT_DAILY_DIGEST,
                    event_key="2026-12-10",
                    dedup_key=build_push_dedup_key(dev.id, None, PUSH_EVENT_DAILY_DIGEST, "2026-12-10"),
                    title="Mükerrer Günlük Özet",
                    body="Gönderilmemeli",
                    status=PUSH_STATUS_CLAIMED,
                )
            )
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()

            # B.2) Ertesi günün daily_digest kaydı (farklı event_key) sorunsuz eklenebilir
            s.add(
                PushDelivery(
                    device_id=dev.id,
                    user_id=user.id,
                    listing_id=None,
                    event_type=PUSH_EVENT_DAILY_DIGEST,
                    event_key="2026-12-11",
                    dedup_key=build_push_dedup_key(dev.id, None, PUSH_EVENT_DAILY_DIGEST, "2026-12-11"),
                    title="Ertesi Gün Özeti",
                    body="Yeni gün",
                    status=PUSH_STATUS_CLAIMED,
                )
            )
            s.commit()
    finally:
        eng.dispose()


# ---------------------------------------------------------------------------
# 3. Cihaz Kaydı, İdempotent Güncelleme, FCM Yenileme ve Hesap Değişimi İzolasyonu
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_device_register_idempotent_fcm_update_list_and_handover_isolation(
    backend: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    if backend == "sqlite":
        db_url = f"sqlite:///{(tmp_path / 'devices_flow.db').as_posix()}"
    else:
        db_url = _get_pg_test_url()
        _reset_pg_schema(db_url)

    command.upgrade(_make_alembic_config(db_url), "head")
    _configure_test_env(monkeypatch, db_url)
    app, eng, SessionTesting = _make_isolated_app(db_url)

    raw_fcm_1 = "fcm_secret_token_alpha_000111222333444555"
    raw_fcm_2 = "fcm_secret_token_beta_999888777666555444"
    install_id = "android-phone-shared-0001"

    try:
        with TestClient(app) as client:
            # Kimliksiz tüm yeni uçlar 401 dönmeli
            assert client.post("/api/v1/devices/register", json={"device_install_id": install_id}).status_code == 401
            assert client.put(
                "/api/v1/devices/fcm-token",
                json={"device_install_id": install_id, "fcm_token": raw_fcm_1},
            ).status_code == 401
            assert client.get("/api/v1/devices").status_code == 401
            assert client.delete("/api/v1/devices/me").status_code == 401
            assert client.get("/api/v1/notifications").status_code == 401
            assert client.request("DELETE", "/api/v1/users/me", json={"current_password": "x"}).status_code == 401

            user_a = _register_and_login(client, email="handover-a@example.com", full_name="Kullanıcı A")
            user_b = _register_and_login(client, email="handover-b@example.com", full_name="Kullanıcı B")

            # İlk kayıt -> 201 Created, ham fcm_token yanıt gövdesinde ASLA yok
            r_reg = client.post(
                "/api/v1/devices/register",
                json={
                    "device_install_id": install_id,
                    "fcm_token": raw_fcm_1,
                    "platform": "android",
                    "app_version": "1.0.0",
                    "os_version": "Android 14",
                },
                headers=user_a["headers"],
            )
            assert r_reg.status_code == 201, r_reg.text
            assert r_reg.headers.get("cache-control") == "no-store"
            assert r_reg.headers.get("pragma") == "no-cache"
            assert raw_fcm_1 not in r_reg.text
            d1 = r_reg.json()
            assert d1["device_install_id"] == install_id
            assert d1["has_fcm_token"] is True
            assert d1["fcm_token_preview"] == "fcm_...4555"
            assert "fcm_token" not in d1

            # Aynı device_install_id ile tekrar kayıt -> 200 OK (idempotent güncelleme)
            r_dup = client.post(
                "/api/v1/devices/register",
                json={
                    "device_install_id": install_id,
                    "app_version": "1.1.0",
                    "os_version": "Android 15",
                },
                headers=user_a["headers"],
            )
            assert r_dup.status_code == 200
            assert r_dup.json()["id"] == d1["id"]
            assert r_dup.json()["app_version"] == "1.1.0"
            assert r_dup.json()["has_fcm_token"] is True  # önceki token korundu

            # PUT /api/v1/devices/fcm-token -> token yenileme
            r_tok = client.put(
                "/api/v1/devices/fcm-token",
                json={"device_install_id": install_id, "fcm_token": raw_fcm_2},
                headers=user_a["headers"],
            )
            assert r_tok.status_code == 200
            assert raw_fcm_2 not in r_tok.text
            assert r_tok.json()["fcm_token_preview"] == "fcm_...5444"

            # GET /api/v1/devices -> ham token sızıntısı sıfır
            r_list = client.get("/api/v1/devices", headers=user_a["headers"])
            assert r_list.status_code == 200
            assert r_list.headers.get("cache-control") == "no-store"
            assert r_list.json()["total"] == 1
            assert raw_fcm_2 not in r_list.text

            # Kullanıcı A'nın bu cihazına ait bildirim geçmişi ekle
            with SessionTesting() as s:
                dev_a_id = uuid.UUID(d1["id"])
                s.add(
                    PushDelivery(
                        device_id=dev_a_id,
                        user_id=user_a["user_id"],
                        listing_id=None,
                        event_type=PUSH_EVENT_DAILY_DIGEST,
                        event_key="2026-12-10",
                        dedup_key=build_push_dedup_key(dev_a_id, None, PUSH_EVENT_DAILY_DIGEST, "2026-12-10"),
                        title="Kullanıcı A Özel Bildirimi",
                        body="Bu bildirim B kullanıcısına asla görünmemeli.",
                        status=PUSH_STATUS_SENT,
                        sent_at=datetime.now(timezone.utc),
                    )
                )
                s.commit()

            # Cihaz el değiştiriyor: Kullanıcı B aynı device_install_id ile kayıt oluyor
            r_handover = client.post(
                "/api/v1/devices/register",
                json={
                    "device_install_id": install_id,
                    "fcm_token": "fcm_new_owner_token_1234567890abcd",
                    "app_version": "1.1.0",
                },
                headers=user_b["headers"],
            )
            assert r_handover.status_code == 201
            assert r_handover.json()["id"] != d1["id"]

            # Kullanıcı B eski sahibin bildirim geçmişini ASLA görmemeli
            r_notif_b = client.get("/api/v1/notifications", headers=user_b["headers"])
            assert r_notif_b.status_code == 200
            assert r_notif_b.json()["total"] == 0

            # Kullanıcı A'nın cihaz listesi temizlenmiş olmalı (eski token koparıldı)
            r_dev_a_after = client.get("/api/v1/devices", headers=user_a["headers"])
            assert r_dev_a_after.status_code == 200
            assert r_dev_a_after.json()["total"] == 0

            # Audit log içinde device_reassigned kaydı olmalı
            with SessionTesting() as s:
                ev = s.scalars(
                    select(SecurityAuditLog).where(SecurityAuditLog.event_type == "device_reassigned")
                ).first()
                assert ev is not None
                assert ev.actor_user_id == str(user_b["user_id"])
                assert ev.target_user_id == str(user_a["user_id"])
                assert raw_fcm_2 not in ev.detail_safe
    finally:
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 4. IDOR Koruması: Başka Kullanıcının Cihazında Güncelleme / Silme Engeli
# ---------------------------------------------------------------------------
def test_device_idor_protection_update_and_delete(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_url = f"sqlite:///{(tmp_path / 'device_idor.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")
    _configure_test_env(monkeypatch, db_url)
    app, eng, SessionTesting = _make_isolated_app(db_url)

    try:
        with TestClient(app) as client:
            user_a = _register_and_login(client, email="idor-a@example.com")
            user_b = _register_and_login(client, email="idor-b@example.com")

            install_a = "install-user-a-000999"
            orig_token = "fcm_owner_a_original_token_999888777"
            r_a = client.post(
                "/api/v1/devices/register",
                json={"device_install_id": install_a, "fcm_token": orig_token},
                headers=user_a["headers"],
            )
            assert r_a.status_code == 201
            dev_a_id = uuid.UUID(r_a.json()["id"])

            with SessionTesting() as s:
                s.add(
                    PushDelivery(
                        device_id=dev_a_id,
                        user_id=user_a["user_id"],
                        listing_id=None,
                        event_type=PUSH_EVENT_DAILY_DIGEST,
                        event_key="2026-12-10",
                        dedup_key=build_push_dedup_key(dev_a_id, None, PUSH_EVENT_DAILY_DIGEST, "2026-12-10"),
                        title="A Bildirimi",
                        body="Silinmemeli",
                        status=PUSH_STATUS_SENT,
                    )
                )
                s.commit()

            # Kullanıcı B -> Kullanıcı A'nın cihazının FCM token'ını değiştiremez (403)
            r_upd = client.put(
                "/api/v1/devices/fcm-token",
                json={
                    "device_install_id": install_a,
                    "fcm_token": "fcm_attacker_hijack_token_111222333",
                },
                headers=user_b["headers"],
            )
            assert r_upd.status_code == 403

            # Kullanıcı B -> Kullanıcı A'nın cihazını silemez (403)
            r_del = client.delete(
                f"/api/v1/devices/me?device_install_id={install_a}",
                headers=user_b["headers"],
            )
            assert r_del.status_code == 403

            # Olmayan cihazda 404
            assert (
                client.delete(
                    "/api/v1/devices/me?device_install_id=nonexistent-install-999",
                    headers=user_b["headers"],
                ).status_code
                == 404
            )

            # Kullanıcı A'nın cihazı, orijinal token'ı ve bildirim geçmişi 100% korunmuş olmalı
            with SessionTesting() as s:
                dev = s.get(Device, dev_a_id)
                assert dev is not None
                assert dev.fcm_token == orig_token
                pds = list(s.scalars(select(PushDelivery).where(PushDelivery.device_id == dev_a_id)).all())
                assert len(pds) == 1
                idor_logs = list(
                    s.scalars(select(SecurityAuditLog).where(SecurityAuditLog.event_type == "idor_denied")).all()
                )
                assert len(idor_logs) == 2
    finally:
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 5. KVKK Ayrımı: DELETE /api/v1/devices/me vs DELETE /api/v1/users/me (SQLite + PG16)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_kvkk_delete_devices_preserves_account_vs_delete_account_cascades_all(
    backend: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    if backend == "sqlite":
        db_url = f"sqlite:///{(tmp_path / 'kvkk_delete.db').as_posix()}"
    else:
        db_url = _get_pg_test_url()
        _reset_pg_schema(db_url)

    command.upgrade(_make_alembic_config(db_url), "head")
    _configure_test_env(monkeypatch, db_url)
    app, eng, SessionTesting = _make_isolated_app(db_url)

    email = "kvkk-user@example.com"
    password = "KvkkStrongPassword2026!"

    try:
        with TestClient(app) as client:
            u = _register_and_login(client, email=email, password=password, full_name="KVKK Adayı")
            uid = u["user_id"]

            # 1) Favori, tercih, 2 cihaz ve bildirimler oluştur
            with SessionTesting() as s:
                lst = _seed_listing(s, uid="kvkk-listing-1")
                s.commit()
                listing_id = lst.id

            assert client.post(f"/api/v1/bookmarks/{listing_id}", json={"note": "Takip"}, headers=u["headers"]).status_code == 201
            assert (
                client.put(
                    "/api/v1/preferences",
                    json={"cities": ["Ankara"], "kpss_types": ["P94"]},
                    headers=u["headers"],
                ).status_code
                == 200
            )

            r_d1 = client.post(
                "/api/v1/devices/register",
                json={"device_install_id": "kvkk-dev-install-001", "fcm_token": "fcm_kvkk_token_one_1234567890"},
                headers=u["headers"],
            )
            r_d2 = client.post(
                "/api/v1/devices/register",
                json={"device_install_id": "kvkk-dev-install-002", "fcm_token": "fcm_kvkk_token_two_1234567890"},
                headers=u["headers"],
            )
            assert r_d1.status_code == 201 and r_d2.status_code == 201
            d1_id, d2_id = uuid.UUID(r_d1.json()["id"]), uuid.UUID(r_d2.json()["id"])

            with SessionTesting() as s:
                for idx, did in enumerate((d1_id, d2_id), start=1):
                    s.add(
                        PushDelivery(
                            device_id=did,
                            user_id=uid,
                            listing_id=listing_id,
                            event_type=PUSH_EVENT_NEW_LISTING,
                            event_key=f"v{idx}",
                            dedup_key=build_push_dedup_key(did, listing_id, PUSH_EVENT_NEW_LISTING, f"v{idx}"),
                            title=f"İlan {idx}",
                            body="Detay",
                            status=PUSH_STATUS_SENT,
                        )
                    )
                s.commit()

            # 2) KVKK Tekil Cihaz Silme -> yalnızca dev-001 silinir, dev-002 ve hesap korunur
            r_del_one = client.delete(
                "/api/v1/devices/me?device_install_id=kvkk-dev-install-001",
                headers=u["headers"],
            )
            assert r_del_one.status_code == 200
            assert r_del_one.headers.get("cache-control") == "no-store"
            assert r_del_one.json()["deleted_devices"] == 1
            assert r_del_one.json()["deleted_deliveries"] == 1
            assert r_del_one.json()["account_preserved"] is True

            assert client.get("/api/v1/devices", headers=u["headers"]).json()["total"] == 1

            # 3) KVKK Tüm Cihazları Silme -> tüm cihaz/push silinir, hesap ve oturum çalışmaya devam eder!
            r_del_all = client.delete("/api/v1/devices/me", headers=u["headers"])
            assert r_del_all.status_code == 200
            assert r_del_all.json()["deleted_devices"] == 1
            assert r_del_all.json()["deleted_deliveries"] == 1
            assert r_del_all.json()["account_preserved"] is True

            assert client.get("/api/v1/devices", headers=u["headers"]).json()["total"] == 0
            assert client.get("/api/v1/notifications", headers=u["headers"]).json()["total"] == 0
            # Hesap, profil, favoriler ve tercihler hâlâ sağlam!
            assert client.get("/api/v1/users/me", headers=u["headers"]).status_code == 200
            assert client.get("/api/v1/bookmarks", headers=u["headers"]).json()["total"] == 1

            # 4) Hesap silme testi için tekrar 1 cihaz + 1 teslimat ekle
            r_d3 = client.post(
                "/api/v1/devices/register",
                json={"device_install_id": "kvkk-dev-install-003", "fcm_token": "fcm_kvkk_token_three_1234567890"},
                headers=u["headers"],
            )
            assert r_d3.status_code == 201
            d3_id = uuid.UUID(r_d3.json()["id"])
            with SessionTesting() as s:
                s.add(
                    PushDelivery(
                        device_id=d3_id,
                        user_id=uid,
                        listing_id=listing_id,
                        event_type=PUSH_EVENT_NEW_LISTING,
                        event_key="v3",
                        dedup_key=build_push_dedup_key(d3_id, listing_id, PUSH_EVENT_NEW_LISTING, "v3"),
                        title="Son İlan",
                        body="Silinecek",
                        status=PUSH_STATUS_CLAIMED,
                    )
                )
                s.commit()

            # 5) Yanlış parola ile DELETE /api/v1/users/me -> 401 (hesap silinmez!)
            r_bad_pw = client.request(
                "DELETE",
                "/api/v1/users/me",
                json={"current_password": "YanlisParola999!"},
                headers=u["headers"],
            )
            assert r_bad_pw.status_code == 401
            assert client.get("/api/v1/users/me", headers=u["headers"]).status_code == 200

            # 6) Doğru parola ile DELETE /api/v1/users/me -> 200 OK ve tüm veriler CASCADE silinir
            r_del_acc = client.request(
                "DELETE",
                "/api/v1/users/me",
                json={"current_password": password},
                headers=u["headers"],
            )
            assert r_del_acc.status_code == 200
            assert r_del_acc.headers.get("cache-control") == "no-store"
            assert r_del_acc.json()["deleted"] is True

            # Eski access ve refresh token'lar anında 401 dönmeli
            assert client.get("/api/v1/users/me", headers=u["headers"]).status_code == 401
            assert (
                client.post("/api/v1/auth/refresh", json={"refresh_token": u["refresh_token"]}).status_code
                == 401
            )

            # Veritabanında kullanıcı + tüm çocuk tabloları sıfırlanmış, audit log kalıcı yazılmış olmalı
            with SessionTesting() as s:
                assert s.get(User, uid) is None
                assert list(s.scalars(select(UserSession).where(UserSession.user_id == uid)).all()) == []
                assert list(s.scalars(select(UserBookmark).where(UserBookmark.user_id == uid)).all()) == []
                assert s.get(UserPreference, uid) is None
                assert list(s.scalars(select(Device).where(Device.user_id == uid)).all()) == []
                assert list(s.scalars(select(PushDelivery).where(PushDelivery.user_id == uid)).all()) == []

                audit_del = s.scalars(
                    select(SecurityAuditLog).where(
                        SecurityAuditLog.event_type == "account_deleted",
                        SecurityAuditLog.status == "success",
                        SecurityAuditLog.actor_user_id == str(uid),
                    )
                ).first()
                assert audit_del is not None
                assert email not in audit_del.detail_safe
                assert password not in audit_del.detail_safe
    finally:
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 6. GET /api/v1/notifications Sayfalama, Kullanıcı İzolasyonu ve Güvenlik
# ---------------------------------------------------------------------------
def test_notifications_history_pagination_isolation_and_no_secret_leak(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_url = f"sqlite:///{(tmp_path / 'notifications_api.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")
    _configure_test_env(monkeypatch, db_url)
    app, eng, SessionTesting = _make_isolated_app(db_url)

    try:
        with TestClient(app) as client:
            user_a = _register_and_login(client, email="notif-a@example.com")
            user_b = _register_and_login(client, email="notif-b@example.com")

            r_da = client.post(
                "/api/v1/devices/register",
                json={"device_install_id": "notif-dev-a-0001", "fcm_token": "fcm_notif_secret_a_1234567890"},
                headers=user_a["headers"],
            )
            r_db = client.post(
                "/api/v1/devices/register",
                json={"device_install_id": "notif-dev-b-0001", "fcm_token": "fcm_notif_secret_b_1234567890"},
                headers=user_b["headers"],
            )
            da_id = uuid.UUID(r_da.json()["id"])
            db_id = uuid.UUID(r_db.json()["id"])

            with SessionTesting() as s:
                for i in range(1, 4):
                    s.add(
                        PushDelivery(
                            device_id=da_id,
                            user_id=user_a["user_id"],
                            listing_id=None,
                            event_type=PUSH_EVENT_DAILY_DIGEST,
                            event_key=f"2026-12-0{i}",
                            dedup_key=build_push_dedup_key(da_id, None, PUSH_EVENT_DAILY_DIGEST, f"2026-12-0{i}"),
                            title=f"Bildirim #{i}",
                            body=f"Özet içerik {i}",
                            fcm_message_id=f"projects/kamu-firsat/messages/internal-{i}",
                            status=PUSH_STATUS_SENT,
                            error="INTERNAL_FCM_DEBUG_ERR_DO_NOT_LEAK",
                            claimed_at=datetime(2026, 12, i, 9, 0, tzinfo=timezone.utc),
                            sent_at=datetime(2026, 12, i, 9, 1, tzinfo=timezone.utc),
                        )
                    )
                s.add(
                    PushDelivery(
                        device_id=db_id,
                        user_id=user_b["user_id"],
                        listing_id=None,
                        event_type=PUSH_EVENT_DAILY_DIGEST,
                        event_key="2026-12-09",
                        dedup_key=build_push_dedup_key(db_id, None, PUSH_EVENT_DAILY_DIGEST, "2026-12-09"),
                        title="Kullanıcı B Gizli Bildirimi",
                        body="Yalnızca B görmeli",
                        status=PUSH_STATUS_SENT,
                    )
                )
                s.commit()

            # Sayfa 1 (limit=2) -> en yeni 2 kayıt (#3, #2)
            p1 = client.get("/api/v1/notifications?page=1&limit=2", headers=user_a["headers"])
            assert p1.status_code == 200
            assert p1.headers.get("cache-control") == "no-store"
            b1 = p1.json()
            assert b1["total"] == 3
            assert b1["pages"] == 2
            assert b1["has_next"] is True
            assert [item["title"] for item in b1["items"]] == ["Bildirim #3", "Bildirim #2"]

            # İç hata, fcm_token, fcm_message_id ve Kullanıcı B verisi asla sızmamalı
            assert "INTERNAL_FCM_DEBUG_ERR_DO_NOT_LEAK" not in p1.text
            assert "fcm_notif_secret_a_1234567890" not in p1.text
            assert "projects/kamu-firsat/messages" not in p1.text
            assert "Kullanıcı B Gizli Bildirimi" not in p1.text
            for item in b1["items"]:
                assert set(item.keys()) == {
                    "id",
                    "listing_id",
                    "event_type",
                    "title",
                    "body",
                    "status",
                    "sent_at",
                    "claimed_at",
                }

            # Sayfa 2 (limit=2) -> kalan 1 kayıt (#1)
            p2 = client.get("/api/v1/notifications?page=2&limit=2", headers=user_a["headers"])
            assert p2.status_code == 200
            assert p2.json()["has_next"] is False
            assert [item["title"] for item in p2.json()["items"]] == ["Bildirim #1"]
    finally:
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 7. Log Maskeleme (fcm_token + Firebase private_key), Delete Rate Limit & OpenAPI
# ---------------------------------------------------------------------------
def test_log_masking_fcm_firebase_delete_rate_limit_and_openapi(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    secret_fcm = "dGhpcy1pcy1hLXJlYWwtbG9va2luZy1mY20tdG9rZW4tOTg3NjU0MzIx"
    secret_pem = "-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSj\n-----END PRIVATE KEY-----"
    secret_key_id = "firebase_priv_key_id_9988776655"

    # 1) mask_sensitive_text ve SecretMaskingFilter testleri
    masked_kv = mask_sensitive_text(f"push send failed fcm_token={secret_fcm}")
    assert secret_fcm not in masked_kv
    assert "fcm_token=***" in masked_kv

    masked_json = mask_sensitive_text(
        f'{{"private_key_id": "{secret_key_id}", "private_key": "{secret_pem}", "fcm_token": "{secret_fcm}"}}'
    )
    assert secret_fcm not in masked_json
    assert secret_key_id not in masked_json
    assert "MIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSj" not in masked_json

    rec = logging.LogRecord(
        name="app.test",
        level=logging.ERROR,
        pathname=__file__,
        lineno=1,
        msg="Firebase err: %s fcm_token=%s",
        args=(secret_pem, secret_fcm),
        exc_info=None,
    )
    assert SecretMaskingFilter().filter(rec) is True
    assert secret_fcm not in rec.getMessage()
    assert "MIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSj" not in rec.getMessage()

    # 2) DELETE /api/v1/users/me sıkı hız sınırı + OpenAPI şema kontrolü
    db_url = f"sqlite:///{(tmp_path / 'delete_rl_openapi.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")
    _configure_test_env(
        monkeypatch,
        db_url,
        APP_ENV="development",
        API_DOCS_ENABLED="true",
        RATE_LIMIT_PASSWORD_PER_MIN="2",
    )
    app, eng, _ = _make_isolated_app(db_url)
    try:
        with TestClient(app) as client:
            u = _register_and_login(client, email="rl-delete@example.com")

            r1 = client.request("DELETE", "/api/v1/users/me", json={"current_password": "Bad1!"}, headers=u["headers"])
            r2 = client.request("DELETE", "/api/v1/users/me", json={"current_password": "Bad2!"}, headers=u["headers"])
            r3 = client.request("DELETE", "/api/v1/users/me", json={"current_password": "Bad3!"}, headers=u["headers"])
            assert r1.status_code == 401
            assert r2.status_code == 401
            assert r3.status_code == 429
            assert r3.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
            assert "retry-after" in r3.headers

            spec = client.get("/openapi.json").json()
            paths = spec["paths"]
            for expected_path in (
                "/api/v1/devices/register",
                "/api/v1/devices/fcm-token",
                "/api/v1/devices",
                "/api/v1/devices/me",
                "/api/v1/notifications",
                "/api/v1/users/me",
            ):
                assert expected_path in paths
            assert "delete" in paths["/api/v1/users/me"]

            # Hiçbir yanıt şemasında ham fcm_token veya password_hash olmamalı
            schemas = spec["components"]["schemas"]
            for name, schema in schemas.items():
                if name.endswith("Response"):
                    props = set(schema.get("properties", {}).keys())
                    assert "password_hash" not in props, f"{name} sızdırıyor"
                    assert "token_hash" not in props, f"{name} sızdırıyor"
                    assert "fcm_token" not in props, f"{name} ham fcm_token sızdırıyor"
    finally:
        eng.dispose()
        clear_settings_cache()
