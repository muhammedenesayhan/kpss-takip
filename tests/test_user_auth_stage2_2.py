"""Aşama 2.2 — Kullanıcı Kayıt, Argon2id Parola Hashleme, Giriş/Çıkış ve Profil Testleri.

Tüm testler izole test veritabanları (SQLite tmp_path + izole PostgreSQL 16 kpss_test)
üzerinde çalışır; üretim veritabanı asla kullanılmaz.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from argon2 import PasswordHasher, Type
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import BASE_DIR, clear_settings_cache
from app.core.database import CORE_TABLES, create_db_engine, get_db, get_db_engine
from app.core.logging import SecretMaskingFilter, mask_sensitive_text
from app.core.security import (
    generate_session_token,
    hash_password,
    hash_session_token,
    verify_password,
)
from app.main import create_app
from app.models import Listing, User, UserSession

DEFAULT_LOCAL_PG_TEST = "postgresql+psycopg://postgres@127.0.0.1:5433/kpss_test"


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


@pytest.fixture()
def pg_auth_env(monkeypatch):
    """İzole PostgreSQL 16 test veritabanı + Alembic head + FastAPI TestClient sağlar."""
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("CATCH_UP_MISSED_RUN", "false")
    # 8 doğrulama isteğini tek testte çalıştıran kayıt matrisi için yüksek pencere
    monkeypatch.setenv("RATE_LIMIT_REGISTER_PER_MIN", "100")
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
# 1. Alembic 0002 Upgrade / Check / Downgrade / Re-Upgrade (SQLite & PG 16)
# ---------------------------------------------------------------------------

def test_alembic_0002_upgrade_check_downgrade_reupgrade_sqlite_and_postgres(tmp_path: Path):
    sqlite_url = f"sqlite:///{(tmp_path / 'alembic_0002.db').as_posix()}"
    pg_url = _get_pg_test_url()
    _reset_pg_schema(pg_url)

    for db_url in (sqlite_url, pg_url):
        cfg = _make_alembic_config(db_url)
        command.upgrade(cfg, "0002_add_users_and_sessions")

        eng = create_db_engine(db_url)
        try:
            tables = set(inspect(eng).get_table_names())
            assert set(CORE_TABLES).issubset(tables)
            assert "users" in tables
            assert "user_sessions" in tables

            with eng.connect() as conn:
                rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
                assert rev == "0002_add_users_and_sessions"

            # Mevcut 5 tablodan listings'e 0001 şemasıyla veri koy -> downgrade -1 veriyi KORUMALI!
            now_param = "2026-12-09 09:00:00"
            with eng.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO listings (uid, source, external_id, institution, title, positions_json, "
                        "position_summary, total_count, locations, education_req, kpss_type, min_score, "
                        "kpss_required, age_req, special_conditions, application_method, official_url, "
                        "apply_url, discovered_via, status, eligibility, eligibility_reasons, verified, "
                        "verification_note, content_hash, raw_text, first_seen_at, last_seen_at) "
                        "VALUES (:uid, 'kariyerkapisi', 'preserve-1', 'TEST KURUMU', 'Mevcut Veri Koruma Testi', "
                        "'[]', '', '', '', '', '', '', 'unknown', '', '', '', '', '', '', 'belirsiz', "
                        "'uncertain', '', :ver, '', '', '', :ts, :ts)"
                    ),
                    {"uid": "uid-preserve-during-0002-downgrade", "ver": False, "ts": now_param},
                )

            # Downgrade -1 -> 0001_initial_baseline
            command.downgrade(cfg, "-1")
            tables_down = set(inspect(eng).get_table_names())
            assert "users" not in tables_down
            assert "user_sessions" not in tables_down
            assert set(CORE_TABLES).issubset(tables_down)

            with eng.connect() as conn:
                rev_down = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
                assert rev_down == "0001_initial_baseline"
                kept = conn.execute(
                    text("SELECT COUNT(*) FROM listings WHERE uid = 'uid-preserve-during-0002-downgrade'")
                ).scalar()
                assert kept == 1

            # Re-Upgrade -> head (0003) ve 0 fark kontrolü
            command.upgrade(cfg, "head")
            command.check(cfg)
            tables_reup = set(inspect(eng).get_table_names())
            assert "users" in tables_reup
            assert "user_sessions" in tables_reup
        finally:
            eng.dispose()


# ---------------------------------------------------------------------------
# 2. Kullanıcı Kayıt, E-posta Normalizasyon, 409, Zayıf Parola, Mass-Assignment
# ---------------------------------------------------------------------------

def test_register_success_normalization_duplicate_409_and_argon2id(pg_auth_env):
    client, SessionTesting, _ = pg_auth_env
    plain_pw = "GucluParola2026!"

    r = client.post(
        "/api/v1/auth/register",
        json={
            "email": "  Enes.Ayhan@Example.COM  ",
            "password": plain_pw,
            "full_name": "  Enes Ayhan  ",
            "kpss_score_type": "p94",
            "kpss_score": 82.45,
            "preferred_city": "  Ankara ",
        },
    )
    assert r.status_code == 201
    data = r.json()
    user_data = data["user"]
    assert user_data["email"] == "enes.ayhan@example.com"
    assert user_data["full_name"] == "Enes Ayhan"
    assert user_data["role"] == "user"
    assert user_data["kpss_score_type"] == "P94"
    assert user_data["kpss_score"] == 82.45
    assert user_data["preferred_city"] == "Ankara"
    assert user_data["is_active"] is True
    assert user_data["is_verified"] is False
    # Yanıtta password_hash veya düz parola asla bulunmamalı
    assert "password_hash" not in user_data
    assert plain_pw not in r.text
    assert "$argon2id$" not in r.text

    # Veritabanında Argon2id hash doğrulaması (düz parola kesinlikle yok)
    with SessionTesting() as s:
        db_user = s.scalars(select(User).where(User.email == "enes.ayhan@example.com")).first()
        assert db_user is not None
        assert db_user.password_hash != plain_pw
        assert db_user.password_hash.startswith("$argon2id$")
        assert verify_password(plain_pw, db_user.password_hash) is True
        assert verify_password("YanlisParola123", db_user.password_hash) is False

    # Tekrarlı e-posta (farklı büyük/küçük harfle bile) -> 409 Conflict
    r_dup = client.post(
        "/api/v1/auth/register",
        json={
            "email": "ENES.AYHAN@EXAMPLE.COM",
            "password": "BaskaParola2026!",
            "full_name": "Tekrar Kayıt",
        },
    )
    assert r_dup.status_code == 409
    assert r_dup.json()["error"]["code"] == "CONFLICT"


def test_register_rejects_weak_passwords_and_mass_assignment(pg_auth_env):
    client, _, _ = pg_auth_env

    weak_passwords = [
        "Kisa1A",          # < 8 karakter
        "kucukharf123",    # büyük harf yok
        "BUYUKHARF123",    # küçük harf yok
        "RakamYokParola",  # rakam yok
        "Aa1" * 50,        # > 128 karakter
    ]
    for idx, weak_pw in enumerate(weak_passwords):
        r = client.post(
            "/api/v1/auth/register",
            json={
                "email": f"weak{idx}@example.com",
                "password": weak_pw,
                "full_name": "Test Kullanıcı",
            },
        )
        assert r.status_code == 422, f"Zayıf parola kabul edildi: idx={idx}"
        # Hata yanıtında düz parola sızmamalı
        assert weak_pw not in r.text

    # Mass-assignment saldırıları (role, is_active, is_verified) reddedilmeli
    for extra_payload in (
        {"role": "admin"},
        {"is_active": False},
        {"is_verified": True},
    ):
        body = {
            "email": "massassign@example.com",
            "password": "GucluParola2026!",
            "full_name": "Yetki Yükseltme Denemesi",
            **extra_payload,
        }
        r = client.post("/api/v1/auth/register", json=body)
        assert r.status_code == 422
        assert r.json()["error"]["code"] == "VALIDATION_ERROR"


# ---------------------------------------------------------------------------
# 3. Giriş, Hatalı Bilgi (401), Pasif Hesap (403), SHA-256 Oturum ve Rehash
# ---------------------------------------------------------------------------

def test_login_errors_inactive_account_session_hash_and_auto_rehash(pg_auth_env):
    client, SessionTesting, _ = pg_auth_env
    plain_pw = "GirisParola2026!"

    client.post(
        "/api/v1/auth/register",
        json={"email": "uye@example.com", "password": plain_pw, "full_name": "Üye Test"},
    )

    # Bilinmeyen e-posta ve hatalı parola AYNI güvenli 401 mesajını döndürmeli
    r_unknown = client.post(
        "/api/v1/auth/login",
        json={"email": "olmayan@example.com", "password": plain_pw},
    )
    r_wrong_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "uye@example.com", "password": "YanlisParola2026!"},
    )
    assert r_unknown.status_code == 401
    assert r_wrong_pw.status_code == 401
    assert r_unknown.json()["error"]["message"] == "E-posta veya parola hatalı."
    assert r_wrong_pw.json()["error"]["message"] == "E-posta veya parola hatalı."

    # Eski/düşük maliyetli Argon2id hash yerleştir -> girişte otomatik rehash doğrulaması
    legacy_hasher = PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1, type=Type.ID)
    old_hash = legacy_hasher.hash(plain_pw)
    with SessionTesting() as s:
        u = s.scalars(select(User).where(User.email == "uye@example.com")).first()
        u.password_hash = old_hash
        s.commit()

    # Başarılı giriş (büyük harfli e-posta normalizasyonuyla)
    r_ok = client.post(
        "/api/v1/auth/login",
        json={"email": "UYE@EXAMPLE.COM", "password": plain_pw},
        headers={"User-Agent": "KamuFirsatTest/1.0"},
    )
    assert r_ok.status_code == 200
    login_data = r_ok.json()
    token = login_data["access_token"]
    refresh_token = login_data["refresh_token"]
    assert login_data["token_type"] == "Bearer"
    assert token.count(".") == 2
    assert refresh_token.count(".") == 2
    assert "password_hash" not in login_data["user"]
    assert plain_pw not in r_ok.text

    # DB'de ham refresh token yerine yalnızca SHA-256 özeti saklanmalı ve otomatik rehash yapılmış olmalı
    with SessionTesting() as s:
        u = s.scalars(select(User).where(User.email == "uye@example.com")).first()
        assert u.last_login_at is not None
        assert u.password_hash != old_hash
        assert u.password_hash.startswith("$argon2id$")

        sess = s.scalars(select(UserSession).where(UserSession.user_id == u.id)).first()
        assert sess is not None
        assert sess.token_hash == hash_session_token(refresh_token)
        assert sess.token_hash != refresh_token
        assert sess.user_agent == "KamuFirsatTest/1.0"
        assert sess.is_revoked is False

        # Hesabı pasife çek -> 403 Forbidden (mevcut oturum da reddedilmeli)
        u.is_active = False
        s.commit()

    r_inactive_login = client.post(
        "/api/v1/auth/login",
        json={"email": "uye@example.com", "password": plain_pw},
    )
    assert r_inactive_login.status_code == 403
    assert r_inactive_login.json()["error"]["code"] == "FORBIDDEN"

    r_inactive_me = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})
    assert r_inactive_me.status_code == 403


# ---------------------------------------------------------------------------
# 4. Çıkış (logout), Tüm Oturumlardan Çıkış (logout-all) ve Süresi Dolmuş Token
# ---------------------------------------------------------------------------

def test_logout_logout_all_and_expired_session_rejected(pg_auth_env):
    client, SessionTesting, _ = pg_auth_env
    pw = "OturumTest2026!"
    client.post(
        "/api/v1/auth/register",
        json={"email": "oturum@example.com", "password": pw, "full_name": "Oturum Test"},
    )

    t1 = client.post("/api/v1/auth/login", json={"email": "oturum@example.com", "password": pw}).json()["access_token"]
    t2 = client.post("/api/v1/auth/login", json={"email": "oturum@example.com", "password": pw}).json()["access_token"]
    t3 = client.post("/api/v1/auth/login", json={"email": "oturum@example.com", "password": pw}).json()["access_token"]

    # Tekil logout -> t1 iptal, t2 ve t3 çalışmaya devam eder
    r_out1 = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {t1}"})
    assert r_out1.status_code == 200
    assert r_out1.json()["revoked_sessions"] == 1

    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {t1}"}).status_code == 401
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {t2}"}).status_code == 200

    # logout-all -> kalan tüm oturumlar (t2 ve t3) iptal olur
    r_out_all = client.post("/api/v1/auth/logout-all", headers={"Authorization": f"Bearer {t2}"})
    assert r_out_all.status_code == 200
    assert r_out_all.json()["revoked_sessions"] == 2

    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {t2}"}).status_code == 401
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {t3}"}).status_code == 401

    # Eksik veya geçersiz Authorization başlığı -> 401
    assert client.get("/api/v1/users/me").status_code == 401
    assert client.get("/api/v1/users/me", headers={"Authorization": "Basic abc"}).status_code == 401

    # Süresi dolmuş oturum -> 401
    login4 = client.post("/api/v1/auth/login", json={"email": "oturum@example.com", "password": pw}).json()
    t4 = login4["access_token"]
    r4 = login4["refresh_token"]
    with SessionTesting() as s:
        sess = s.scalars(select(UserSession).where(UserSession.token_hash == hash_session_token(r4))).first()
        sess.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        s.commit()
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {t4}"}).status_code == 401


# ---------------------------------------------------------------------------
# 5. Profil Okuma/Güncelleme, Hassas Alan Engeli ve Parola Değiştirme
# ---------------------------------------------------------------------------

def test_user_profile_update_and_password_change(pg_auth_env):
    client, SessionTesting, _ = pg_auth_env
    old_pw = "EskiParola2026!"
    new_pw = "YeniParola2027!"

    client.post(
        "/api/v1/auth/register",
        json={"email": "profil@example.com", "password": old_pw, "full_name": "İlk Ad"},
    )
    tok_main = client.post("/api/v1/auth/login", json={"email": "profil@example.com", "password": old_pw}).json()["access_token"]
    tok_other = client.post("/api/v1/auth/login", json={"email": "profil@example.com", "password": old_pw}).json()["access_token"]

    # GET /api/v1/users/me
    r_me = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {tok_main}"})
    assert r_me.status_code == 200
    assert r_me.json()["full_name"] == "İlk Ad"
    assert "password_hash" not in r_me.json()

    # PATCH /api/v1/users/me (güvenli alanlar)
    r_patch = client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {tok_main}"},
        json={
            "full_name": "Güncel Şanlıurfa Adayı",
            "kpss_score_type": "P94",
            "kpss_score": 76.85,
            "preferred_city": "Şanlıurfa",
        },
    )
    assert r_patch.status_code == 200
    p_data = r_patch.json()
    assert p_data["full_name"] == "Güncel Şanlıurfa Adayı"
    assert p_data["kpss_score_type"] == "P94"
    assert p_data["kpss_score"] == 76.85
    assert p_data["preferred_city"] == "Şanlıurfa"
    assert p_data["role"] == "user"

    # PATCH hassas alanları reddetmeli (role, is_active, is_verified, email, password_hash)
    for forbidden_patch in (
        {"role": "admin"},
        {"is_active": False},
        {"is_verified": True},
        {"email": "baska@example.com"},
        {"password_hash": "$argon2id$fake"},
    ):
        r_forb = client.patch(
            "/api/v1/users/me",
            headers={"Authorization": f"Bearer {tok_main}"},
            json=forbidden_patch,
        )
        assert r_forb.status_code == 422

    # Geçersiz KPSS puanı (0-100 dışı) veya puan türü reddedilmeli
    assert client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {tok_main}"},
        json={"kpss_score": 105.0},
    ).status_code == 422
    assert client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {tok_main}"},
        json={"kpss_score_type": "P1"},
    ).status_code == 422

    # Parola değiştirme: hatalı mevcut parola -> 401
    r_bad_cur = client.post(
        "/api/v1/users/me/password",
        headers={"Authorization": f"Bearer {tok_main}"},
        json={"current_password": "YanlisMevcut123", "new_password": new_pw},
    )
    assert r_bad_cur.status_code == 401

    # Parola değiştirme: mevcut ile aynı yeni parola -> 400
    r_same = client.post(
        "/api/v1/users/me/password",
        headers={"Authorization": f"Bearer {tok_main}"},
        json={"current_password": old_pw, "new_password": old_pw},
    )
    assert r_same.status_code == 400

    # Parola değiştirme: başarılı -> diğer aktif oturum sonlanır, mevcut oturum devam eder
    r_chg = client.post(
        "/api/v1/users/me/password",
        headers={"Authorization": f"Bearer {tok_main}"},
        json={"current_password": old_pw, "new_password": new_pw},
    )
    assert r_chg.status_code == 200
    assert r_chg.json()["revoked_other_sessions"] == 1
    assert old_pw not in r_chg.text
    assert new_pw not in r_chg.text

    # Diğer cihaz oturumu iptal edilmiş olmalı, mevcut oturum aktif kalmalı
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {tok_other}"}).status_code == 401
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {tok_main}"}).status_code == 200

    # Eski parola artık giriş yapamamalı, yeni parola yapabilmeli
    assert client.post("/api/v1/auth/login", json={"email": "profil@example.com", "password": old_pw}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": "profil@example.com", "password": new_pw}).status_code == 200

    # ON DELETE CASCADE doğrulaması (kullanıcı silinince oturumları da silinir)
    with SessionTesting() as s:
        u = s.scalars(select(User).where(User.email == "profil@example.com")).first()
        uid = u.id
        s.delete(u)
        s.commit()
        rem = s.scalars(select(UserSession).where(UserSession.user_id == uid)).all()
        assert rem == []


# ---------------------------------------------------------------------------
# 6. Log Maskeleme Testi (Oturum Token'ı ve Argon2id Hash Sızıntı Kontrolü)
# ---------------------------------------------------------------------------

def test_log_masking_redacts_session_tokens_and_argon2_hashes():
    real_token = generate_session_token()
    real_hash = hash_password("MaskelemeTest2026!")

    raw_msg = f"Auth debug: Authorization=Bearer {real_token} token={real_token} hash={real_hash}"
    masked = mask_sensitive_text(raw_msg)
    assert real_token not in masked
    assert real_hash not in masked
    assert "$argon2id$" not in masked

    # SecretMaskingFilter'ı gerçek LogRecord üzerinde doğrula
    rec = logging.LogRecord(
        name="app.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Leaked %s and %s",
        args=(real_token, real_hash),
        exc_info=None,
    )
    filt = SecretMaskingFilter()
    assert filt.filter(rec) is True
    final_msg = rec.getMessage()
    assert real_token not in final_msg
    assert real_hash not in final_msg
