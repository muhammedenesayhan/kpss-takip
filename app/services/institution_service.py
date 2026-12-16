"""Kurum bazlı ilan gruplama ve kurum detay (pozisyonlar + iller) iş mantığı servisi."""
from __future__ import annotations

import math
import re
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models import ATTENTION, Listing
from app.repositories.bookmark_repository import BookmarkRepository
from app.repositories.listing_repository import ListingRepository
from app.schemas.institution import (
    InstitutionDetailResponse,
    InstitutionListResponse,
    InstitutionPositionItem,
    InstitutionProvinceItem,
    InstitutionSummaryResponse,
)
from app.schemas.listing import INDEPENDENT_APP_DISCLAIMER
from app.services.listing_enrichment import TURKIYE_GENELI_LABEL
from app.services.listing_service import (
    _PROVINCE_LOWER_MAP,
    _as_utc,
    _compute_days_remaining,
    _matches_tab,
    serialize_listing_summary,
)
from app.utils import tr_lower

_QUOTA_INT_RE = re.compile(r"\b(\d{1,6})\b")
_POSITION_SPLIT_RE = re.compile(r"[,;/|]+")
_FALLBACK_INSTITUTION_NAME = "Diğer Kamu Kurumları"

_VALID_DOMAIN_RE = re.compile(
    r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)*\.[a-z]{2,}$"
)
_PUBLIC_DOMAIN_SUFFIXES = (
    ".gov.tr",
    ".edu.tr",
    ".bel.tr",
    ".pol.tr",
    ".tsk.tr",
    ".org.tr",
    ".net.tr",
)
_AGGREGATOR_HOSTS = frozenset(
    {
        "kariyerkapisi.gov.tr",
        "kariyerkapisi.cbiko.gov.tr",
        "isealimkariyerkapisi.cbiko.gov.tr",
        "esube.iskur.gov.tr",
        "iskur.gov.tr",
        "resmigazete.gov.tr",
        "ilan.gov.tr",
        "kamuilan.sbb.gov.tr",
        "turkiye.gov.tr",
    }
)
_AGGREGATOR_HOST_SUFFIXES = (
    ".kariyerkapisi.gov.tr",
    ".kariyerkapisi.cbiko.gov.tr",
    ".turkiye.gov.tr",
)

