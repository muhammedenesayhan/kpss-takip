"""Aşama 2.1 — FastAPI Backend Temel Mimarisi Testleri.

Kapsam:
- FastAPI uygulama başlatma (create_app + lifespan)
- Kök (GET /), uygulama sağlığı (GET /health), API v1 sağlığı (GET /api/v1/health)
- PostgreSQL bağlantı sağlık testi (GET /api/v1/health/database -> 200, izole test DB)
- Hatalı / erişilemeyen veritabanı bağlantı testi (503, parola/URL sızıntısı sıfır)
- API sürümleme (/api/v1/* ve X-API-Version başlığı)
- Swagger (/docs, /redoc, /openapi.json) geliştirme ve üretim yapılandırma testleri
- Merkezi hata yönetimi ve log maskeleme testleri
- Mevcut tarayıcı/panel geriye dönük uyumluluk (Accept: text/html ve /dashboard)
"""
from __future__ import annotations

import logging
import os

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.core.config import ApiSettings, clear_settings_cache, get_api_settings
from app.core.database import create_db_engine, get_db, get_db_engine
from app.core.exceptions import BadRequestError, NotFoundError
from app.core.logging import mask_sensitive_text
from app.main import create_app

DEFAULT_LOCAL_PG_TEST = "postgresql+psycopg://postgres@127.0.0.1:5433/kpss_test"


def _get_test_pg_url() -> str:
    return os.getenv("TEST_POSTGRES_URL", DEFAULT_LOCAL_PG_TEST).strip()


# ---------------------------------------------------------------------------
# 1. FastAPI Başlatma ve Kök / Health Uç Noktaları
# ---------------------------------------------------------------------------

def test_fastapi_startup_and_root_and_health_endpoints(monkeypatch, tmp_path):
    from app.db import configure_database

    iso_url = f"sqlite:///{(tmp_path / 'fastapi_root_health.db').as_posix()}"
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", iso_url)
    clear_settings_cache()
    configure_database(iso_url)
    try:
        application = create_app()
        with TestClient(application) as client:
            # GET / -> API çalıştığını gösteren JSON
            r_root = client.get("/", headers={"X-Request-ID": "req-stage2-001"})
            assert r_root.status_code == 200
            body = r_root.json()
            assert body["status"] == "running"
            assert body["api_version"] == "v1"
            assert body["api_prefix"] == "/api/v1"
            assert body["endpoints"]["health"] == "/health"
            assert body["endpoints"]["api_health"] == "/api/v1/health"
            assert body["endpoints"]["database_health"] == "/api/v1/health/database"
            assert r_root.headers["x-request-id"] == "req-stage2-001"
            assert r_root.headers["x-api-version"] == "v1"

            # GET /health
            r_health = client.get("/health")
            assert r_health.status_code == 200
            h_body = r_health.json()
            assert h_body["status"] == "ok"
            assert h_body["service"] == "kamu-firsat-api"
            assert "timestamp_utc" in h_body
            # Gizli bilgi sızmamalı
            for forbidden in ("password", "database_url", "postgres://", "postgresql"):
                assert forbidden not in r_health.text.lower()

            # GET /api/v1/health
            r_v1 = client.get("/api/v1/health")
            assert r_v1.status_code == 200
            v1_body = r_v1.json()
            assert v1_body["status"] == "ok"
            assert v1_body["api_version"] == "v1"
            assert "timestamp_utc" in v1_body

            # Mevcut tarayıcı paneli geriye dönük uyumluluk (Accept: text/html ve /dashboard)
            r_html = client.get("/", headers={"Accept": "text/html,application/xhtml+xml"})
            assert r_html.status_code == 200
            assert "text/html" in r_html.headers["content-type"]
            assert "KPSS Ortaöğretim" in r_html.text

            r_dash = client.get("/dashboard")
            assert r_dash.status_code == 200
            assert "text/html" in r_dash.headers["content-type"]
    finally:
        monkeypatch.delenv("DATABASE_URL", raising=False)
        clear_settings_cache()
        configure_database()


# ---------------------------------------------------------------------------
# 2. PostgreSQL Bağlantı Sağlık Testi (İzole Test DB) & Session Dependency
# ---------------------------------------------------------------------------

