"""Aşama 6.2 — Web ve API Güvenlik Sertleştirme (AdSense Uyumlu Defense-in-Depth) Testleri."""
from __future__ import annotations

import logging
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from fastapi.testclient import TestClient

from app.core.config import clear_settings_cache, get_api_settings
from app.core.security_middleware import (
    build_content_security_policy,
    is_suspicious_scanner_path,
    validate_host_header,
)
from app.db import configure_database
from app.main import create_app

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ALEMBIC_INI = PROJECT_ROOT / "alembic.ini"


def _make_alembic_config(db_url: str) -> AlembicConfig:
    cfg = AlembicConfig(str(ALEMBIC_INI))
    cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def _build_isolated_app(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    env_overrides: dict[str, str] | None = None,
):
    db_url = f"sqlite:///{(tmp_path / 'web_sec_stage6_2.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")

    base_env = {
        "APP_ENV": "development",
        "DATABASE_URL": db_url,
        "ADMIN_USERNAME": "admin",
        "ADMIN_PASSWORD": "Str0ng!AdminPass#2026",
        "API_DOCS_ENABLED": "true",
        "RUN_SCHEDULER": "false",
        "CATCH_UP_MISSED_RUN": "false",
        "ENABLE_LEGACY_NOTIFICATIONS": "false",
        "SITE_BASE_URL": "https://kamu-firsat-api.onrender.com",
        "RATE_LIMIT_ENABLED": "true",
        "RATE_LIMIT_WINDOW_SECONDS": "60",
        "RATE_LIMIT_ADMIN_PER_MIN": "15",
        "RATE_LIMIT_PUBLIC_WEB_PER_MIN": "120",
    }
    if env_overrides:
        base_env.update(env_overrides)

    for key, val in base_env.items():
        monkeypatch.setenv(key, val)
    monkeypatch.delenv("RATE_LIMIT_REDIS_URL", raising=False)
    monkeypatch.delenv("REDIS_URL", raising=False)
    clear_settings_cache()
    configure_database(db_url)
    return create_app(get_api_settings())


def test_security_middleware_helpers_unit():
    # Scanner probes engellenmeli
    for bad in (
        "/.env",
        "/.env.production",
        "/.git/config",
        "/.aws/credentials",
        "/.ssh/id_rsa",
        "/wp-admin",
        "/wp-admin/install.php",
        "/wp-login.php",
        "/xmlrpc.php",
        "/phpmyadmin",
        "/pma/index.php",
        "/cgi-bin/test",
        "/actuator/env",
        "/static/../etc/passwd",
        "/foo%00bar",
        "/foo\x00bar",
    ):
        assert is_suspicious_scanner_path(bad) is True, f"Engellenmeliydi: {bad}"

    # Meşru yollar ve security.txt izinli kalmalı
    for ok in (
        "/",
        "/.well-known/security.txt",
        "/merkezi-atama",
        "/ilan/123",
        "/nitelik-kodu/2001",
        "/api/v1/health",
        "/static/css/kamufirsat.css",
    ):
        assert is_suspicious_scanner_path(ok) is False, f"İzin verilmeliydi: {ok}"

    # Host doğrulama (üretimde port + IPv6 köşeli parantez dahil)
    allowed = ["kamu-firsat-api.onrender.com", "::1"]
    assert validate_host_header("kamu-firsat-api.onrender.com", allowed, is_production=True) is True
    assert validate_host_header("KAMU-FIRSAT-API.ONRENDER.COM:443", allowed, is_production=True) is True
    assert validate_host_header("[::1]:8000", allowed, is_production=True) is True
    assert validate_host_header("evil.example", allowed, is_production=True) is False
    assert validate_host_header("kamu-firsat-api.onrender.com@evil.example", allowed, is_production=True) is False
    assert validate_host_header("evil.example", allowed, is_production=False) is True

    # CSP başlıkları
    api_csp = build_content_security_policy(path="/api/v1/health", api_prefix="/api/v1", is_production=True)
    assert api_csp == "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"

    web_csp_dev = build_content_security_policy(path="/merkezi-atama", api_prefix="/api/v1", is_production=False)
    assert "pagead2.googlesyndication.com" in web_csp_dev
    assert "object-src 'none'" in web_csp_dev
    assert "frame-ancestors 'none'" in web_csp_dev
    assert "upgrade-insecure-requests" not in web_csp_dev

    web_csp_prod = build_content_security_policy(path="/", api_prefix="/api/v1", is_production=True)
    assert "upgrade-insecure-requests" in web_csp_prod


