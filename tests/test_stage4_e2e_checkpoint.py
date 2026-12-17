"""Aşama 4.3 — Aşama 4 Kapanış E2E, Alembic 0001–0006 Tam Zincir ve OpenAPI Denetim Testleri.

Kapsam:
1. Tam Aşama 4 Uçtan Uca Yaşam Döngüsü (SQLite ve İzole PostgreSQL 16):
   Kayıt -> JWT giriş -> PUT /api/v1/preferences -> POST /api/v1/devices/register ->
   PUT /api/v1/devices/fcm-token -> run_full_scan(send_fcm=True) (dağıtık kilit altında yeni
   ilan + günlük özet, Android kanal & deep link) -> GET /api/v1/notifications (sıfır sır/hata
   sızıntısı) -> 2. dağıtım (skipped_duplicate, 0 çift bildirim) -> UNREGISTERED token temizliği
   -> IDOR reddi (403 + idor_denied audit) -> DELETE /api/v1/devices/me (hesap ve JWT korunur)
   -> DELETE /api/v1/users/me (Argon2id + PII'siz account_deleted audit + eski JWT anında 401).
2. Alembic 0001 -> 0006 tam zincir (upgrade head -> check 0 fark -> downgrade -1 ->
   downgrade base -> upgrade head -> check 0 fark; SQLite + PostgreSQL 16).
3. OpenAPI /openapi.json denetimi: version == "2.0.0-alpha.4", 28 API yolu, sıfır legacy SSR
   sızıntısı ve yanıt şemalarında sıfır password_hash / token_hash / ham fcm_token.
"""
from __future__ import annotations

