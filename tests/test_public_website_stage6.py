"""Aşama 6 — Halka Açık Kamu Fırsat Web Sitesi, PWA, SEO ve Google AdSense Testleri."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.core.config import clear_settings_cache, get_api_settings
from app.db import configure_database, create_db_engine
from app.main import create_app
from app.models import ELIGIBLE, Listing

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ALEMBIC_INI = PROJECT_ROOT / "alembic.ini"


def _make_alembic_config(db_url: str) -> AlembicConfig:
    cfg = AlembicConfig(str(ALEMBIC_INI))
    cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def _setup_app_with_listing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    admin_password: str = "Str0ng!AdminPass#2026",
    adsense_client: str = "",
    adsense_slot_home: str = "",
    adsense_slot_central: str = "",
    adsense_slot_detail: str = "",
):
    db_url = f"sqlite:///{(tmp_path / 'public_web_stage6.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")

    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("ADMIN_PASSWORD", admin_password)
    monkeypatch.setenv("API_DOCS_ENABLED", "true")
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("CATCH_UP_MISSED_RUN", "false")
    monkeypatch.setenv("ENABLE_LEGACY_NOTIFICATIONS", "false")
    monkeypatch.setenv("SITE_BASE_URL", "https://kamu-firsat-api.onrender.com")
    monkeypatch.setenv("ADSENSE_CLIENT_ID", adsense_client)
    monkeypatch.setenv("ADSENSE_SLOT_HOME", adsense_slot_home)
    monkeypatch.setenv("ADSENSE_SLOT_CENTRAL", adsense_slot_central)
    monkeypatch.setenv("ADSENSE_SLOT_DETAIL", adsense_slot_detail)
    clear_settings_cache()
    configure_database(db_url)

    eng = create_db_engine(db_url)
    SessionLocal = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    now_utc = datetime.now(timezone.utc)
    with SessionLocal() as s:
        lst = Listing(
            uid="web-stage6-saglik-1",
            source="kariyerkapisi",
            external_id="ext-web-1",
            title="Sağlık Bakanlığı Destek Personeli Alımı",
            institution="SAĞLIK BAKANLIĞI",
            position_summary="Destek Personeli (50)",
            total_count="50",
            locations="Ankara",
            provinces_json='["Ankara"]',
            kpss_type="KPSS P94",
            kpss_codes_json='["P94"]',
            education_levels_json='["lise"]',
            kpss_required="yes",
            official_url="https://www.saglik.gov.tr/duyuru/123",
            apply_url="https://kariyerkapisi.cbiko.gov.tr/",
            verified=True,
            status="aktif",
            eligibility=ELIGIBLE,
            first_seen_at=now_utc - timedelta(hours=2),
            end_date=now_utc + timedelta(days=5),
        )
        s.add(lst)
        s.commit()
        listing_id = lst.id

    app = create_app(get_api_settings())
    return app, eng, listing_id


def test_public_website_routes_no_login_required_while_admin_dashboard_remains_protected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    app, eng, listing_id = _setup_app_with_listing(tmp_path, monkeypatch)
    try:
        with TestClient(app) as client:
            # 1) Tarayıcıdan GET / -> şifre istemeden (200 OK) halka açık ana sayfa açılmalı
            r_home = client.get("/", headers={"Accept": "text/html,application/xhtml+xml"})
            assert r_home.status_code == 200
            assert "text/html" in r_home.headers["content-type"]
            assert "Kamu Fırsat" in r_home.text
            assert 'data-theme="light" data-palette="crimson"' in r_home.text
            assert '<meta name="theme-color" content="#B91C1C" />' in r_home.text
            assert "prefers-color-scheme: dark" not in r_home.text
            assert "onerror=" not in r_home.text.lower()
            assert "KPSS Ortaöğretim" in r_home.text
            assert "KPSS-2026/2" in r_home.text
            assert "SAĞLIK BAKANLIĞI" in r_home.text
            # Güvenlik başlıkları HTML yanıtlarda da olmalı
            assert r_home.headers["x-content-type-options"] == "nosniff"
            assert r_home.headers["x-frame-options"] == "DENY"
            assert r_home.headers["referrer-policy"] == "strict-origin-when-cross-origin"

            # 2) API istemcisi (JSON/default) GET / -> mevcut JSON yanıtı korunmalı
            r_api_root = client.get("/")
            assert r_api_root.status_code == 200
            assert r_api_root.json()["status"] == "running"

            # 3) Yönetim paneli (/dashboard) şifre olmadan hâlâ 401 dönmeli!
            r_dash = client.get("/dashboard")
            assert r_dash.status_code == 401

            # 4) Merkezi Atama, Rehber, Nitelik Kodları ve Kurum/İlan sayfaları -> 200 OK
            r_central = client.get("/merkezi-atama?level=ortaogretim&view=positions")
            assert r_central.status_code == 200
            assert "102010101" in r_central.text
            assert "DESTEK PERSONELİ" in r_central.text
            assert 'name="code"' in r_central.text
            assert 'name="qual_category"' in r_central.text
            assert "data-mobile-filter-toggle" in r_central.text
            assert 'id="kf-appearance-modal"' in r_central.text
            assert "data-kf-open-appearance" in r_central.text
            assert "mobile-nav-pill" in r_central.text
            assert "sheet-handle" in r_central.text
            assert 'id="kf-qual-datalist"' in r_central.text
            assert "data-toggle-qual-code=" in r_central.text
            assert "onerror=" not in r_central.text.lower()

            # 4b) Çoklu nitelik kodu (2001,7348) ve kategori (certificate) filtreleme
            r_multi = client.get("/merkezi-atama?level=ortaogretim&view=positions&code=2001,7348")
            assert r_multi.status_code == 200
            assert "Kod: 2001" in r_multi.text
            assert "Kod: 7348" in r_multi.text
            assert "DESTEK PERSONELİ" in r_multi.text
            assert "seçili filtrelere uygun" not in r_multi.text.lower()

            r_cert = client.get("/merkezi-atama?level=all&view=positions&qual_category=certificate")
            assert r_cert.status_code == 200
            assert "Kategori: Sertifika" in r_cert.text
            assert "seçili filtrelere uygun" not in r_cert.text.lower()
            assert "onerror=" not in r_cert.text.lower()

            # 4c) Aşırı uzun query parametreleri 422 ile sınırlandırılmalı
            assert client.get(f"/merkezi-atama?q={'a' * 121}").status_code == 422
            assert client.get(f"/merkezi-atama?code={'1' * 65}").status_code == 422

            r_guide = client.get("/merkezi-atama/rehber")
            assert r_guide.status_code == 200
            assert "Gerekli Belgeler" in r_guide.text
            assert "https://ais.osym.gov.tr" in r_guide.text

            r_quals = client.get("/nitelik-kodlari?q=7348")
            assert r_quals.status_code == 200
            assert "7348" in r_quals.text

            r_qual_detail = client.get("/nitelik-kodu/7348")
            assert r_qual_detail.status_code == 200
            assert "7348 Nitelik Kodu Nedir?" in r_qual_detail.text
            assert "DESTEK PERSONELİ" in r_qual_detail.text
            assert "onerror=" not in r_qual_detail.text.lower()

            r_listings = client.get("/ilanlar?view=listings")
            assert r_listings.status_code == 200
            assert "Sağlık Bakanlığı Destek Personeli Alımı" in r_listings.text
            assert "inst-logo-box" in r_listings.text
            assert "onerror=" not in r_listings.text.lower()

            r_kurumlar = client.get("/kurumlar")
            assert r_kurumlar.status_code == 200
            assert "SAĞLIK BAKANLIĞI" in r_kurumlar.text
            assert "onerror=" not in r_kurumlar.text.lower()

            r_detail = client.get(f"/ilan/{listing_id}")
            assert r_detail.status_code == 200
            assert "https://www.saglik.gov.tr/duyuru/123" in r_detail.text
            assert '"@type":"JobPosting"' in r_detail.text.replace(" ", "")
            assert "onerror=" not in r_detail.text.lower()

            # 5) Olmayan kayıtlar temiz 404 dönmeli
            assert client.get("/ilan/999999").status_code == 404
            assert client.get("/nitelik-kodu/9999").status_code == 404

            # 6) PWA, Statik Varlıklar ve SEO dosyaları
            assert client.get("/static/css/kamufirsat.css").status_code == 200
            assert client.get("/static/js/app.js").status_code == 200
            r_png = client.get("/static/icons/icon-192.png")
            assert r_png.status_code == 200
            assert r_png.content.startswith(b"\x89PNG\r\n\x1a\n")
            r_manifest = client.get("/manifest.webmanifest")
            assert r_manifest.status_code == 200
            assert r_manifest.json()["theme_color"] == "#B91C1C"
            r_sw = client.get("/sw.js")
            assert r_sw.status_code == 200
            assert "kamu-firsat-web-v8" in r_sw.text
            assert r_sw.headers.get("service-worker-allowed") == "/"

            r_sec = client.get("/.well-known/security.txt")
            assert r_sec.status_code == 200
            assert "Contact: https://github.com/muhammedenesayhan/kpss-takip/security/advisories" in r_sec.text
            assert "Canonical: https://kamu-firsat-api.onrender.com/.well-known/security.txt" in r_sec.text
            assert "Expires: 2027-12-31T23:59:59Z" in r_sec.text

            r_robots = client.get("/robots.txt")
            assert r_robots.status_code == 200
            assert "Disallow: /dashboard" in r_robots.text
            assert "Sitemap: https://kamu-firsat-api.onrender.com/sitemap.xml" in r_robots.text

            r_sitemap = client.get("/sitemap.xml")
            assert r_sitemap.status_code == 200
            root_xml = ET.fromstring(r_sitemap.content)
            locs = [el.text for el in root_xml.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
            assert "https://kamu-firsat-api.onrender.com/merkezi-atama" in locs
            assert "https://kamu-firsat-api.onrender.com/nitelik-kodu/2001" in locs
            assert f"https://kamu-firsat-api.onrender.com/ilan/{listing_id}" in locs

            # 7) OpenAPI şeması tam 41 yol kalmalı, web sayfaları sızmamalı
            spec = client.get("/openapi.json").json()
            paths = set(spec["paths"].keys())
            assert len(paths) == 41
            for web_path in ("/merkezi-atama", "/ilanlar", "/kurumlar", "/sitemap.xml", "/ads.txt"):
                assert web_path not in paths
    finally:
        eng.dispose()
        clear_settings_cache()
        configure_database()


def test_ads_txt_and_conditional_adsense_rendering(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    # 1) AdSense yapılandırılmamışken boş <ins class="adsbygoogle"> oluşmamalı ve ads.txt yer tutucu dönmeli
    app_no_ads, eng1, _ = _setup_app_with_listing(tmp_path, monkeypatch)
    try:
        with TestClient(app_no_ads) as client:
            r_txt = client.get("/ads.txt")
            assert r_txt.status_code == 200
            assert "set ADSENSE_CLIENT_ID" in r_txt.text

            r_home = client.get("/", headers={"Accept": "text/html"})
            assert r_home.status_code == 200
            assert "adsbygoogle" not in r_home.text
            assert "google-adsense-account" not in r_home.text

            r_priv = client.get("/legal/privacy")
            assert r_priv.status_code == 200
            assert "google-adsense-account" not in r_priv.text
            assert "adsbygoogle.js" not in r_priv.text

            # Geçersiz/enjeksiyon denemeli ADSENSE_CLIENT_ID asla HTML'e yansımamalı
            monkeypatch.setenv("ADSENSE_CLIENT_ID", 'ca-pub-evil"><script>alert(1)</script>')
            clear_settings_cache()
            r_bad = client.get("/", headers={"Accept": "text/html"})
            assert r_bad.status_code == 200
            assert "ca-pub-evil" not in r_bad.text
            assert "google-adsense-account" not in r_bad.text
            assert "adsbygoogle.js" not in r_bad.text
    finally:
        eng1.dispose()
        clear_settings_cache()

    # 2) Geçerli ADSENSE_CLIENT_ID & slotlar girildiğinde ads.txt, <head> doğrulama ve reklam alanı temiz basılmalı
    sub_dir = tmp_path / "with_ads"
    sub_dir.mkdir(parents=True, exist_ok=True)
    app_with_ads, eng2, listing_id2 = _setup_app_with_listing(
        sub_dir,
        monkeypatch,
        adsense_client="ca-pub-1234567890123456",
        adsense_slot_home="1111111111",
        adsense_slot_central="2222222222",
        adsense_slot_detail="3333333333",
    )
    try:
        with TestClient(app_with_ads) as client:
            r_txt = client.get("/ads.txt")
            assert r_txt.status_code == 200
            assert r_txt.text == "google.com, pub-1234567890123456, DIRECT, f08c47fec0942fa0\n"

            expected_meta = '<meta name="google-adsense-account" content="ca-pub-1234567890123456" />'
            expected_script = '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-1234567890123456" crossorigin="anonymous"></script>'

            r_home = client.get("/", headers={"Accept": "text/html"})
            assert expected_meta in r_home.text
            assert expected_script in r_home.text
            assert 'data-ad-client="ca-pub-1234567890123456"' in r_home.text
            assert 'data-ad-slot="1111111111"' in r_home.text
            assert ">Reklam<" in r_home.text

            r_central = client.get("/merkezi-atama")
            assert expected_meta in r_central.text
            assert expected_script in r_central.text
            assert 'data-ad-slot="2222222222"' in r_central.text

            r_priv = client.get("/legal/privacy")
            assert expected_meta in r_priv.text
            assert expected_script in r_priv.text

            r_detail = client.get(f"/ilan/{listing_id2}")
            assert 'data-ad-slot="3333333333"' in r_detail.text

            # Google AdSense / Search tarayıcıları (Mediapartners-Google, Googlebot, Google, boş UA, karma Accept) HTML + AdSense almalı
            for crawler_hdrs in (
                {"User-Agent": "Mediapartners-Google", "Accept": "*/*"},
                {"User-Agent": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"},
                {"User-Agent": "Google", "Accept": "*/*"},
                {"User-Agent": "", "Accept": "*/*"},
                {"User-Agent": "AppEngine-Google"},
                {"Accept": "text/html,application/json,*/*"},
            ):
                r_crawl = client.get("/", headers=crawler_hdrs)
                assert r_crawl.status_code == 200
                assert "text/html" in r_crawl.headers["content-type"]
                assert r_crawl.text.startswith("<!DOCTYPE html>")
                assert expected_meta in r_crawl.text
                assert expected_script in r_crawl.text

            # robots.txt hem Mediapartners-Google hem AdsBot-Google izni içermeli
            r_robots = client.get("/robots.txt")
            assert r_robots.status_code == 200
            assert "User-agent: Mediapartners-Google" in r_robots.text
            assert "User-agent: AdsBot-Google" in r_robots.text

            # HEAD / ve HEAD /ads.txt -> 200 OK
            assert client.head("/", headers={"User-Agent": "Mediapartners-Google"}).status_code == 200
            assert client.head("/ads.txt").status_code == 200

            # Varsayılan API/TestClient/OkHttp/Accept:application/json istekleri hâlâ JSON dönmeli ve OpenAPI 41 yol kalmalı
            for api_hdrs in (
                None,
                {"User-Agent": "okhttp/4.12.0", "Accept": "*/*"},
                {"Accept": "application/json"},
            ):
                r_json = client.get("/", headers=api_hdrs)
                assert r_json.status_code == 200
                assert r_json.json()["status"] == "running"
            assert len(client.get("/openapi.json").json()["paths"]) == 41
    finally:
        eng2.dispose()
        clear_settings_cache()
        configure_database()