# Canlı doğrulanmış (HTTP 200, SVG veya >=96px yüksek çözünürlüklü PNG) resmî kurum logoları.
# Bulanık 16x16 favicon servisleri ASLA kullanılmaz; listede olmayan kurumlar
# boş logo_url döndürür ve mobil istemcide keskin vektörel kategori rozeti gösterilir.
_VERIFIED_HIGH_RES_LOGOS: dict[str, str] = {
    # Aktif kurumlar & üniversiteler
    "gib.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/5/50/Gelir_%C4%B0daresi_Ba%C5%9Fkanl%C4%B1%C4%9F%C4%B1_logo.svg",
    "etimaden.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/f/fa/Eti_Maden_logo.svg",
    "dsi.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/0/00/Logo_-_T%C3%BCrkisches_Amt_f%C3%BCr_Wasserwirtschaft.svg",
    "tarimorman.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/6/6d/Tar%C4%B1m_ve_Orman_Bakanl%C4%B1%C4%9F%C4%B1_logo.svg",
    "egm.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/a/ac/Logo_of_General_Directorate_of_Security_%28Turkey%29.svg",
    "ab.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/2/2e/Logo_of_the_Turkish_Application_to_the_European_Union.svg",
    "bandirma.edu.tr": "https://www.bandirma.edu.tr/Content/v2/images/logo_banu.png",
    "hsk.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/4/41/HSK_logo.png",
    "selcuk.edu.tr": "https://upload.wikimedia.org/wikipedia/tr/f/f5/Sel%C3%A7uk_%C3%9Cniversitesi_logosu.png",
    "alanya.edu.tr": "https://upload.wikimedia.org/wikipedia/tr/2/2e/Alkulogo.png",
    "iuc.edu.tr": "https://upload.wikimedia.org/wikipedia/commons/7/78/%C4%B0stanbul_%C3%9Cniversitesi-Cerrahpa%C5%9Fa_logo.svg",
    "atk.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/4/48/Adli_T%C4%B1p_Kurumu_logo.png",
    "sivas.edu.tr": "https://upload.wikimedia.org/wikipedia/tr/4/4c/Sivas_Bilim_ve_Teknoloji_%C3%9Cniversitesi_logosu.png",
    "artuklu.edu.tr": "https://upload.wikimedia.org/wikipedia/commons/2/20/Mardin_Artuklu_University_logo.svg",
    "tccb.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/d/d8/Emblem_of_the_President_of_Turkey.png",
    # Başlıca bakanlıklar ve kamu kurumları
    "saglik.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/thumb/2/2c/Logo_of_Ministry_of_Health_%28Turkey%29.png/250px-Logo_of_Ministry_of_Health_%28Turkey%29.png",
    "adalet.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/d/db/Logo_of_Ministry_of_Justice_%28Turkey%29.svg",
    "meb.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/c/cc/Milli_E%C4%9Fitim_Bakanl%C4%B1%C4%9F%C4%B1_Logo.svg",
    "jandarma.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/6/6e/Jandarma_Genel_Komutanl%C4%B1%C4%9F%C4%B1_logo.png",
    "icisleri.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/3/34/InteriorMinistryTR.png",
    "hmb.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/5/5d/Hmb_logo.png",
    "afad.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/e/e5/AFAD_logo.svg",
    "tubitak.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/0/05/T%C3%9CB%C4%B0TAK_logo.svg",
    "tcdd.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/c/c0/TCDD_Ta%C5%9F%C4%B1mac%C4%B1l%C4%B1k_Logo.png",
    "sgk.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/0/00/T.C._Sosyal_G%C3%BCvenlik_Kurumu_logo.svg",
    "iskur.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/1/19/T%C3%BCrkiye_%C4%B0%C5%9F_Kurumu_logo.svg",
    "osym.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/3/33/%C3%96SYM.svg",
    "diyanet.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/4/46/Diyanet_%C4%B0%C5%9Fleri_Ba%C5%9Fkanl%C4%B1%C4%9F%C4%B1_yeni_logo.svg",
    "msb.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/e/e9/MSB-Logo.png",
    "uab.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/f/f1/T%C3%BCrkiye_Cumhuriyeti_Ula%C5%9Ft%C4%B1rma%2C_Denizcilik_ve_Haberle%C5%9Fme_Bakanl%C4%B1%C4%9F%C4%B1_logo.png",
    "csb.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/d/d9/%C3%87evre%2C_%C5%9Eehircilik_ve_%C4%B0klim_De%C4%9Fi%C5%9Fikli%C4%9Fi_Bakanl%C4%B1%C4%9F%C4%B1_logo.png",
    "gsb.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/0/04/Gen%C3%A7lik_ve_Spor_Bakanl%C4%B1%C4%9F%C4%B1.svg",
    "aile.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/d/de/T.C._Aile_ve_Sosyal_Hizmetler_Bakanl%C4%B1%C4%9F%C4%B1_logo.svg",
    "csgb.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/c/c6/T.C._%C3%87al%C4%B1%C5%9Fma_ve_Sosyal_G%C3%BCvenlik_Bakanl%C4%B1%C4%9F%C4%B1_logo.svg",
    "ticaret.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/c/c5/Ticaret_Bakanl%C4%B1%C4%9F%C4%B1_logo.svg",
    "sanayi.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/a/ac/Sanayi_ve_Teknoloji_Bakanl%C4%B1%C4%9F%C4%B1_logo.svg",
    "ktb.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/9/90/Ministry_of_Culture_and_Tourism_%28Turkey%29_logo.svg",
    "enerji.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/2/2d/Enerji_tabii_kaynaklar_bakanligi_logo.png",
    "mfa.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/c/c6/Republic_of_T%C3%BCrkiye_Ministry_of_Foreign_Affairs_logo.svg",
    "sg.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/e/e5/Sahil_G%C3%BCvenlik_Komutanl%C4%B1%C4%9F%C4%B1_Br%C3%B6vesi.png",
    "kgm.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/e/ea/KGM_logo.svg",
    "ptt.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/a/a7/Ptt_yenilogo.png",
    "tcmb.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/5/58/TCMB_logo.svg",
}

