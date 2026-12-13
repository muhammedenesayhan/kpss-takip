"""Aşama 5.5 — Şifremi Unuttum (Password Reset), E-posta Doğrulama ve Alembic 0007 Testleri.

Kapsam:
1. Alembic 0007 upgrade head -> alembic check (0 fark) -> downgrade -1 -> upgrade head (SQLite & PG16).
2. Şifre sıfırlama isteği user enumeration engeli (kayıtlı/kayıtsız aynı 200 OK yanıtı),
   DB'de ham token olmaması (yalnızca SHA-256), tek kullanımlık ve süre sonu kontrolü,
   sıfırlama sonrası eski JWT oturumlarının anında 401 dönmesi, brute-force kilidinin açılması
   ve yeni Argon2id parolayla giriş.
3. E-posta doğrulama isteği & onayı -> users.is_verified = True, idempotent tekrar istek,
   audit loglarında 0 sır/PII sızıntısı.
4. Sıkı rate limiting (429) ve ENABLE_LEGACY_NOTIFICATIONS=false + AUTH_MAIL_ENABLED=false izolasyonu.
"""
from __future__ import annotations

import os
import smtplib
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, text
from sqlalchemy.orm import sessionmaker

from app.api.v1.endpoints.auth import get_auth_mail_transport
from app.core.config import clear_settings_cache, get_api_settings
from app.core.database import create_db_engine, get_db, get_db_engine
from app.core.logging import mask_sensitive_text
from app.main import create_app
from app.models import (
    AUTH_ACTION_EMAIL_VERIFY,
    AUTH_ACTION_PASSWORD_RESET,
    AuthActionToken,
    SecurityAuditLog,
    User,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ALEMBIC_INI = PROJECT_ROOT / "alembic.ini"
REV_0008 = "0008_add_listing_reports"
REV_0007 = "0007_add_auth_action_tokens"
REV_0006 = "0006_devices_and_push_deliveries"
TEST_JWT_SECRET = "stage5-5-auth-recovery-jwt-secret-key-998877665544332211"


class _FakeAuthMailTransport:
    def __init__(self) -> None:
        self.reset_messages: list[dict] = []
        self.verify_messages: list[dict] = []

    def send_password_reset(
        self, *, to_email: str, full_name: str, token: str, expire_minutes: int
    ) -> bool:
        self.reset_messages.append(
            {
                "to_email": to_email,
                "full_name": full_name,
                "token": token,
                "expire_minutes": expire_minutes,
            }
        )
        return True

    def send_email_verification(
        self, *, to_email: str, full_name: str, token: str, expire_hours: int
    ) -> bool:
        self.verify_messages.append(
            {
                "to_email": to_email,
                "full_name": full_name,
                "token": token,
                "expire_hours": expire_hours,
            }
        )
        return True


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
    *,
    mail_transport: _FakeAuthMailTransport | None = None,
    **extra_env: str,
):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("CATCH_UP_MISSED_RUN", "false")
    monkeypatch.setenv("ENABLE_LEGACY_NOTIFICATIONS", "false")
    monkeypatch.setenv("AUTH_MAIL_ENABLED", "false")
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET)
    monkeypatch.setenv("LOGIN_MAX_FAILED_ATTEMPTS", "2")
    monkeypatch.setenv("LOGIN_LOCKOUT_MINUTES", "15")
    monkeypatch.setenv("RATE_LIMIT_AUTH_RECOVERY_PER_MIN", extra_env.get("RATE_LIMIT_AUTH_RECOVERY_PER_MIN", "20"))
    monkeypatch.setenv(
        "RATE_LIMIT_AUTH_RECOVERY_CONFIRM_PER_MIN",
        extra_env.get("RATE_LIMIT_AUTH_RECOVERY_CONFIRM_PER_MIN", "20"),
    )
    for k, v in extra_env.items():
        monkeypatch.setenv(k, v)
    clear_settings_cache()

    eng = create_db_engine(db_url)
    SessionLocal = sessionmaker(bind=eng, autoflush=False, autocommit=False, expire_on_commit=False)
    app = create_app(get_api_settings())

    def _override_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_db_engine] = lambda: eng
    if mail_transport is not None:
        app.dependency_overrides[get_auth_mail_transport] = lambda: mail_transport
    return app, eng, SessionLocal


