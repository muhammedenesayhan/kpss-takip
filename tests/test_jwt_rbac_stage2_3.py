"""Aşama 2.3 — JWT Access/Refresh Token Rotation, Reuse Detection ve RBAC Testleri.

Tüm testler izole test veritabanlarında (SQLite tmp_path + izole PostgreSQL 16 kpss_test)
çalışır; üretim veritabanı asla kullanılmaz.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import (
    BASE_DIR,
    SecurityConfigurationError,
    clear_settings_cache,
    get_api_settings,
    resolve_jwt_algorithm,
    resolve_jwt_secret_key,
)
from app.core.database import CORE_TABLES, create_db_engine, get_db, get_db_engine
from app.core.logging import SecretMaskingFilter, mask_sensitive_text
from app.core.security import create_access_token, hash_password, hash_session_token
from app.main import create_app
from app.models import (
    REVOKE_REASON_REUSE_DETECTED,
    REVOKE_REASON_ROTATED,
    REVOKE_REASON_USER_DEACTIVATED,
    ROLE_ADMIN,
    ROLE_USER,
    Listing,
    User,
    UserSession,
)

DEFAULT_LOCAL_PG_TEST = "postgresql+psycopg://postgres@127.0.0.1:5433/kpss_test"
TEST_JWT_SECRET = "TestOnlyHighEntropyJwtSecretKey_2026_x9K2mPq7vL4nR8wT!"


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


def _b64url_json(obj: dict) -> str:
    raw = json.dumps(obj, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


@pytest.fixture()
def pg_jwt_env(monkeypatch):
    """İzole PostgreSQL 16 + Alembic 0003 head + FastAPI TestClient sağlar."""
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("CATCH_UP_MISSED_RUN", "false")
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET)
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "15")
    monkeypatch.setenv("JWT_REFRESH_TOKEN_EXPIRE_DAYS", "14")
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

    try:
        with TestClient(application) as client:
            yield client, SessionTesting, eng
    finally:
        application.dependency_overrides.clear()
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 1. Alembic 0003 Upgrade / Check / Downgrade / Re-Upgrade (SQLite & PG 16)
# ---------------------------------------------------------------------------

def test_alembic_0003_upgrade_check_downgrade_reupgrade_sqlite_and_postgres(tmp_path: Path):
    sqlite_url = f"sqlite:///{(tmp_path / 'alembic_0003.db').as_posix()}"
    pg_url = _get_pg_test_url()
    _reset_pg_schema(pg_url)

    for db_url in (sqlite_url, pg_url):
        cfg = _make_alembic_config(db_url)
        # Önce 0002'ye çık ve örnek 0002 satırı (user + session + listing) ekle -> backfill testi!
        command.upgrade(cfg, "0002_add_users_and_sessions")

        eng = create_db_engine(db_url)
        try:
            uid = uuid.uuid4()
            sid = uuid.uuid4()
            now = datetime.now(timezone.utc)
            now_param = now if eng.dialect.name == "postgresql" else now.isoformat()
            exp_param = (now + timedelta(days=7)) if eng.dialect.name == "postgresql" else (now + timedelta(days=7)).isoformat()
            with eng.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO users (id, email, password_hash, full_name, role, is_active, is_verified, created_at, updated_at) "
                        "VALUES (:id, :email, :pw, :name, :role, :active, :ver, :ts, :ts)"
                    ),
                    {
                        "id": uid if eng.dialect.name == "postgresql" else uid.hex,
                        "email": "backfill@example.com",
                        "pw": "$argon2id$placeholder",
                        "name": "Backfill Test",
                        "role": "user",
                        "active": True,
                        "ver": False,
                        "ts": now_param,
                    },
                )
                conn.execute(
                    text(
                        "INSERT INTO user_sessions (id, user_id, token_hash, is_revoked, expires_at, created_at) "
                        "VALUES (:id, :uid, :th, :rev, :exp, :ts)"
                    ),
                    {
                        "id": sid if eng.dialect.name == "postgresql" else sid.hex,
                        "uid": uid if eng.dialect.name == "postgresql" else uid.hex,
                        "th": "a" * 64,
                        "rev": False,
                        "exp": exp_param,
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
                        "VALUES ('uid-preserve-0003', 'kariyerkapisi', 'p-0003', 'TEST KURUMU', '0003 Veri Koruma Testi', "
                        "'[]', '', '', '', '', '', '', 'unknown', '', '', '', '', '', '', 'belirsiz', "
                        "'uncertain', '', :ver, '', '', '', :ts, :ts)"
                    ),
                    {"ver": False, "ts": now_param},
                )

            # 0003'e yükselt
            command.upgrade(cfg, "0003_jwt_refresh_tokens_and_rbac")

            cols = {c["name"] for c in inspect(eng).get_columns("user_sessions")}
            assert {"jti", "family_id", "replaced_by_jti", "revoked_reason"}.issubset(cols)
            assert set(CORE_TABLES).issubset(set(inspect(eng).get_table_names()))

            with eng.connect() as conn:
                rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
                assert rev == "0003_jwt_refresh_tokens_and_rbac"
                # Backfill edilen 0002 satırında jti ve family_id dolu olmalı
                row = conn.execute(text("SELECT jti, family_id FROM user_sessions")).first()
                assert row is not None and row[0] and row[1]

            # Downgrade -1 -> 0002 (veriler ve mevcut 5 tablo korunmalı)
            command.downgrade(cfg, "-1")
            cols_down = {c["name"] for c in inspect(eng).get_columns("user_sessions")}
            assert "jti" not in cols_down
            assert "family_id" not in cols_down
            with eng.connect() as conn:
                assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar() == "0002_add_users_and_sessions"
                assert conn.execute(text("SELECT COUNT(*) FROM listings WHERE uid='uid-preserve-0003'")).scalar() == 1
                assert conn.execute(text("SELECT COUNT(*) FROM users WHERE email='backfill@example.com'")).scalar() == 1

            # Re-Upgrade -> head (0004) + 0 fark
            command.upgrade(cfg, "head")
            command.check(cfg)
        finally:
            eng.dispose()


# ---------------------------------------------------------------------------
# 2. Üretimde Eksik / Zayıf JWT_SECRET_KEY ve alg="none" Fail-Closed Testi
# ---------------------------------------------------------------------------

def test_production_jwt_secret_and_algorithm_fail_closed(monkeypatch):
    # Boş, kısa (<32), yer tutucu veya düşük entropili anahtar üretimde kesinlikle reddedilmeli
    for bad_secret in (
        "",
        None,
        "short_secret_12345",
        "change-me-super-secret-key-at-least-32-chars-long",
        "dev-only-non-production-jwt-secret-key-do-not-use-in-prod-0000",
        "a" * 48,
    ):
        with pytest.raises(SecurityConfigurationError):
            resolve_jwt_secret_key(bad_secret, app_env="production")

    # alg="none" ve izinli olmayan algoritmalar reddedilmeli
    for bad_alg in ("none", "None", "NONE", "RS256", "PS256"):
        with pytest.raises(SecurityConfigurationError):
            resolve_jwt_algorithm(bad_alg)

    assert resolve_jwt_algorithm("hs256") == "HS256"

    # get_api_settings() üzerinden tam fail-closed testi
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DATABASE_URL", _get_pg_test_url())
    monkeypatch.setenv("ADMIN_PASSWORD", "Pr0d_Adm!n_Str0ng_P@ss_2026")
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    clear_settings_cache()
    try:
        with pytest.raises(SecurityConfigurationError):
            get_api_settings()

        monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET)
        clear_settings_cache()
        cfg = get_api_settings()
        assert cfg.is_production is True
        assert cfg.jwt_algorithm == "HS256"
        # repr çıktısında secret görünmemeli
        assert TEST_JWT_SECRET not in repr(cfg)
    finally:
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 3. Access Token Doğrulama, Süre Dolumu, Bozuk İmza, alg="none", Refresh Reddi
# ---------------------------------------------------------------------------

def test_access_token_validation_and_security_rejections(pg_jwt_env):
    client, _, _ = pg_jwt_env
    pw = "JwtGuvenlik2026!"
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "jwtuser@example.com", "password": pw, "full_name": "JWT Test"},
    ).json()
    user_id = reg["user"]["id"]

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "jwtuser@example.com", "password": pw},
    )
    assert login_res.status_code == 200
    body = login_res.json()
    assert body["token_type"] == "Bearer"
    assert body["access_token_expires_in"] == 15 * 60
    assert body["access_expires_at"]
    assert body["refresh_expires_at"]
    access_token = body["access_token"]
    refresh_token = body["refresh_token"]

    # Claim kontrolü
    claims = jwt.decode(
        access_token,
        TEST_JWT_SECRET,
        algorithms=["HS256"],
        issuer="kamu-firsat-api",
        audience="kamu-firsat-clients",
    )
    assert claims["sub"] == user_id
    assert claims["role"] == ROLE_USER
    assert claims["type"] == "access"
    assert claims["sid"] and claims["jti"]
    assert claims["iat"] and claims["nbf"] and claims["exp"]

    # Geçerli access token -> 200
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {access_token}"}).status_code == 200

    # Refresh token access token yerine ASLA kabul edilmemeli -> 401
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {refresh_token}"}).status_code == 401

    # Bozulmuş imza -> 401
    tampered = access_token[:-4] + ("AAAA" if not access_token.endswith("AAAA") else "BBBB")
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {tampered}"}).status_code == 401

    # alg="none" saldırısı -> 401
    none_token = f"{_b64url_json({'alg': 'none', 'typ': 'JWT'})}.{_b64url_json(claims)}."
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {none_token}"}).status_code == 401

    # Süresi dolmuş access token -> 401
    expired_tok, _, _ = create_access_token(
        user_id=uuid.UUID(user_id),
        role=ROLE_USER,
        family_id=uuid.UUID(claims["sid"]),
        secret_key=TEST_JWT_SECRET,
        algorithm="HS256",
        issuer="kamu-firsat-api",
        audience="kamu-firsat-clients",
        expire_minutes=1,
        now_utc=datetime.now(timezone.utc) - timedelta(minutes=10),
    )
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {expired_tok}"}).status_code == 401

    # Yanlış iss / aud -> 401
    bad_iss_tok, _, _ = create_access_token(
        user_id=uuid.UUID(user_id),
        role=ROLE_USER,
        family_id=uuid.UUID(claims["sid"]),
        secret_key=TEST_JWT_SECRET,
        algorithm="HS256",
        issuer="wrong-issuer",
        audience="kamu-firsat-clients",
        expire_minutes=15,
    )
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {bad_iss_tok}"}).status_code == 401


# ---------------------------------------------------------------------------
# 4. Refresh Token Rotation ve Tekrar Kullanım (Reuse Detection) Koruması
# ---------------------------------------------------------------------------

def test_refresh_token_rotation_and_reuse_detection_revokes_entire_family(pg_jwt_env):
    client, SessionTesting, _ = pg_jwt_env
    pw = "RotateGuvenli2026!"
    client.post(
        "/api/v1/auth/register",
        json={"email": "rotate@example.com", "password": pw, "full_name": "Rotate Test"},
    )

    # Cihaz 1 (aile F1) ve Cihaz 2 (aile F2) giriş
    dev1 = client.post(
        "/api/v1/auth/login",
        json={"email": "rotate@example.com", "password": pw},
        headers={"User-Agent": "AndroidDevice-1"},
    ).json()
    dev2 = client.post(
        "/api/v1/auth/login",
        json={"email": "rotate@example.com", "password": pw},
        headers={"User-Agent": "AndroidDevice-2"},
    ).json()

    r1 = dev1["refresh_token"]
    a1 = dev1["access_token"]

    # 1) Normal Rotation -> yeni çift üretilir, eski refresh token rotated olarak işaretlenir
    ref_res = client.post("/api/v1/auth/refresh", json={"refresh_token": r1})
    assert ref_res.status_code == 200
    rot = ref_res.json()
    r2 = rot["refresh_token"]
    a2 = rot["access_token"]
    assert r2 != r1
    assert a2 != a1
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {a2}"}).status_code == 200

    with SessionTesting() as s:
        old_row = s.scalars(select(UserSession).where(UserSession.token_hash == hash_session_token(r1))).first()
        new_row = s.scalars(select(UserSession).where(UserSession.token_hash == hash_session_token(r2))).first()
        assert old_row is not None and new_row is not None
        assert old_row.is_revoked is True
        assert old_row.revoked_reason == REVOKE_REASON_ROTATED
        assert old_row.replaced_by_jti == new_row.jti
        assert old_row.family_id == new_row.family_id
        assert new_row.is_revoked is False
        f1_id = old_row.family_id

    # Access token refresh endpoint'ine verilirse reddedilmeli (401)
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": a2}).status_code == 401

    # 2) REUSE DETECTION: Eski (rotate edilmiş) r1 tekrar gönderilir -> 401 VE tüm F1 ailesi iptal!
    replay_res = client.post("/api/v1/auth/refresh", json={"refresh_token": r1})
    assert replay_res.status_code == 401

    with SessionTesting() as s:
        f1_rows = s.scalars(select(UserSession).where(UserSession.family_id == f1_id)).all()
        assert len(f1_rows) == 2
        assert all(row.is_revoked is True for row in f1_rows)
        assert any(row.revoked_reason == REVOKE_REASON_REUSE_DETECTED for row in f1_rows)

    # Kurbanın güncel r2 ve a2 token'ları da güvenlik nedeniyle artık çalışmamalı (401)!
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": r2}).status_code == 401
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {a2}"}).status_code == 401
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {a1}"}).status_code == 401

    # Farklı cihazın (F2) oturumu etkilenmeden devam etmeli (200)
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {dev2['access_token']}"}).status_code == 200


# ---------------------------------------------------------------------------
# 5. Logout, Logout-All, Parola Değişikliği ve GET /api/v1/auth/sessions
# ---------------------------------------------------------------------------

def test_logout_logout_all_password_change_and_sessions_listing(pg_jwt_env):
    client, _, _ = pg_jwt_env
    pw1 = "IlkParola2026!"
    pw2 = "YeniParola2027!"
    client.post(
        "/api/v1/auth/register",
        json={"email": "sessions@example.com", "password": pw1, "full_name": "Oturum Sahibi"},
    )

    d1 = client.post("/api/v1/auth/login", json={"email": "sessions@example.com", "password": pw1}, headers={"User-Agent": "Phone-A"}).json()
    d2 = client.post("/api/v1/auth/login", json={"email": "sessions@example.com", "password": pw1}, headers={"User-Agent": "Phone-B"}).json()
    d3 = client.post("/api/v1/auth/login", json={"email": "sessions@example.com", "password": pw1}, headers={"User-Agent": "Phone-C"}).json()

    # d1'i bir kez rotate et -> aktif oturum sayısı hâlâ 3 olmalı (eski rotated satır listelenmemeli)
    d1 = client.post("/api/v1/auth/refresh", json={"refresh_token": d1["refresh_token"]}).json()

    # GET /api/v1/auth/sessions
    s_res = client.get("/api/v1/auth/sessions", headers={"Authorization": f"Bearer {d1['access_token']}"})
    assert s_res.status_code == 200
    s_body = s_res.json()
    assert s_body["total"] == 3
    assert len(s_body["sessions"]) == 3
    assert sum(1 for item in s_body["sessions"] if item["is_current"]) == 1
    # token_hash, jti veya ham token ASLA yanıt metninde bulunmamalı
    assert "token_hash" not in s_res.text
    assert d1["refresh_token"] not in s_res.text
    assert d1["access_token"] not in s_res.text

    # 1) Logout (d3) -> hem access hem refresh reddedilir
    assert client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {d3['access_token']}"}).status_code == 200
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {d3['access_token']}"}).status_code == 401
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": d3["refresh_token"]}).status_code == 401

    # 2) Parola değişikliği (d1 üzerinden) -> d2'nin hem access hem refresh token'ı iptal olur
    chg = client.post(
        "/api/v1/users/me/password",
        headers={"Authorization": f"Bearer {d1['access_token']}"},
        json={"current_password": pw1, "new_password": pw2},
    )
    assert chg.status_code == 200
    assert chg.json()["revoked_other_sessions"] == 1
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {d2['access_token']}"}).status_code == 401
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": d2["refresh_token"]}).status_code == 401
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {d1['access_token']}"}).status_code == 200

    # 3) Logout-all (d1 üzerinden) -> d1'in hem access hem refresh token'ı iptal olur
    assert client.post("/api/v1/auth/logout-all", headers={"Authorization": f"Bearer {d1['access_token']}"}).status_code == 200
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {d1['access_token']}"}).status_code == 401
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": d1["refresh_token"]}).status_code == 401


# ---------------------------------------------------------------------------
# 6. RBAC Yetkilendirme ve Admin Uç Noktaları Testleri
# ---------------------------------------------------------------------------

def test_rbac_admin_endpoints_and_deactivation_revokes_tokens(pg_jwt_env):
    client, SessionTesting, _ = pg_jwt_env
    pw = "RbacGuclu2026!"

    # 1) Normal kullanıcı ve yönetici adayını kayıt et (HTTP üzerinden rol yükseltme kapalı)
    reg_user = client.post(
        "/api/v1/auth/register",
        json={"email": "normal@example.com", "password": pw, "full_name": "Normal Kullanıcı"},
    ).json()["user"]
    reg_admin = client.post(
        "/api/v1/auth/register",
        json={"email": "yonetici@example.com", "password": pw, "full_name": "Sistem Yöneticisi"},
    ).json()["user"]
    assert reg_admin["role"] == ROLE_USER

    # Admin rolü yalnızca doğrudan DB/CLI üzerinden atanır (açık HTTP arka kapısı yoktur)
    with SessionTesting() as s:
        adm = s.get(User, uuid.UUID(reg_admin["id"]))
        adm.role = ROLE_ADMIN
        s.commit()

    user_login = client.post("/api/v1/auth/login", json={"email": "normal@example.com", "password": pw}).json()
    admin_login = client.post("/api/v1/auth/login", json={"email": "yonetici@example.com", "password": pw}).json()

    user_headers = {"Authorization": f"Bearer {user_login['access_token']}"}
    admin_headers = {"Authorization": f"Bearer {admin_login['access_token']}"}

    # Kimlik doğrulamasız -> 401
    assert client.get("/api/v1/admin/users").status_code == 401
    assert client.patch(f"/api/v1/admin/users/{reg_user['id']}/role", json={"role": "admin"}).status_code == 401
    assert client.patch(f"/api/v1/admin/users/{reg_user['id']}/status", json={"is_active": False}).status_code == 401

    # Normal kullanıcı -> admin uçları 403 Forbidden
    assert client.get("/api/v1/admin/users", headers=user_headers).status_code == 403
    assert client.patch(
        f"/api/v1/admin/users/{reg_user['id']}/role",
        headers=user_headers,
        json={"role": "admin"},
    ).status_code == 403
    assert client.patch(
        f"/api/v1/admin/users/{reg_user['id']}/status",
        headers=user_headers,
        json={"is_active": False},
    ).status_code == 403

    # Admin -> GET /api/v1/admin/users 200 + sayfalamalı + password_hash yok
    r_list = client.get("/api/v1/admin/users?page=1&page_size=10", headers=admin_headers)
    assert r_list.status_code == 200
    list_body = r_list.json()
    assert list_body["total"] == 2
    assert list_body["page"] == 1
    assert list_body["total_pages"] == 1
    assert "password_hash" not in r_list.text

    # Admin normal kullanıcı rolünü güncelleyebilir (admin -> user)
    r_prom = client.patch(
        f"/api/v1/admin/users/{reg_user['id']}/role",
        headers=admin_headers,
        json={"role": "admin"},
    )
    assert r_prom.status_code == 200
    assert r_prom.json()["role"] == ROLE_ADMIN

    r_dem = client.patch(
        f"/api/v1/admin/users/{reg_user['id']}/role",
        headers=admin_headers,
        json={"role": "user"},
    )
    assert r_dem.status_code == 200
    assert r_dem.json()["role"] == ROLE_USER

    # Admin kendi rolünü düşüremez -> 400
    r_self_demote = client.patch(
        f"/api/v1/admin/users/{reg_admin['id']}/role",
        headers=admin_headers,
        json={"role": "user"},
    )
    assert r_self_demote.status_code == 400

    # Admin kendi hesabını pasife alamaz -> 400
    r_self_deact = client.patch(
        f"/api/v1/admin/users/{reg_admin['id']}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert r_self_deact.status_code == 400

    # Olmayan kullanıcı -> 404
    assert client.patch(
        f"/api/v1/admin/users/{uuid.uuid4()}/role",
        headers=admin_headers,
        json={"role": "admin"},
    ).status_code == 404

    # Admin normal kullanıcıyı pasife alır -> tüm aktif oturum/token'ları anında iptal olur!
    r_deact = client.patch(
        f"/api/v1/admin/users/{reg_user['id']}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert r_deact.status_code == 200
    assert r_deact.json()["user"]["is_active"] is False
    assert r_deact.json()["revoked_sessions"] >= 1

    with SessionTesting() as s:
        u_sessions = s.scalars(select(UserSession).where(UserSession.user_id == uuid.UUID(reg_user["id"]))).all()
        assert all(sess.is_revoked and sess.revoked_reason == REVOKE_REASON_USER_DEACTIVATED for sess in u_sessions)

    # Pasife alınan kullanıcının mevcut access ve refresh token'ları anında reddedilmeli
    assert client.get("/api/v1/users/me", headers=user_headers).status_code == 403
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": user_login["refresh_token"]}).status_code == 401

    # Sonradan yeniden aktif edilse bile eski iptal edilmiş token'lar artık çalışmamalı (401)!
    r_react = client.patch(
        f"/api/v1/admin/users/{reg_user['id']}/status",
        headers=admin_headers,
        json={"is_active": True},
    )
    assert r_react.status_code == 200
    assert client.get("/api/v1/users/me", headers=user_headers).status_code == 401
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": user_login["refresh_token"]}).status_code == 401


# ---------------------------------------------------------------------------
# 7. Log Maskeleme Testi (JWT ve JWT_SECRET_KEY Sızıntısı Sıfır)
# ---------------------------------------------------------------------------

def test_log_masking_redacts_jwts_and_jwt_secret_key(monkeypatch):
    canary_secret = "CanaryJwtSigningSecretKey_998877665544332211!!"
    monkeypatch.setenv("JWT_SECRET_KEY", canary_secret)

    sample_jwt, _, _ = create_access_token(
        user_id=uuid.uuid4(),
        role=ROLE_USER,
        family_id=uuid.uuid4(),
        secret_key=canary_secret,
        algorithm="HS256",
        issuer="kamu-firsat-api",
        audience="kamu-firsat-clients",
        expire_minutes=15,
    )
    none_jwt = f"{_b64url_json({'alg': 'none'})}.{_b64url_json({'sub': '123'})}."
    raw_log = f"Debug jwt={sample_jwt} none={none_jwt} secret={canary_secret} JWT_SECRET_KEY={canary_secret}"

    masked = mask_sensitive_text(raw_log)
    assert sample_jwt not in masked
    assert none_jwt not in masked
    assert canary_secret not in masked
    assert "eyJ" not in masked

    rec = logging.LogRecord(
        name="app.jwt_test",
        level=logging.WARNING,
        pathname=__file__,
        lineno=1,
        msg="Token=%s Secret=%s",
        args=(sample_jwt, canary_secret),
        exc_info=None,
    )
    assert SecretMaskingFilter().filter(rec) is True
    assert sample_jwt not in rec.getMessage()
    assert canary_secret not in rec.getMessage()