# Özgül kurum/genel müdürlük eşleşmeleri üst bakanlıklardan önce gelir.
_INSTITUTION_KEYWORD_DOMAINS: tuple[tuple[tuple[str, ...], str], ...] = (
    # Üniversiteler
    (("bandırma onyedi eylül",), "bandirma.edu.tr"),
    (("selçuk üniversitesi",), "selcuk.edu.tr"),
    (("alanya alaaddin keykubat",), "alanya.edu.tr"),
    (("cerrahpaşa",), "iuc.edu.tr"),
    (("sivas bilim ve teknoloji",), "sivas.edu.tr"),
    (("mardin artuklu",), "artuklu.edu.tr"),
    # Gelir, Hazine, Maliye ve Denetim Kurumları
    (("gelir idaresi",), "gib.gov.tr"),
    (("tüik", "türkiye istatistik"), "tuik.gov.tr"),
    (("bddk", "bankacılık düzenleme"), "bddk.gov.tr"),
    (("spk", "sermaye piyasası"), "spk.gov.tr"),
    (("merkez bankası", "tcmb"), "tcmb.gov.tr"),
    (("rekabet kurumu", "rekabet"), "rekabet.gov.tr"),
    (("sayıştay",), "sayistay.gov.tr"),
    (("hazine ve maliye",), "hmb.gov.tr"),
    # Enerji, Maden ve Kamu İktisadi Teşebbüsleri
    (("eti maden",), "etimaden.gov.tr"),
    (("botaş", "botas"), "botas.gov.tr"),
    (("tpao", "türkiye petrolleri"), "tpao.gov.tr"),
    (("teiaş", "teias"), "teias.gov.tr"),
    (("eüaş", "euas"), "euas.gov.tr"),
    (("enerji ve tabii",), "enerji.gov.tr"),
    # Tarım, Orman, Su ve Gıda Kurumları
    (("devlet su işleri", "dsi"), "dsi.gov.tr"),
    (("toprak mahsulleri", "tmo"), "tmo.gov.tr"),
    (("çaykur", "caykur"), "caykur.gov.tr"),
    (("tarım ve orman", "doğa koruma", "orman genel"), "tarimorman.gov.tr"),
    # Sağlık
    (("sağlık bakanlığı", "halk sağlığı"), "saglik.gov.tr"),
    # Adalet ve Yüksek Yargı
    (("hakimler ve savcılar", "hsk"), "hsk.gov.tr"),
    (("adli tıp",), "atk.gov.tr"),
    (("danıştay",), "danistay.gov.tr"),
    (("yargıtay",), "yargitay.gov.tr"),
    (("adalet bakanlığı",), "adalet.gov.tr"),
    # İçişleri ve Güvenlik
    (("emniyet genel", "polis"), "egm.gov.tr"),
    (("jandarma",), "jandarma.gov.tr"),
    (("sahil güvenlik",), "sg.gov.tr"),
    (("afad", "afet ve acil durum"), "afad.gov.tr"),
    (("içişleri",), "icisleri.gov.tr"),
    # Millî Savunma ve Savunma Sanayii
    (("mke", "makine ve kimya"), "mke.gov.tr"),
    (("milli savunma", "millî savunma"), "msb.gov.tr"),
    # Eğitim ve Bilim
    (("milli eğitim", "millî eğitim"), "meb.gov.tr"),
    (("ösym", "ölçme, seçme ve yerleştirme"), "osym.gov.tr"),
    (("yök", "yükseköğretim kurulu"), "yok.gov.tr"),
    (("tübitak",), "tubitak.gov.tr"),
    # Ulaştırma, Haberleşme ve Altyapı
    (("karayolları",), "kgm.gov.tr"),
    (("tcdd", "devlet demiryolları"), "tcdd.gov.tr"),
    (("ptt", "posta ve telgraf"), "ptt.gov.tr"),
    (("dhmi", "devlet hava meydanları"), "dhmi.gov.tr"),
    (("kıyı emniyeti",), "kiyiemniyeti.gov.tr"),
    (("türksat",), "turksat.com.tr"),
    (("ulaştırma ve altyapı",), "uab.gov.tr"),
    # Çevre, Tapu ve Meteoroloji
    (("tapu ve kadastro",), "tkgm.gov.tr"),
    (("meteoroloji",), "mgm.gov.tr"),
    (("çevre, şehircilik", "çevre şehircilik", "çevre ve şehircilik"), "csb.gov.tr"),
    # Çalışma, Sosyal Güvenlik ve Aile (Bakanlık eşleşmesi SGK'dan önce gelmeli)
    (("çalışma ve sosyal",), "csgb.gov.tr"),
    (("sgk", "sosyal güvenlik"), "sgk.gov.tr"),
    (("işkur", "türkiye iş kurumu"), "iskur.gov.tr"),
    (("aile ve sosyal",), "aile.gov.tr"),
    # Dışişleri, Avrupa Birliği, Ticaret, Sanayi, Kültür, Gençlik, Cumhurbaşkanlığı
    (("avrupa birliği",), "ab.gov.tr"),
    (("helal akreditasyon",), "hak.gov.tr"),
    (("ticaret bakanlığı",), "ticaret.gov.tr"),
    (("sanayi ve teknoloji",), "sanayi.gov.tr"),
    (("gençlik ve spor",), "gsb.gov.tr"),
    (("kültür ve turizm",), "ktb.gov.tr"),
    (("dışişleri",), "mfa.gov.tr"),
    (("diyanet",), "diyanet.gov.tr"),
    (("trt", "türkiye radyo"), "trt.net.tr"),
    (("kızılay",), "kizilay.org.tr"),
    (("cumhurbaşkanlığı",), "tccb.gov.tr"),
)

INSTITUTION_CATEGORIES = (
    "health",
    "justice",
    "university",
    "security",
    "economy",
    "agriculture",
    "energy_water",
    "ministry",
    "municipality",
    "public",
)

