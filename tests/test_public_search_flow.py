"""Ana sayfa, kurum, ilan, detay ve dönüş akışının regresyon kontrolleri."""
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import clear_settings_cache
from app.db import configure_database, init_db
from app.main import create_app
from app.models import ELIGIBLE, ST_ACTIVE, ST_EXPIRED, ST_UPCOMING, Listing
from app.services.listing_enrichment import listing_quota
from app.services.listing_service import _compute_days_remaining, effective_status
from app.utils import BELIRTILMEMIS
from app.web.public_routes import _direct_source


@pytest.fixture
def site(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'public-search.db').as_posix()}"
    for key, value in {
        "APP_ENV": "test", "DATABASE_URL": url, "AUTO_CREATE_TABLES": "true",
        "RUN_SCHEDULER": "false", "CATCH_UP_MISSED_RUN": "false",
        "ENABLE_LEGACY_NOTIFICATIONS": "false", "ENABLE_FCM_NOTIFICATIONS": "false",
        "ADSENSE_CLIENT_ID": "",
    }.items():
        monkeypatch.setenv(key, value)
    clear_settings_cache()
    engine = configure_database(url)
    init_db()
    now = datetime.now(ZoneInfo("Europe/Istanbul")).replace(tzinfo=None)
    try:
        with Session(engine) as db:
            def add(n, institution, title, **fields):
                db.add(Listing(
                    id=n, uid=str(n), external_id=str(n), eligibility=ELIGIBLE,
                    institution=institution, title=title, source="news_discovery",
                    verified=True, locations="İstanbul", provinces_json='["İstanbul"]',
                    status=ST_ACTIVE, **fields,
                ))

            add(1, "İstanbul İli  Kadıköy Belediye Başkanlığından", "Kadıköy - ÇEŞİTLİ İLAN",
                positions_json='[{"pozisyon":"Zabıta Memuru"}]', position_summary="Zabıta Memuru",
                start_date=now + timedelta(days=2), end_date=now + timedelta(days=7),
                min_score_numeric=70, kpss_codes_json='["P94"]', kpss_required="yes",
                apply_url="https://example.org/basvuru/1")
            add(2, "Orman Genel Müdürlüğünden", "Orman Genel Müdürlüğü 76 Sözleşmeli Güvenlik Görevlisi Alacak",
                total_count=BELIRTILMEMIS, official_url="https://www.ogm.gov.tr/tr",
                kpss_codes_json='["P94"]', min_score_numeric=85, end_date=now + timedelta(days=1))
            add(3, "Örnek Kurum", "Personel", end_date=now - timedelta(days=1),
                apply_url="https://example.org/basvuru/3")
            add(4, "Deneme Üniversitesi", "Personel", min_score_numeric=80, kpss_required="no",
                positions_json='[{"unvan":"Kütüphaneci"}]', kpss_codes_json='["NONE"]')
            db.commit()
        with TestClient(create_app()) as client:
            yield client
    finally:
        engine.dispose()
        clear_settings_cache()
        configure_database()


def page(site, url, **kwargs):
    result = site.get(url, headers={"Accept": "text/html"}, **kwargs)
    assert result.status_code == 200, result.url
    return BeautifulSoup(result.text, "html.parser")


def test_home_to_institution_to_detail_and_filtered_return(site):
    assert page(site, "/").select_one('form[action="/ara"] input[name="q"]')
    results = page(site, "/ara", params={"q": "  Kadıköy  "})
    assert "Zabıta Memuru" in results.get_text()
    groups = page(site, "/ilanlar", params={"q": "Kadikoy", "view": "institutions", "city": "İstanbul",
                                            "score": "75,5", "kpss_type": "P94"})
    card = groups.select_one("a.inst-card")
    assert "Başvuru yakında" in card.get_text()
    listings = page(site, card["href"])
    assert len(listings.select("article.pos-card")) == 1
    linked = listings.select_one("a.pos-detail-btn")["href"]
    detail = page(site, linked)
    assert "Başvuru yakında" in detail.get_text()
    assert "Başvuru Başlangıcı" in detail.get_text()
    assert not detail.select_one('a[href*="/basvuru/1"]')
    back = detail.find("a", string="← İlanlara Dön")["href"]
    assert urlsplit(back).path == "/ilanlar"
    assert parse_qs(urlsplit(back).query) == parse_qs(urlsplit(linked).query)
    assert "Zabıta Memuru" in page(site, back).get_text()


