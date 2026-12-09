"""Haber / İlan Portalları Keşif ve Resmî Kaynak Doğrulama Modülü.

KURAL: Haber siteleri YALNIZCA Türkiye genelindeki belediye, üniversite, valilik, kaymakamlık
ve diğer kamu kurumlarının ilanlarını KEŞFETMEK için kullanılır.
Keşfedilen bir ilan, içindeki resmî kurum bağlantısı (*.gov.tr, *.edu.tr, *.bel.tr, *.tsk.tr,
kariyerkapisi.gov.tr, resmigazete.gov.tr, esube.iskur.gov.tr) canlı olarak doğrulanmadıkça
(HTTP 200) kesinlikle doğrulanmış uygun ilan olarak raporlanmaz.
"""
from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from ..config import get_settings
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

# robots.txt tarafından izin verilen keşif kategorileri
MEMURLAR_CATEGORIES = [
    "https://ilan.memurlar.net/kategori/4b-ilanlari/?Expire=false",
    "https://ilan.memurlar.net/kategori/daimi-isci-ilanlari/?Expire=false",
    "https://ilan.memurlar.net/kategori/kpss-b-ilanlari/?Expire=false",
    "https://ilan.memurlar.net/kategori/mahalli-ilanlari/?Expire=false",
]
KAMUAJANS_RSS = "https://www.kamuajans.com/service/rss.php"

_OFFICIAL_URL_RE = re.compile(
    r"(https?://(?:[\w\-]+\.)+(?:gov\.tr|edu\.tr|bel\.tr|tsk\.tr|istanbul)(?:/[^\s\"'<>),;]*)?|"
    r"(?:[\w\-]+\.)+(?:gov\.tr|edu\.tr|bel\.tr)(?:/[^\s\"'<>),;]*)?)",
    re.IGNORECASE,
)

# Genel ana sayfalar (bunlar spesifik ilan kanıtı sayılmaz; Kariyer Kapısı zaten doğrudan API ile taranıyor)
_GENERIC_PORTAL_HOSTS = {"turkiye.gov.tr", "www.turkiye.gov.tr", "giris.turkiye.gov.tr"}
_GENERIC_PORTAL_EXACT_PATHS = {
    ("kariyerkapisi.gov.tr", ""),
    ("kariyerkapisi.gov.tr", "/"),
    ("kariyerkapisi.gov.tr", "/isealim"),
    ("www.kariyerkapisi.gov.tr", ""),
    ("www.kariyerkapisi.gov.tr", "/"),
    ("www.kariyerkapisi.gov.tr", "/isealim"),
    ("resmigazete.gov.tr", ""),
    ("resmigazete.gov.tr", "/"),
    ("www.resmigazete.gov.tr", ""),
    ("www.resmigazete.gov.tr", "/"),
}


def _extract_official_urls(html_or_text: str) -> list[str]:
    found: list[str] = []
    for m in _OFFICIAL_URL_RE.finditer(html_or_text or ""):
        u = m.group(1).rstrip(".,;:)")
        if not u.lower().startswith(("http://", "https://")):
            u = "https://" + u
        parsed = urlparse(u)
        host = parsed.netloc.lower()
        if host in _GENERIC_PORTAL_HOSTS:
            continue
        if (host, parsed.path.rstrip("/").lower()) in _GENERIC_PORTAL_EXACT_PATHS and not parsed.query:
            continue
        if u not in found:
            found.append(u)
    return found