_CATEGORY_KEYWORD_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "university",
        ("üniversite", "rektörlük", "rektörlüğü", "yüksek teknoloji enstitü", "yükseköğretim", "yök"),
    ),
    (
        "justice",
        (
            "adalet",
            "hakimler ve savcılar",
            "hsk",
            "adli tıp",
            "danıştay",
            "yargıtay",
            "anayasa mahkemesi",
            "ceza ve tevkifevleri",
            "başsavcılık",
            "mahkeme",
        ),
    ),
    (
        "health",
        ("sağlık bakanlığı", "halk sağlığı", "hastane", "sağlık müdürlüğü", "kızılay"),
    ),
    (
        "security",
        (
            "emniyet",
            "polis",
            "jandarma",
            "sahil güvenlik",
            "milli savunma",
            "makine ve kimya",
            "mke",
            "afad",
            "afet ve acil durum",
            "içişleri",
            "göç idaresi",
        ),
    ),
    (
        "energy_water",
        (
            "devlet su işleri",
            "dsi",
            "eti maden",
            "enerji ve tabii",
            "botaş",
            "botas",
            "tpao",
            "türkiye petrolleri",
            "teiaş",
            "teias",
            "eüaş",
            "euas",
            "maden tetkik",
            "su ve kanalizasyon",
        ),
    ),
    (
        "agriculture",
        (
            "tarım ve orman",
            "doğa koruma",
            "orman genel",
            "toprak mahsulleri",
            "tmo",
            "çaykur",
            "caykur",
            "tarım işletmeleri",
            "et ve süt",
        ),
    ),
    (
        "economy",
        (
            "gelir idaresi",
            "hazine ve maliye",
            "merkez bankası",
            "tcmb",
            "bddk",
            "spk",
            "sermaye piyasası",
            "rekabet",
            "sayıştay",
            "tüik",
            "türkiye istatistik",
            "ticaret bakanlığı",
            "sgk",
            "sosyal güvenlik",
            "işkur",
            "türkiye iş kurumu",
            "çalışma ve sosyal",
            "helal akreditasyon",
        ),
    ),
    (
        "municipality",
        ("belediye", "büyükşehir", "il özel idare"),
    ),
    (
        "ministry",
        (
            "bakanlığı",
            "bakanlık",
            "avrupa birliği",
            "cumhurbaşkanlığı",
            "diyanet",
            "ulaştırma",
            "karayolları",
            "tcdd",
            "devlet demiryolları",
            "ptt",
            "dhmi",
            "kıyı emniyeti",
            "çevre",
            "tapu ve kadastro",
            "meteoroloji",
            "gençlik ve spor",
            "aile ve sosyal",
            "kültür ve turizm",
            "sanayi ve teknoloji",
            "tübitak",
            "milli eğitim",
            "ösym",
            "dışişleri",
            "trt",
        ),
    ),
)


def _matches_keyword(inst_low: str, keyword: str) -> bool:
    if len(keyword) <= 5 and " " not in keyword:
        pattern = rf"(?<![a-z0-9çğıöşü]){re.escape(keyword)}(?![a-z0-9çğıöşü])"
        return re.search(pattern, inst_low) is not None
    return keyword in inst_low


def resolve_institution_category(institution_name: str) -> str:
    """Kurum adından mobil vektörel rozet ve erişilebilirlik için kurum kategorisini çözümler."""
    inst_low = tr_lower(normalize_institution_name(institution_name))
    for category, keywords in _CATEGORY_KEYWORD_RULES:
        if any(_matches_keyword(inst_low, kw) for kw in keywords):
            return category
    return "public"


def _is_aggregator_host(host: str) -> bool:
    return host in _AGGREGATOR_HOSTS or any(
        host.endswith(suffix) for suffix in _AGGREGATOR_HOST_SUFFIXES
    )


def _extract_valid_public_host(raw_url: str | None, *, inst_low: str) -> str:
    if not raw_url or not raw_url.strip():
        return ""
    try:
        parsed = urlparse(raw_url.strip())
    except ValueError:
        return ""
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return ""

    host = parsed.hostname.strip().lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    if not host or not _VALID_DOMAIN_RE.match(host):
        return ""
    if not any(host.endswith(suffix) for suffix in _PUBLIC_DOMAIN_SUFFIXES):
        return ""

    if _is_aggregator_host(host):
        if host in {"iskur.gov.tr", "esube.iskur.gov.tr"} and (
            _matches_keyword(inst_low, "işkur") or "türkiye iş kurumu" in inst_low
        ):
            return "iskur.gov.tr"
        if host == "kamuilan.sbb.gov.tr" and (
            "strateji ve bütçe" in inst_low or _matches_keyword(inst_low, "sbb")
        ):
            return "sbb.gov.tr"
        return ""

    return host


