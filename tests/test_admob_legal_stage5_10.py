"""Aşama 5.10 — Google AdMob app-ads.txt, KVKK/Gizlilik Beyanları ve OpenAPI İzolasyonu Testleri."""
from __future__ import annotations

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from fastapi.testclient import TestClient

from app.core.config import clear_settings_cache, get_api_settings
from app.main import create_app

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ALEMBIC_INI = PROJECT_ROOT / "alembic.ini"
PLACEHOLDER_LINE = "# Kamu Firsat app-ads.txt - set ADMOB_PUBLISHER_ID to publish\n"


def _make_alembic_config(db_url: str) -> AlembicConfig:
    cfg = AlembicConfig(str(ALEMBIC_INI))
    cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def _build_test_app(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    admob_publisher_id: str | None = None,
):
    db_url = f"sqlite:///{(tmp_path / 'admob_legal_5_10.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")

    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("API_DOCS_ENABLED", "true")
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("CATCH_UP_MISSED_RUN", "false")
    monkeypatch.setenv("ENABLE_LEGACY_NOTIFICATIONS", "false")
    if admob_publisher_id is None:
        monkeypatch.delenv("ADMOB_PUBLISHER_ID", raising=False)
    else:
        monkeypatch.setenv("ADMOB_PUBLISHER_ID", admob_publisher_id)
    clear_settings_cache()
    return create_app(get_api_settings())


def test_app_ads_txt_unconfigured_valid_and_invalid_publisher_ids(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    app = _build_test_app(tmp_path, monkeypatch, admob_publisher_id=None)
    try:
        with TestClient(app) as client:
            # 1) Tanımsız / boş iken güvenli yer tutucu + HTTP 200 + Cache-Control
            r_empty = client.get("/app-ads.txt")
            assert r_empty.status_code == 200
            assert "text/plain" in r_empty.headers.get("content-type", "")
            assert r_empty.headers.get("cache-control") == "public, max-age=3600"
            assert r_empty.text == PLACEHOLDER_LINE

            # 2) Geçerli pub-XXXXXXXXXXXXXXXX biçimi -> Google DIRECT satırı
            valid_pub = "pub-1234567890123456"
            monkeypatch.setenv("ADMOB_PUBLISHER_ID", valid_pub)
            clear_settings_cache()
            r_valid = client.get("/app-ads.txt")
            assert r_valid.status_code == 200
            assert "text/plain" in r_valid.headers.get("content-type", "")
            assert r_valid.headers.get("cache-control") == "public, max-age=3600"
            assert r_valid.text == f"google.com, {valid_pub}, DIRECT, f08c47fec0942fa0\n"

            # 3) Geçersiz veya enjeksiyon denemeli değerler -> yer tutucuya düşer, asla yansıtmaz
            for bad_pub in (
                "",
                "pub-12345",  # çok kısa (<10 hane)
                "pub-123456789012345678901",  # çok uzun (>20 hane)
                "ca-app-pub-1234567890123456",  # yanlış önek
                "pub-1234567890123456\nevil.com, pub-9999999999999999, DIRECT",
                "invalid-id",
            ):
                monkeypatch.setenv("ADMOB_PUBLISHER_ID", bad_pub)
                clear_settings_cache()
                r_bad = client.get("/app-ads.txt")
                assert r_bad.status_code == 200
                assert r_bad.text == PLACEHOLDER_LINE
                assert "evil.com" not in r_bad.text
                assert "ca-app-pub" not in r_bad.text
    finally:
        clear_settings_cache()


def test_privacy_and_kvkk_disclose_admob_ump_and_openapi_excludes_app_ads_txt(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    app = _build_test_app(tmp_path, monkeypatch, admob_publisher_id="pub-1234567890123456")
    try:
        with TestClient(app) as client:
            for privacy_path in ("/privacy", "/legal/privacy"):
                resp = client.get(privacy_path)
                assert resp.status_code == 200, f"{privacy_path} 200 dönmeli"
                assert "text/html" in resp.headers.get("content-type", "")
                html = resp.text
                assert "Google AdMob" in html
                assert "Google UMP" in html
                assert "AD_ID" in html
                assert "kişiselleştirilmiş" in html.lower()
                assert "Ayarlar" in html

            for kvkk_path in ("/kvkk", "/legal/kvkk"):
                resp = client.get(kvkk_path)
                assert resp.status_code == 200, f"{kvkk_path} 200 dönmeli"
                assert "text/html" in resp.headers.get("content-type", "")
                html = resp.text
                assert "Google AdMob" in html
                assert "Google UMP" in html
                assert "AD_ID" in html
                assert "kişiselleştirilmiş" in html.lower()
                assert "Ayarlar" in html

            # OpenAPI şemasına /app-ads.txt veya yasal HTML yolları ASLA sızmamalı
            spec = client.get("/openapi.json").json()
            paths = set(spec["paths"].keys())
            assert len(paths) == 37
            for hidden_path in (
                "/app-ads.txt",
                "/privacy",
                "/kvkk",
                "/delete-account",
                "/legal/privacy",
                "/legal/kvkk",
                "/legal/delete-account",
            ):
                assert hidden_path not in paths
    finally:
        clear_settings_cache()
