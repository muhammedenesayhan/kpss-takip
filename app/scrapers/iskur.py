"""İŞKUR e-Şube (esube.iskur.gov.tr) Kamu Açık İş İlanları tarama modülü.

Türkiye genelinde (81 il) kamu kurumları, bakanlık taşra birimleri, belediyeler, belediye
iştirakleri, üniversiteler ve devlet hastanelerinin Ortaöğretim (Lise ve dengi) mezunlarına
açık sürekli işçi, geçici işçi ve kamu personeli ilanlarını (KPSS P94 veya KPSS şartsız/kuralı)
giriş gerektirmeden ve robots.txt kurallarına tam uyumla çeker.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime

from bs4 import BeautifulSoup

from ..config import get_settings
from ..schemas import RawListing
from ..utils import (
    clean_whitespace,
    decode_response_html,
    extract_provinces,
    get_http_client,
    parse_iso_datetime,
    tr_lower,
)
from .base import BaseScraper, ScrapeOutcome

logger = logging.getLogger(__name__)

SEARCH_URL = "https://esube.iskur.gov.tr/Istihdam/AcikIsIlanAra.aspx"
DETAIL_URL_TPL = "https://esube.iskur.gov.tr/Istihdam/AcikIsIlanDetay.aspx?uiID={ui_id}"


def _extract_form_state(soup: BeautifulSoup) -> dict[str, str]:
    data: dict[str, str] = {}
    for inp in soup.select("input[name]"):
        itype = (inp.get("type") or "").lower()
        if itype in ("submit", "button", "image"):
            continue
        if itype in ("radio", "checkbox") and not inp.has_attr("checked"):
            continue
        data[inp["name"]] = inp.get("value", "on" if itype == "checkbox" else "")
    for sel in soup.select("select[name]"):
        opt = sel.select_one("option[selected]") or sel.select_one("option")
        data[sel["name"]] = opt.get("value", "") if opt else ""
    return data


def _span_text(row, suffix: str) -> str:
    el = row.select_one(f"span[id$='{suffix}']")
    return clean_whitespace(el.get_text(" ", strip=True)) if el else ""


class IskurScraper(BaseScraper):
    name = "iskur"
    display_name = "İŞKUR Kamu Açık İş İlanları (81 İl)"

    def scrape(self, *, known_urls: set[str] | None = None, first_run: bool = False) -> ScrapeOutcome:
        client = get_http_client()
        settings = get_settings()

        try:
            get_resp = client.get(SEARCH_URL)
        except PermissionError as exc:
            return ScrapeOutcome(self.name, self.display_name, status="blocked", error_message=str(exc))
        except Exception as exc:
            return ScrapeOutcome(self.name, self.display_name, status="error", error_message=str(exc))

        if get_resp.status_code in (401, 403):
            return ScrapeOutcome(self.name, self.display_name, status="blocked", error_message=f"HTTP {get_resp.status_code}")
        if get_resp.status_code >= 400:
            return ScrapeOutcome(self.name, self.display_name, status="error", error_message=f"HTTP {get_resp.status_code}")

        soup = BeautifulSoup(decode_response_html(get_resp), "lxml")
        form_data = _extract_form_state(soup)
        # Kamu işyerleri + Ortaöğretim (Lise ve Dengi) filtresi ("3")
        form_data.update({
            "ctl04$IsyeriTuruRadios": "kamuRadio",
            "ctl04$ctlOgrenimDurum": "3",
            "__EVENTTARGET": "ctl04$ctlAcikIsPageCommand$CommandItem_Search",
            "__EVENTARGUMENT": "",
        })

        try:
            post_resp = client.post(SEARCH_URL, data=form_data, headers={"Referer": SEARCH_URL})
        except Exception as exc:
            return ScrapeOutcome(self.name, self.display_name, status="error", error_message=str(exc))

        if post_resp.status_code >= 400:
            return ScrapeOutcome(self.name, self.display_name, status="error", error_message=f"POST HTTP {post_resp.status_code}")

        page_soup = BeautifulSoup(decode_response_html(post_resp), "lxml")
        grid_items: list[dict] = []
        active_ids: set[str] = set()
        max_pages = 8
        page_no = 1

        # 1) Önce tüm sayfalardaki tablo satırlarını topla (ASP.NET ViewState oturumunu bozmamak için)
        while page_no <= max_pages:
            rows = page_soup.select("#ctl04_ctlGridAcikIslerListeDetail tr")
            for row in rows[1:]:
                link = row.select_one("a[id*='_flag_']")
                if not link:
                    continue
                link_id = link.get("id") or ""
                ui_id = link_id.split("_flag_")[-1].strip()
                if not ui_id or ui_id in active_ids:
                    continue
                active_ids.add(ui_id)
                grid_items.append({
                    "ui_id": ui_id,
                    "profession": clean_whitespace(link.get_text(" ", strip=True)),
                    "employer": _span_text(row, "_ctlIsverenDL") or "Kamu Kurumu (İŞKUR)",
                    "work_period": _span_text(row, "_ctlCalismaPeriyotDL"),
                    "headcount": _span_text(row, "_Label9"),
                    "workplace_raw": _span_text(row, "_ctlCalismaYeriDL"),
                    "deadline_raw": _span_text(row, "_ctlSonBasvuruTarihi"),
                })

            next_btn = page_soup.select_one("#ctl04_ctlDataPagerDetay_btnNext")
            pager_info = page_soup.select_one("span.DataPagerInformation")
            total_pages = 1
            if pager_info:
                m = re.search(r"/\s*(\d+)", pager_info.get_text())
                if m:
                    total_pages = int(m.group(1))
            btn_classes = next_btn.get("class") or [] if next_btn else []
            if not next_btn or "disabled" in btn_classes or next_btn.has_attr("disabled") or page_no >= total_pages:
                break

            page_no += 1
            next_form = _extract_form_state(page_soup)
            next_form.update({
                "ctl04$IsyeriTuruRadios": "kamuRadio",
                "ctl04$ctlOgrenimDurum": "3",
                "ctl04$ctlDataPagerDetay$txtCurrentPage": str(page_no),
                "__EVENTTARGET": "ctl04$ctlDataPagerDetay$btnChangeCurrentPage",
                "__EVENTARGUMENT": "",
            })
            try:
                p_resp = client.post(SEARCH_URL, data=next_form, headers={"Referer": SEARCH_URL})
                if p_resp.status_code != 200:
                    break
                page_soup = BeautifulSoup(decode_response_html(p_resp), "lxml")
            except Exception:
                break

        # 2) Şimdi her bir açık iş ilanının detay sayfasını çek
        listings: list[RawListing] = []
        for idx, g in enumerate(grid_items):
            ui_id = g["ui_id"]
            profession = g["profession"]
            employer = g["employer"]
            work_period = g["work_period"]
            headcount = g["headcount"]
            workplace_raw = g["workplace_raw"]
            deadline_raw = g["deadline_raw"]

            end_dt = parse_iso_datetime(deadline_raw)
            detail_url = DETAIL_URL_TPL.format(ui_id=ui_id)
            provs = extract_provinces(workplace_raw, employer)

            edu_hint = "Ortaöğretim (Lise ve Dengi)"
            special_parts: list[str] = []
            detail_body = ""
            if idx < settings.max_details_per_source:
                try:
                    d_resp = client.get(detail_url)
                    if d_resp.status_code == 200:
                        ds = BeautifulSoup(decode_response_html(d_resp), "lxml")
                        kisisel = ds.select_one("#ctl01_ctlIsIlanBilgileri_ctlKisiselDurum")
                        asgari = ds.select_one("#ctl01_ctlIsIlanBilgileri_ctlOgrenimAsgari")
                        azami = ds.select_one("#ctl01_ctlIsIlanBilgileri_ctlOgrenimAzami")
                        deneyim = ds.select_one("#ctl01_ctlIsIlanBilgileri_repeaterMeslek_ctl01_ctlMeslekDeneyimSuresiLabel")

                        asg_txt = clean_whitespace(asgari.get_text(" ", strip=True)) if asgari else ""
                        azm_txt = clean_whitespace(azami.get_text(" ", strip=True)) if azami else ""
                        if asg_txt or azm_txt:
                            edu_hint = f"En az: {asg_txt or 'Belirtilmemiş'} / En fazla: {azm_txt or 'Belirtilmemiş'}"

                        if kisisel:
                            kd_txt = clean_whitespace(kisisel.get_text(" ", strip=True))
                            if kd_txt and tr_lower(kd_txt) not in ("normal", "genel", ""):
                                special_parts.append(f"Kişisel durum kontenjanı: {kd_txt}")
                        if deneyim:
                            dn_txt = clean_whitespace(deneyim.get_text(" ", strip=True))
                            if dn_txt and dn_txt not in ("0", "-"):
                                special_parts.append(f"Deneyim süresi: {dn_txt} yıl")

                        body_chunks: list[str] = []
                        for sel_id in (
                            "#ctl01_ctlIsIlanBilgileri_ctlGenelSartlar",
                            "#ctl01_ctlIsIlanBilgileri_ctlOzelSartlarText",
                            "#ctl01_ctlIsIlanBilgileri_ctlGenelSartlarManuel",
                            "#ctl01_ctlIsIlanBilgileri_ctlGenelSartlar2",
                        ):
                            blk = ds.select_one(sel_id)
                            if blk:
                                t = clean_whitespace(blk.get_text("\n", strip=True))
                                if t and t not in body_chunks:
                                    body_chunks.append(t)
                        detail_body = "\n".join(body_chunks)
                except Exception as exc:
                    logger.debug("İŞKUR detay hatası (%s): %s", ui_id, exc)

            if workplace_raw and ("il geneli" in tr_lower(workplace_raw) or "ilçe" in tr_lower(workplace_raw)):
                special_parts.append(f"Başvuru kapsamı: {workplace_raw}")

            period_tag = f" ({work_period})" if work_period else ""
            title = f"{employer} - {profession}{period_tag} Alımı (İŞKUR İlan No: {ui_id})"
            loc_list = [workplace_raw] if workplace_raw else provs

            listings.append(
                RawListing(
                    source=self.name,
                    external_id=ui_id,
                    institution=employer,
                    title=title,
                    official_url=detail_url,
                    apply_url=detail_url,
                    published_date=None,
                    end_date=end_dt,
                    raw_text=f"Meslek: {profession}\nÇalışma Periyodu: {work_period}\nÇalışma Yeri: {workplace_raw}\nÖğrenim: {edu_hint}\n{detail_body}",
                    locations_hint=loc_list,
                    count_hint=headcount,
                    education_hint=edu_hint,
                    special_hint="; ".join(special_parts),
                    application_method_hint="İŞKUR e-Şube (esube.iskur.gov.tr), İŞKUR Hizmet Merkezleri veya ALO 170",
                    status_hint="Aktif",
                    verified=True,
                    verification_note="İŞKUR e-Şube resmî açık iş ilanı üzerinden doğrulandı.",
                )
            )

        return ScrapeOutcome(
            source_name=self.name,
            display_name=self.display_name,
            listings=listings,
            active_external_ids=active_ids if active_ids else None,
            status="ok",
            notes=[f"{page_no} sayfa tarandı, {len(listings)} aktif kamu+ortaöğretim İŞKUR ilanı alındı."],
        )