def resolve_institution_domain_and_logo(
    institution_name: str,
    rows: list[Listing],
) -> tuple[str, str]:
    """Kurum adı ve resmî ilan bağlantılarından doğrulanmış alan adı ve yüksek çözünürlüklü logo URL'si çözümler.

    Yalnızca canlı doğrulanmış yüksek çözünürlüklü SVG/PNG logolar döndürülür; bulanık
    favicon servislerine asla düşülmez (bilinmeyen kurumlar boş logo_url döndürür).
    """
    inst_low = tr_lower(normalize_institution_name(institution_name))
    domain = ""

    for keywords, mapped_domain in _INSTITUTION_KEYWORD_DOMAINS:
        if any(_matches_keyword(inst_low, kw) for kw in keywords):
            domain = mapped_domain
            break

    if not domain:
        for row in rows:
            for candidate_url in (row.official_url, row.apply_url):
                host = _extract_valid_public_host(candidate_url, inst_low=inst_low)
                if host:
                    domain = host
                    break
            if domain:
                break

    if not domain or not _VALID_DOMAIN_RE.match(domain):
        return "", ""

    logo_url = _VERIFIED_HIGH_RES_LOGOS.get(domain, "")
    if not logo_url:
        parts = domain.split(".")
        if len(parts) > 3:
            parent_domain = ".".join(parts[-3:])
            logo_url = _VERIFIED_HIGH_RES_LOGOS.get(parent_domain, "")
    return domain, logo_url


_ABLATIVE_SUFFIX_REPLACEMENTS: tuple[tuple[str, str, str], ...] = (
    ("rektörlüğünden", "Rektörlüğü", "REKTÖRLÜĞÜ"),
    ("müdürlüğünden", "Müdürlüğü", "MÜDÜRLÜĞÜ"),
    ("başkanlığından", "Başkanlığı", "BAŞKANLIĞI"),
    ("bakanlığından", "Bakanlığı", "BAKANLIĞI"),
    ("komutanlığından", "Komutanlığı", "KOMUTANLIĞI"),
    ("dekanlığından", "Dekanlığı", "DEKANLIĞI"),
    ("valiliğinden", "Valiliği", "VALİLİĞİ"),
    ("kaymakamlığından", "Kaymakamlığı", "KAYMAKAMLIĞI"),
    ("belediyesinden", "Belediyesi", "BELEDİYESİ"),
    ("kurumundan", "Kurumu", "KURUMU"),
    ("enstitüsünden", "Enstitüsü", "ENSTİTÜSÜ"),
)


def normalize_institution_name(raw: str | None) -> str:
    cleaned = " ".join((raw or "").split()).strip().rstrip(":-–—").strip()
    if not cleaned:
        return _FALLBACK_INSTITUTION_NAME
    low = tr_lower(cleaned)
    for ablative_low, title_repl, upper_repl in _ABLATIVE_SUFFIX_REPLACEMENTS:
        if low.endswith(ablative_low) and len(cleaned) > len(ablative_low):
            tail = cleaned[-len(ablative_low) :]
            prefix = cleaned[: -len(ablative_low)]
            repl = upper_repl if tail.isupper() else title_repl
            return f"{prefix}{repl}"
    return cleaned


def _parse_quota_number(text: str | None) -> int | None:
    if not text:
        return None
    m = _QUOTA_INT_RE.search(text)
    if not m:
        return None
    try:
        val = int(m.group(1))
        return val if val > 0 else None
    except ValueError:
        return None


def _extract_dict_str(item: dict[str, Any], keys: tuple[str, ...]) -> str:
    for key in keys:
        val = item.get(key)
        if val is not None:
            s = " ".join(str(val).split()).strip()
            if s:
                return s
    return ""


def _resolve_row_provinces(row: Listing) -> list[str]:
    provs = [p.strip() for p in row.provinces if p and p.strip()]
    if provs:
        return provs
    loc_raw = " ".join((row.locations or "").split()).strip()
    if loc_raw:
        low = tr_lower(loc_raw)
        if low in _PROVINCE_LOWER_MAP:
            return [_PROVINCE_LOWER_MAP[low]]
        if "türkiye geneli" in low or "turkiye geneli" in low or "81 il" in low:
            return [TURKIYE_GENELI_LABEL]
        return [loc_raw]
    return [TURKIYE_GENELI_LABEL]


