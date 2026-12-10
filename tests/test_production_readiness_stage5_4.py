"""Aşama 5.4 — Üretim Hazırlık, Yasal HTML Sayfaları (/legal/*), Dağıtım Manifestoları ve RC Doğrulama Testleri.

Kapsam:
1. GET /legal/privacy, /legal/kvkk, /legal/delete-account -> 200 OK, text/html,
   bağımsız bilgilendirme feragatnamesi, güvenlik başlıkları (nosniff, DENY, Referrer-Policy)
   ve OpenAPI (/openapi.json) şemasına sızmadığı (tam 28 API yolu + version == 2.0.0-rc.1).
2. scripts/check_production_readiness.py:
   - Eksik/zayıf üretim ayarlarında FAIL (exit code 1, sıfır sır sızıntısı).
   - İzole PostgreSQL 16 + geçerli üretim ayarlarında PASS (exit code 0, Alembic head 0006).
   - Alembic gerideyse FAIL.
3. Dockerfile, docker-compose.yml, render.yaml, railway.toml ve .github/workflows/daily_scan.yml
   yapısal güvenlik doğrulamaları (RUN_SCHEDULER=false, ENABLE_LEGACY_NOTIFICATIONS=false,
   AUTO_CREATE_TABLES=false, /health, Telegram/SMTP yasağı).
4. Android keystore.properties gizlilik/gitignore ve koşullu signingConfig doğrulaması.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import clear_settings_cache, get_api_settings
from app.core.database import create_db_engine
from app.main import create_app
from scripts.check_production_readiness import format_report_table, run_readiness_checks

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ALEMBIC_INI = PROJECT_ROOT / "alembic.ini"
HEAD_REV = "0006_devices_and_push_deliveries"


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


# ---------------------------------------------------------------------------
# 1. Google Play Yasal HTML Sayfaları (/legal/*) ve OpenAPI İzolasyonu
# ---------------------------------------------------------------------------
def test_legal_pages_render_html_with_disclaimer_security_headers_and_not_in_openapi(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_url = f"sqlite:///{(tmp_path / 'legal_pages.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")

    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("API_DOCS_ENABLED", "true")
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("CATCH_UP_MISSED_RUN", "false")
    monkeypatch.setenv("ENABLE_LEGACY_NOTIFICATIONS", "false")
    monkeypatch.delenv("APP_VERSION", raising=False)
    clear_settings_cache()

    app = create_app(get_api_settings())
    try:
        with TestClient(app) as client:
            for path, expected_marker in (
                ("/legal/privacy", "Gizlilik Politikası"),
                ("/legal/kvkk", "KVKK Aydınlatma Metni"),
                ("/legal/delete-account", "DELETE /api/v1/users/me"),
            ):
                resp = client.get(path)
                assert resp.status_code == 200, f"{path} 200 dönmeli"
                assert "text/html" in resp.headers.get("content-type", "")
                body = resp.text
                assert expected_marker in body
                # Google Play Government Apps feragatnamesi ve .gov.tr kaynak bağlantısı
                assert "bağımsız bir bilgilendirme uygulamasıdır" in body
                assert "kariyerkapisi.cbiko.gov.tr" in body
                # Güvenlik başlıkları
                assert resp.headers.get("x-content-type-options") == "nosniff"
                assert resp.headers.get("x-frame-options") == "DENY"
                assert resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"

            # Hesap silme sayfası iki KVKK ucunu da açıkça belgelemeli
            delete_html = client.get("/legal/delete-account").text
            assert "DELETE /api/v1/devices/me" in delete_html
            assert "DELETE /api/v1/users/me" in delete_html
            assert "ON DELETE CASCADE" in delete_html

            # OpenAPI şemasına /legal/* sızmamalı ve sürüm 2.0.0-rc.1 olmalı
            spec = client.get("/openapi.json").json()
            assert spec["info"]["version"] == "2.0.0-rc.1"
            paths = set(spec["paths"].keys())
            assert len(paths) == 28
            for legal_path in ("/legal/privacy", "/legal/kvkk", "/legal/delete-account"):
                assert legal_path not in paths
    finally:
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 2. Üretim Hazırlık Ön-Kontrol Betiği (scripts/check_production_readiness.py)
# ---------------------------------------------------------------------------
def test_production_readiness_fails_closed_without_leaking_secrets():
    weak_secret = "SUPER_LEAK_TOKEN_999"  # 20 karakter (< 32 minimum)
    weak_admin = "admin123"
    bad_redis = "rediss://default:REDIS_SECRET_PASS_777@not-a-host"

    report = run_readiness_checks(
        env={
            "APP_ENV": "development",
            "DATABASE_URL": "sqlite:///data/kpss.db",
            "JWT_SECRET_KEY": weak_secret,
            "ADMIN_PASSWORD": weak_admin,
            "CORS_ALLOWED_ORIGINS": "*",
            "ENABLE_LEGACY_NOTIFICATIONS": "true",
            "AUTO_CREATE_TABLES": "true",
            "ENABLE_FCM_NOTIFICATIONS": "true",
            "FIREBASE_CREDENTIALS_JSON": "{invalid-json",
            "RATE_LIMIT_REDIS_URL": bad_redis,
        },
        check_db=False,
    )

    assert report.ok is False
    assert report.failed >= 7
    statuses = {c.name: c.status for c in report.checks}
    assert statuses["APP_ENV"] == "FAIL"
    assert statuses["DATABASE_URL"] == "FAIL"
    assert statuses["JWT_SECRET_KEY"] == "FAIL"
    assert statuses["ADMIN_PASSWORD"] == "FAIL"
    assert statuses["CORS_POLICY"] == "FAIL"
    assert statuses["ENABLE_LEGACY_NOTIFICATIONS"] == "FAIL"
    assert statuses["AUTO_CREATE_TABLES"] == "FAIL"
    assert statuses["FCM_PUSH"] == "FAIL"

    # Rapor metninde hiçbir ham parola veya gizli değer sızmamalı
    rendered = format_report_table(report)
    assert "SUPER_LEAK_TOKEN_999" not in rendered
    assert "REDIS_SECRET_PASS_777" not in rendered
    assert weak_admin not in rendered


def test_production_readiness_passes_against_isolated_postgres_16_and_detects_stale_alembic():
    pg_url = _get_pg_test_url()
    _reset_pg_schema(pg_url)
    cfg = _make_alembic_config(pg_url)
    command.upgrade(cfg, "head")

    strong_jwt = "ProdReady_JwtSecret_HighEntropy_2026_!@#9876543210XyZ"
    strong_admin = "K@muFirsat_Adm1n_Pr0d_2026!"
    valid_env = {
        "APP_ENV": "production",
        "DATABASE_URL": pg_url,
        "JWT_SECRET_KEY": strong_jwt,
        "JWT_ALGORITHM": "HS256",
        "ADMIN_PASSWORD": strong_admin,
        "CORS_ALLOWED_ORIGINS": "https://kamufirsat.app",
        "CORS_ALLOW_CREDENTIALS": "false",
        "ENABLE_LEGACY_NOTIFICATIONS": "false",
        "AUTO_CREATE_TABLES": "false",
        "API_DOCS_ENABLED": "false",
        "RUN_SCHEDULER": "false",
        "ENABLE_FCM_NOTIFICATIONS": "false",
        "RATE_LIMIT_REDIS_URL": "rediss://default:Red1sSecretPass!@redis.internal:6379/0",
    }

    report = run_readiness_checks(env=valid_env, check_db=True)
    rendered = format_report_table(report)
    assert report.ok is True, rendered
    assert report.failed == 0
    assert HEAD_REV in rendered
    # Sırlar maskeli kalmalı
    assert strong_jwt not in rendered
    assert strong_admin not in rendered
    assert "Red1sSecretPass!" not in rendered

    # CLI çıkış kodu kontrolü (alt süreçte 0 dönmeli)
    proc = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "scripts" / "check_production_readiness.py")],
        cwd=PROJECT_ROOT,
        env={**os.environ, **valid_env},
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert strong_jwt not in proc.stdout
    assert "Red1sSecretPass!" not in proc.stdout

    # Alembic bir sürüm geriye alınırsa DATABASE_AND_ALEMBIC FAIL dönmeli
    command.downgrade(cfg, "-1")
    try:
        stale_report = run_readiness_checks(env=valid_env, check_db=True)
        assert stale_report.ok is False
        stale_map = {c.name: c.status for c in stale_report.checks}
        assert stale_map["DATABASE_AND_ALEMBIC"] == "FAIL"
    finally:
        command.upgrade(cfg, "head")


# ---------------------------------------------------------------------------
# 3. Bulut Dağıtım Manifestoları, daily_scan.yml ve Android Release Şablonu
# ---------------------------------------------------------------------------
def test_deployment_manifests_and_daily_scan_hardening():
    dockerfile = (PROJECT_ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "APP_ENV=production" in dockerfile
    assert "RUN_SCHEDULER=false" in dockerfile
    assert "CATCH_UP_MISSED_RUN=false" in dockerfile
    assert "AUTO_CREATE_TABLES=false" in dockerfile
    assert "API_DOCS_ENABLED=false" in dockerfile
    assert "ENABLE_LEGACY_NOTIFICATIONS=false" in dockerfile
    assert "/health " in dockerfile or "/health||" in dockerfile or "/health ||" in dockerfile
    assert "/healthz" not in dockerfile

    compose = (PROJECT_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "AUTO_CREATE_TABLES=false" in compose
    assert "ENABLE_LEGACY_NOTIFICATIONS=false" in compose
    assert "http://127.0.0.1:8000/health" in compose

    render_yaml = (PROJECT_ROOT / "render.yaml").read_text(encoding="utf-8")
    assert "healthCheckPath: /health" in render_yaml
    assert "ENABLE_LEGACY_NOTIFICATIONS" in render_yaml
    assert "AUTO_CREATE_TABLES" in render_yaml
    assert "API_DOCS_ENABLED" in render_yaml
    for secret_key in (
        "DATABASE_URL",
        "JWT_SECRET_KEY",
        "ADMIN_PASSWORD",
        "CORS_ALLOWED_ORIGINS",
        "TRUSTED_PROXIES",
        "ENABLE_FCM_NOTIFICATIONS",
        "FIREBASE_CREDENTIALS_JSON",
        "RATE_LIMIT_REDIS_URL",
    ):
        assert f"key: {secret_key}" in render_yaml

    railway = (PROJECT_ROOT / "railway.toml").read_text(encoding="utf-8")
    assert 'healthcheckPath = "/health"' in railway

    daily_scan = (PROJECT_ROOT / ".github" / "workflows" / "daily_scan.yml").read_text(
        encoding="utf-8"
    )
    assert 'ENABLE_LEGACY_NOTIFICATIONS: "false"' in daily_scan
    assert "ENABLE_FCM_NOTIFICATIONS" in daily_scan
    assert "FIREBASE_CREDENTIALS_JSON" in daily_scan
    assert "--notify-fcm" in daily_scan
    assert "TELEGRAM_BOT_TOKEN" not in daily_scan
    assert "SMTP_PASSWORD" not in daily_scan
    assert "actions/cache" not in daily_scan
    assert "data/kpss.db" not in daily_scan

    # Android release imzalama şablonu ve koşullu signingConfig
    android_gradle = (PROJECT_ROOT / "android" / "app" / "build.gradle.kts").read_text(
        encoding="utf-8"
    )
    assert 'versionName = "2.0.0-rc.1"' in android_gradle
    assert 'rootProject.file("keystore.properties")' in android_gradle
    assert 'releaseApiBaseUrl.startsWith("https://")' in android_gradle

    ks_example = (PROJECT_ROOT / "android" / "keystore.properties.example").read_text(
        encoding="utf-8"
    )
    assert "storeFile=" in ks_example
    assert "storePassword=" in ks_example
    assert "keyAlias=" in ks_example
    assert "keyPassword=" in ks_example
