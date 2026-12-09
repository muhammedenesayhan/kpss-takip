"""Basın İlan Kurumu Resmî İlan Portalı (ilan.gov.tr) kontrol modülü.

Not: ilan.gov.tr kullanım şartlarına, robots.txt kurallarına ve WAF/erişim kısıtlarına
kesin olarak uyulur. Otomatik erişime 403 döndürüldüğünde hiçbir engel aşma girişimi yapılmaz;
durum şeffaf biçimde 'blocked' olarak kaydedilir (ilan.gov.tr'deki kamu personel ilanlarının
tamamına yakını eş zamanlı olarak Resmî Gazete, Kariyer Kapısı ve İŞKUR'da da yayımlanmaktadır).
"""
from __future__ import annotations

import json
import logging

from ..schemas import RawListing
from ..utils import clean_whitespace, get_http_client, parse_iso_datetime
from .base import BaseScraper, ScrapeOutcome

logger = logging.getLogger(__name__)

API_URL = "https://www.ilan.gov.tr/api/api/services/app/Ad/AdsByFilter"
WEB_BASE = "https://www.ilan.gov.tr"


class IlanGovTrScraper(BaseScraper):
    name = "ilangovtr"
    display_name = "Basın İlan Kurumu (ilan.gov.tr)"

    def scrape(self, *, known_urls: set[str] | None = None, first_run: bool = False) -> ScrapeOutcome:
        client = get_http_client()
        known = known_urls or set()

        headers = {
            "Origin": WEB_BASE,
            "Referer": f"{WEB_BASE}/ilan/kategori/9/personel-alimlari",
            "Content-Type": "application/json-patch+json",
            "Accept": "text/plain, application/json",
            "X-Requested-With": "XMLHttpRequest",
        }
        payload = {
            "keys": {"q": ["personel alımı"]},
            "sorting": "publish_time desc",
            "skipCount": 0,
            "maxResultCount": 25,
        }

        try:
            resp = client.post(API_URL, data=json.dumps(payload), headers=headers)
        except PermissionError as exc:
            return ScrapeOutcome(self.name, self.display_name, status="blocked", error_message=str(exc))
        except Exception as exc:
            return ScrapeOutcome(self.name, self.display_name, status="error", error_message=str(exc))

        if resp.status_code in (401, 403, 451):
            return ScrapeOutcome(
                self.name,
                self.display_name,
                status="blocked",
                error_message="HTTP 403 (Sunucu güvenlik duvarı otomatik API erişimine kapalı; kurallar gereği zorlanmadı)",
            )
        if resp.status_code >= 400:
            return ScrapeOutcome(self.name, self.display_name, status="error", error_message=f"HTTP {resp.status_code}")

        try:
            data = resp.json() or {}
        except Exception as exc:
            return ScrapeOutcome(self.name, self.display_name, status="error", error_message=f"JSON hatası: {exc}")

        result = data.get("result") or data
        ads = result.get("ads") or result.get("items") or []
        listings: list[RawListing] = []
        for ad in ads:
            ad_no = str(ad.get("adNo") or ad.get("id") or "").strip()
            url_slug = clean_whitespace(ad.get("urlStr") or ad.get("url") or "")
            if not ad_no and not url_slug:
                continue
            detail_url = f"{WEB_BASE}{url_slug}" if url_slug.startswith("/") else (url_slug or f"{WEB_BASE}/ilan/{ad_no}")
            if detail_url in known:
                continue
            title = clean_whitespace(ad.get("title") or "")
            inst = clean_whitespace(ad.get("advertiserName") or ad.get("companyName") or "")
            city = clean_whitespace(ad.get("cityName") or "")
            pub_dt = parse_iso_datetime(ad.get("publishStartDate") or ad.get("publishTime"))
            body_text, _ = client.fetch_text(detail_url)
            listings.append(
                RawListing(
                    source=self.name,
                    external_id=ad_no or detail_url,
                    institution=inst or "Kamu Kurumu (ilan.gov.tr)",
                    title=title,
                    official_url=detail_url,
                    published_date=pub_dt.date() if pub_dt else None,
                    locations_hint=[city] if city else [],
                    raw_text=body_text[:25000],
                    verified=True,
                    verification_note="Basın İlan Kurumu (ilan.gov.tr) üzerinden doğrulandı.",
                )
            )
        return ScrapeOutcome(self.name, self.display_name, listings=listings, status="ok")