def test_api_v1_database_health_with_isolated_postgres(monkeypatch):
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("APP_ENV", "test")
    clear_settings_cache()

    pg_url = _get_test_pg_url()
    pg_engine = create_db_engine(pg_url)
    try:
        application = create_app()
        application.dependency_overrides[get_db_engine] = lambda: pg_engine

        with TestClient(application) as client:
            r = client.get("/api/v1/health/database")
            assert r.status_code == 200
            data = r.json()
            assert data["status"] == "ok"
            assert data["api_version"] == "v1"
            assert data["database"]["connected"] is True
            assert data["database"]["engine"] == "postgresql"
            assert isinstance(data["database"]["latency_ms"], (int, float))
            assert data["database"]["latency_ms"] >= 0.0
            assert data["database"]["error"] is None

            # Sağlık yanıtında URL, host, port veya parola bulunmamalı
            raw = r.text.lower()
            for sensitive in ("127.0.0.1", "5433", "5432", "kpss_test", "kpss_ci_test", "psycopg", "password"):
                assert sensitive not in raw

        # get_db() FastAPI session generator bağımlılığını doğrula
        gen = get_db()
        db_session = next(gen)
        try:
            assert db_session.execute(text("SELECT 1")).scalar() == 1
        finally:
            try:
                next(gen)
            except StopIteration:
                pass
    finally:
        pg_engine.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 3. Hatalı / Erişilemeyen Veritabanı Bağlantısı Testi (503 + Sıfır Sızıntı)
# ---------------------------------------------------------------------------

def test_api_v1_database_health_failure_returns_503_without_leaking_secrets(monkeypatch, caplog):
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("APP_ENV", "test")
    clear_settings_cache()

    canary_secret = "CANARY_PG_PASSWORD_98765"
    broken_url = f"postgresql+psycopg://secret_db_user:{canary_secret}@127.0.0.1:59999/broken_test_db"
    broken_engine = create_engine(
        broken_url,
        future=True,
        connect_args={"connect_timeout": 1},
    )
    try:
        application = create_app()
        application.dependency_overrides[get_db_engine] = lambda: broken_engine

        with caplog.at_level(logging.ERROR):
            with TestClient(application) as client:
                r = client.get("/api/v1/health/database")

        assert r.status_code == 503
        data = r.json()
        assert data["status"] == "degraded"
        assert data["api_version"] == "v1"
        assert data["database"]["connected"] is False
        assert data["database"]["engine"] == "postgresql"
        assert data["database"]["error"] == "Veritabanı bağlantısı kurulamadı."

        # İstemci yanıtında ve loglarda parola/gizli URL sızıntısı olmamalı
        assert canary_secret not in r.text
        assert "secret_db_user" not in r.text
        assert "59999" not in r.text
        assert "broken_test_db" not in r.text
        for record in caplog.records:
            assert canary_secret not in record.getMessage()
    finally:
        broken_engine.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 4. API Sürümleme ve Swagger / OpenAPI Yapılandırma Testleri
# ---------------------------------------------------------------------------

def test_api_versioning_and_swagger_enabled_in_development(monkeypatch):
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.delenv("API_DOCS_ENABLED", raising=False)
    monkeypatch.delenv("ENABLE_DOCS", raising=False)
    clear_settings_cache()
    try:
        application = create_app()
        with TestClient(application) as client:
            r_docs = client.get("/docs")
            assert r_docs.status_code == 200
            assert "swagger" in r_docs.text.lower()

            r_redoc = client.get("/redoc")
            assert r_redoc.status_code == 200

            r_openapi = client.get("/openapi.json")
            assert r_openapi.status_code == 200
            spec = r_openapi.json()
            paths = set(spec["paths"].keys())
            assert "/" in paths
            assert "/health" in paths
            assert "/api/v1/health" in paths
            assert "/api/v1/health/database" in paths
            # Eski HTML yönetim paneli uçları OpenAPI şemasına karışmamalı
            assert "/sources" not in paths
            assert "/actions/scan" not in paths
    finally:
        clear_settings_cache()