def test_csp_isolation_headers_and_dashboard_no_store(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    app = _build_isolated_app(tmp_path, monkeypatch)
    try:
        with TestClient(app) as client:
            r_html = client.get("/", headers={"Accept": "text/html"})
            assert r_html.status_code == 200
            csp_html = r_html.headers["content-security-policy"]
            assert "pagead2.googlesyndication.com" in csp_html
            assert "object-src 'none'" in csp_html
            assert "frame-ancestors 'none'" in csp_html
            assert r_html.headers["cross-origin-opener-policy"] == "same-origin-allow-popups"
            assert r_html.headers["cross-origin-resource-policy"] == "same-origin"
            assert r_html.headers["x-permitted-cross-domain-policies"] == "none"

            r_api = client.get("/api/v1/health")
            assert r_api.status_code == 200
            assert r_api.headers["content-security-policy"] == (
                "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
            )
            assert r_api.headers["cross-origin-opener-policy"] == "same-origin-allow-popups"
            assert r_api.headers["cross-origin-resource-policy"] == "same-origin"
            assert r_api.headers["x-permitted-cross-domain-policies"] == "none"

            r_dash = client.get("/dashboard", auth=("admin", "Str0ng!AdminPass#2026"))
            assert r_dash.status_code == 200
            assert r_dash.headers["cache-control"] == "no-store"
            assert r_dash.headers["pragma"] == "no-cache"

            # OpenAPI sözleşmesi tam 41 yol kalmalı
            assert len(client.get("/openapi.json").json()["paths"]) == 41
            assert client.head("/").status_code == 200
    finally:
        clear_settings_cache()
        configure_database()


def test_scanner_probes_blocked_and_security_txt_allowed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    app = _build_isolated_app(tmp_path, monkeypatch)
    try:
        with TestClient(app) as client:
            for probe in (
                "/.env",
                "/.git/config",
                "/wp-admin",
                "/wp-login.php",
                "/phpmyadmin",
                "/cgi-bin/test",
            ):
                r = client.get(probe)
                assert r.status_code == 404, f"{probe} için 404 bekleniyordu"
                body = r.json()
                assert body["error"]["code"] == "NOT_FOUND"
                assert r.headers.get("x-request-id")
                assert r.headers.get("x-content-type-options") == "nosniff"

            # /.well-known/security.txt tarayıcı kalkanına takılmamalı
            r_sec = client.get("/.well-known/security.txt")
            if r_sec.status_code == 404:
                # Rota tanımlı olmasa bile security_middleware tarafından NOT_FOUND error payload ile engellenmemiş olmalı
                assert r_sec.headers.get("content-security-policy")
                assert is_suspicious_scanner_path("/.well-known/security.txt") is False
            else:
                assert r_sec.status_code == 200
    finally:
        clear_settings_cache()
        configure_database()


def test_request_limits_and_production_host_validation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    app_dev = _build_isolated_app(tmp_path, monkeypatch)
    try:
        with TestClient(app_dev) as client:
            # 1 MiB üzeri Content-Length -> 413
            r_big = client.post(
                "/api/v1/health",
                headers={"Content-Length": str(1048576 + 1)},
            )
            assert r_big.status_code == 413
            assert r_big.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"
            assert r_big.headers.get("x-request-id")

            # Geçersiz Content-Length -> 400
            r_bad_cl = client.post(
                "/api/v1/health",
                headers={"Content-Length": "not-a-number"},
            )
            assert r_bad_cl.status_code == 400
            assert r_bad_cl.json()["error"]["code"] == "INVALID_REQUEST"

            # 2048 karakteri aşan URL -> 414
            long_q = "a" * 2100
            r_long = client.get(f"/merkezi-atama?q={long_q}")
            assert r_long.status_code == 414
            assert r_long.json()["error"]["code"] == "URI_TOO_LONG"

            # Null byte (%00) -> 400
            r_null = client.get("/merkezi-atama?q=test%00evil")
            assert r_null.status_code == 400
            assert r_null.json()["error"]["code"] == "INVALID_REQUEST"
    finally:
        clear_settings_cache()
        configure_database()

    # Üretim ortamında Host başlığı doğrulaması (ApiSettings doğrudan üretim modunda oluşturulur)
    from app.core.config import ApiSettings

    prod_cfg = ApiSettings(
        app_env="production",
        site_base_url="https://kamu-firsat-api.onrender.com",
        allowed_hosts=["kamu-firsat-api.onrender.com"],
        jwt_secret_key="x9K2mPq7vL4nR8wT1zB6cF3hJ5yN0uA2sE7dG4kQ9",
        docs_enabled=False,
    )
    app_prod = create_app(prod_cfg)
    with TestClient(app_prod) as client_prod:
        r_bad_host = client_prod.get("/health", headers={"Host": "evil.example"})
        assert r_bad_host.status_code == 400
        assert r_bad_host.json()["error"]["code"] == "INVALID_HOST"

        r_ok_host = client_prod.get(
            "/health",
            headers={"Host": "kamu-firsat-api.onrender.com"},
        )
        assert r_ok_host.status_code == 200
        assert "upgrade-insecure-requests" in r_ok_host.headers["content-security-policy"]


def test_admin_rate_limit_csrf_and_auth_failure_log(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    app = _build_isolated_app(
        tmp_path,
        monkeypatch,
        env_overrides={"RATE_LIMIT_ADMIN_PER_MIN": "3"},
    )
    monkeypatch.setattr("app.web.legacy_routes.is_scan_running", lambda: True)

    captured_warnings: list[str] = []

    class _ListHandler(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            captured_warnings.append(record.getMessage())

    legacy_logger = logging.getLogger("app.web.legacy_routes")
    handler = _ListHandler(level=logging.WARNING)
    legacy_logger.addHandler(handler)
    try:
        with TestClient(app) as client:
            auth = ("admin", "Str0ng!AdminPass#2026")

            # Yanlış parola -> 401 ve loglarda şifre/kullanıcı adı sızmamalı
            canary_user = "wrong_admin_canary"
            canary_pw = "wrong_secret_pw_999!"
            r_bad_auth = client.get("/dashboard", auth=(canary_user, canary_pw))
            assert r_bad_auth.status_code == 401
            assert any("başarısız Basic Auth" in msg for msg in captured_warnings)
            for msg in captured_warnings:
                assert canary_user not in msg
                assert canary_pw not in msg

            # Cross-origin CSRF -> 403
            r_csrf_evil = client.post(
                "/actions/scan",
                auth=auth,
                headers={"Origin": "https://evil.example"},
                follow_redirects=False,
            )
            assert r_csrf_evil.status_code == 403
            assert "CSRF" in r_csrf_evil.text

            # Aynı origin -> CSRF geçer (303 redirect)
            r_csrf_ok = client.post(
                "/actions/scan",
                auth=auth,
                headers={"Origin": "http://testserver"},
                follow_redirects=False,
            )
            assert r_csrf_ok.status_code == 303

            # Rate limit (admin bucket limiti = 3; yukarıda 3 istek yapıldı -> 4. istek 429)
            r_limited = client.get("/dashboard", auth=auth)
            assert r_limited.status_code == 429
            assert r_limited.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
            assert "retry-after" in r_limited.headers
    finally:
        legacy_logger.removeHandler(handler)
        clear_settings_cache()
        configure_database()


def test_public_web_rate_limit_and_exemptions(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    app = _build_isolated_app(
        tmp_path,
        monkeypatch,
        env_overrides={"RATE_LIMIT_PUBLIC_WEB_PER_MIN": "3"},
    )
    try:
        with TestClient(app) as client:
            for _ in range(3):
                r_ok = client.get("/merkezi-atama")
                assert r_ok.status_code == 200
            r_429 = client.get("/merkezi-atama")
            assert r_429.status_code == 429
            assert r_429.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"

            # Muaf yollar hız sınırından etkilenmemeli
            for exempt in ("/ads.txt", "/robots.txt", "/health"):
                for _ in range(4):
                    assert client.get(exempt).status_code == 200
    finally:
        clear_settings_cache()
        configure_database()


def test_xss_payload_escaped_in_merkezi_atama(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    app = _build_isolated_app(tmp_path, monkeypatch)
    try:
        with TestClient(app) as client:
            payload = "<script>alert(1)</script>"
            r = client.get("/merkezi-atama", params={"q": payload})
            assert r.status_code == 200
            assert payload not in r.text
            assert "&lt;script&gt;alert(1)&lt;/script&gt;" in r.text
    finally:
        clear_settings_cache()
        configure_database()


def test_stage6_5_chunked_body_limit_methods_exploits_cooldown_lockout_and_masking(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    from app.core.logging import mask_sensitive_text
    from app.web.legacy_routes import reset_admin_lockouts

    # 1) Log maskeleme: Basic auth + ADMIN_PASSWORD
    monkeypatch.setenv("ADMIN_PASSWORD", "SuperSecretAdminPw_99")
    masked = mask_sensitive_text("Authorization: Basic dXNlcjpwYXNz pwd=SuperSecretAdminPw_99")
    assert "dXNlcjpwYXNz" not in masked
    assert "SuperSecretAdminPw_99" not in masked
    assert "Basic ***" in masked

    # 2) ASGI chunked/streaming body kalkanı, TRACE 405, yeni exploit imzaları ve IP cooldown
    reset_admin_lockouts()
    app = _build_isolated_app(
        tmp_path,
        monkeypatch,
        env_overrides={
            "MAX_REQUEST_BODY_BYTES": "1024",
            "SCANNER_BAN_THRESHOLD": "3",
            "SCANNER_BAN_SECONDS": "60",
            "ADMIN_MAX_FAILED_ATTEMPTS": "3",
            "ADMIN_LOCKOUT_SECONDS": "60",
            "RATE_LIMIT_ADMIN_PER_MIN": "50",
        },
    )
    try:
        with TestClient(app) as client:
            # Yeni tarayıcı izolasyon başlıkları (AdSense CSP ve Permissions-Policy korunmalı)
            r_home = client.get("/", headers={"Accept": "text/html"})
            assert r_home.status_code == 200
            assert r_home.headers.get("x-download-options") == "noopen"
            assert r_home.headers.get("x-dns-prefetch-control") == "off"
            assert r_home.headers.get("origin-agent-cluster") == "?1"
            assert r_home.headers.get("permissions-policy") == "geolocation=(), microphone=(), camera=()"
            assert "pagead2.googlesyndication.com" in r_home.headers.get("content-security-policy", "")

            # Tehlikeli HTTP metodları reddedilmeli
            assert client.request("TRACE", "/").status_code == 405

            # Content-Length olmayan chunked/streaming dev gövde -> 413
            def _big_stream():
                for _ in range(4):
                    yield b"x" * 512

            r_chunk = client.post("/api/v1/auth/login", content=_big_stream())
            assert r_chunk.status_code == 413
            assert r_chunk.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"
            assert r_chunk.headers.get("x-content-type-options") == "nosniff"

            # Genişletilmiş exploit yolları + otomatik IP cooldown (threshold=3)
            assert client.get("/.htaccess").status_code == 404
            assert client.get("/backup.sql").status_code == 404
            r_ban = client.get("/vendor/phpunit/eval-stdin.php")
            assert r_ban.status_code == 429
            assert int(r_ban.headers.get("retry-after", "0")) >= 1

            # Kilitlenen IP normal sayfalarda da 429 alır; /health muaf kalır
            assert client.get("/").status_code == 429
            assert client.get("/health").status_code == 200

            # Scanner cooldown sıfırlanır; admin Basic Auth IP kilidi ayrıca doğrulanır
            app.state.abuse_tracker.reset()
            for _ in range(2):
                r_fail = client.get("/dashboard", auth=("admin", "wrong-pass"))
                assert r_fail.status_code == 401
            r_lock = client.get("/dashboard", auth=("admin", "wrong-pass"))
            assert r_lock.status_code == 429
            assert int(r_lock.headers.get("retry-after", "0")) >= 1
            # Doğru parola bile kilit süresi dolmadan geçemez
            r_blocked = client.get("/dashboard", auth=("admin", "TestAdmin_Strong_2026!"))
            assert r_blocked.status_code == 429
    finally:
        reset_admin_lockouts()
        clear_settings_cache()
        configure_database()
