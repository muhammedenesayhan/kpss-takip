"""Aşama 5.7 — Hatalı İlan Bildirimi (Listing Reports), Admin RBAC, Alembic 0008 & Scraper Sağlık CLI Testleri.

Kapsam (SQLite ve izole PostgreSQL 16):
1. Alembic 0008 upgrade head -> alembic check (0 fark) -> downgrade -1 -> re-upgrade head
   (mevcut 12 tablo ve veriler korunur).
2. POST /api/v1/listings/{id}/report:
   - Anonim + Bearer kullanıcı bildirimi (201 Created),
   - DB'de yalnızca SHA-256 ip_hash saklanması (ham IP yok, yanıtta ip_hash/IP yok),
   - Geçersiz reason / bilinmeyen alan / >500 karakter note -> 422,
   - Bulunamayan veya görünür olmayan (not_job / ineligible) ilan -> 404,
   - Sıkı rate limit (429 Too Many Requests + Retry-After),
   - security_audit_logs üzerinde PII içermeyen `listing_reported` kaydı.
3. GET /api/v1/admin/reports ve PATCH /api/v1/admin/reports/{report_id}:
   - Yetkisiz (401) ve normal kullanıcı (403) reddi,
   - Admin 200 OK sayfalama, status/reason filtreleme, ilan başlığı & kurum bilgisi,
   - Durum güncelleme (reviewed/resolved/dismissed), reviewed_at set, `listing_report_updated` audit,
   - Yanıtlarda ASLA ip_hash veya ham IP dönmemesi.
4. scripts/check_scrapers_health.py:
   - Sağlıklı senaryo -> çıkış kodu 0 (metin + JSON),
   - Hata oranı eşik üstü veya bayat tarama -> çıkış kodu 1 + hatalı kaynak adları,
   - DB URL / parola / sır sızıntısı = 0.
5. OpenAPI 37 yol ve 0 gizli/PII alan sızıntısı + ENABLE_LEGACY_NOTIFICATIONS=false koruması.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, text
from sqlalchemy.orm import sessionmaker

from app.core.config import clear_settings_cache, get_api_settings
from app.core.database import get_db, get_db_engine
from app.core.security import hash_password
from app.db import create_db_engine
from app.main import create_app
from app.models import (
    ELIGIBLE,
    INELIGIBLE,
    NOT_JOB,
    ROLE_ADMIN,
    ROLE_USER,
    ST_ACTIVE,
    Listing,
    ListingReport,
    ScanRun,
    SecurityAuditLog,
    SourceStatus,
    User,
    utcnow_naive,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ALEMBIC_INI = PROJECT_ROOT / "alembic.ini"
REV_0008 = "0008_add_listing_reports"
REV_0007 = "0007_add_auth_action_tokens"
TEST_JWT_SECRET = "stage5-7-listing-reports-and-health-jwt-secret-key-1122334455"

EXISTING_12_TABLES = {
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
}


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
            return conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
    finally:
        eng.dispose()


def _make_isolated_app(
    db_url: str,
    monkeypatch: pytest.MonkeyPatch,
    **extra_env: str,
):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("CATCH_UP_MISSED_RUN", "false")
    monkeypatch.setenv("ENABLE_LEGACY_NOTIFICATIONS", "false")
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET)
    monkeypatch.setenv("RATE_LIMIT_GENERAL_PER_MIN", "500")
    monkeypatch.setenv(
        "RATE_LIMIT_LISTING_REPORT_PER_MIN",
        extra_env.get("RATE_LIMIT_LISTING_REPORT_PER_MIN", "50"),
    )
    for key, val in extra_env.items():
        monkeypatch.setenv(key, val)
    clear_settings_cache()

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


def _seed_listings_and_users(session) -> dict:
    now = utcnow_naive()
    visible_1 = Listing(
        uid="rep-visible-1",
        source="kariyer_kapisi",
        external_id="ext-rep-1",
        fingerprint="fp-rep-1",
        institution="T.C. Sağlık Bakanlığı",
        title="2026 Sözleşmeli Büro Personeli Alımı",
        provinces_json=json.dumps(["Ankara"], ensure_ascii=False),
        kpss_codes_json=json.dumps(["P94"]),
        education_levels_json=json.dumps(["lise"]),
        status=ST_ACTIVE,
        eligibility=ELIGIBLE,
        verified=True,
        end_date=now + timedelta(days=5),
        official_url="https://kariyerkapisi.cbiko.gov.tr/ilan/rep-1",
        updated_at=datetime.now(timezone.utc),
    )
    visible_2 = Listing(
        uid="rep-visible-2",
        source="iskur",
        external_id="ext-rep-2",
        fingerprint="fp-rep-2",
        institution="Adalet Bakanlığı",
        title="Zabıt Katibi ve Mübaşir Alımı",
        provinces_json=json.dumps(["İstanbul"], ensure_ascii=False),
        kpss_codes_json=json.dumps(["P94"]),
        education_levels_json=json.dumps(["lise"]),
        status=ST_ACTIVE,
        eligibility=ELIGIBLE,
        verified=True,
        end_date=now + timedelta(days=8),
        official_url="https://pgm.adalet.gov.tr/ilan/rep-2",
        updated_at=datetime.now(timezone.utc),
    )
    hidden_ineligible = Listing(
        uid="rep-ineligible-1",
        source="osym",
        external_id="ext-rep-inelig",
        fingerprint="fp-rep-inelig",
        institution="Lisans Kurumu",
        title="Yalnızca KPSS P3 Mühendis Alımı",
        provinces_json=json.dumps(["Ankara"]),
        kpss_codes_json=json.dumps(["P3"]),
        status=ST_ACTIVE,
        eligibility=INELIGIBLE,
        verified=True,
        official_url="https://example.gov.tr/inelig",
    )
    hidden_not_job = Listing(
        uid="rep-notjob-1",
        source="resmi_gazete",
        external_id="ext-rep-notjob",
        fingerprint="fp-rep-notjob",
        institution="İhale Kurumu",
        title="İhale Duyurusu",
        provinces_json=json.dumps(["Ankara"]),
        kpss_codes_json=json.dumps(["NONE"]),
        status=ST_ACTIVE,
        eligibility=NOT_JOB,
        verified=True,
        official_url="https://example.gov.tr/notjob",
    )

    normal_user = User(
        email="aday.report@example.com",
        password_hash=hash_password("GucluParola2026!"),
        full_name="Normal Aday",
        role=ROLE_USER,
        is_active=True,
        is_verified=True,
    )
    admin_user = User(
        email="admin.report@example.com",
        password_hash=hash_password("AdminParola2026!"),
        full_name="Sistem Yöneticisi",
        role=ROLE_ADMIN,
        is_active=True,
        is_verified=True,
    )

    session.add_all([visible_1, visible_2, hidden_ineligible, hidden_not_job, normal_user, admin_user])
    session.commit()
    return {
        "visible_1": visible_1.id,
        "visible_2": visible_2.id,
        "hidden_ineligible": hidden_ineligible.id,
        "hidden_not_job": hidden_not_job.id,
        "normal_user_id": normal_user.id,
        "admin_user_id": admin_user.id,
    }


# ---------------------------------------------------------------------------
# 1. Alembic 0008 Upgrade / Check / Downgrade / Re-Upgrade (SQLite & PG16)
# ---------------------------------------------------------------------------
def test_alembic_0008_upgrade_check_downgrade_reupgrade_sqlite_and_postgres(tmp_path: Path):
    pg_url = _get_pg_test_url()
    _reset_pg_schema(pg_url)
    sqlite_url = f"sqlite:///{(tmp_path / 'alembic_0008.db').as_posix()}"

    for db_url in (sqlite_url, pg_url):
        cfg = _make_alembic_config(db_url)

        # Önce 0007'ye yüksel ve mevcut tablolara örnek veri yaz
        command.upgrade(cfg, REV_0007)
        assert _current_revision(db_url) == REV_0007

        eng_pre = create_db_engine(db_url)
        try:
            SessionPre = sessionmaker(bind=eng_pre)
            with SessionPre() as s:
                s.add(
                    Listing(
                        uid="pre-0008-listing",
                        source="kariyer_kapisi",
                        external_id="pre-0008-ext",
                        fingerprint="fp-pre-0008",
                        institution="Örnek Kurum",
                        title="0008 Öncesi İlan",
                        status=ST_ACTIVE,
                        eligibility=ELIGIBLE,
                    )
                )
                s.commit()
        finally:
            eng_pre.dispose()

        # 0008'e yüksel + alembic check (0 fark)
        command.upgrade(cfg, "head")
        assert _current_revision(db_url) == REV_0008
        command.check(cfg)

        eng = create_db_engine(db_url)
        try:
            insp = inspect(eng)
            tables = set(insp.get_table_names())
            assert "listing_reports" in tables
            assert "auth_action_tokens" in tables
            assert EXISTING_12_TABLES.issubset(tables)

            indexes = {ix["name"] for ix in insp.get_indexes("listing_reports")}
            assert {
                "ix_listing_reports_listing_id",
                "ix_listing_reports_user_id",
                "ix_listing_reports_reason",
                "ix_listing_reports_ip_hash",
                "ix_listing_reports_status",
                "ix_listing_reports_created_at",
            }.issubset(indexes)

            fks = insp.get_foreign_keys("listing_reports")
            fk_targets = {(tuple(fk["constrained_columns"]), fk["referred_table"]) for fk in fks}
            assert (("listing_id",), "listings") in fk_targets
            assert (("user_id",), "users") in fk_targets

            with eng.connect() as conn:
                assert (
                    conn.execute(
                        text("SELECT COUNT(*) FROM listings WHERE uid = 'pre-0008-listing'")
                    ).scalar()
                    == 1
                )
        finally:
            eng.dispose()

        # Downgrade -1 -> 0007 (listing_reports kalkar, önceki tablolar ve veri korunur)
        command.downgrade(cfg, "-1")
        assert _current_revision(db_url) == REV_0007

        eng_down = create_db_engine(db_url)
        try:
            tables_down = set(inspect(eng_down).get_table_names())
            assert "listing_reports" not in tables_down
            assert "auth_action_tokens" in tables_down
            assert EXISTING_12_TABLES.issubset(tables_down)
            with eng_down.connect() as conn:
                assert (
                    conn.execute(
                        text("SELECT COUNT(*) FROM listings WHERE uid = 'pre-0008-listing'")
                    ).scalar()
                    == 1
                )
        finally:
            eng_down.dispose()

        # Re-upgrade head -> 0008 + alembic check (0 fark)
        command.upgrade(cfg, "head")
        assert _current_revision(db_url) == REV_0008
        command.check(cfg)


# ---------------------------------------------------------------------------
# 2. Listing Reports Public/Bearer + Admin RBAC E2E (SQLite & PG16)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_listing_reports_and_admin_moderation_e2e(
    backend: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    if backend == "sqlite":
        db_url = f"sqlite:///{(tmp_path / 'reports_e2e.db').as_posix()}"
    else:
        db_url = _get_pg_test_url()
        _reset_pg_schema(db_url)

    command.upgrade(_make_alembic_config(db_url), "head")
    app, eng, SessionTesting = _make_isolated_app(
        db_url,
        monkeypatch,
        TRUSTED_PROXIES="testclient,127.0.0.1",
    )

    try:
        with SessionTesting() as s:
            seeded = _seed_listings_and_users(s)

        with TestClient(app) as client:
            # 1) Anonim bildirim -> 201 Created, ip_hash DB'de saklanır ama yanıtta ASLA dönmez
            anon_ip = "203.0.113.42"
            expected_anon_hash = hashlib.sha256(anon_ip.encode("utf-8")).hexdigest()
            secret_note = "Resmi basvuru linki 404 veriyor - gizli kullanici notu"

            r_anon = client.post(
                f"/api/v1/listings/{seeded['visible_1']}/report",
                json={"reason": "broken_link", "note": secret_note},
                headers={"X-Forwarded-For": anon_ip},
            )
            assert r_anon.status_code == 201, r_anon.text
            anon_body = r_anon.json()
            assert set(anon_body.keys()) == {
                "id",
                "listing_id",
                "reason",
                "status",
                "created_at",
                "message",
            }
            assert anon_body["listing_id"] == seeded["visible_1"]
            assert anon_body["reason"] == "broken_link"
            assert anon_body["status"] == "open"
            assert "ip_hash" not in anon_body
            assert anon_ip not in r_anon.text
            assert expected_anon_hash not in r_anon.text

            anon_report_id = uuid.UUID(anon_body["id"])

            # 2) Doğrulama hataları (422) ve bulunamayan/görünür olmayan ilanlar (404)
            assert (
                client.post(
                    f"/api/v1/listings/{seeded['visible_1']}/report",
                    json={"reason": "invalid_reason"},
                ).status_code
                == 422
            )
            assert (
                client.post(
                    f"/api/v1/listings/{seeded['visible_1']}/report",
                    json={"reason": "other", "unexpected_field": "x"},
                ).status_code
                == 422
            )
            assert (
                client.post(
                    f"/api/v1/listings/{seeded['visible_1']}/report",
                    json={"reason": "other", "note": "a" * 501},
                ).status_code
                == 422
            )
            assert (
                client.post(
                    "/api/v1/listings/999999/report",
                    json={"reason": "broken_link"},
                ).status_code
                == 404
            )
            assert (
                client.post(
                    f"/api/v1/listings/{seeded['hidden_ineligible']}/report",
                    json={"reason": "wrong_kpss"},
                ).status_code
                == 404
            )
            assert (
                client.post(
                    f"/api/v1/listings/{seeded['hidden_not_job']}/report",
                    json={"reason": "cancelled"},
                ).status_code
                == 404
            )

            # 3) Normal kullanıcı girişi + Bearer ile bildirim -> user_id dolar
            r_user_login = client.post(
                "/api/v1/auth/login",
                json={"email": "aday.report@example.com", "password": "GucluParola2026!"},
            )
            assert r_user_login.status_code == 200
            user_hdr = {"Authorization": f"Bearer {r_user_login.json()['access_token']}"}

            auth_ip = "198.51.100.77"
            expected_auth_hash = hashlib.sha256(auth_ip.encode("utf-8")).hexdigest()
            r_auth_rep = client.post(
                f"/api/v1/listings/{seeded['visible_2']}/report",
                json={"reason": "wrong_deadline", "note": "Son basvuru 15 Mart olmali"},
                headers={**user_hdr, "X-Forwarded-For": auth_ip},
            )
            assert r_auth_rep.status_code == 201
            auth_rep_id = uuid.UUID(r_auth_rep.json()["id"])
            assert "ip_hash" not in r_auth_rep.json()
            assert auth_ip not in r_auth_rep.text

            # 4) DB ve security_audit_logs doğrulaması (ham IP ve PII sıfır)
            with SessionTesting() as db:
                row_anon = db.get(ListingReport, anon_report_id)
                assert row_anon is not None
                assert row_anon.user_id is None
                assert row_anon.ip_hash == expected_anon_hash
                assert row_anon.ip_hash != anon_ip

                row_auth = db.get(ListingReport, auth_rep_id)
                assert row_auth is not None
                assert row_auth.user_id == seeded["normal_user_id"]
                assert row_auth.ip_hash == expected_auth_hash

                audit_rows = list(
                    db.scalars(
                        select(SecurityAuditLog).where(
                            SecurityAuditLog.event_type == "listing_reported"
                        )
                    ).all()
                )
                assert len(audit_rows) == 2
                for log in audit_rows:
                    assert log.ip_address is None
                    assert anon_ip not in log.detail_safe
                    assert auth_ip not in log.detail_safe
                    assert secret_note not in log.detail_safe
                    assert "aday.report@example.com" not in log.detail_safe

            # 5) Admin RBAC kontrolleri: anon 401, normal user 403
            assert client.get("/api/v1/admin/reports").status_code == 401
            assert client.get("/api/v1/admin/reports", headers=user_hdr).status_code == 403
            assert (
                client.patch(
                    f"/api/v1/admin/reports/{anon_report_id}",
                    json={"status": "reviewed"},
                    headers=user_hdr,
                ).status_code
                == 403
            )

            # 6) Admin girişi + GET /api/v1/admin/reports sayfalama & filtreleme
            r_admin_login = client.post(
                "/api/v1/auth/login",
                json={"email": "admin.report@example.com", "password": "AdminParola2026!"},
            )
            assert r_admin_login.status_code == 200
            admin_hdr = {"Authorization": f"Bearer {r_admin_login.json()['access_token']}"}

            r_list_all = client.get(
                "/api/v1/admin/reports",
                params={"page": 1, "limit": 1},
                headers=admin_hdr,
            )
            assert r_list_all.status_code == 200
            body_p1 = r_list_all.json()
            assert body_p1["total"] == 2
            assert body_p1["pages"] == 2
            assert body_p1["has_next"] is True
            assert len(body_p1["items"]) == 1
            first_item = body_p1["items"][0]
            assert "listing_title" in first_item and first_item["listing_title"]
            assert "listing_institution" in first_item and first_item["listing_institution"]
            assert "ip_hash" not in first_item
            assert "ip_address" not in first_item
            assert anon_ip not in r_list_all.text
            assert auth_ip not in r_list_all.text
            assert expected_anon_hash not in r_list_all.text
            assert expected_auth_hash not in r_list_all.text

            # Filtre: reason=broken_link
            r_filtered = client.get(
                "/api/v1/admin/reports",
                params={"reason": "broken_link", "status": "open"},
                headers=admin_hdr,
            )
            assert r_filtered.status_code == 200
            assert r_filtered.json()["total"] == 1
            assert r_filtered.json()["items"][0]["id"] == str(anon_report_id)
            assert r_filtered.json()["items"][0]["listing_institution"] == "T.C. Sağlık Bakanlığı"
            assert r_filtered.json()["items"][0]["listing_title"] == "2026 Sözleşmeli Büro Personeli Alımı"

            # 7) Admin PATCH /api/v1/admin/reports/{report_id}
            assert (
                client.patch(
                    f"/api/v1/admin/reports/{anon_report_id}",
                    json={"status": "open"},
                    headers=admin_hdr,
                ).status_code
                == 422
            )
            assert (
                client.patch(
                    f"/api/v1/admin/reports/{uuid.uuid4()}",
                    json={"status": "resolved"},
                    headers=admin_hdr,
                ).status_code
                == 404
            )

            r_patch = client.patch(
                f"/api/v1/admin/reports/{anon_report_id}",
                json={"status": "resolved"},
                headers=admin_hdr,
            )
            assert r_patch.status_code == 200
            patched = r_patch.json()
            assert patched["status"] == "resolved"
            assert patched["reviewed_at"] is not None
            assert "ip_hash" not in patched
            assert anon_ip not in r_patch.text

            # status=resolved filtresi artık bu kaydı döndürmeli
            r_resolved = client.get(
                "/api/v1/admin/reports",
                params={"status": "resolved"},
                headers=admin_hdr,
            )
            assert r_resolved.status_code == 200
            assert r_resolved.json()["total"] == 1
            assert r_resolved.json()["items"][0]["id"] == str(anon_report_id)

            # listing_report_updated audit log kaydı
            with SessionTesting() as db:
                upd_log = db.scalars(
                    select(SecurityAuditLog).where(
                        SecurityAuditLog.event_type == "listing_report_updated"
                    )
                ).first()
                assert upd_log is not None
                assert upd_log.actor_user_id == str(seeded["admin_user_id"])
                assert upd_log.ip_address is None
                assert "open->resolved" in upd_log.detail_safe
                assert anon_ip not in upd_log.detail_safe
    finally:
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 3. Listing Report Strict Rate Limit (429 Too Many Requests)
# ---------------------------------------------------------------------------
def test_listing_report_strict_rate_limit_429(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_url = f"sqlite:///{(tmp_path / 'report_rl.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")

    # Varsayılan limitin 5 olduğunu ayrıca doğrula
    monkeypatch.delenv("RATE_LIMIT_LISTING_REPORT_PER_MIN", raising=False)
    clear_settings_cache()
    assert get_api_settings().rate_limit_listing_report_per_min == 5

    app, eng, SessionTesting = _make_isolated_app(
        db_url,
        monkeypatch,
        RATE_LIMIT_LISTING_REPORT_PER_MIN="2",
    )
    try:
        with SessionTesting() as s:
            seeded = _seed_listings_and_users(s)

        with TestClient(app) as client:
            r1 = client.post(
                f"/api/v1/listings/{seeded['visible_1']}/report",
                json={"reason": "broken_link"},
            )
            r2 = client.post(
                f"/api/v1/listings/{seeded['visible_1']}/report",
                json={"reason": "wrong_deadline"},
            )
            r3 = client.post(
                f"/api/v1/listings/{seeded['visible_1']}/report",
                json={"reason": "other"},
            )
            assert r1.status_code == 201
            assert r2.status_code == 201
            assert r3.status_code == 429
            assert "retry-after" in r3.headers
    finally:
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 4. Live Scraper Health CLI (scripts/check_scrapers_health.py)
# ---------------------------------------------------------------------------
def test_check_scrapers_health_cli_healthy_failing_stale_and_no_secret_leak(tmp_path: Path):
    db_file = tmp_path / "scraper_health.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")

    script_path = PROJECT_ROOT / "scripts" / "check_scrapers_health.py"
    eng = create_db_engine(db_url)
    SessionLocal = sessionmaker(bind=eng)
    now_naive = utcnow_naive()

    try:
        # Senaryo A: Sağlıklı (4/5 ok -> fail_ratio 0.20 <= 0.30, son tarama 2 saat önce <= 36)
        with SessionLocal() as s:
            s.add_all(
                [
                    SourceStatus(name="kariyer_kapisi", display_name="Kariyer Kapısı", last_status="ok", last_run_at=now_naive),
                    SourceStatus(name="iskur", display_name="İŞKUR", last_status="ok", last_run_at=now_naive),
                    SourceStatus(name="osym", display_name="ÖSYM", last_status="ok", last_run_at=now_naive),
                    SourceStatus(name="resmi_gazete", display_name="Resmî Gazete", last_status="ok", last_run_at=now_naive),
                    SourceStatus(name="ilan_gov_tr", display_name="ilan.gov.tr", last_status="error", consecutive_failures=1, last_run_at=now_naive),
                    ScanRun(
                        trigger="schedule",
                        started_at=now_naive - timedelta(hours=2, minutes=5),
                        finished_at=now_naive - timedelta(hours=2),
                        status="partial",
                        found_count=12,
                    ),
                ]
            )
            s.commit()

        proc_ok = subprocess.run(
            [
                sys.executable,
                str(script_path),
                "--database-url",
                db_url,
                "--max-age-hours",
                "36",
                "--max-fail-ratio",
                "0.30",
                "--json",
            ],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
        )
        assert proc_ok.returncode == 0, proc_ok.stdout + proc_ok.stderr
        payload_ok = json.loads(proc_ok.stdout)
        assert payload_ok["ok"] is True
        assert payload_ok["healthy_count"] == 4
        assert payload_ok["failing_count"] == 1
        assert payload_ok["failing_sources"] == ["ilan_gov_tr"]
        assert payload_ok["last_scan_age_hours"] is not None
        assert payload_ok["last_scan_age_hours"] < 3.0
        # DB URL çıktıya sızmamalı
        assert db_url not in proc_ok.stdout
        assert "sqlite:///" not in proc_ok.stdout

        # Senaryo B: Hata oranı eşiği aşıyor (3/5 failing -> 0.60 > 0.30) -> çıkış kodu 1
        with SessionLocal() as s:
            s.get(SourceStatus, "osym").last_status = "error"
            s.get(SourceStatus, "resmi_gazete").last_status = "blocked"
            s.commit()

        proc_fail = subprocess.run(
            [
                sys.executable,
                str(script_path),
                "--database-url",
                db_url,
                "--max-age-hours",
                "36",
                "--max-fail-ratio",
                "0.30",
            ],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
        )
        assert proc_fail.returncode != 0
        assert "ilan_gov_tr" in proc_fail.stdout
        assert "osym" in proc_fail.stdout
        assert "resmi_gazete" in proc_fail.stdout
        assert db_url not in proc_fail.stdout

        # Senaryo C: Kaynaklar sağlıklı ama son tarama bayat (48 saat > 36 saat) -> çıkış kodu 1
        with SessionLocal() as s:
            for name in ("osym", "resmi_gazete", "ilan_gov_tr"):
                row = s.get(SourceStatus, name)
                row.last_status = "ok"
                row.consecutive_failures = 0
            scan = s.scalars(select(ScanRun).order_by(ScanRun.id.desc())).first()
            scan.started_at = now_naive - timedelta(hours=49)
            scan.finished_at = now_naive - timedelta(hours=48)
            s.commit()

        proc_stale = subprocess.run(
            [
                sys.executable,
                str(script_path),
                "--database-url",
                db_url,
                "--max-age-hours",
                "36",
                "--max-fail-ratio",
                "0.30",
                "--json",
            ],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
        )
        assert proc_stale.returncode != 0
        stale_data = json.loads(proc_stale.stdout)
        assert stale_data["ok"] is False
        assert stale_data["last_scan_age_hours"] >= 47.0

        # Senaryo D: Gizli parolalı hatalı PG URL -> sıfır dışı çıkış ve 0 sır/URL sızıntısı
        secret_pw = "UltraSecretScraperHealthPwd99!"
        secret_user = "health_secret_user"
        bad_pg_url = f"postgresql+psycopg://{secret_user}:{secret_pw}@127.0.0.1:59998/kpss_secret_db"
        proc_secret = subprocess.run(
            [
                sys.executable,
                str(script_path),
                "--database-url",
                bad_pg_url,
                "--json",
            ],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
        )
        assert proc_secret.returncode != 0
        combined = proc_secret.stdout + proc_secret.stderr
        assert secret_pw not in combined
        assert secret_user not in combined
        assert "postgresql+psycopg://" not in combined
        assert "kpss_secret_db" not in combined
    finally:
        eng.dispose()


# ---------------------------------------------------------------------------
# 5. OpenAPI 37 Yol ve Sıfır Sır/PII Sızıntısı
# ---------------------------------------------------------------------------
def test_stage5_7_openapi_37_paths_and_zero_secret_pii_leak(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_url = f"sqlite:///{(tmp_path / 'openapi_5_7.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")
    app, eng, _ = _make_isolated_app(db_url, monkeypatch)

    try:
        assert get_api_settings().enable_legacy_notifications is False
        with TestClient(app) as client:
            spec = client.get("/openapi.json").json()
            paths = spec["paths"]
            assert len(paths) == 41
            assert "/api/v1/listings/{listing_id}/report" in paths
            assert "post" in paths["/api/v1/listings/{listing_id}/report"]
            assert "/api/v1/admin/reports" in paths
            assert "get" in paths["/api/v1/admin/reports"]
            assert "/api/v1/admin/reports/{report_id}" in paths
            assert "patch" in paths["/api/v1/admin/reports/{report_id}"]

            schemas = spec.get("components", {}).get("schemas", {})
            for name, schema_def in schemas.items():
                props = set(schema_def.get("properties", {}).keys())
                assert "password_hash" not in props, f"{name} password_hash sızdırıyor"
                assert "token_hash" not in props, f"{name} token_hash sızdırıyor"
                assert "ip_hash" not in props, f"{name} ip_hash sızdırıyor"
                if name.endswith("Response"):
                    assert "fcm_token" not in props, f"{name} fcm_token sızdırıyor"
                    if "Report" in name:
                        assert "ip_address" not in props, f"{name} ip_address sızdırıyor"
    finally:
        eng.dispose()
        clear_settings_cache()
