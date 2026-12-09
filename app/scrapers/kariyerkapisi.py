"""Kariyer Kapısı Kamu İşe Alım Platformu (kariyerkapisi.gov.tr/isealim) tarama modülü.

Cumhurbaşkanlığı, bakanlıklar, bağlı/ilgili kurumlar, üniversiteler, belediyeler ve KİT'lerin
merkezi kamu işe alım ilanlarını resmi JSON servislerinden çeker; alt kadroları (altIlan) ve
81 il bazlı kontenjan dağılımını ayrı ayrı ayrıştırır.
"""
from __future__ import annotations

import logging

from ..config import get_settings
from ..schemas import RawListing, RawPosition
from ..utils import (
    clean_whitespace,
    get_http_client,
    parse_iso_datetime,
    strip_bbcode_and_html,
    tr_lower,
)
from .base import BaseScraper, ScrapeOutcome

logger = logging.getLogger(__name__)

API_BASE = "https://api.kariyerkapisi.gov.tr/api"
WEB_BASE = "https://kariyerkapisi.gov.tr"

# Lise mezunlarının kesinlikle başvuramayacağı ilan türlerini detay indirmeden önce elemek yerine
# yalnızca tamamen alakasız iç kategorileri hariç tutuyoruz; B Grubu, Sözleşmeli, İşçi, Sürekli İşçi,
# Geçici İşçi, Askeri, Tercih, Merkezi Yerleştirme vb. tamamının alt kadroları incelenir.
_SKIP_ILAN_TURU = {
    "görevde yükselme ve unvan değişikliği ilanları",
    "hakim ve savcı ilanları",
    "öğretim üyesi",
}