def test_swagger_disabled_by_default_in_production_and_configurable(monkeypatch):
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DATABASE_URL", _get_test_pg_url())
    monkeypatch.setenv("JWT_SECRET_KEY", "x9K2mPq7vL4nR8wT1zB6cF3hJ5yN0uA2sE7dG4kQ9")
    monkeypatch.setenv("ADMIN_PASSWORD", "Pr0d_Adm!n_Str0ng_P@ss_2026")
    monkeypatch.delenv("API_DOCS_ENABLED", raising=False)
    monkeypatch.delenv("ENABLE_DOCS", raising=False)
    clear_settings_cache()
    try:
        # 1) Üretimde varsayılan: Swagger/ReDoc/OpenAPI kapalı (404)
        prod_cfg = get_api_settings()
        assert prod_cfg.is_production is True
        assert prod_cfg.docs_enabled is False
        assert prod_cfg.docs_url is None

        app_prod_closed = create_app(prod_cfg)
        client_closed = TestClient(app_prod_closed, base_url="https://kamu-firsat-api.onrender.com")
        assert client_closed.get("/docs").status_code == 404
        assert client_closed.get("/redoc").status_code == 404
        assert client_closed.get("/openapi.json").status_code == 404
        root_data = client_closed.get("/").json()
        assert root_data["endpoints"]["docs"] is None
        assert root_data["endpoints"]["redoc"] is None

        # 2) Üretimde API_DOCS_ENABLED=true ile açıkça etkinleştirilebilir
        monkeypatch.setenv("API_DOCS_ENABLED", "true")
        clear_settings_cache()
        prod_cfg_open = get_api_settings()
        assert prod_cfg_open.docs_enabled is True
        app_prod_open = create_app(prod_cfg_open)
        client_open = TestClient(app_prod_open, base_url="https://kamu-firsat-api.onrender.com")
        assert client_open.get("/docs").status_code == 200
        assert client_open.get("/openapi.json").status_code == 200
    finally:
        clear_settings_cache()


def test_custom_api_v1_prefix_versioning_support():
    custom_cfg = ApiSettings(
        app_name="Kamu Fırsat Test",
        app_version="2.0.0-test",
        api_v1_prefix="/api/v1",
        app_env="test",
        docs_enabled=True,
    )
    application = create_app(custom_cfg)
    client = TestClient(application)
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v2/health").status_code == 404


# ---------------------------------------------------------------------------
# 5. Merkezi Hata Yönetimi ve Log Maskeleme Testleri
# ---------------------------------------------------------------------------

def test_central_exception_handlers_and_log_masking():
    application = create_app(
        ApiSettings(app_env="test", docs_enabled=False, log_level="INFO")
    )

    @application.get("/_test/not-found")
    def _raise_nf():
        raise NotFoundError("Örnek kayıt bulunamadı.")

    @application.get("/_test/bad-request")
    def _raise_br():
        raise BadRequestError("Geçersiz filtre parametresi.")

    @application.get("/_test/crash")
    def _raise_crash():
        raise RuntimeError("postgresql+psycopg://u:INTERNAL_SECRET@db:5432/prod")

    @application.get("/_test/validate/{item_id}")
    def _validate(item_id: int):
        return {"item_id": item_id}

    client = TestClient(application, raise_server_exceptions=False)

    r_nf = client.get("/_test/not-found")
    assert r_nf.status_code == 404
    assert r_nf.json()["error"]["code"] == "NOT_FOUND"
    assert r_nf.json()["error"]["request_id"]

    r_br = client.get("/_test/bad-request")
    assert r_br.status_code == 400
    assert r_br.json()["error"]["code"] == "BAD_REQUEST"

    r_val = client.get("/_test/validate/not-an-integer")
    assert r_val.status_code == 422
    assert r_val.json()["error"]["code"] == "VALIDATION_ERROR"

    # Beklenmeyen 500 hatası ham istisna metnini veya gizli bilgiyi istemciye sızdırmamalı
    r_500 = client.get("/_test/crash")
    assert r_500.status_code == 500
    assert r_500.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"
    assert "INTERNAL_SECRET" not in r_500.text
    assert "RuntimeError" not in r_500.text

    # Log maskeleme doğrulaması
    raw_log = (
        "Failed postgresql+psycopg://admin:MySuperPass123@10.0.0.5:5432/kpss "
        "Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig "
        "token=mysecretvalue 1234567890:AAFxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
    )
    masked = mask_sensitive_text(raw_log)
    assert "MySuperPass123" not in masked
    assert "eyJhbGciOiJIUzI1NiJ9" not in masked
    assert "mysecretvalue" not in masked
    assert "AAFxxxxxxxx" not in masked