def test_names_and_structured_positions_match_across_views(site):
    for name in ("İstanbul İli Kadıköy Belediye Başkanlığı", "İstanbul İli  Kadıköy Belediye Başkanlığı’ndan"):
        assert "Zabıta Memuru" in page(site, "/ilanlar", params={"institution": name}).get_text()
    for view in ("listings", "institutions"):
        data = page(site, "/ilanlar", params={"view": view, "q": "kutuphaneci", "score": "65"})
        assert "Deneme Üniversitesi" in data.get_text()
        assert "Orman Genel" not in data.get_text()
    assert "Orman Genel" not in page(site, "/ilanlar?score=75").get_text()
    assert "Puan filtresi uygulanmadı" in page(site, "/ilanlar?score=NaN").get_text()


def test_direct_and_general_url_labels_and_invalid_return_params(site):
    results = page(site, "/ilanlar?sort=newest")
    ogm = results.select_one('a[href^="/ilan/2?"]').find_parent("article")
    assert "76 kişi" in ogm.get_text() and "Kaynak doğrulandı" not in ogm.get_text()
    detail = page(site, "/ilan/2", params={"page": "abc", "q": "a"*121, "next": "//example.org"})
    assert "Kurum Ana Sayfası" in detail.get_text()
    assert "76 kişi" in detail.get_text() and "news_discovery" not in detail.get_text()
    assert "Uygun" not in detail.get_text() and "Resmî Kaynak Doğrulandı" not in detail.get_text()
    assert detail.find("a", string="← İlanlara Dön")["href"] == "/ilanlar"
    assert site.get("/api/v1/listings/2").json()["total_count"] == "76"


def test_web_dates_and_code_routing(site):
    assert not page(site, "/ilanlar?tab=open").select_one('a[href^="/ilan/1?"]')
    assert page(site, "/ilanlar?tab=upcoming").select_one('a[href^="/ilan/1?"]')
    assert page(site, "/ilanlar?tab=past").select_one('a[href^="/ilan/3?"]')
    assert not page(site, "/ilan/3").select_one('a[href*="/basvuru/3"]')
    assert "Adalet Alanı" not in page(site, "/nitelik-kodu/2001").select_one(".hero-card").get_text()
    assert "Adalet Alanı" in page(site, "/nitelik-kodu/2003").get_text()
    assert page(site, "/ara?q=2001").select_one('a[href="/nitelik-kodu/2001"]')
    assert "102010101" in page(site, "/ara?q=102010101").get_text()
    assert "Tüm Bölümler (121)" in page(site, "/merkezi-atama?view=min_scores").get_text()


def test_tr_dates_are_consistent_between_scans():
    end = datetime(2026, 12, 28, 21, 0, tzinfo=timezone.utc)
    row = Listing(status=ST_ACTIVE, end_date=end)
    assert _compute_days_remaining(row, now_utc=end - timedelta(minutes=1)) == 1
    assert effective_status(row, now_utc=end + timedelta(minutes=1)) == ST_EXPIRED
    row.start_date = end - timedelta(hours=1)
    assert effective_status(row, now_utc=end - timedelta(hours=2)) == ST_UPCOMING


@pytest.mark.parametrize(("title", "expected"), [
    ("1 200 sözleşmeli personel alımı", "1200"), ("1.500 sürekli işçi alımı", "1500"),
    ("50 personel alım ilanı", "50"), ("20 işçi alınacaktır", "20"),
    ("2026 personel alımı", ""), ("KPSS 70 personel alımı", ""),
    ("15-20 işçi alımı", ""), ("20 işçi alımı ve 10 memur alımı", ""),
])
def test_title_quota_fallback(title, expected):
    assert listing_quota(Listing(title=title, total_count="")) == expected
    assert listing_quota(Listing(title=title, total_count="12")) == "12"


def test_only_direct_announcement_urls_receive_a_badge():
    for link in ["https://example.org/tr/anasayfa", "https://example.org/?lang=tr",
                 "https://example.org/duyurular", "https://example.org/isealimilanlari",
                 "https://example.org/Istihdam/AcikIsIlanAra.aspx", "ftp://example.org/a",
                 "https://user@example.org/ilan", "https://[invalid"]:
        assert not _direct_source(link)
    assert _direct_source("https://example.org/ilanlar/451.pdf")
    assert _direct_source("https://example.org/duyurular?id=2")