# ---------------------------------------------------------------------------
# 1. Alembic 0007 Upgrade / Check / Downgrade / Re-Upgrade (SQLite & PG16)
# ---------------------------------------------------------------------------
def test_alembic_0007_upgrade_check_downgrade_reupgrade_sqlite_and_postgres(tmp_path: Path):
    pg_url = _get_pg_test_url()
    _reset_pg_schema(pg_url)
    sqlite_url = f"sqlite:///{(tmp_path / 'alembic_0007.db').as_posix()}"

    for db_url in (sqlite_url, pg_url):
        cfg = _make_alembic_config(db_url)
        command.upgrade(cfg, REV_0007)
        assert _current_revision(db_url) == REV_0007

        eng = create_db_engine(db_url)
        try:
            tables = set(inspect(eng).get_table_names())
            assert "auth_action_tokens" in tables
            assert {"listings", "users", "devices", "push_deliveries"}.issubset(tables)
        finally:
            eng.dispose()

        command.downgrade(cfg, "-1")
        assert _current_revision(db_url) == REV_0006

        eng = create_db_engine(db_url)
        try:
            tables_down = set(inspect(eng).get_table_names())
            assert "auth_action_tokens" not in tables_down
            assert {"listings", "users", "devices", "push_deliveries"}.issubset(tables_down)
        finally:
            eng.dispose()

        command.upgrade(cfg, REV_0007)
        assert _current_revision(db_url) == REV_0007
        command.upgrade(cfg, "head")
        assert _current_revision(db_url) == REV_0008
        command.check(cfg)


