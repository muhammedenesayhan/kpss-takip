"""Aşama 2.5 — Aşama 2 Kapanış Uçtan Uca (E2E), OpenAPI, Fail-Closed ve Tam Zincir Testleri.

Kapsam:
1. Tam Aşama 2 kullanıcı & yönetici yaşam döngüsü E2E testi (SQLite + İzole PostgreSQL 16):
   Kayıt -> Giriş (JWT access/refresh) -> GET/PATCH /users/me -> GET /auth/sessions ->
   POST /auth/refresh (rotation) -> reuse detection (aile iptali) -> yeni giriş ->
   parola değiştirme (diğer oturumların iptali) -> IDOR/BOLA reddi + audit doğrulaması ->
   Admin RBAC (liste, detay, rol, pasife alma & aktif token iptali) ->
   rate limit (429) & brute-force hesap kilidi -> logout -> audit log sızıntı kontrolü.
2. OpenAPI şema denetimi:
   - Tüm /api/v1/* uçları ve HTTPBearer güvenlik şeması eksiksiz olmalı.
   - Eski SSR yönetim paneli rotaları OpenAPI şemasına sızmamalı.
   - Hiçbir OpenAPI yanıt veya bileşen şemasında password_hash / token_hash bulunmamalı.
3. Üretim ortamı (APP_ENV=production) toplu fail-closed doğrulaması:
   - DATABASE_URL, JWT_SECRET_KEY, JWT_ALGORITHM, ADMIN_PASSWORD, CORS_ALLOWED_ORIGINS.
4. Alembic tam zincir testi (SQLite + PostgreSQL 16):
   - upgrade head (0004) -> check (0 fark) -> downgrade -1 -> downgrade base -> upgrade head -> check.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from alembic.runtime.migration import MigrationContext
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import DatabaseConfigurationError, get_settings
from app.core.config import SecurityConfigurationError, clear_settings_cache
from app.core.database import create_db_engine, get_db, get_db_engine
from app.db import configure_database
from app.main import create_app
from app.models import ROLE_ADMIN, ROLE_USER, SecurityAuditLog, User

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ALEMBIC_INI = PROJECT_ROOT / "alembic.ini"
HEAD_REVISION = "0008_add_listing_reports"
PREV_REVISION = "0007_add_auth_action_tokens"
ALL_TABLES = {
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
TEST_JWT_SECRET = "stage2-5-e2e-checkpoint-jwt-secret-key-998877665544332211"
PROD_ADMIN_PASSWORD = "Stage25!ProdAdmin#StrongPassword99"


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


def _reset_env(monkeypatch: pytest.MonkeyPatch, db_url: str, **extra_env: str) -> None:
    clear_settings_cache()

    defaults = {
        "APP_ENV": "test",
        "DATABASE_URL": db_url,
        "RUN_SCHEDULER": "false",
        "CATCH_UP_MISSED_RUN": "false",
        "API_DOCS_ENABLED": "true",
        "JWT_SECRET_KEY": TEST_JWT_SECRET,
        "JWT_ALGORITHM": "HS256",
        "JWT_ACCESS_TOKEN_EXPIRE_MINUTES": "15",
        "JWT_REFRESH_TOKEN_EXPIRE_DAYS": "14",
        "RATE_LIMIT_ENABLED": "true",
        "RATE_LIMIT_LOGIN_PER_MIN": "50",
        "RATE_LIMIT_REGISTER_PER_MIN": "50",
        "RATE_LIMIT_REFRESH_PER_MIN": "50",
        "RATE_LIMIT_PASSWORD_PER_MIN": "50",
        "RATE_LIMIT_GENERAL_PER_MIN": "500",
        "LOGIN_MAX_FAILED_ATTEMPTS": "3",
        "LOGIN_LOCKOUT_MINUTES": "15",
        "CORS_ALLOWED_ORIGINS": "",
        "CORS_ALLOW_CREDENTIALS": "false",
        "TRUSTED_PROXIES": "",
        "ADMIN_PASSWORD": "",
    }
    defaults.update(extra_env)
    for k, v in defaults.items():
        monkeypatch.setenv(k, v)
    clear_settings_cache()


def _make_isolated_app(db_url: str):
    eng = create_db_engine(db_url)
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
    return application, eng


def _promote_to_admin(db_url: str, email: str) -> None:
    eng = create_db_engine(db_url)
    try:
        with Session(eng) as s:
            user = s.scalar(select(User).where(User.email == email.lower()))
            assert user is not None
            user.role = ROLE_ADMIN
            s.commit()
    finally:
        eng.dispose()


# ---------------------------------------------------------------------------
# 1. Alembic tam zincir testi (0001-0004: upgrade -> check -> -1 -> base -> head)
# ---------------------------------------------------------------------------
def test_alembic_full_chain_upgrade_check_downgrade_base_reupgrade(tmp_path: Path):
    sqlite_url = f"sqlite:///{(tmp_path / 'alembic_full_chain.db').as_posix()}"
    pg_url = _get_pg_test_url()
    _reset_pg_schema(pg_url)

    for db_url in (sqlite_url, pg_url):
        cfg = _make_alembic_config(db_url)

        # 1) upgrade head -> 0004 + alembic check (0 fark)
        command.upgrade(cfg, "head")
        assert _current_revision(db_url) == HEAD_REVISION
        command.check(cfg)

        eng = create_db_engine(db_url)
        try:
            tables = set(inspect(eng).get_table_names())
            assert ALL_TABLES.issubset(tables)
        finally:
            eng.dispose()

        # 2) downgrade -1 -> 0003
        command.downgrade(cfg, "-1")
        assert _current_revision(db_url) == PREV_REVISION

        # 3) downgrade base -> temiz taban (tüm uygulama tabloları kaldırılır)
        command.downgrade(cfg, "base")
        assert _current_revision(db_url) is None

        eng = create_db_engine(db_url)
        try:
            remaining = set(inspect(eng).get_table_names()) - {"alembic_version"}
            assert remaining == set()
        finally:
            eng.dispose()

        # 4) tekrar upgrade head -> 0004 + alembic check (0 fark)
        command.upgrade(cfg, "head")
        assert _current_revision(db_url) == HEAD_REVISION
        command.check(cfg)

        eng = create_db_engine(db_url)
        try:
            tables_after = set(inspect(eng).get_table_names())
            assert ALL_TABLES.issubset(tables_after)
        finally:
            eng.dispose()


# ---------------------------------------------------------------------------
# 2. Tam Aşama 2 E2E yaşam döngüsü testi (SQLite + PostgreSQL 16)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_stage2_full_user_and_admin_lifecycle_e2e(
    backend: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    if backend == "sqlite":
        db_url = f"sqlite:///{(tmp_path / 'stage2_e2e.db').as_posix()}"
    else:
        db_url = _get_pg_test_url()
        _reset_pg_schema(db_url)

    command.upgrade(_make_alembic_config(db_url), "head")
    _reset_env(monkeypatch, db_url)

    app, app_eng = _make_isolated_app(db_url)
    user_a_email = "Aday.E2E@Example.COM"
    user_a_pw1 = "IlkGucluParola123"
    user_a_pw2 = "YeniGucluParola456"
    user_b_email = "diger.aday@example.com"
    user_b_pw = "DigerGucluParola789"
    admin_email = "yonetici.e2e@example.com"
    admin_pw = "AdminGucluParola999"

    captured_tokens: list[str] = []

    with TestClient(app) as client:
        # 1) Sağlık uçları
        assert client.get("/health").status_code == 200
        assert client.get("/api/v1/health").status_code == 200
        db_health = client.get("/api/v1/health/database")
        assert db_health.status_code == 200
        assert db_health.json()["database"]["connected"] is True

        # 2) Kullanıcı kayıtları (User A, User B, Admin)
        reg_a = client.post(
            "/api/v1/auth/register",
            json={
                "email": user_a_email,
                "password": user_a_pw1,
                "full_name": "E2E Aday Kullanıcı",
                "kpss_score_type": "P94",
                "kpss_score": 78.5,
                "preferred_city": "İstanbul",
            },
        )
        assert reg_a.status_code == 201
        user_a_id = reg_a.json()["user"]["id"]
        assert reg_a.json()["user"]["email"] == "aday.e2e@example.com"
        assert reg_a.json()["user"]["role"] == ROLE_USER
        assert "password_hash" not in reg_a.json()["user"]

        reg_b = client.post(
            "/api/v1/auth/register",
            json={"email": user_b_email, "password": user_b_pw, "full_name": "Diğer Kullanıcı"},
        )
        assert reg_b.status_code == 201
        user_b_id = reg_b.json()["user"]["id"]

        reg_admin = client.post(
            "/api/v1/auth/register",
            json={"email": admin_email, "password": admin_pw, "full_name": "Sistem Yöneticisi"},
        )
        assert reg_admin.status_code == 201
        _promote_to_admin(db_url, admin_email)

        # 3) Giriş (User A -> 2 cihaz, User B -> 1 cihaz, Admin -> 1 cihaz)
        login_a1 = client.post(
            "/api/v1/auth/login",
            json={"email": user_a_email, "password": user_a_pw1},
            headers={"User-Agent": "KamuFirsat-Android/2.0-Device1"},
        )
        assert login_a1.status_code == 200
        a1_body = login_a1.json()
        assert a1_body["token_type"] == "Bearer"
        a1_access = a1_body["access_token"]
        a1_refresh = a1_body["refresh_token"]
        captured_tokens.extend([a1_access, a1_refresh])

        login_a2 = client.post(
            "/api/v1/auth/login",
            json={"email": user_a_email, "password": user_a_pw1},
            headers={"User-Agent": "KamuFirsat-Android/2.0-Device2"},
        )
        assert login_a2.status_code == 200
        a2_access = login_a2.json()["access_token"]
        a2_refresh = login_a2.json()["refresh_token"]
        captured_tokens.extend([a2_access, a2_refresh])

        login_b = client.post(
            "/api/v1/auth/login",
            json={"email": user_b_email, "password": user_b_pw},
            headers={"User-Agent": "KamuFirsat-Android/2.0-UserB"},
        )
        assert login_b.status_code == 200
        b_access = login_b.json()["access_token"]
        captured_tokens.append(b_access)

        login_adm = client.post(
            "/api/v1/auth/login",
            json={"email": admin_email, "password": admin_pw},
        )
        assert login_adm.status_code == 200
        adm_access = login_adm.json()["access_token"]
        adm_refresh = login_adm.json()["refresh_token"]
        captured_tokens.extend([adm_access, adm_refresh])

        # 4) GET & PATCH /api/v1/users/me
        me_get = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {a1_access}"})
        assert me_get.status_code == 200
        assert me_get.json()["email"] == "aday.e2e@example.com"
        assert "no-store" in me_get.headers.get("cache-control", "")

        me_patch = client.patch(
            "/api/v1/users/me",
            headers={"Authorization": f"Bearer {a1_access}"},
            json={
                "full_name": "E2E Güncellenmiş Aday",
                "kpss_score_type": "P94",
                "kpss_score": 84.75,
                "preferred_city": "Ankara",
            },
        )
        assert me_patch.status_code == 200
        assert me_patch.json()["full_name"] == "E2E Güncellenmiş Aday"
        assert me_patch.json()["preferred_city"] == "Ankara"
        assert me_patch.json()["kpss_score"] == 84.75

        # 5) GET /api/v1/auth/sessions (User A -> 2 aktif oturum, sızıntı yok)
        sess_a = client.get("/api/v1/auth/sessions", headers={"Authorization": f"Bearer {a1_access}"})
        assert sess_a.status_code == 200
        assert sess_a.json()["total"] == 2
        assert sum(1 for item in sess_a.json()["sessions"] if item["is_current"]) == 1
        assert "token_hash" not in sess_a.text

        # 6) POST /api/v1/auth/refresh (Rotation) -> yeni çift geçerli
        ref_ok = client.post("/api/v1/auth/refresh", json={"refresh_token": a1_refresh})
        assert ref_ok.status_code == 200
        a1_access_rot = ref_ok.json()["access_token"]
        a1_refresh_rot = ref_ok.json()["refresh_token"]
        assert a1_refresh_rot != a1_refresh
        captured_tokens.extend([a1_access_rot, a1_refresh_rot])
        assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {a1_access_rot}"}).status_code == 200

        # 7) Eski refresh token tekrar kullanımı (Reuse Detection) -> tüm Device 1 ailesi iptal!
        reuse_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": a1_refresh})
        assert reuse_resp.status_code == 401
        assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {a1_access_rot}"}).status_code == 401
        assert client.post("/api/v1/auth/refresh", json={"refresh_token": a1_refresh_rot}).status_code == 401
        # Device 2 ayrı aile olduğu için hâlâ aktif kalmalı
        assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {a2_access}"}).status_code == 200

        # 8) Yeni giriş (Device 3) -> Parola değiştirme (Device 2 iptal edilir, Device 3 kalır)
        login_a3 = client.post(
            "/api/v1/auth/login",
            json={"email": user_a_email, "password": user_a_pw1},
            headers={"User-Agent": "KamuFirsat-Android/2.0-Device3"},
        )
        assert login_a3.status_code == 200
        a3_access = login_a3.json()["access_token"]
        captured_tokens.append(a3_access)

        pw_change = client.post(
            "/api/v1/users/me/password",
            headers={"Authorization": f"Bearer {a3_access}"},
            json={"current_password": user_a_pw1, "new_password": user_a_pw2},
        )
        assert pw_change.status_code == 200
        assert pw_change.json()["revoked_other_sessions"] >= 1
        # Device 2 artık geçersiz, Device 3 geçerli
        assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {a2_access}"}).status_code == 401
        assert client.post("/api/v1/auth/refresh", json={"refresh_token": a2_refresh}).status_code == 401
        assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {a3_access}"}).status_code == 200

        # 9) IDOR / BOLA reddi (User A -> User B'nin oturumunu silemez, admin detayına giremez)
        sess_b = client.get("/api/v1/auth/sessions", headers={"Authorization": f"Bearer {b_access}"})
        assert sess_b.status_code == 200
        user_b_session_id = sess_b.json()["sessions"][0]["id"]

        idor_del = client.delete(
            f"/api/v1/auth/sessions/{user_b_session_id}",
            headers={"Authorization": f"Bearer {a3_access}"},
        )
        assert idor_del.status_code == 403
        # User B'nin oturumuna dokunulmadı
        assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {b_access}"}).status_code == 200

        # Normal kullanıcı admin uçlarına erişemez
        assert client.get(f"/api/v1/admin/users/{user_b_id}", headers={"Authorization": f"Bearer {a3_access}"}).status_code == 403

        # 10) Admin RBAC: listele, detay gör, rol güncelle, pasife al (aktif token anında iptal)
        adm_list = client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {adm_access}"})
        assert adm_list.status_code == 200
        assert adm_list.json()["total"] == 3
        assert "password_hash" not in adm_list.text

        adm_detail = client.get(
            f"/api/v1/admin/users/{user_b_id}",
            headers={"Authorization": f"Bearer {adm_access}"},
        )
        assert adm_detail.status_code == 200
        assert adm_detail.json()["email"] == user_b_email

        role_up = client.patch(
            f"/api/v1/admin/users/{user_b_id}/role",
            headers={"Authorization": f"Bearer {adm_access}"},
            json={"role": "admin"},
        )
        assert role_up.status_code == 200
        assert role_up.json()["role"] == "admin"

        role_down = client.patch(
            f"/api/v1/admin/users/{user_b_id}/role",
            headers={"Authorization": f"Bearer {adm_access}"},
            json={"role": "user"},
        )
        assert role_down.status_code == 200
        assert role_down.json()["role"] == "user"

        deact = client.patch(
            f"/api/v1/admin/users/{user_b_id}/status",
            headers={"Authorization": f"Bearer {adm_access}"},
            json={"is_active": False},
        )
        assert deact.status_code == 200
        assert deact.json()["user"]["is_active"] is False
        assert deact.json()["revoked_sessions"] >= 1
        # Pasife alınan User B'nin aktif JWT'si anında reddedilmeli
        assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {b_access}"}).status_code in (401, 403)

        # 11) Brute-force hesap kilitleme (LOGIN_MAX_FAILED_ATTEMPTS=3:
        #     ilk 2 yanlış parola 401, 3. yanlış parola hesabı kilitleyip 429 döner,
        #     4. deneme doğru parolayla bile 429 ACCOUNT_LOCKED ile reddedilir)
        for attempt in range(3):
            bad_login = client.post(
                "/api/v1/auth/login",
                json={"email": user_a_email, "password": "YanlisParola999"},
            )
            if attempt < 2:
                assert bad_login.status_code == 401
            else:
                assert bad_login.status_code == 429
                assert bad_login.json()["error"]["code"] == "ACCOUNT_LOCKED"

        locked_login = client.post(
            "/api/v1/auth/login",
            json={"email": user_a_email, "password": user_a_pw2},
        )
        assert locked_login.status_code == 429
        assert locked_login.json()["error"]["code"] == "ACCOUNT_LOCKED"
        assert int(locked_login.headers.get("retry-after", "0")) >= 1

        # 12) Admin logout -> access ve refresh anında geçersizleşir
        adm_logout = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {adm_access}"})
        assert adm_logout.status_code == 200
        assert client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {adm_access}"}).status_code == 401
        assert client.post("/api/v1/auth/refresh", json={"refresh_token": adm_refresh}).status_code == 401

    app_eng.dispose()

    # 13) Rate limiting 429 doğrulaması (düşük limitli izole uygulama örneği ile)
    _reset_env(monkeypatch, db_url, RATE_LIMIT_LOGIN_PER_MIN="2")
    rl_app, rl_eng = _make_isolated_app(db_url)
    try:
        with TestClient(rl_app) as rl_client:
            for _ in range(2):
                r = rl_client.post("/api/v1/auth/login", json={"email": "unknown.rl@example.com", "password": "BadPassword123"})
                assert r.status_code == 401
            r3 = rl_client.post("/api/v1/auth/login", json={"email": "unknown.rl@example.com", "password": "BadPassword123"})
            assert r3.status_code == 429
            assert r3.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
            assert "retry-after" in r3.headers
            assert "x-ratelimit-limit" in r3.headers
            assert rl_client.get("/api/v1/health").status_code == 200
    finally:
        rl_eng.dispose()

    # 14) security_audit_logs kayıtları tam ve gizli veri sızıntısı sıfır olmalı
    eng = create_db_engine(db_url)
    try:
        with Session(eng) as s:
            logs = list(s.scalars(select(SecurityAuditLog)).all())
            event_types = {row.event_type for row in logs}
            required_events = {
                "login_success",
                "login_failed",
                "account_locked",
                "token_reuse_detected",
                "password_changed",
                "idor_denied",
                "role_changed",
                "status_changed",
                "session_revoked",
            }
            assert required_events.issubset(event_types), f"Eksik audit olayları: {required_events - event_types}"

            idor_rows = [row for row in logs if row.event_type == "idor_denied"]
            assert any(row.actor_user_id == user_a_id and row.target_user_id == user_b_id for row in idor_rows)

            sensitive_values = [
                user_a_pw1,
                user_a_pw2,
                user_b_pw,
                admin_pw,
                TEST_JWT_SECRET,
                "$argon2id$",
                "eyJ",
                *captured_tokens,
            ]
            for row in logs:
                blob = f"{row.event_type}|{row.detail_safe}|{row.status}"
                for secret in sensitive_values:
                    assert secret not in blob, f"Audit log gizli veri sızdırdı ({row.event_type}): {secret[:12]}"
    finally:
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 3. OpenAPI şema denetim testi
# ---------------------------------------------------------------------------
def test_openapi_schema_audit_stage2_checkpoint(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_url = f"sqlite:///{(tmp_path / 'openapi_audit.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")
    _reset_env(monkeypatch, db_url, API_DOCS_ENABLED="true")

    app, app_eng = _make_isolated_app(db_url)
    try:
        with TestClient(app) as client:
            resp = client.get("/openapi.json")
            assert resp.status_code == 200
            schema = resp.json()
    finally:
        app_eng.dispose()

    paths: dict = schema["paths"]

    # 1) Tüm beklenen /api/v1/* ve kök/sağlık uçları eksiksiz bulunmalı
    expected_operations = {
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
    }
    for path, methods in expected_operations.items():
        assert path in paths, f"OpenAPI yolunda eksik endpoint: {path}"
        present = {m.lower() for m in paths[path].keys()}
        assert methods.issubset(present), f"{path} için eksik metotlar: {methods - present}"

    # 2) Bearer güvenlik şeması tanımlı ve korumalı uçlara bağlı olmalı
    security_schemes = schema.get("components", {}).get("securitySchemes", {})
    assert "HTTPBearer" in security_schemes
    assert security_schemes["HTTPBearer"]["type"] == "http"
    assert security_schemes["HTTPBearer"]["scheme"] == "bearer"

    protected_ops = [
        ("/api/v1/auth/logout", "post"),
        ("/api/v1/auth/logout-all", "post"),
        ("/api/v1/auth/sessions", "get"),
        ("/api/v1/auth/sessions/{session_id}", "delete"),
        ("/api/v1/users/me", "get"),
        ("/api/v1/users/me", "patch"),
        ("/api/v1/users/me/password", "post"),
        ("/api/v1/admin/users", "get"),
        ("/api/v1/admin/users/{user_id}", "get"),
        ("/api/v1/admin/users/{user_id}/role", "patch"),
        ("/api/v1/admin/users/{user_id}/status", "patch"),
    ]
    for path, method in protected_ops:
        sec = paths[path][method].get("security", [])
        assert any("HTTPBearer" in entry for entry in sec), f"{method.upper()} {path} Bearer security eksik!"

    # 3) Eski SSR yönetim paneli rotaları OpenAPI'ye asla sızmamalı
    forbidden_legacy_paths = {
        "/dashboard",
        "/sources",
        "/actions/scan",
        "/actions/send-email",
        "/actions/send-telegram",
        "/email-preview",
        "/healthz",
        "/listing/{listing_id}",
    }
    leaked = forbidden_legacy_paths.intersection(paths.keys())
    assert not leaked, f"Eski SSR panel rotaları OpenAPI'ye sızdı: {leaked}"
    assert not any(p.startswith("/actions/") or p.startswith("/listing/") for p in paths)

    # 4) Hiçbir OpenAPI bileşen/yanıt şemasında password_hash veya token_hash alanı olmamalı
    schemas_block = schema.get("components", {}).get("schemas", {})
    for schema_name, schema_def in schemas_block.items():
        props = schema_def.get("properties", {})
        assert "password_hash" not in props, f"{schema_name} şemasında password_hash bulundu!"
        assert "token_hash" not in props, f"{schema_name} şemasında token_hash bulundu!"

    raw_schemas_json = json.dumps(schemas_block)
    assert '"password_hash"' not in raw_schemas_json
    assert '"token_hash"' not in raw_schemas_json

    clear_settings_cache()


# ---------------------------------------------------------------------------
# 4. Üretim ortamı (APP_ENV=production) fail-closed toplu doğrulama testi
# ---------------------------------------------------------------------------
def test_production_fail_closed_matrix_all_guards(monkeypatch: pytest.MonkeyPatch):
    pg_url = _get_pg_test_url()
    valid_prod_env = {
        "APP_ENV": "production",
        "DATABASE_URL": pg_url,
        "JWT_SECRET_KEY": "Prod-Valid-HighEntropy-Secret-Key-A1B2C3D4E5F6!",
        "JWT_ALGORITHM": "HS256",
        "ADMIN_PASSWORD": PROD_ADMIN_PASSWORD,
        "CORS_ALLOWED_ORIGINS": "https://app.kamufirsat.example",
        "CORS_ALLOW_CREDENTIALS": "false",
        "RUN_SCHEDULER": "false",
        "CATCH_UP_MISSED_RUN": "false",
    }

    def _apply(overrides: dict[str, str]) -> None:
        clear_settings_cache()
        monkeypatch.delenv("API_DOCS_ENABLED", raising=False)
        monkeypatch.delenv("ENABLE_DOCS", raising=False)
        merged = dict(valid_prod_env)
        merged.update(overrides)
        for k, v in merged.items():
            monkeypatch.setenv(k, v)
        clear_settings_cache()

    # 1) DATABASE_URL eksik veya SQLite -> DatabaseConfigurationError
    _apply({"DATABASE_URL": ""})
    with pytest.raises(DatabaseConfigurationError):
        get_settings()

    _apply({"DATABASE_URL": "sqlite:///data/kpss.db"})
    with pytest.raises(DatabaseConfigurationError):
        get_settings()

    # 2) JWT_SECRET_KEY eksik / kısa / yer tutucu -> SecurityConfigurationError
    for bad_secret in ("", "kisa-anahtar", "changeme-super-long-placeholder-secret-123456"):
        _apply({"JWT_SECRET_KEY": bad_secret})
        with pytest.raises(SecurityConfigurationError):
            create_app()

    # 3) JWT_ALGORITHM=none -> SecurityConfigurationError
    _apply({"JWT_ALGORITHM": "none"})
    with pytest.raises(SecurityConfigurationError):
        create_app()

    # 4) ADMIN_PASSWORD boş / kısa / yer tutucu -> SecurityConfigurationError
    for bad_admin_pw in ("", "kisa123", "guclu-ve-benzersiz-bir-sifre-belirleyin"):
        _apply({"ADMIN_PASSWORD": bad_admin_pw})
        with pytest.raises(SecurityConfigurationError):
            create_app()

    # 5) CORS wildcard veya geçersiz şema -> SecurityConfigurationError
    for bad_cors in ("*", "https://ok.example,*", "ftp://evil.example"):
        _apply({"CORS_ALLOWED_ORIGINS": bad_cors})
        with pytest.raises(SecurityConfigurationError):
            create_app()

    # 6) Tüm ayarlar geçerliyken üretim uygulaması güvenli şekilde başlar, Swagger kapalı ve HSTS aktif olur
    _reset_pg_schema(pg_url)
    command.upgrade(_make_alembic_config(pg_url), "head")
    _apply({})
    configure_database(pg_url)
    try:
        prod_app = create_app()
        with TestClient(prod_app, base_url="https://kamu-firsat-api.onrender.com") as client:
            h = client.get("/api/v1/health")
            assert h.status_code == 200
            assert h.headers.get("strict-transport-security") == "max-age=31536000; includeSubDomains"
            assert h.headers.get("x-content-type-options") == "nosniff"
            assert h.headers.get("x-frame-options") == "DENY"
            assert h.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
            assert "geolocation=()" in h.headers.get("permissions-policy", "")
            assert client.get("/docs").status_code == 404
            assert client.get("/redoc").status_code == 404
            assert client.get("/openapi.json").status_code == 404
    finally:
        monkeypatch.setenv("APP_ENV", "test")
        monkeypatch.delenv("DATABASE_URL", raising=False)
        clear_settings_cache()
        configure_database()