def _extract_positions_for_listing(
    row: Listing,
    *,
    now_utc: datetime,
    is_bookmarked: bool,
) -> list[InstitutionPositionItem]:
    """Bir ilanın alt pozisyonlarını (positions_json -> position_summary -> title) ayrıştırır."""
    row_provinces = _resolve_row_provinces(row)
    days_remaining = _compute_days_remaining(row, now_utc=now_utc)
    raw_positions = row.positions

    extracted: list[InstitutionPositionItem] = []
    if raw_positions:
        for pos in raw_positions:
            if not isinstance(pos, dict):
                continue
            pos_title = _extract_dict_str(
                pos,
                ("title", "position", "unvan", "kadro", "name", "pozisyon"),
            )
            if not pos_title:
                continue
            pos_quota = _extract_dict_str(pos, ("count", "quota", "adet", "sayi", "kontenjan"))
            pos_kpss = _extract_dict_str(pos, ("kpss_type", "kpss", "puan_turu")) or row.kpss_type
            pos_min_score = _extract_dict_str(pos, ("min_score", "taban_puan")) or row.min_score
            pos_loc = _extract_dict_str(pos, ("location", "city", "province", "il"))
            if pos_loc:
                loc_low = tr_lower(pos_loc)
                canonical = _PROVINCE_LOWER_MAP.get(loc_low)
                pos_provinces = [canonical] if canonical else [pos_loc]
            else:
                pos_provinces = row_provinces

            extracted.append(
                InstitutionPositionItem(
                    listing_id=row.id,
                    position_title=pos_title,
                    listing_title=row.title,
                    quota=pos_quota or row.total_count,
                    kpss_type=pos_kpss,
                    kpss_codes=list(row.kpss_codes),
                    min_score=pos_min_score,
                    min_score_numeric=row.min_score_numeric,
                    provinces=pos_provinces,
                    locations=pos_loc or row.locations,
                    has_special_conditions=bool(row.has_special_conditions),
                    status=row.status,
                    end_date=row.end_date,
                    days_remaining=days_remaining,
                    verified=bool(row.verified),
                    official_url=row.official_url,
                    is_bookmarked=is_bookmarked,
                )
            )

    if extracted:
        return extracted

    summary = " ".join((row.position_summary or "").split()).strip()
    if summary:
        parts = [p.strip() for p in _POSITION_SPLIT_RE.split(summary) if p and p.strip()]
        if parts:
            for part in parts:
                extracted.append(
                    InstitutionPositionItem(
                        listing_id=row.id,
                        position_title=part,
                        listing_title=row.title,
                        quota=row.total_count if len(parts) == 1 else "",
                        kpss_type=row.kpss_type,
                        kpss_codes=list(row.kpss_codes),
                        min_score=row.min_score,
                        min_score_numeric=row.min_score_numeric,
                        provinces=row_provinces,
                        locations=row.locations,
                        has_special_conditions=bool(row.has_special_conditions),
                        status=row.status,
                        end_date=row.end_date,
                        days_remaining=days_remaining,
                        verified=bool(row.verified),
                        official_url=row.official_url,
                        is_bookmarked=is_bookmarked,
                    )
                )
            return extracted

    return [
        InstitutionPositionItem(
            listing_id=row.id,
            position_title=row.title or "Kamu Personeli Alımı",
            listing_title=row.title,
            quota=row.total_count,
            kpss_type=row.kpss_type,
            kpss_codes=list(row.kpss_codes),
            min_score=row.min_score,
            min_score_numeric=row.min_score_numeric,
            provinces=row_provinces,
            locations=row.locations,
            has_special_conditions=bool(row.has_special_conditions),
            status=row.status,
            end_date=row.end_date,
            days_remaining=days_remaining,
            verified=bool(row.verified),
            official_url=row.official_url,
            is_bookmarked=is_bookmarked,
        )
    ]


def _sort_provinces(provinces: set[str]) -> list[str]:
    ordered = sorted(
        provinces,
        key=lambda p: (0 if p == TURKIYE_GENELI_LABEL else 1, tr_lower(p)),
    )
    return ordered


def _build_institution_summary(
    institution_name: str,
    rows: list[Listing],
    positions: list[InstitutionPositionItem],
    *,
    now_utc: datetime,
    fallback_domain_rows: list[Listing] | None = None,
) -> InstitutionSummaryResponse:
    province_set: set[str] = set()
    kpss_set: set[str] = set()
    min_scores: list[float] = []
    end_dates: list[datetime] = []
    remaining_list: list[int] = []
    quota_total = 0
    has_special = False
    verified_all = bool(rows)

    for row in rows:
        for prov in _resolve_row_provinces(row):
            province_set.add(prov)
        for code in row.kpss_codes:
            if code and code.strip():
                kpss_set.add(code.strip().upper())
        if not row.kpss_codes and row.kpss_required == "no":
            kpss_set.add("NONE")
        if row.min_score_numeric is not None:
            min_scores.append(float(row.min_score_numeric))
        if row.end_date is not None:
            end_dates.append(row.end_date)
        dr = _compute_days_remaining(row, now_utc=now_utc)
        if dr is not None:
            remaining_list.append(dr)
        if row.has_special_conditions or row.eligibility == ATTENTION:
            has_special = True
        if not row.verified:
            verified_all = False
        q_num = _parse_quota_number(row.total_count)
        if q_num is not None:
            quota_total += q_num

    provinces_sorted = _sort_provinces(province_set)
    is_nationwide = TURKIYE_GENELI_LABEL in province_set

    sample_positions: list[str] = []
    seen_pos: set[str] = set()
    for p in positions:
        key = tr_lower(p.position_title)
        if key not in seen_pos:
            seen_pos.add(key)
            sample_positions.append(p.position_title)
        if len(sample_positions) >= 3:
            break

    earliest_end = min(end_dates, key=lambda dt: _as_utc(dt).timestamp()) if end_dates else None
    earliest_days = min(remaining_list) if remaining_list else None
    kpss_order = {"P94": 0, "NONE": 1, "P93": 2, "P3": 3}
    kpss_sorted = sorted(kpss_set, key=lambda c: (kpss_order.get(c, 99), c))
    official_domain, logo_url = resolve_institution_domain_and_logo(
        institution_name,
        rows if rows else (fallback_domain_rows or []),
    )
    institution_category = resolve_institution_category(institution_name)

    return InstitutionSummaryResponse(
        institution=institution_name,
        listing_count=len(rows),
        position_count=len(positions),
        total_quota_summary=f"{quota_total} kişi" if quota_total > 0 else "",
        provinces=provinces_sorted,
        province_count=len(provinces_sorted),
        is_nationwide=is_nationwide,
        kpss_codes=kpss_sorted,
        min_score_numeric=min(min_scores) if min_scores else None,
        earliest_end_date=earliest_end,
        days_remaining=earliest_days,
        has_special_conditions=has_special,
        sample_positions=sample_positions,
        verified_all=verified_all,
        official_domain=official_domain,
        logo_url=logo_url,
        institution_category=institution_category,
    )