import os
import threading
import uuid
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from alembic.runtime.migration import MigrationContext
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, text
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.core.config import clear_settings_cache, get_api_settings
from app.core.database import create_db_engine, get_db, get_db_engine
from app.main import create_app
from app.models import (
    Device,
    ELIGIBLE,
    Listing,
    PUSH_EVENT_DAILY_DIGEST,
    PUSH_EVENT_NEW_LISTING,
    PUSH_STATUS_TOKEN_INVALID,
    PushDelivery,
    ST_ACTIVE,
    SecurityAuditLog,
    User,
    UserBookmark,
    UserPreference,
    UserSession,
    utcnow_naive,
)
from app.notifications.fcm_client import (
    FcmMessage,
    FcmSendResult,
    OUTCOME_SENT,
    OUTCOME_TOKEN_INVALID,
)
from app.notifications.fcm_service import FcmNotificationService
from app.pipeline import run_full_scan
from app.schemas import RawListing
from app.scrapers.base import ScrapeOutcome

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ALEMBIC_INI = PROJECT_ROOT / "alembic.ini"
HEAD_REV = "0008_add_listing_reports"
PREV_REV = "0007_add_auth_action_tokens"
ALL_STAGE4_TABLES = {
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
TEST_JWT_SECRET = "stage4-3-checkpoint-e2e-jwt-secret-key-99887766554433221100"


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


def _current_revision(db_url: str) -> str | None:
    eng = create_db_engine(db_url)
    try:
        with eng.connect() as conn:
            return MigrationContext.configure(conn).get_current_revision()
    finally:
        eng.dispose()


def _configure_test_env(monkeypatch: pytest.MonkeyPatch, db_url: str, **extra: str) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("CATCH_UP_MISSED_RUN", "false")
    monkeypatch.setenv("ENABLE_LEGACY_NOTIFICATIONS", "false")
    monkeypatch.setenv("ENABLE_FCM_NOTIFICATIONS", "true")
    monkeypatch.setenv("FIREBASE_CREDENTIALS_JSON", "")
    monkeypatch.setenv("FIREBASE_CREDENTIALS_FILE", "")
    monkeypatch.setenv("FCM_MAX_RETRIES", "3")
    monkeypatch.setenv("FCM_BATCH_SIZE", "500")
    monkeypatch.setenv("FCM_CONSOLIDATED_DIGEST", "false")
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
    SessionTesting = sessionmaker(
        bind=eng,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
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


class _SpyFcmTransport:
    def __init__(self, *, mode: str = "ok") -> None:
        self._lock = threading.Lock()
        self.mode = mode
        self.sent_messages: list[FcmMessage] = []
        self._seq = 0

    def send_one(self, message: FcmMessage) -> FcmSendResult:
        with self._lock:
            self._seq += 1
            idx = self._seq
            self.sent_messages.append(message)
        if self.mode == "unregistered":
            return FcmSendResult(
                outcome=OUTCOME_TOKEN_INVALID,
                error_code="UNREGISTERED",
                error_message="fcm_token_invalid",
            )
        return FcmSendResult(
            outcome=OUTCOME_SENT,
            fcm_message_id=f"projects/kamu-firsat/messages/e2e4-{idx}",
        )

    def send_batch(self, messages: Sequence[FcmMessage]) -> list[FcmSendResult]:
        return [self.send_one(m) for m in messages]


# ---------------------------------------------------------------------------
# 1. Tam Aşama 4 Uçtan Uca Yaşam Döngüsü (SQLite ve İzole PostgreSQL 16)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_stage4_full_lifecycle_e2e(
    backend: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    if backend == "sqlite":
        db_url = f"sqlite:///{(tmp_path / 'stage4_e2e.db').as_posix()}"
    else:
        db_url = _get_pg_test_url()
        _reset_pg_schema(db_url)

    command.upgrade(_make_alembic_config(db_url), "head")
    _configure_test_env(monkeypatch, db_url)
    app, eng, SessionTesting = _make_isolated_app(db_url)

    today_utc = datetime.now(timezone.utc).date()

    def _fake_kariyer_scrape(self, known_urls=None, first_run=False):
        return ScrapeOutcome(
            source_name="kariyerkapisi",
            display_name="Kariyer Kapısı",
            status="ok",
            listings=[
                RawListing(
                    source="kariyerkapisi",
                    external_id="e2e4-ankara-p94",
                    institution="SAĞLIK BAKANLIĞI",
                    title="Ankara Sözleşmeli Büro Personeli Alımı",
                    official_url="https://kariyerkapisi.gov.tr/e2e4-ankara-p94",
                    published_date=today_utc,
                    end_date=datetime.combine(today_utc + timedelta(days=5), datetime.min.time()).replace(hour=17),
                    raw_text="Ortaöğretim mezunu. KPSS P94 en az 65 puan. Ankara.",
                )
            ],
        )

    monkeypatch.setattr("app.pipeline.KariyerKapisiScraper.scrape", _fake_kariyer_scrape)

    email_a = "stage4-e2e-a@example.com"
    password_a = "Stage4StrongPass2026!"
    fcm_tok_1 = "fcm_e2e_stage4_token_initial_1234567890"
    fcm_tok_2 = "fcm_e2e_stage4_token_rotated_9876543210"
    install_a = "android-e2e4-install-001"
    spy_ok = _SpyFcmTransport(mode="ok")

    try:
        with TestClient(app) as client:
            # 1) Kullanıcı A & B kayıt ve JWT giriş
            assert (
                client.post(
                    "/api/v1/auth/register",
                    json={"email": email_a, "password": password_a, "full_name": "Aday A"},
                ).status_code
                == 201
            )
            r_login_a = client.post(
                "/api/v1/auth/login",
                json={"email": email_a, "password": password_a},
            )
            assert r_login_a.status_code == 200
            body_a = r_login_a.json()
            uid_a = uuid.UUID(body_a["user"]["id"])
            hdr_a = {"Authorization": f"Bearer {body_a['access_token']}"}
            refresh_a = body_a["refresh_token"]

            assert (
                client.post(
                    "/api/v1/auth/register",
                    json={"email": "stage4-e2e-b@example.com", "password": password_a, "full_name": "Aday B"},
                ).status_code
                == 201
            )
            r_login_b = client.post(
                "/api/v1/auth/login",
                json={"email": "stage4-e2e-b@example.com", "password": password_a},
            )
            hdr_b = {"Authorization": f"Bearer {r_login_b.json()['access_token']}"}

            # 2) Kullanıcı tercihlerini ayarla (Ankara, P94, puan 70)
            r_pref = client.put(
                "/api/v1/preferences",
                json={
                    "cities": ["Ankara"],
                    "kpss_types": ["P94"],
                    "user_kpss_score": 70.0,
                    "include_special_conditions": True,
                    "notify_new_listings": True,
                    "notify_deadline_3d": True,
                    "notify_deadline_1d": True,
                    "notify_cancellations": True,
                    "digest_hour": 9,
                    "timezone": "Europe/Istanbul",
                },
                headers=hdr_a,
            )
            assert r_pref.status_code == 200

            # 3) Cihaz kaydı + FCM token yenileme (ham fcm_token sızmaz)
            r_dev = client.post(
                "/api/v1/devices/register",
                json={
                    "device_install_id": install_a,
                    "fcm_token": fcm_tok_1,
                    "platform": "android",
                    "app_version": "2.0.0",
                    "os_version": "Android 15",
                },
                headers=hdr_a,
            )
            assert r_dev.status_code == 201
            assert fcm_tok_1 not in r_dev.text
            dev_a_id = uuid.UUID(r_dev.json()["id"])

            r_tok = client.put(
                "/api/v1/devices/fcm-token",
                json={"device_install_id": install_a, "fcm_token": fcm_tok_2},
                headers=hdr_a,
            )
            assert r_tok.status_code == 200
            assert fcm_tok_2 not in r_tok.text
            assert r_tok.json()["fcm_token_preview"] == "fcm_...3210"

            # 4) run_full_scan(send_fcm=True) -> dağıtık kilit altında yeni ilan + günlük özet
            scan_1 = run_full_scan(
                trigger="schedule",
                send_email=True,
                send_telegram=True,
                send_fcm=True,
                include_fcm_daily_digest=True,
                fcm_transport=spy_ok,
                only_sources={"kariyerkapisi"},
                target_engine=eng,
            )
            assert scan_1["status"] == "ok"
            assert scan_1["telegram"]["disabled"] is True
            assert scan_1["email"]["disabled"] is True
            assert scan_1["fcm"]["status"] == "ok"
            assert scan_1["fcm"]["sent"] == 2
            assert scan_1["fcm"]["skipped_duplicate"] == 0
            assert len(spy_ok.sent_messages) == 2

            # Android kanal & deep link doğrulaması
            msg_by_type = {m.data["type"]: m for m in spy_ok.sent_messages}
            assert set(msg_by_type.keys()) == {PUSH_EVENT_NEW_LISTING, PUSH_EVENT_DAILY_DIGEST}
            m_new = msg_by_type[PUSH_EVENT_NEW_LISTING]
            m_dg = msg_by_type[PUSH_EVENT_DAILY_DIGEST]
            assert m_new.channel_id == "new_listings"
            assert m_new.data["screen"] == "detail"
            assert m_new.data["deep_link"].startswith("kamufirsat://listing/")
            assert m_dg.channel_id == "daily_digest"
            assert m_dg.data["screen"] == "home"
            assert m_dg.data["deep_link"] == "kamufirsat://home"
            assert all(isinstance(v, str) for v in m_new.data.values())
            assert all(isinstance(v, str) for v in m_dg.data.values())
            new_listing_id = int(m_new.data["listing_id"])

            # Favori de ekleyelim (hesap silmede CASCADE doğrulaması için)
            assert client.post(f"/api/v1/bookmarks/{new_listing_id}", json={"note": "Takip"}, headers=hdr_a).status_code == 201

            # 5) GET /api/v1/notifications -> 2 teslimat görünür, sıfır sır/iç hata sızıntısı
            r_notifs = client.get("/api/v1/notifications", headers=hdr_a)
            assert r_notifs.status_code == 200
            assert r_notifs.headers.get("cache-control") == "no-store"
            assert r_notifs.json()["total"] == 2
            assert fcm_tok_2 not in r_notifs.text
            assert "projects/kamu-firsat/messages" not in r_notifs.text
            assert "dedup_key" not in r_notifs.text

            # 6) 2. dağıtım çağrısı -> skipped_duplicate, 0 yeni FCM gönderimi
            scan_2 = run_full_scan(
                trigger="schedule",
                send_email=False,
                send_telegram=False,
                send_fcm=True,
                include_fcm_daily_digest=True,
                fcm_transport=spy_ok,
                only_sources={"kariyerkapisi"},
                target_engine=eng,
            )
            assert scan_2["fcm"]["sent"] == 0
            assert scan_2["fcm"]["skipped_duplicate"] >= 1
            assert len(spy_ok.sent_messages) == 2

            # 7) UNREGISTERED token temizliği -> cihaz otomatik pasifleşir
            with SessionTesting() as s:
                l_second = Listing(
                    uid="e2e4-second-listing",
                    source="kariyerkapisi",
                    external_id="e2e4-second",
                    institution="ADALET BAKANLIĞI",
                    title="Ankara Destek Personeli",
                    locations="Ankara",
                    kpss_type="KPSS P94",
                    min_score="60",
                    kpss_required="yes",
                    official_url="https://kariyerkapisi.gov.tr/e2e4-second",
                    status=ST_ACTIVE,
                    eligibility=ELIGIBLE,
                    verified=True,
                    first_seen_at=utcnow_naive(),
                    last_seen_at=utcnow_naive(),
                    provinces_json='["Ankara"]',
                    kpss_codes_json='["P94"]',
                    education_levels_json='["lise"]',
                    min_score_numeric=60.0,
                    has_special_conditions=False,
                    updated_at=datetime.now(timezone.utc),
                )
                s.add(l_second)
                s.commit()

            spy_unreg = _SpyFcmTransport(mode="unregistered")
            res_unreg = FcmNotificationService(
                engine=eng,
                transport=spy_unreg,
                settings=get_settings(),
                sleep_fn=lambda _: None,
            ).dispatch_scan_events(new_listings=[l_second])
            assert res_unreg["token_invalid"] == 1
            assert res_unreg["disabled_devices"] == 1

            with SessionTesting() as s:
                dev_after = s.get(Device, dev_a_id)
                assert dev_after is not None
                assert dev_after.is_active is False
                assert dev_after.fcm_token is None
                assert dev_after.fcm_token_hash is None
                pd_inv = s.scalars(
                    select(PushDelivery).where(
                        PushDelivery.device_id == dev_a_id,
                        PushDelivery.status == PUSH_STATUS_TOKEN_INVALID,
                    )
                ).first()
                assert pd_inv is not None

            # 8) IDOR reddi: Kullanıcı B, Kullanıcı A'nın cihazını güncelleyemez veya silemez (403 + idor_denied)
            assert (
                client.put(
                    "/api/v1/devices/fcm-token",
                    json={"device_install_id": install_a, "fcm_token": "fcm_attacker_token_00000000001"},
                    headers=hdr_b,
                ).status_code
                == 403
            )
            assert (
                client.delete(f"/api/v1/devices/me?device_install_id={install_a}", headers=hdr_b).status_code
                == 403
            )
            with SessionTesting() as s:
                idor_cnt = len(
                    list(s.scalars(select(SecurityAuditLog).where(SecurityAuditLog.event_type == "idor_denied")).all())
                )
                assert idor_cnt == 2

            # 9) KVKK Cihaz Silme (DELETE /api/v1/devices/me) -> cihaz & push silinir, hesap + JWT YAŞAR
            r_del_dev = client.delete("/api/v1/devices/me", headers=hdr_a)
            assert r_del_dev.status_code == 200
            assert r_del_dev.json()["deleted_devices"] == 1
            assert r_del_dev.json()["deleted_deliveries"] == 3
            assert r_del_dev.json()["account_preserved"] is True
            assert client.get("/api/v1/users/me", headers=hdr_a).status_code == 200
            assert client.get("/api/v1/bookmarks", headers=hdr_a).json()["total"] == 1

            # 10) KVKK Kalıcı Hesap Silme (DELETE /api/v1/users/me) -> Argon2id + CASCADE + PII'siz audit + eski JWT 401
            assert (
                client.request(
                    "DELETE",
                    "/api/v1/users/me",
                    json={"current_password": "YanlisParola1!"},
                    headers=hdr_a,
                ).status_code
                == 401
            )
            r_del_acc = client.request(
                "DELETE",
                "/api/v1/users/me",
                json={"current_password": password_a},
                headers=hdr_a,
            )
            assert r_del_acc.status_code == 200
            assert r_del_acc.json()["deleted"] is True

            # Eski access ve refresh JWT anında 401
            assert client.get("/api/v1/users/me", headers=hdr_a).status_code == 401
            assert client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_a}).status_code == 401

            with SessionTesting() as s:
                assert s.get(User, uid_a) is None
                assert list(s.scalars(select(UserSession).where(UserSession.user_id == uid_a)).all()) == []
                assert list(s.scalars(select(UserBookmark).where(UserBookmark.user_id == uid_a)).all()) == []
                assert s.get(UserPreference, uid_a) is None
                assert list(s.scalars(select(Device).where(Device.user_id == uid_a)).all()) == []
                assert list(s.scalars(select(PushDelivery).where(PushDelivery.user_id == uid_a)).all()) == []

                audit_acc = s.scalars(
                    select(SecurityAuditLog).where(
                        SecurityAuditLog.event_type == "account_deleted",
                        SecurityAuditLog.status == "success",
                        SecurityAuditLog.actor_user_id == str(uid_a),
                    )
                ).first()
                assert audit_acc is not None
                assert email_a not in audit_acc.detail_safe
                assert password_a not in audit_acc.detail_safe
    finally:
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 2. Alembic 0001 -> 0006 Tam Zincir Doğrulaması (SQLite + PostgreSQL 16)
# ---------------------------------------------------------------------------
def test_alembic_0001_to_0006_full_chain_sqlite_and_postgres(tmp_path: Path):
    sqlite_url = f"sqlite:///{(tmp_path / 'alembic_0006_chain.db').as_posix()}"
    pg_url = _get_pg_test_url()
    _reset_pg_schema(pg_url)

    for db_url in (sqlite_url, pg_url):
        cfg = _make_alembic_config(db_url)

        command.upgrade(cfg, "head")
        assert _current_revision(db_url) == HEAD_REV
        command.check(cfg)

        eng = create_db_engine(db_url)
        try:
            assert ALL_STAGE4_TABLES.issubset(set(inspect(eng).get_table_names()))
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
# 3. OpenAPI /openapi.json Denetimi (v2.0.0-alpha.4, 28 Yol, Sıfır Sızıntı)
# ---------------------------------------------------------------------------
def test_stage4_openapi_schema_full_audit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_url = f"sqlite:///{(tmp_path / 'openapi_stage4.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")
    _configure_test_env(monkeypatch, db_url, APP_ENV="development", API_DOCS_ENABLED="true")
    app, eng, _ = _make_isolated_app(db_url)
    try:
        with TestClient(app) as client:
            resp = client.get("/openapi.json")
            assert resp.status_code == 200
            spec = resp.json()

            assert spec["info"]["version"] == get_api_settings().app_version
            paths = spec["paths"]
            assert len(paths) == 41

            expected_paths = {
                "/",
                "/health",
                "/api/v1/health",
                "/api/v1/health/database",
                "/api/v1/auth/register",
                "/api/v1/auth/login",
                "/api/v1/auth/refresh",
                "/api/v1/auth/logout",
                "/api/v1/auth/logout-all",
                "/api/v1/auth/sessions",
                "/api/v1/auth/sessions/{session_id}",
                "/api/v1/auth/password-reset/request",
                "/api/v1/auth/password-reset/confirm",
                "/api/v1/auth/email-verification/request",
                "/api/v1/auth/email-verification/confirm",
                "/api/v1/users/me",
                "/api/v1/users/me/password",
                "/api/v1/admin/users",
                "/api/v1/admin/users/{user_id}",
                "/api/v1/admin/users/{user_id}/role",
                "/api/v1/admin/users/{user_id}/status",
                "/api/v1/admin/reports",
                "/api/v1/admin/reports/{report_id}",
                "/api/v1/listings",
                "/api/v1/listings/{listing_id}",
                "/api/v1/listings/{listing_id}/report",
                "/api/v1/institutions",
                "/api/v1/institutions/detail",
                "/api/v1/central-placement/overview",
                "/api/v1/central-placement/institutions",
                "/api/v1/central-placement/positions",
                "/api/v1/central-placement/qualifications",
                "/api/v1/meta",
                "/api/v1/bookmarks",
                "/api/v1/bookmarks/{listing_id}",
                "/api/v1/preferences",
                "/api/v1/devices/register",
                "/api/v1/devices/fcm-token",
                "/api/v1/devices",
                "/api/v1/devices/me",
                "/api/v1/notifications",
            }
            assert expected_paths == set(paths.keys())
            assert {"get", "patch", "delete"}.issubset(set(paths["/api/v1/users/me"].keys()))

            # Eski SSR rotaları OpenAPI şemasına ASLA sızmamalı
            for legacy_path in (
                "/dashboard",
                "/sources",
                "/actions/scan",
                "/actions/send-email",
                "/actions/send-telegram",
                "/email-preview",
                "/healthz",
            ):
                assert legacy_path not in paths

            # Hiçbir yanıt şemasında password_hash, token_hash veya ham fcm_token olmamalı
            schemas = spec.get("components", {}).get("schemas", {})
            for name, schema in schemas.items():
                if name.endswith("Response"):
                    props = set(schema.get("properties", {}).keys())
                    assert "password_hash" not in props, f"{name} password_hash sızdırıyor"
                    assert "token_hash" not in props, f"{name} token_hash sızdırıyor"
                    assert "fcm_token" not in props, f"{name} ham fcm_token sızdırıyor"
    finally:
        eng.dispose()
        clear_settings_cache()