# ---------------------------------------------------------------------------
# 2. Password Reset + Email Verification E2E (SQLite & PG16)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_password_reset_and_email_verification_e2e_security(
    backend: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    if backend == "postgres":
        db_url = _get_pg_test_url()
        _reset_pg_schema(db_url)
    else:
        db_url = f"sqlite:///{(tmp_path / 'auth_recovery.db').as_posix()}"

    command.upgrade(_make_alembic_config(db_url), "head")
    fake_mail = _FakeAuthMailTransport()
    app, eng, SessionLocal = _make_isolated_app(db_url, monkeypatch, mail_transport=fake_mail)

    try:
        with TestClient(app) as client:
            # 1) Kullanıcı kaydı + giriş
            r_reg = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "Aday.Recovery@Example.com",
                    "password": "OldStrongPassword1",
                    "full_name": "Aday Kullanıcı",
                },
            )
            assert r_reg.status_code == 201
            assert r_reg.json()["user"]["is_verified"] is False

            r_login = client.post(
                "/api/v1/auth/login",
                json={"email": "aday.recovery@example.com", "password": "OldStrongPassword1"},
            )
            assert r_login.status_code == 200
            old_access = r_login.json()["access_token"]
            hdr = {"Authorization": f"Bearer {old_access}"}

            # 2) E-posta doğrulama isteği + onayı
            r_ver_req = client.post("/api/v1/auth/email-verification/request", headers=hdr)
            assert r_ver_req.status_code == 200
            assert r_ver_req.json()["already_verified"] is False
            assert len(fake_mail.verify_messages) == 1
            raw_verify_token = fake_mail.verify_messages[0]["token"]
            assert raw_verify_token not in r_ver_req.text

            # DB'de ham token ASLA düz metin saklanmamalı
            with SessionLocal() as db:
                row = db.scalars(
                    select(AuthActionToken).where(
                        AuthActionToken.purpose == AUTH_ACTION_EMAIL_VERIFY
                    )
                ).first()
                assert row is not None
                assert row.token_hash != raw_verify_token
                assert len(row.token_hash) == 64

            # Geçersiz doğrulama kodu -> 400
            assert (
                client.post(
                    "/api/v1/auth/email-verification/confirm",
                    json={"token": "yanlis-dogrulama-kodu-123"},
                ).status_code
                == 400
            )

            # Geçerli doğrulama kodu -> 200 + is_verified=True
            r_ver_ok = client.post(
                "/api/v1/auth/email-verification/confirm",
                json={"token": raw_verify_token},
            )
            assert r_ver_ok.status_code == 200
            assert client.get("/api/v1/users/me", headers=hdr).json()["is_verified"] is True

            # Aynı kod tekrar kullanılamaz -> 400
            assert (
                client.post(
                    "/api/v1/auth/email-verification/confirm",
                    json={"token": raw_verify_token},
                ).status_code
                == 400
            )

            # Zaten doğrulanmış kullanıcı tekrar isterse idempotent 200 (yeni mail yok)
            r_ver_again = client.post("/api/v1/auth/email-verification/request", headers=hdr)
            assert r_ver_again.status_code == 200
            assert r_ver_again.json()["already_verified"] is True
            assert len(fake_mail.verify_messages) == 1

            # 3) Brute-force kilidi tetikle (LOGIN_MAX_FAILED_ATTEMPTS=2)
            assert (
                client.post(
                    "/api/v1/auth/login",
                    json={"email": "aday.recovery@example.com", "password": "WrongPassword1"},
                ).status_code
                == 401
            )
            assert (
                client.post(
                    "/api/v1/auth/login",
                    json={"email": "aday.recovery@example.com", "password": "WrongPassword2"},
                ).status_code
                == 429
            )

            # 4) User Enumeration Engeli: kayıtlı vs kayıtsız e-posta birebir aynı 200 OK yanıtı
            r_unknown = client.post(
                "/api/v1/auth/password-reset/request",
                json={"email": "boyle.biri.yok@example.com"},
            )
            r_known = client.post(
                "/api/v1/auth/password-reset/request",
                json={"email": "aday.recovery@example.com"},
            )
            assert r_unknown.status_code == 200
            assert r_known.status_code == 200
            assert r_unknown.json() == r_known.json()
            assert len(fake_mail.reset_messages) == 1
            raw_reset_token = fake_mail.reset_messages[0]["token"]
            assert raw_reset_token not in r_known.text

            # 5) Süresi dolmuş token reddedilmeli (önce expired yapıp doğrula, sonra geri aç)
            with SessionLocal() as db:
                tok_row = db.scalars(
                    select(AuthActionToken).where(
                        AuthActionToken.purpose == AUTH_ACTION_PASSWORD_RESET
                    )
                ).first()
                assert tok_row is not None
                assert tok_row.token_hash != raw_reset_token
                orig_exp = tok_row.expires_at
                tok_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
                db.commit()

            assert (
                client.post(
                    "/api/v1/auth/password-reset/confirm",
                    json={"token": raw_reset_token, "new_password": "NewStrongPassword2"},
                ).status_code
                == 400
            )

            # Süreyi geçerli hâle getirip gerçek onayı çalıştır
            with SessionLocal() as db:
                tok_row = db.scalars(
                    select(AuthActionToken).where(
                        AuthActionToken.purpose == AUTH_ACTION_PASSWORD_RESET
                    )
                ).first()
                tok_row.expires_at = orig_exp
                db.commit()

            # Zayıf parola -> 422
            assert (
                client.post(
                    "/api/v1/auth/password-reset/confirm",
                    json={"token": raw_reset_token, "new_password": "weak"},
                ).status_code
                == 422
            )

            # Geçerli onay -> 200, eski oturumlar iptal, kilit temizlenir
            r_confirm = client.post(
                "/api/v1/auth/password-reset/confirm",
                json={"token": raw_reset_token, "new_password": "NewStrongPassword2"},
            )
            assert r_confirm.status_code == 200
            assert r_confirm.json()["revoked_sessions"] >= 1

            # Eski JWT anında 401 dönmeli
            assert client.get("/api/v1/users/me", headers=hdr).status_code == 401

            # Aynı reset kodu tek kullanımlık -> tekrar denemede 400
            assert (
                client.post(
                    "/api/v1/auth/password-reset/confirm",
                    json={"token": raw_reset_token, "new_password": "AnotherStrongPassword3"},
                ).status_code
                == 400
            )

            # Brute-force kilidi açılmış ve yeni parolayla giriş başarılı olmalı
            r_new_login = client.post(
                "/api/v1/auth/login",
                json={"email": "aday.recovery@example.com", "password": "NewStrongPassword2"},
            )
            assert r_new_login.status_code == 200

            # Audit loglarında sıfır sır / sıfır PII sızıntısı
            with SessionLocal() as db:
                logs = list(db.scalars(select(SecurityAuditLog)).all())
                events = {log.event_type for log in logs}
                assert {
                    "email_verification_requested",
                    "email_verified",
                    "password_reset_requested",
                    "password_reset_completed",
                }.issubset(events)
                for log in logs:
                    assert raw_reset_token not in log.detail_safe
                    assert raw_verify_token not in log.detail_safe
                    assert "NewStrongPassword2" not in log.detail_safe
                    assert "aday.recovery@example.com" not in log.detail_safe
    finally:
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 3. Rate Limiting (429), Varsayılan İzolasyon (0 Dış SMTP) ve Log Maskeleme
# ---------------------------------------------------------------------------
def test_auth_recovery_rate_limit_disabled_mail_isolation_and_log_masking(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_url = f"sqlite:///{(tmp_path / 'recovery_rl.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")

    def _forbid_smtp(*args, **kwargs):
        raise AssertionError("AUTH_MAIL_ENABLED=false iken dış SMTP bağlantısı yapılamaz!")

    monkeypatch.setattr(smtplib, "SMTP", _forbid_smtp)
    monkeypatch.setattr(smtplib, "SMTP_SSL", _forbid_smtp)

    app, eng, _ = _make_isolated_app(
        db_url,
        monkeypatch,
        mail_transport=None,  # Gerçek DisabledAuthMailTransport kullan!
        RATE_LIMIT_AUTH_RECOVERY_PER_MIN="2",
        AUTH_SMTP_PASSWORD="SuperSecretSmtpPass99!",
    )
    try:
        with TestClient(app) as client:
            r1 = client.post("/api/v1/auth/password-reset/request", json={"email": "a@example.com"})
            r2 = client.post("/api/v1/auth/password-reset/request", json={"email": "b@example.com"})
            r3 = client.post("/api/v1/auth/password-reset/request", json={"email": "c@example.com"})
            assert r1.status_code == 200
            assert r2.status_code == 200
            assert r3.status_code == 429
            assert "retry-after" in r3.headers

        masked = mask_sensitive_text(
            "AUTH_SMTP_PASSWORD=SuperSecretSmtpPass99! reset_token=abc123456 verify_token=xyz987654"
        )
        assert "SuperSecretSmtpPass99!" not in masked
        assert "abc123456" not in masked
        assert "xyz987654" not in masked
    finally:
        eng.dispose()
        clear_settings_cache()