class NewsDiscoveryScraper(BaseScraper):
    name = "news_discovery"
    display_name = "İlan Keşif & Resmî Kaynak Doğrulama"

    def scrape(self, *, known_urls: set[str] | None = None, first_run: bool = False) -> ScrapeOutcome:
        client = get_http_client()
        settings = get_settings()
        known = known_urls or set()
        listings: list[RawListing] = []
        notes: list[str] = []
        verified_cnt = 0
        unverified_cnt = 0

        # 1) ilan.memurlar.net aktif kamu kategorileri (özellikle mahalli idareler / belediyeler / üniversiteler)
        discovered_links: list[tuple[str, str]] = []
        seen: set[str] = set()
        for cat_url in MEMURLAR_CATEGORIES:
            try:
                r = client.get(cat_url)
                if r.status_code != 200:
                    continue
                sp = BeautifulSoup(decode_response_html(r), "lxml")
                for a in sp.select("div.content-items.list > a.item[href*='/ilan/']")[:10]:
                    u = normalize_url("https://ilan.memurlar.net", a.get("href"))
                    if not u or u in seen or u in known:
                        continue
                    seen.add(u)
                    discovered_links.append((u, clean_whitespace(a.get_text(" ", strip=True))))
            except PermissionError:
                continue
            except Exception as exc:
                logger.debug("Keşif kategori hatası (%s): %s", cat_url, exc)

        for disc_url, list_title in discovered_links[: min(20, settings.max_details_per_source)]:
            try:
                dr = client.get(disc_url)
                if dr.status_code != 200:
                    continue
            except Exception:
                continue

            ds = BeautifulSoup(decode_response_html(dr), "lxml")
            h1 = ds.select_one("article h1")
            title = clean_whitespace(h1.get_text(" ", strip=True)) if h1 else list_title
            detail_el = ds.select_one("article div.detail")
            detail_text = clean_whitespace(detail_el.get_text("\n", strip=True)) if detail_el else ""
            if not detail_text:
                continue

            # Kurum adını başlıktan veya ilk satırdan çıkar
            first_line = clean_whitespace(detail_text.splitlines()[0]) if detail_text.splitlines() else ""
            inst = first_line.rstrip(":") if (
                len(first_line) < 110 and any(k in tr_lower(first_line) for k in ("belediye", "üniversite", "bakanlığ", "başkanlığ", "müdürlüğ", "valiliğ", "kaymakamlığ", "komutanlığ"))
            ) else title.split(" ", 3)[0]

            # Resmî kaynak URL çıkarımı ve CANLI DOĞRULAMA
            candidate_officials = _extract_official_urls(detail_text)
            verified_url = ""
            official_body = ""
            v_note = ""

            for off_u in candidate_officials[:3]:
                try:
                    off_resp = client.get(off_u)
                    if off_resp.status_code == 200:
                        verified_url = off_resp.url or off_u
                        ct = (off_resp.headers.get("Content-Type") or "").lower()
                        if "pdf" not in ct and "html" in ct:
                            osp = BeautifulSoup(decode_response_html(off_resp), "lxml")
                            for t in osp(["script", "style", "nav", "footer"]):
                                t.decompose()
                            official_body = clean_whitespace(osp.get_text("\n"))[:15000]
                        v_note = f"Keşif sonrası resmî kaynak doğrulandı: {verified_url}"
                        break
                except Exception:
                    continue

            is_verified = bool(verified_url)
            if is_verified:
                verified_cnt += 1
            else:
                unverified_cnt += 1
                v_note = "Haber/ilan portalında keşfedildi; doğrudan resmî URL doğrulanamadığı için ana rapora dahil edilmedi."

            listings.append(
                RawListing(
                    source=self.name,
                    external_id=disc_url,
                    institution=inst[:250],
                    title=title,
                    official_url=verified_url,
                    apply_url=verified_url,
                    discovered_via=disc_url,
                    raw_text=f"{detail_text}\n{official_body}"[:28000],
                    verified=is_verified,
                    verification_note=v_note,
                )
            )

        # 2) kamuajans.com RSS (yalnızca ipucu taraması; dış resmi link varsa doğrular)
        try:
            rss_resp = client.get(KAMUAJANS_RSS)
            if rss_resp.status_code == 200 and rss_resp.content.lstrip().startswith(b"<"):
                root = ET.fromstring(rss_resp.content)
                for item in root.findall("./channel/item")[:15]:
                    r_title = clean_whitespace(item.findtext("title") or "")
                    r_link = clean_whitespace(item.findtext("link") or "")
                    if not r_link or r_link in known:
                        continue
                    low_rt = tr_lower(r_title)
                    if not any(k in low_rt for k in ("personel alım", "işçi alım", "memur alım", "zabıta alım", "itfaiye", "bekçi alım")):
                        continue
                    ar = client.get(r_link)
                    if ar.status_code != 200:
                        continue
                    asp = BeautifulSoup(decode_response_html(ar), "lxml")
                    art = asp.select_one("div.article-content")
                    art_txt = clean_whitespace(art.get_text("\n", strip=True)) if art else ""
                    off_urls = _extract_official_urls(art_txt)
                    verified_u = ""
                    for ou in off_urls[:2]:
                        try:
                            or_resp = client.get(ou)
                            if or_resp.status_code == 200:
                                verified_u = or_resp.url or ou
                                break
                        except Exception:
                            continue
                    if verified_u:
                        verified_cnt += 1
                        listings.append(
                            RawListing(
                                source=self.name,
                                external_id=r_link,
                                institution=r_title.split(" ", 2)[0],
                                title=r_title,
                                official_url=verified_u,
                                apply_url=verified_u,
                                discovered_via=r_link,
                                raw_text=art_txt[:20000],
                                verified=True,
                                verification_note=f"RSS keşfi sonrası resmî kaynak doğrulandı: {verified_u}",
                            )
                        )
        except Exception as exc:
            logger.debug("Kamuajans RSS keşif hatası: %s", exc)

        notes.append(f"{verified_cnt} keşif resmî kaynağından doğrulandı, {unverified_cnt} doğrulanamayan kayıt ayrıldı.")
        return ScrapeOutcome(
            source_name=self.name,
            display_name=self.display_name,
            listings=listings,
            status="ok",
            notes=notes,
        )
