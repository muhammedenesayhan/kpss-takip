"""Aşama 2.4 — Rate Limiting, Brute-Force Kilitleme, IDOR/BOLA, CORS, Güvenlik Başlıkları,
Üretim ADMIN_PASSWORD Fail-Closed ve Security Audit Log Testleri.

Tüm testler izole test veritabanlarında (SQLite tmp_path + izole PostgreSQL 16 kpss_test)
çalışır; üretim veritabanı asla kullanılmaz.
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.api.v1.dependencies import AuthenticatedContext, ensure_resource_owner_or_admin
from app.core.config import (
    BASE_DIR,
    SecurityConfigurationError,
    clear_settings_cache,
    get_api_settings,
    resolve_cors_origins,
    validate_production_admin_password,
)
from app.core.database import CORE_TABLES, create_db_engine, get_db, get_db_engine
from app.core.exceptions import ForbiddenError
from app.main import create_app
from app.models import ROLE_ADMIN, ROLE_USER, Listing, SecurityAuditLog, User, UserSession
from app.web.legacy_routes import verify_admin

DEFAULT_LOCAL_PG_TEST = "postgresql+psycopg://postgres@127.0.0.1:5433/kpss_test"
TEST_JWT_SECRET = "Stage24TestJwtSecretKey_HighEntropy_x9K2mPq7vL4nR8wT!"
TEST_PROD_ADMIN_PW = "Pr0d_Adm!n_Str0ng_P@ss_2026"


def _get_pg_test_url() -> str:
    return os.getenv("TEST_POSTGRES_URL", DEFAULT_LOCAL_PG_TEST).strip()


def _make_alembic_config(db_url: str) -> Config:
    cfg = Config(str(BASE_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BASE_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url.replace("%", "%%"))
    return cfg


def _reset_pg_schema(pg_url: str) -> None:
    eng = create_db_engine(pg_url)
    try:
        with eng.begin() as conn:
            conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
    finally:
        eng.dispose()


def _make_pg_client(monkeypatch, *, env_overrides: dict[str, str] | None = None):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("CATCH_UP_MISSED_RUN", "false")
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET)
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.delenv("TRUSTED_PROXIES", raising=False)
    for k, v in (env_overrides or {}).items():
        monkeypatch.setenv(k, v)
    clear_settings_cache()

    pg_url = _get_pg_test_url()
    _reset_pg_schema(pg_url)
    command.upgrade(_make_alembic_config(pg_url), "head")

    eng = create_db_engine(pg_url)
    SessionTesting = sessionmaker(bind=eng, expire_on_commit=False, future=True)

    application = create_app()

    def _override_get_db():
        s = SessionTesting()
        try:
            yield s
        except Exception:
            s.rollback()
            raise
        finally:
            s.close()

    application.dependency_overrides[get_db] = _override_get_db
    application.dependency_overrides[get_db_engine] = lambda: eng
    return application, SessionTesting, eng


# ---------------------------------------------------------------------------
# 1. Alembic 0004 Upgrade / Check / Downgrade / Re-Upgrade (SQLite & PG 16)
# ---------------------------------------------------------------------------

def test_alembic_0004_upgrade_check_downgrade_reupgrade_sqlite_and_postgres(tmp_path: Path):
    sqlite_url = f"sqlite:///{(tmp_path / 'alembic_0004.db').as_posix()}"
    pg_url = _get_pg_test_url()
    _reset_pg_schema(pg_url)

    for db_url in (sqlite_url, pg_url):
        cfg = _make_alembic_config(db_url)
        command.upgrade(cfg, "0003_jwt_refresh_tokens_and_rbac")

        eng = create_db_engine(db_url)
        try:
            uid = uuid.uuid4()
            now = datetime.now(timezone.utc)
            now_param = now if eng.dialect.name == "postgresql" else now.isoformat()
            with eng.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO users (id, email, password_hash, full_name, role, is_active, is_verified, created_at, updated_at) "
                        "VALUES (:id, :email, :pw, :name, :role, :active, :ver, :ts, :ts)"
                    ),
                    {
                        "id": uid if eng.dialect.name == "postgresql" else uid.hex,
                        "email": "existing0003@example.com",
                        "pw": "$argon2id$placeholder",
                        "name": "Mevcut 0003 Kullanıcısı",
                        "role": "user",
                        "active": True,
                        "ver": False,
                        "ts": now_param,
                    },
                )

                conn.execute(
                    text(
                        "INSERT INTO listings (uid, source, external_id, institution, title, positions_json, "
                        "position_summary, total_count, locations, education_req, kpss_type, min_score, "
                        "kpss_required, age_req, special_conditions, application_method, official_url, "
                        "apply_url, discovered_via, status, eligibility, eligibility_reasons, verified, "
                        "verification_note, content_hash, raw_text, first_seen_at, last_seen_at) "
                        "VALUES ('uid-preserve-0004', 'kariyerkapisi', 'p-0004', 'TEST KURUMU', '0004 Veri Koruma Testi', "
                        "'[]', '', '', '', '', '', '', 'unknown', '', '', '', '', '', '', 'belirsiz', "
                        "'uncertain', '', :ver, '', '', '', :ts, :ts)"
                    ),
                    {"ver": False, "ts": now_param},
                )

            # Upgrade -> 0004
            command.upgrade(cfg, "0004_security_hardening_and_audit_logs")

            insp = inspect(eng)
            tables = set(insp.get_table_names())
            assert set(CORE_TABLES).issubset(tables)
            assert "security_audit_logs" in tables
            user_cols = {c["name"] for c in insp.get_columns("users")}
            assert {"failed_login_attempts", "locked_until"}.issubset(user_cols)

            with eng.connect() as conn:
                assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar() == "0004_security_hardening_and_audit_logs"
                # Mevcut 0003 satırı 0 ile doldurulmuş olmalı
                attempts = conn.execute(
                    text("SELECT failed_login_attempts FROM users WHERE email='existing0003@example.com'")
                ).scalar()
                assert attempts == 0

            # Downgrade -1 -> 0003 (mevcut tüm tablolar ve veriler korunmalı)
            command.downgrade(cfg, "-1")
            insp_down = inspect(eng)
            assert "security_audit_logs" not in insp_down.get_table_names()
            assert "failed_login_attempts" not in {c["name"] for c in insp_down.get_columns("users")}
            with eng.connect() as conn:
                assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar() == "0003_jwt_refresh_tokens_and_rbac"
                assert conn.execute(text("SELECT COUNT(*) FROM listings WHERE uid='uid-preserve-0004'")).scalar() == 1
                assert conn.execute(text("SELECT COUNT(*) FROM users WHERE email='existing0003@example.com'")).scalar() == 1

            # Re-Upgrade -> 0004 + 0 fark
            command.upgrade(cfg, "head")
            command.check(cfg)
        finally:
            eng.dispose()


# ---------------------------------------------------------------------------
# 2. Rate Limiting (429, Retry-After, X-RateLimit-*, XFF Spoofing Reddi, Health Muaf)
# ---------------------------------------------------------------------------

def test_rate_limiting_429_headers_xff_spoofing_and_health_exempt(monkeypatch):
    app_inst, _, eng = _make_pg_client(
        monkeypatch,
        env_overrides={
            "RATE_LIMIT_LOGIN_PER_MIN": "3",
            "RATE_LIMIT_REGISTER_PER_MIN": "2",
            "RATE_LIMIT_GENERAL_PER_MIN": "20",
        },
    )
    try:
        with TestClient(app_inst) as client:
            for expected_rem in ("2", "1", "0"):
                r = client.post(
                    "/api/v1/auth/login",
                    json={"email": "nobody@example.com", "password": "SomePassword123!"},
                )
                assert r.status_code == 401
                assert r.headers["x-ratelimit-limit"] == "3"
                assert r.headers["x-ratelimit-remaining"] == expected_rem
                assert int(r.headers["x-ratelimit-reset"]) > 0

            # 4. istek -> 429 Too Many Requests + Retry-After
            r_429 = client.post(
                "/api/v1/auth/login",
                json={"email": "nobody@example.com", "password": "SomePassword123!"},
            )
            assert r_429.status_code == 429
            assert r_429.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
            assert int(r_429.headers["retry-after"]) >= 1
            assert r_429.headers["x-ratelimit-remaining"] == "0"

            # Sahte X-Forwarded-For spoofing girişimi (TRUSTED_PROXIES boş) -> yine 429!
            r_spoof = client.post(
                "/api/v1/auth/login",
                headers={"X-Forwarded-For": "203.0.113.99"},
                json={"email": "nobody@example.com", "password": "SomePassword123!"},
            )
            assert r_spoof.status_code == 429

            # Sağlık uçları hız sınırından muaf kalmalı
            assert client.get("/health").status_code == 200
            assert client.get("/api/v1/health").status_code == 200
            assert client.get("/api/v1/health/database").status_code == 200
    finally:
        app_inst.dependency_overrides.clear()
        eng.dispose()
        clear_settings_cache()

    # TRUSTED_PROXIES yapılandırıldığında gerçek istemci IP'leri ayrıştırılabilmeli
    app_proxy, _, eng2 = _make_pg_client(
        monkeypatch,
        env_overrides={
            "RATE_LIMIT_LOGIN_PER_MIN": "1",
            "TRUSTED_PROXIES": "testclient,127.0.0.1",
        },
    )
    try:
        with TestClient(app_proxy) as client:
            r1 = client.post(
                "/api/v1/auth/login",
                headers={"X-Forwarded-For": "198.51.100.10"},
                json={"email": "nobody@example.com", "password": "SomePassword123!"},
            )
            assert r1.status_code == 401
            # Aynı XFF IP ikinci istekte 429
            r1_dup = client.post(
                "/api/v1/auth/login",
                headers={"X-Forwarded-For": "198.51.100.10"},
                json={"email": "nobody@example.com", "password": "SomePassword123!"},
            )
            assert r1_dup.status_code == 429
            # Farklı XFF IP (güvenilir proxy arkasından) ayrı kovada 401 alır
            r2 = client.post(
                "/api/v1/auth/login",
                headers={"X-Forwarded-For": "198.51.100.20"},
                json={"email": "nobody@example.com", "password": "SomePassword123!"},
            )
            assert r2.status_code == 401
    finally:
        app_proxy.dependency_overrides.clear()
        eng2.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 3. Brute-Force Hesap Kilitleme ve Kilit Süresi Sonrası Sıfırlama
# ---------------------------------------------------------------------------

def test_brute_force_account_lockout_and_recovery(monkeypatch):
    app_inst, SessionTesting, eng = _make_pg_client(
        monkeypatch,
        env_overrides={
            "RATE_LIMIT_LOGIN_PER_MIN": "50",
            "LOGIN_MAX_FAILED_ATTEMPTS": "3",
            "LOGIN_LOCKOUT_MINUTES": "15",
        },
    )
    pw = "BruteForceTest2026!"
    try:
        with TestClient(app_inst) as client:
            client.post(
                "/api/v1/auth/register",
                json={"email": "kilit@example.com", "password": pw, "full_name": "Kilit Test"},
            )

            # 1. ve 2. hatalı deneme -> 401
            assert client.post("/api/v1/auth/login", json={"email": "kilit@example.com", "password": "Wrong1!"}).status_code == 401
            assert client.post("/api/v1/auth/login", json={"email": "kilit@example.com", "password": "Wrong2!"}).status_code == 401

            # 3. hatalı deneme -> eşik aşıldı, hesap geçici kilitlenir (429 + Retry-After)
            r_lock = client.post("/api/v1/auth/login", json={"email": "kilit@example.com", "password": "Wrong3!"})
            assert r_lock.status_code == 429
            assert r_lock.json()["error"]["code"] == "ACCOUNT_LOCKED"
            assert int(r_lock.headers["retry-after"]) >= 1

            # Kilitliyken DOĞRU parolayla bile giriş reddedilmeli (429)
            r_right_while_locked = client.post("/api/v1/auth/login", json={"email": "kilit@example.com", "password": pw})
            assert r_right_while_locked.status_code == 429
            assert r_right_while_locked.json()["error"]["code"] == "ACCOUNT_LOCKED"

            # Kilit süresini geçmişe çek -> doğru parolayla giriş açılmalı ve sayaç sıfırlanmalı
            with SessionTesting() as s:
                u = s.scalars(select(User).where(User.email == "kilit@example.com")).first()
                assert u.failed_login_attempts == 3
                assert u.locked_until is not None
                u.locked_until = datetime.now(timezone.utc) - timedelta(seconds=10)
                s.commit()

            r_ok = client.post("/api/v1/auth/login", json={"email": "kilit@example.com", "password": pw})
            assert r_ok.status_code == 200

            with SessionTesting() as s:
                u = s.scalars(select(User).where(User.email == "kilit@example.com")).first()
                assert u.failed_login_attempts == 0
                assert u.locked_until is None
    finally:
        app_inst.dependency_overrides.clear()
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 4. IDOR / BOLA Koruması (Oturum Silme & Admin Kullanıcı Detayı)
# ---------------------------------------------------------------------------

def test_idor_bola_session_revocation_and_admin_user_detail(monkeypatch):
    app_inst, SessionTesting, eng = _make_pg_client(
        monkeypatch,
        env_overrides={"RATE_LIMIT_REGISTER_PER_MIN": "20", "RATE_LIMIT_LOGIN_PER_MIN": "30"},
    )
    pw = "IdorGuvenlik2026!"
    try:
        with TestClient(app_inst) as client:
            u_a = client.post("/api/v1/auth/register", json={"email": "usera@example.com", "password": pw, "full_name": "Kullanıcı A"}).json()["user"]
            u_b = client.post("/api/v1/auth/register", json={"email": "userb@example.com", "password": pw, "full_name": "Kullanıcı B"}).json()["user"]
            u_adm = client.post("/api/v1/auth/register", json={"email": "adm24@example.com", "password": pw, "full_name": "Admin 24"}).json()["user"]

            with SessionTesting() as s:
                adm = s.get(User, uuid.UUID(u_adm["id"]))
                adm.role = ROLE_ADMIN
                s.commit()

            tok_a = client.post("/api/v1/auth/login", json={"email": "usera@example.com", "password": pw}).json()["access_token"]
            tok_b = client.post("/api/v1/auth/login", json={"email": "userb@example.com", "password": pw}).json()["access_token"]
            tok_adm = client.post("/api/v1/auth/login", json={"email": "adm24@example.com", "password": pw}).json()["access_token"]

            hdr_a = {"Authorization": f"Bearer {tok_a}"}
            hdr_b = {"Authorization": f"Bearer {tok_b}"}
            hdr_adm = {"Authorization": f"Bearer {tok_adm}"}

            sess_a_id = client.get("/api/v1/auth/sessions", headers=hdr_a).json()["sessions"][0]["id"]
            sess_b_id = client.get("/api/v1/auth/sessions", headers=hdr_b).json()["sessions"][0]["id"]

            # IDOR denemesi: Kullanıcı A, Kullanıcı B'nin oturumunu silememeli -> 403 Forbidden
            r_idor = client.delete(f"/api/v1/auth/sessions/{sess_b_id}", headers=hdr_a)
            assert r_idor.status_code == 403
            assert r_idor.json()["error"]["code"] == "FORBIDDEN"

            # Kullanıcı B'nin oturumu kesinlikle dokunulmamış ve aktif kalmalı!
            assert client.get("/api/v1/users/me", headers=hdr_b).status_code == 200

            # IDOR denemesi security_audit_logs içine kaydedilmiş olmalı
            with SessionTesting() as s:
                idor_log = s.scalars(
                    select(SecurityAuditLog).where(SecurityAuditLog.event_type == "idor_denied")
                ).first()
                assert idor_log is not None
                assert idor_log.actor_user_id == u_a["id"]
                assert idor_log.target_user_id == u_b["id"]
                assert idor_log.status == "denied"

            # Kullanıcı A kendi oturumunu silebilir -> 200, ardından A'nın token'ı 401 olur
            r_own_del = client.delete(f"/api/v1/auth/sessions/{sess_a_id}", headers=hdr_a)
            assert r_own_del.status_code == 200
            assert client.get("/api/v1/users/me", headers=hdr_a).status_code == 401

            # GET /api/v1/admin/users/{user_id}: normal kullanıcı 403, admin 200
            assert client.get(f"/api/v1/admin/users/{u_a['id']}", headers=hdr_b).status_code == 403
            r_adm_get = client.get(f"/api/v1/admin/users/{u_a['id']}", headers=hdr_adm)
            assert r_adm_get.status_code == 200
            assert r_adm_get.json()["email"] == "usera@example.com"
            assert "password_hash" not in r_adm_get.text

            # ensure_resource_owner_or_admin yardımcı birim doğrulaması
            with SessionTesting() as s:
                db_b = s.get(User, uuid.UUID(u_b["id"]))
                db_adm = s.get(User, uuid.UUID(u_adm["id"]))
                dummy_sess = s.scalars(select(UserSession).where(UserSession.user_id == db_b.id)).first()
                ctx_b = AuthenticatedContext(user=db_b, session=dummy_sess)
                ctx_adm = AuthenticatedContext(user=db_adm, session=dummy_sess)
                ensure_resource_owner_or_admin(ctx_b, db_b.id)
                ensure_resource_owner_or_admin(ctx_adm, db_b.id, allow_admin=True)
                with pytest.raises(ForbiddenError):
                    ensure_resource_owner_or_admin(ctx_b, db_adm.id)
    finally:
        app_inst.dependency_overrides.clear()
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 5. Üretim CORS Wildcard & ADMIN_PASSWORD Fail-Closed Testleri (P0)
# ---------------------------------------------------------------------------

def test_production_cors_and_admin_password_fail_closed(monkeypatch):
    # Production CORS wildcard ('*') ve geçersiz şemalar reddedilmeli
    with pytest.raises(SecurityConfigurationError):
        resolve_cors_origins("*", app_env="production")
    with pytest.raises(SecurityConfigurationError):
        resolve_cors_origins("https://*.kamufirsat.com", app_env="production")
    with pytest.raises(SecurityConfigurationError):
        resolve_cors_origins("javascript:alert(1)", app_env="production")
    with pytest.raises(SecurityConfigurationError):
        resolve_cors_origins("*", app_env="development", allow_credentials=True)

    assert resolve_cors_origins("https://app.kamufirsat.com/", app_env="production") == [
        "https://app.kamufirsat.com"
    ]

    # Production ADMIN_PASSWORD: boş, kısa (<12), yer tutucu veya düşük entropi -> fail-closed
    for bad_pw in (
        "",
        None,
        "short123",
        "admin",
        "password123",
        "guclu-ve-benzersiz-bir-sifre-belirleyin",
        "changeme123456",
        "aaaaaaaaaaaa",
    ):
        with pytest.raises(SecurityConfigurationError):
            validate_production_admin_password(bad_pw, app_env="production")

    # Startup (get_api_settings) seviyesinde fail-closed doğrulama
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DATABASE_URL", _get_pg_test_url())
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET)
    monkeypatch.setenv("ADMIN_PASSWORD", "")
    monkeypatch.delenv("CORS_ALLOWED_ORIGINS", raising=False)
    clear_settings_cache()
    try:
        with pytest.raises(SecurityConfigurationError):
            get_api_settings()

        # verify_admin doğrudan çağrılsa bile üretimde boş şifreye izin vermemeli (503)
        with pytest.raises(HTTPException) as exc_info:
            verify_admin(request=Request({"type": "http", "headers": []}), credentials=None)
        assert exc_info.value.status_code == 503

        # Geçerli güçlü ADMIN_PASSWORD + geçerli CORS ile açılmalı
        monkeypatch.setenv("ADMIN_PASSWORD", TEST_PROD_ADMIN_PW)
        monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "https://panel.kamufirsat.com")
        clear_settings_cache()
        cfg = get_api_settings()
        assert cfg.cors_origins == ["https://panel.kamufirsat.com"]
        assert cfg.cors_allow_credentials is False
    finally:
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 6. HTTP Güvenlik Başlıkları, Cache-Control: no-store ve Üretim HSTS Testi
# ---------------------------------------------------------------------------

def test_security_headers_cache_control_and_production_hsts(monkeypatch):
    # Geliştirme/test ortamı başlıkları
    app_dev, _, eng = _make_pg_client(monkeypatch)
    try:
        with TestClient(app_dev) as client:
            r_health = client.get("/health")
            assert r_health.headers["x-content-type-options"] == "nosniff"
            assert r_health.headers["x-frame-options"] == "DENY"
            assert r_health.headers["referrer-policy"] == "strict-origin-when-cross-origin"
            assert r_health.headers["permissions-policy"] == "geolocation=(), microphone=(), camera=()"
            assert "strict-transport-security" not in r_health.headers

            r_auth = client.post(
                "/api/v1/auth/login",
                json={"email": "nobody@example.com", "password": "SomePassword123!"},
            )
            assert r_auth.headers["cache-control"] == "no-store"
            assert r_auth.headers["pragma"] == "no-cache"
    finally:
        app_dev.dependency_overrides.clear()
        eng.dispose()
        clear_settings_cache()

    # Üretim ortamında HSTS (Strict-Transport-Security) aktif olmalı
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DATABASE_URL", _get_pg_test_url())
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET)
    monkeypatch.setenv("ADMIN_PASSWORD", TEST_PROD_ADMIN_PW)
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    clear_settings_cache()
    try:
        app_prod = create_app()
        client_prod = TestClient(app_prod, base_url="https://kamu-firsat-api.onrender.com")
        r_prod = client_prod.get("/health")
        assert r_prod.status_code == 200
        assert r_prod.headers["strict-transport-security"] == "max-age=31536000; includeSubDomains"
        assert r_prod.headers["x-content-type-options"] == "nosniff"
        assert r_prod.headers["x-frame-options"] == "DENY"
    finally:
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 7. Security Audit Log Kapsamlı Kayıt ve Sıfır Gizli Bilgi Sızıntısı Testi
# ---------------------------------------------------------------------------

def test_security_audit_logs_recorded_without_leaking_secrets(monkeypatch):
    app_inst, SessionTesting, eng = _make_pg_client(
        monkeypatch,
        env_overrides={
            "RATE_LIMIT_LOGIN_PER_MIN": "50",
            "RATE_LIMIT_REGISTER_PER_MIN": "20",
            "RATE_LIMIT_REFRESH_PER_MIN": "30",
            "LOGIN_MAX_FAILED_ATTEMPTS": "2",
        },
    )
    pw1 = "AuditSecretPass2026!"
    pw2 = "AuditNewSecretPass2027!"
    try:
        with TestClient(app_inst) as client:
            u = client.post("/api/v1/auth/register", json={"email": "audit@example.com", "password": pw1, "full_name": "Audit Test"}).json()["user"]
            adm = client.post("/api/v1/auth/register", json={"email": "auditadm@example.com", "password": pw1, "full_name": "Audit Admin"}).json()["user"]
            with SessionTesting() as s:
                a_obj = s.get(User, uuid.UUID(adm["id"]))
                a_obj.role = ROLE_ADMIN
                s.commit()

            # login_failed + account_locked
            client.post("/api/v1/auth/login", json={"email": "audit@example.com", "password": "BadPassword1!"})
            client.post("/api/v1/auth/login", json={"email": "audit@example.com", "password": "BadPassword2!"})

            # Kilidi açıp login_success + token_reuse_detected + password_changed + role_changed + status_changed + session_revoked
            with SessionTesting() as s:
                u_obj = s.get(User, uuid.UUID(u["id"]))
                u_obj.locked_until = None
                u_obj.failed_login_attempts = 0
                s.commit()

            login_u = client.post("/api/v1/auth/login", json={"email": "audit@example.com", "password": pw1}).json()
            login_adm = client.post("/api/v1/auth/login", json={"email": "auditadm@example.com", "password": pw1}).json()

            # Rotate + reuse detection
            rot = client.post("/api/v1/auth/refresh", json={"refresh_token": login_u["refresh_token"]}).json()
            client.post("/api/v1/auth/refresh", json={"refresh_token": login_u["refresh_token"]})

            # Yeni giriş + password_changed + logout (session_revoked)
            login_u2 = client.post("/api/v1/auth/login", json={"email": "audit@example.com", "password": pw1}).json()
            client.post(
                "/api/v1/users/me/password",
                headers={"Authorization": f"Bearer {login_u2['access_token']}"},
                json={"current_password": pw1, "new_password": pw2},
            )
            client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {login_u2['access_token']}"})

            # Admin role_changed ve status_changed
            adm_hdr = {"Authorization": f"Bearer {login_adm['access_token']}"}
            client.patch(f"/api/v1/admin/users/{u['id']}/role", headers=adm_hdr, json={"role": "admin"})
            client.patch(f"/api/v1/admin/users/{u['id']}/status", headers=adm_hdr, json={"is_active": False})

            with SessionTesting() as s:
                logs = s.scalars(select(SecurityAuditLog)).all()
                event_types = {entry.event_type for entry in logs}
                expected_events = {
                    "login_failed",
                    "account_locked",
                    "login_success",
                    "token_reuse_detected",
                    "password_changed",
                    "session_revoked",
                    "role_changed",
                    "status_changed",
                }
                assert expected_events.issubset(event_types)

                # Hiçbir denetim kaydı parola, Argon2 hash, JWT, refresh token veya secret içermemeli
                forbidden_fragments = (
                    pw1,
                    pw2,
                    "$argon2id$",
                    "eyJ",
                    TEST_JWT_SECRET,
                    login_u["access_token"],
                    login_u["refresh_token"],
                    rot["refresh_token"],
                )
                for entry in logs:
                    blob = f"{entry.event_type} {entry.detail_safe} {entry.status}"
                    for frag in forbidden_fragments:
                        assert frag not in blob
    finally:
        app_inst.dependency_overrides.clear()
        eng.dispose()
        clear_settings_cache()
