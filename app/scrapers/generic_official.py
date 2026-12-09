"""Doğrulanmış resmî kamu kurumları duyuru sayfaları tarayıcısı (config/sources_generic.yaml).

Bakanlıklar, Emniyet, Jandarma, Sahil Güvenlik, MSB, Adalet (PGM/CTE/ATK), Sağlık (YHGM),
üniversiteler, valilikler, belediyeler, DSİ/KGM/OGM/TİGEM/TMO/BOTAŞ/EÜAŞ/TPAO/SGK/TÜİK vb.
resmî duyuru sayfalarını bağımsız şekilde tarar. Bir kurumun erişilememesi diğerlerini etkilemez.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from ..config import get_settings, load_generic_sources
from ..schemas import RawListing
from ..utils import (
    clean_whitespace,
    decode_response_html,
    get_http_client,
    normalize_url,
    parse_tr_dates_in_text,
    tr_lower,
)
from .base import BaseScraper, ScrapeOutcome

logger = logging.getLogger(__name__)

# Duyuru başlığında personel / işçi / memur / sınav / alım sinyali arayan filtre
_LINK_KEYWORD_RE = re.compile(
    r"(?:personel|işçi|memur|sözleşmeli|istihdam|alım\w*|sınav\w*|kadro|temin\w*|"
    r"bekçi|uzman\s*erbaş|sözleşmeli\s*er|astsubay|güvenlik\s*görevli|koruma\s*ve\s*güvenlik|"
    r"destek\s*personel|büro\s*personel|hizmetli|şoför|teknisyen|itfaiye|zabıta|"
    r"zabıt\s*katib|mübaşir|infaz\s*ve\s*koruma|tercih\s*kılavuz|kura\s*çekim|iptal\s*ilan)"
)

# Navigasyon / menü / ihale / sabit kurum bağlantıları elemesi
_NAV_SKIP_RE = re.compile(
    r"(?:^(?:personel|öğrenci)\s*(?:temini\.?|genel\s*müdürlüğü|daire\w*\s*başkanlığı|başkanlığı|girişi|istatistik\w*|durumu|profili|e-posta)$|"
    r"ihale\s*ilanları|doğrudan\s*temin|sendika|etik\s*komisyon|faaliyet\s*raporu|bilgi\s*edinme|iletişim|hakkımızda)"
)


class GenericOfficialScraper(BaseScraper):
    name = "generic"
    display_name = "Resmî Kurum Duyuru Sayfaları"

    def scrape_single_source(
        self,
        src: dict,
        *,
        known_urls: set[str],
    ) -> ScrapeOutcome:
        client = get_http_client()
        src_id = str(src.get("id") or "kurum").strip()
        inst_name = clean_whitespace(str(src.get("name") or src_id))
        list_url = str(src.get("url") or "").strip()
        max_links = min(int(src.get("max_links") or 6), 6)
        link_pat_raw = src.get("link_pattern")
        link_re = re.compile(link_pat_raw, re.IGNORECASE) if link_pat_raw else None
        full_source_key = f"generic:{src_id}"

        try:
            resp = client.get(list_url)
        except PermissionError as exc:
            return ScrapeOutcome(full_source_key, inst_name, status="blocked", error_message=str(exc))
        except Exception as exc:
            return ScrapeOutcome(full_source_key, inst_name, status="error", error_message=str(exc))

        if resp.status_code in (401, 403, 451):
            return ScrapeOutcome(full_source_key, inst_name, status="blocked", error_message=f"HTTP {resp.status_code}")
        if resp.status_code >= 400:
            return ScrapeOutcome(full_source_key, inst_name, status="error", error_message=f"HTTP {resp.status_code}")

        soup = BeautifulSoup(decode_response_html(resp), "lxml")
        base_host = urlparse(resp.url).netloc.lower().lstrip("www.")

        candidates: list[tuple[str, str]] = []
        seen_hrefs: set[str] = set()

        for a in soup.find_all("a", href=True):
            href = normalize_url(resp.url, a.get("href"))
            href_key = href.lower()
            if not href or href_key in seen_hrefs or href == resp.url or href == list_url:
                continue
            target_host = urlparse(href).netloc.lower().lstrip("www.")
            # Yalnızca aynı kurum alan adı / alt alan adı veya gov.tr / edu.tr / bel.tr resmi hedefler
            if target_host != base_host and not target_host.endswith(
                (".gov.tr", ".edu.tr", ".bel.tr", ".tsk.tr", ".istanbul")
            ):
                continue
            if link_re and not link_re.search(href):
                continue

            anchor_txt = clean_whitespace(a.get_text(" ", strip=True) or a.get("title") or "")
            if len(anchor_txt) < 12 or len(anchor_txt) > 350:
                continue
            low_txt = tr_lower(anchor_txt)
            if _NAV_SKIP_RE.search(low_txt):
                continue
            if not _LINK_KEYWORD_RE.search(low_txt):
                continue

            seen_hrefs.add(href_key)
            candidates.append((href, anchor_txt))

        listings: list[RawListing] = []
        fetched = 0
        today = datetime.now(get_settings().tz).date()

        for href, anchor_txt in candidates:
            if href in known_urls:
                continue
            if fetched >= max_links:
                break
            try:
                body_text, kind = client.fetch_text(href)
                fetched += 1
            except PermissionError:
                continue
            except Exception as exc:
                logger.debug("Kurum detay okunamadı (%s): %s", href, exc)
                continue

            if kind in ("blocked",) or (not body_text and kind not in ("pdf",)):
                continue

            # Başlıkta tarih geçiyorsa yayım tarihi olarak al
            pub_dates = parse_tr_dates_in_text(anchor_txt)
            pub_date = pub_dates[0].date() if pub_dates and pub_dates[0].date() <= today else None

            listings.append(
                RawListing(
                    source=self.name,
                    external_id=href,
                    institution=inst_name,
                    title=anchor_txt,
                    official_url=href,
                    apply_url="",
                    published_date=pub_date,
                    raw_text=body_text[:25000],
                    verified=True,
                    verification_note=f"{inst_name} resmî duyuru sayfasından doğrulandı.",
                )
            )

        return ScrapeOutcome(
            source_name=full_source_key,
            display_name=inst_name,
            listings=listings,
            status="ok",
            notes=[f"{len(candidates)} aday duyuru linki bulundu, {fetched} yeni sayfa incelendi."],
        )

    def scrape_all(self, *, known_urls: set[str] | None = None) -> list[ScrapeOutcome]:
        known = known_urls or set()
        sources = load_generic_sources()
        outcomes: list[ScrapeOutcome] = []
        for src in sources:
            out = self.scrape_single_source(src, known_urls=known)
            outcomes.append(out)
        return outcomes