class KariyerKapisiScraper(BaseScraper):
    name = "kariyerkapisi"
    display_name = "Kariyer Kapısı Kamu İşe Alım Platformu"

    def scrape(self, *, known_urls: set[str] | None = None, first_run: bool = False) -> ScrapeOutcome:
        client = get_http_client()
        settings = get_settings()
        headers = {
            "Origin": WEB_BASE,
            "Referer": f"{WEB_BASE}/isealim",
            "Accept": "application/json",
        }

        try:
            resp = client.post(
                f"{API_BASE}/ilan/GetIseAlimPage",
                json={"krM_ID": 0, "searchText": "", "il": "0", "ilanTuru": "0"},
                headers=headers,
                check_robots=False,  # Resmi kamu açık API uç noktası
            )
        except Exception as exc:
            logger.exception("Kariyer Kapısı liste hatası")
            return ScrapeOutcome(self.name, self.display_name, status="error", error_message=str(exc))

        if resp.status_code in (401, 403):
            return ScrapeOutcome(
                self.name,
                self.display_name,
                status="blocked",
                error_message=f"HTTP {resp.status_code}",
            )
        if resp.status_code >= 400:
            return ScrapeOutcome(
                self.name,
                self.display_name,
                status="error",
                error_message=f"HTTP {resp.status_code}",
            )

        data = resp.json() or {}
        items = data.get("searchIlan") or []
        listings: list[RawListing] = []
        active_ids: set[str] = set()

        for item in items:
            guid = str(item.get("guid") or "").strip()
            if not guid:
                continue
            active_ids.add(guid)

            ilan_turu = clean_whitespace(item.get("ilanTuru") or "")
            if tr_lower(ilan_turu) in _SKIP_ILAN_TURU:
                continue

            institution = clean_whitespace(item.get("kurumAdi") or "")
            birim = clean_whitespace(item.get("birimAdi") or "")
            if birim and tr_lower(birim) not in tr_lower(institution) and "personel" not in tr_lower(birim):
                institution_full = f"{institution} ({birim})"
            else:
                institution_full = institution

            title = clean_whitespace(item.get("ilanBaslik") or "")
            ilan_tipi = item.get("ilanTipi")
            bas_dt = parse_iso_datetime(item.get("basTarih"))
            bit_dt = parse_iso_datetime(item.get("bitTarih"))
            onay_dt = parse_iso_datetime(item.get("onayDate"))
            pub_date = (onay_dt.date() if onay_dt else (bas_dt.date() if bas_dt else None))
            ext_link = clean_whitespace(item.get("basvuruLinki") or "")

            official_url = f"{WEB_BASE}/IlanDetay?i={guid}" if ilan_tipi == 1 else (ext_link or f"{WEB_BASE}/isealim")
            apply_url = ext_link or official_url

            main_text = ""
            positions: list[RawPosition] = []
            count_hint = ""

            if ilan_tipi == 1:
                # 1) Ana ilan önizleme detayı
                try:
                    d_resp = client.post(
                        f"{API_BASE}/ilan/GetIlanPreviewPublic",
                        json={"ilanGuid": guid},
                        headers=headers,
                        check_robots=False,
                    )
                    if d_resp.status_code == 200 and d_resp.text.strip():
                        det = d_resp.json() or {}
                        main_text = strip_bbcode_and_html(det.get("ilanMetni"))
                        if det.get("eDevletteGorunsun") == 1 and det.get("eDevletServisURL"):
                            apply_url = clean_whitespace(det.get("eDevletServisURL"))
                        elif det.get("basvuruLinki"):
                            apply_url = clean_whitespace(det.get("basvuruLinki"))
                        if det.get("kontenjan"):
                            count_hint = str(det.get("kontenjan"))
                except Exception as exc:
                    logger.warning("Kariyer Kapısı detay hatası (%s): %s", guid, exc)

                # 2) Alt kadro ve il kontenjan listesi
                try:
                    a_resp = client.post(
                        f"{API_BASE}/altilan/GetAltIlanInfoByIlanIdPublic",
                        json={"ilanGuid": guid},
                        headers=headers,
                        check_robots=False,
                    )
                    if a_resp.status_code == 200 and a_resp.text.strip():
                        alt_list = a_resp.json() or []
                        for alt in alt_list:
                            unvan = clean_whitespace(alt.get("unvan") or alt.get("ilanBaslik") or "")
                            alt_title = clean_whitespace(alt.get("ilanBaslik") or unvan)
                            if unvan and tr_lower(unvan) not in tr_lower(alt_title):
                                pos_title = f"{alt_title} ({unvan})"
                            else:
                                pos_title = alt_title or unvan
                            alt_text = strip_bbcode_and_html(alt.get("ilanMetni"))
                            k_list = alt.get("kontenjanList") or []
                            pos_count = 0
                            pos_locs: list[str] = []
                            for k in k_list:
                                il_name = clean_whitespace(str(k.get("il") or ""))
                                kj = int(k.get("kontenjan") or 0)
                                pos_count += kj
                                if il_name:
                                    pos_locs.append(f"{il_name} ({kj})" if kj else il_name)
                            positions.append(
                                RawPosition(
                                    title=pos_title,
                                    count=pos_count if pos_count > 0 else None,
                                    locations=pos_locs,
                                    text=alt_text,
                                )
                            )
                except Exception as exc:
                    logger.warning("Kariyer Kapısı alt ilan hatası (%s): %s", guid, exc)
            else:
                # Dış bağlantılı duyuru (ilanTipi == 2): e-Devlet giriş duvarı değilse resmi sayfayı çek
                if ext_link and "turkiye.gov.tr" not in ext_link.lower():
                    try:
                        fetched, kind = client.fetch_text(ext_link)
                        if fetched and kind in ("html", "pdf"):
                            main_text = fetched[:25000]
                    except Exception as exc:
                        logger.debug("Kariyer Kapısı dış link okunamadı (%s): %s", ext_link, exc)

            listings.append(
                RawListing(
                    source=self.name,
                    external_id=guid,
                    institution=institution_full,
                    title=title,
                    official_url=official_url,
                    apply_url=apply_url,
                    published_date=pub_date,
                    start_date=bas_dt,
                    end_date=bit_dt,
                    raw_text=f"İlan Türü: {ilan_turu}\n{main_text}",
                    positions=positions,
                    count_hint=count_hint,
                    status_hint=clean_whitespace(item.get("sonDurumu") or "Aktif"),
                    verified=True,
                    verification_note="Kariyer Kapısı resmî API üzerinden doğrulandı.",
                )
            )
            if len(listings) >= settings.max_details_per_source * 3:
                break

        return ScrapeOutcome(
            source_name=self.name,
            display_name=self.display_name,
            listings=listings,
            active_external_ids=active_ids,
            status="ok",
            notes=[f"Toplam {len(items)} aktif Kariyer Kapısı ilanı kontrol edildi."],
        )