def _build_province_items(
    rows: list[Listing],
    positions: list[InstitutionPositionItem],
) -> list[InstitutionProvinceItem]:
    listing_ids_by_prov: dict[str, set[int]] = defaultdict(set)
    position_count_by_prov: dict[str, int] = defaultdict(int)

    for row in rows:
        for prov in _resolve_row_provinces(row):
            listing_ids_by_prov[prov].add(row.id)

    for pos in positions:
        pos_provs = pos.provinces or [TURKIYE_GENELI_LABEL]
        for prov in set(pos_provs):
            listing_ids_by_prov[prov].add(pos.listing_id)
            position_count_by_prov[prov] += 1

    ordered = _sort_provinces(set(listing_ids_by_prov.keys()))
    return [
        InstitutionProvinceItem(
            province=prov,
            listing_count=len(listing_ids_by_prov[prov]),
            position_count=position_count_by_prov[prov],
            is_nationwide=(prov == TURKIYE_GENELI_LABEL),
        )
        for prov in ordered
    ]


class InstitutionService:
    """Kurum gruplama ve kurum detay (pozisyonlar & iller) API servisi."""

    def __init__(self, db: Session) -> None:
        self._repo = ListingRepository(db)
        self._bookmarks = BookmarkRepository(db)

    def _filter_rows(
        self,
        *,
        rows: list[Listing],
        now_utc: datetime,
        tab: str,
        city: str | None,
        include_nationwide: bool,
        kpss_type: str | None,
        max_min_score: float | None,
        include_special: bool,
        q: str | None,
    ) -> list[Listing]:
        city_low: str | None = None
        city_canonical: str | None = None
        if city and city.strip():
            city_low = tr_lower(city.strip())
            city_canonical = _PROVINCE_LOWER_MAP.get(city_low)

        kpss_code = kpss_type.strip().upper() if kpss_type and kpss_type.strip() else None
        q_low = tr_lower(q.strip()) if q and q.strip() else None

        filtered: list[Listing] = []
        for row in rows:
            if not _matches_tab(row, tab, now_utc=now_utc):
                continue

            if city_low is not None:
                provs = row.provinces
                provs_low = {tr_lower(p) for p in provs}
                is_nw = TURKIYE_GENELI_LABEL in provs or tr_lower(TURKIYE_GENELI_LABEL) in provs_low
                matched_city = (
                    (city_canonical is not None and city_canonical in provs)
                    or city_low in provs_low
                    or city_low in tr_lower(row.locations or "")
                )
                if not matched_city and not (include_nationwide and is_nw):
                    continue

            if kpss_code is not None:
                codes = row.kpss_codes
                if kpss_code == "NONE":
                    if "NONE" not in codes and row.kpss_required != "no":
                        continue
                elif kpss_code not in codes:
                    continue

            if max_min_score is not None:
                if row.min_score_numeric is not None and row.min_score_numeric > max_min_score:
                    continue

            if not include_special:
                if row.has_special_conditions or row.eligibility == ATTENTION:
                    continue

            if q_low is not None:
                pos_titles = " ".join(
                    tr_lower(_extract_dict_str(p, ("title", "position", "unvan", "kadro", "name", "pozisyon")))
                    for p in row.positions
                    if isinstance(p, dict)
                )
                haystack = " ".join(
                    [
                        tr_lower(row.institution or ""),
                        tr_lower(row.title or ""),
                        tr_lower(row.position_summary or ""),
                        pos_titles,
                        tr_lower(row.locations or ""),
                        " ".join(tr_lower(p) for p in row.provinces),
                    ]
                )
                if q_low not in haystack:
                    continue

            filtered.append(row)

        return filtered

    def list_institutions(
        self,
        *,
        tab: str = "active",
        city: str | None = None,
        include_nationwide: bool = True,
        kpss_type: str | None = None,
        max_min_score: float | None = None,
        include_special: bool = True,
        include_uncertain: bool = False,
        q: str | None = None,
        sort: str = "deadline_asc",
        page: int = 1,
        limit: int = 20,
    ) -> InstitutionListResponse:
        now_utc = datetime.now(timezone.utc)
        rows = self._repo.list_master_candidates(include_uncertain=include_uncertain)
        filtered = self._filter_rows(
            rows=rows,
            now_utc=now_utc,
            tab=tab,
            city=city,
            include_nationwide=include_nationwide,
            kpss_type=kpss_type,
            max_min_score=max_min_score,
            include_special=include_special,
            q=q,
        )

        grouped: dict[str, list[Listing]] = defaultdict(list)
        display_names: dict[str, str] = {}
        for row in filtered:
            norm = normalize_institution_name(row.institution)
            key = tr_lower(norm)
            grouped[key].append(row)
            if key not in display_names:
                display_names[key] = norm

        summaries: list[InstitutionSummaryResponse] = []
        for key, inst_rows in grouped.items():
            positions: list[InstitutionPositionItem] = []
            for r in inst_rows:
                positions.extend(_extract_positions_for_listing(r, now_utc=now_utc, is_bookmarked=False))
            summaries.append(
                _build_institution_summary(
                    display_names[key],
                    inst_rows,
                    positions,
                    now_utc=now_utc,
                )
            )

        if sort == "listing_count_desc":
            summaries.sort(
                key=lambda s: (-s.listing_count, -s.position_count, tr_lower(s.institution)),
            )
        elif sort == "name_asc":
            summaries.sort(key=lambda s: tr_lower(s.institution))
        else:
            # deadline_asc (varsayılan): en yakın son başvuru üstte, tarihi olmayanlar sonda
            summaries.sort(
                key=lambda s: (
                    0 if s.earliest_end_date is not None else 1,
                    _as_utc(s.earliest_end_date).timestamp() if s.earliest_end_date is not None else float("inf"),
                    -s.listing_count,
                    tr_lower(s.institution),
                )
            )

        total = len(summaries)
        pages = math.ceil(total / limit) if total > 0 else 0
        offset = (page - 1) * limit
        page_items = summaries[offset : offset + limit]

        return InstitutionListResponse(
            items=page_items,
            total=total,
            page=page,
            limit=limit,
            pages=pages,
            has_next=(offset + limit) < total,
            server_time_utc=now_utc,
            disclaimer=INDEPENDENT_APP_DISCLAIMER,
        )

    def get_institution_detail(
        self,
        *,
        name: str,
        tab: str = "active",
        city: str | None = None,
        include_nationwide: bool = True,
        kpss_type: str | None = None,
        max_min_score: float | None = None,
        include_special: bool = True,
        include_uncertain: bool = False,
        user_id: uuid.UUID | None = None,
    ) -> InstitutionDetailResponse:
        now_utc = datetime.now(timezone.utc)
        target_norm = normalize_institution_name(name)
        target_key = tr_lower(target_norm)

        all_candidates = self._repo.list_master_candidates(include_uncertain=include_uncertain)
        inst_all_rows = [r for r in all_candidates if tr_lower(normalize_institution_name(r.institution)) == target_key]
        if not inst_all_rows:
            raise NotFoundError("Kurum bulunamadı.")

        canonical_name = normalize_institution_name(inst_all_rows[0].institution)
        matched_rows = self._filter_rows(
            rows=inst_all_rows,
            now_utc=now_utc,
            tab=tab,
            city=city,
            include_nationwide=include_nationwide,
            kpss_type=kpss_type,
            max_min_score=max_min_score,
            include_special=include_special,
            q=None,
        )

        # Kurum ilanlarını en yakın son başvuruya göre sırala
        matched_rows.sort(
            key=lambda r: (
                0 if r.end_date is not None else 1,
                _as_utc(r.end_date).timestamp() if r.end_date is not None else float("inf"),
                -r.id,
            )
        )

        bookmarked_ids: set[int] = set()
        if user_id is not None and matched_rows:
            bookmarked_ids = self._bookmarks.get_bookmarked_listing_ids(
                user_id,
                [r.id for r in matched_rows],
            )

        positions: list[InstitutionPositionItem] = []
        for row in matched_rows:
            positions.extend(
                _extract_positions_for_listing(
                    row,
                    now_utc=now_utc,
                    is_bookmarked=(row.id in bookmarked_ids),
                )
            )

        provinces = _build_province_items(matched_rows, positions)
        summary = _build_institution_summary(
            canonical_name,
            matched_rows,
            positions,
            now_utc=now_utc,
            fallback_domain_rows=inst_all_rows,
        )
        listing_summaries = [
            serialize_listing_summary(r, now_utc=now_utc, is_bookmarked=(r.id in bookmarked_ids))
            for r in matched_rows
        ]

        return InstitutionDetailResponse(
            summary=summary,
            positions=positions,
            provinces=provinces,
            listings=listing_summaries,
            server_time_utc=now_utc,
            disclaimer=INDEPENDENT_APP_DISCLAIMER,
        )
