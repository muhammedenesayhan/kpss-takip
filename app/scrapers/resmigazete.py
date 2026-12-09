"""T.C. Resmî Gazete (resmigazete.gov.tr) 'Çeşitli İlanlar' tarama modülü.

Her günün (ve geriye dönük son N günün) Çeşitli İlanlar bölümündeki (YYYYMMDD-4.htm)
kamu kurum ve kuruluşlarına ait personel/işçi alımı, düzeltme ve iptal ilanlarını (PDF/HTML)
indirip ayrıştırır. Daha önce işlenmiş PDF'leri tekrar indirmez.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta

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

RG_BASE = "https://www.resmigazete.gov.tr"

# Kurum başlığından kesin olarak personel alımı olamayacak bildirimleri ele
_SKIP_ANCHOR_RE = re.compile(
    r"(?:merkez\s*bankası|döviz\s*kurları|tebliğ|yönetmelik|enerji\s*piyasası\s*düzenleme|"
    r"kamulaştırma|çevresel\s*etki\s*değerlendirmesi|vakıf\s*senedi|tasfiye\s*halinde)"
)

_RG_FILM_HEADER_RE = re.compile(r"“ç[eê]ş[iı]tl[iı]\s*[iı]lanlar”", re.IGNORECASE)


def _extract_rg_title(body_text: str, institution: str) -> str:
    lines = [clean_whitespace(ln) for ln in body_text.splitlines() if clean_whitespace(ln)]
    filtered: list[str] = []
    for ln in lines[:25]:
        low = tr_lower(ln)
        if any(tok in low for tok in ("“film”", "çeşitli ilanlar", "ayşegül")) or re.fullmatch(r"[\d/\-\s.]+", ln):
            continue
        if tr_lower(institution[:20]) in low and ln.endswith(":"):
            continue
        filtered.append(ln)
    for ln in filtered[:6]:
        low = tr_lower(ln)
        if any(k in low for k in ("ilan", "duyuru", "personel", "işçi", "memur", "iptal", "düzeltme", "sınav")):
            return f"{institution} - {ln}"[:260]
    if filtered:
        return f"{institution} - {filtered[0]}"[:260]
    return f"{institution} - Resmî Gazete İlanı"


class ResmiGazeteScraper(BaseScraper):
    name = "resmigazete"
    display_name = "T.C. Resmî Gazete (Çeşitli İlanlar)"

    def scrape(self, *, known_urls: set[str] | None = None, first_run: bool = False) -> ScrapeOutcome:
        client = get_http_client()
        settings = get_settings()
        known = known_urls or set()

        days = settings.resmigazete_first_run_days if first_run else settings.resmigazete_lookback_days
        today = datetime.now(settings.tz).date()

        listings: list[RawListing] = []
        checked_days = 0
        fetched_docs = 0
        errors: list[str] = []

        consecutive_timeouts = 0
        for delta in range(days):
            d = today - timedelta(days=delta)
            index_url = f"{RG_BASE}/ilanlar/eskiilanlar/{d:%Y}/{d:%m}/{d:%Y%m%d}-4.htm"
            try:
                resp = client.get(index_url, timeout=12, max_retries=1)
                consecutive_timeouts = 0
            except Exception as exc:
                errors.append(f"{d:%d.%m.%Y}: {exc}")
                consecutive_timeouts += 1
                if consecutive_timeouts >= 2:
                    break
                continue

            if resp.status_code == 404:
                continue
            if resp.status_code in (401, 403):
                return ScrapeOutcome(self.name, self.display_name, status="blocked", error_message=f"HTTP {resp.status_code}")
            if resp.status_code >= 400:
                errors.append(f"{d:%d.%m.%Y}: HTTP {resp.status_code}")
                continue

            checked_days += 1
            soup = BeautifulSoup(decode_response_html(resp), "lxml")

            for a in soup.find_all("a", href=True):
                doc_url = normalize_url(index_url, a.get("href"))
                if not doc_url or doc_url in known:
                    continue
                if not doc_url.lower().endswith((".pdf", ".htm", ".html")):
                    continue

                inst_raw = clean_whitespace(a.get_text(" ", strip=True)).rstrip(":").strip()
                if not inst_raw:
                    continue
                if _SKIP_ANCHOR_RE.search(tr_lower(inst_raw)):
                    continue
                # "Rektörlüğünden" / "Bakanlığından" eklerini okunaklı kurum adına çevir
                institution = re.sub(
                    r"(?:Rektörlüğünden|Başkanlığından|Bakanlığından|Müdürlüğünden|Komutanlığından|Valiliğinden|Kaymakamlığından)$",
                    lambda m: {
                        "Rektörlüğünden": "Rektörlüğü",
                        "Başkanlığından": "Başkanlığı",
                        "Bakanlığından": "Bakanlığı",
                        "Müdürlüğünden": "Müdürlüğü",
                        "Komutanlığından": "Komutanlığı",
                        "Valiliğinden": "Valiliği",
                        "Kaymakamlığından": "Kaymakamlığı",
                    }.get(m.group(0), m.group(0)),
                    inst_raw,
                )

                if fetched_docs >= settings.max_details_per_source:
                    break

                try:
                    text, kind = client.fetch_text(doc_url)
                    fetched_docs += 1
                except PermissionError:
                    continue
                except Exception as exc:
                    logger.debug("Resmî Gazete belge hatası (%s): %s", doc_url, exc)
                    continue

                if not text and kind != "pdf":
                    continue

                title = _extract_rg_title(text, institution)
                low_text = tr_lower(text)
                is_cancel = "iptal ilanı" in low_text[:400]

                # Görsel ("FİLM") olarak basılmış tablo kontrolü
                cleaned_no_hdr = _RG_FILM_HEADER_RE.sub("", text)
                is_image_scan = ("“film”" in low_text or '"film"' in low_text) and len(cleaned_no_hdr) < 600
                note = "T.C. Resmî Gazete Çeşitli İlanlar bölümünden doğrulandı."
                if is_image_scan:
                    note = "Resmî Gazete PDF ilanı görsel (film) tablo içeriyor; detay tablosu için PDF bağlantısını açınız."

                ext_id = doc_url.rsplit("/", 1)[-1]
                listings.append(
                    RawListing(
                        source=self.name,
                        external_id=ext_id,
                        institution=institution,
                        title=title,
                        official_url=doc_url,
                        apply_url="",
                        published_date=d,
                        raw_text=text[:30000],
                        verified=True,
                        verification_note=note,
                        is_cancellation=is_cancel,
                    )
                )

        status = "ok" if checked_days > 0 or not errors else "error"
        return ScrapeOutcome(
            source_name=self.name,
            display_name=self.display_name,
            listings=listings,
            status=status,
            error_message="; ".join(errors[:3]),
            notes=[f"{checked_days} günlük sayı tarandı, {fetched_docs} yeni belge incelendi."],
        )
