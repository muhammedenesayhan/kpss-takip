"""ÖSYM (osym.gov.tr) KPSS ve Merkezi Yerleştirme / Tercih Kılavuzları tarama modülü.

KPSS merkezi yerleştirme (KPSS-YYYY/1, KPSS-YYYY/2) ve bakanlık sözleşmeli personel
(KPSS-YYYY/3, /4, /5 vb.) tercih kılavuzlarını, özellikle TABLO-1 (Ortaöğretim Mezunları - P94)
içeren duyuruları takip eder.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime

from bs4 import BeautifulSoup

from ..schemas import RawListing
from ..utils import (
    clean_whitespace,
    decode_response_html,
    get_http_client,
    normalize_url,
    tr_lower,
)
from .base import BaseScraper, ScrapeOutcome

logger = logging.getLogger(__name__)

OSYM_BASE = "https://www.osym.gov.tr"
KPSS_GROUP_URL = f"{OSYM_BASE}/SinavGrubu/Index/3"

# Yalnızca personel yerleştirme / tercih / alım duyurularını yakala (sınav giriş belgesi / sınav sonucu hariç)
_RELEVANT_OSYM_RE = re.compile(
    r"(?:tercih\s*kılavuz\w*|tercih\s*işlemleri|tercihlerin\s*alınması|"
    r"sözleşmeli\s*personel|bazı\s*kamu\s*kurum\s*ve\s*kuruluşlarının\s*kadro\s*ve\s*pozisyonlarına)"
)
_SKIP_OSYM_RE = re.compile(
    r"(?:yerleştirme\s*sonuçları\s*açıklandı|sayısal\s*bilgiler|giriş\s*belgesi|"
    r"soru\s*kitapçığı|cevap\s*kağıtları|sınav\s*sonuçları\s*açıklandı)"
)


class OsymScraper(BaseScraper):
    name = "osym"
    display_name = "ÖSYM (KPSS Merkezi Yerleştirme & Tercih Kılavuzları)"

    def scrape(self, *, known_urls: set[str] | None = None, first_run: bool = False) -> ScrapeOutcome:
        client = get_http_client()
        known = known_urls or set()

        try:
            resp = client.get(KPSS_GROUP_URL)
        except Exception as exc:
            return ScrapeOutcome(self.name, self.display_name, status="error", error_message=str(exc))

        if resp.status_code in (401, 403):
            return ScrapeOutcome(self.name, self.display_name, status="blocked", error_message=f"HTTP {resp.status_code}")
        if resp.status_code >= 400:
            return ScrapeOutcome(self.name, self.display_name, status="error", error_message=f"HTTP {resp.status_code}")

        soup = BeautifulSoup(decode_response_html(resp), "lxml")
        items = soup.select("div.duyuru-list > a.duyuru-list-item")
        listings: list[RawListing] = []
        checked = 0

        for a in items[:25]:
            href = normalize_url(OSYM_BASE, (a.get("href") or "").strip())
            if not href or href in known:
                continue

            title_el = a.select_one("span.duyuru-list-title")
            title = clean_whitespace(title_el.get_text(" ", strip=True) if title_el else a.get_text(" ", strip=True))
            low_title = tr_lower(title)
            if not title or _SKIP_OSYM_RE.search(low_title):
                continue
            if not _RELEVANT_OSYM_RE.search(low_title):
                continue

            pub_date = None
            dm = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", a.get("data-search-text") or "")
            if dm:
                try:
                    pub_date = datetime(int(dm.group(3)), int(dm.group(2)), int(dm.group(1))).date()
                except ValueError:
                    pass

            try:
                d_resp = client.get(href)
                checked += 1
            except Exception as exc:
                logger.debug("ÖSYM detay hatası (%s): %s", href, exc)
                continue

            if d_resp.status_code != 200:
                continue

            ds = BeautifulSoup(decode_response_html(d_resp), "lxml")
            content_div = ds.select_one("div.row.content") or ds
            body_text = clean_whitespace(content_div.get_text("\n", strip=True))

            # İçerideki bağlantılarda TABLO-1 / Ortaöğretim ibaresini de metne dahil et
            sub_links_txt: list[str] = []
            for sub_a in content_div.find_all("a", href=True):
                st = clean_whitespace(sub_a.get_text(" ", strip=True))
                sh = normalize_url(href, (sub_a.get("href") or "").strip())
                if st:
                    sub_links_txt.append(f"{st} ({sh})")
            combined_text = f"{body_text}\nEkler:\n" + "\n".join(sub_links_txt)
            low_comb = tr_lower(combined_text)

            has_hs_tablo = "ortaöğretim" in low_comb or "tablo-1" in low_comb or "tablo 1" in low_comb or "p94" in low_comb

            listings.append(
                RawListing(
                    source=self.name,
                    external_id=href.rstrip("/").rsplit("/", 1)[-1],
                    institution="ÖSYM Başkanlığı (Merkezi Yerleştirme)",
                    title=title,
                    official_url=href,
                    apply_url="https://ais.osym.gov.tr",
                    published_date=pub_date,
                    raw_text=combined_text[:25000],
                    locations_hint=["Türkiye Geneli (81 İl - Kılavuz Tabloları)"],
                    education_hint="Ortaöğretim / Lise (Tablo-1 kadroları)" if has_hs_tablo else "",
                    kpss_type_hint="KPSS P94" if has_hs_tablo else "",
                    kpss_required_hint="yes",
                    application_method_hint="ÖSYM Aday İşlemleri Sistemi (https://ais.osym.gov.tr)",
                    verified=True,
                    verification_note="ÖSYM resmî KPSS duyurular sayfasından doğrulandı.",
                )
            )

        return ScrapeOutcome(
            source_name=self.name,
            display_name=self.display_name,
            listings=listings,
            status="ok",
            notes=[f"{len(items)} KPSS duyurusu listelendi, {checked} tercih/yerleştirme detayı incelendi."],
        )
