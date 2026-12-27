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

# Canlı doğrulanmış (HTTP 200, image/*, SVG veya yüksek çözünürlüklü PNG/WebP) resmî kurum logoları.
# Bulanık 16x16 favicon servisleri ASLA kullanılmaz; listede olmayan kurumlar
# boş logo_url döndürür ve istemcide keskin vektörel kategori rozeti + monogram gösterilir.
_VERIFIED_HIGH_RES_LOGOS: dict[str, str] = {
    "ab.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/2/2e/Logo_of_the_Turkish_Application_to_the_European_Union.svg",
    "adalet.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/d/db/Logo_of_Ministry_of_Justice_%28Turkey%29.svg",
    "adu.edu.tr": "https://upload.wikimedia.org/wikipedia/commons/b/ba/Ayd%C4%B1n_Adnan_Menderes_University_logo.svg",
    "afad.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/e/e5/AFAD_logo.svg",
    "afsu.edu.tr": "https://upload.wikimedia.org/wikipedia/tr/e/e3/Afyonkarahisar_Sa%C4%9Fl%C4%B1k_Bilimleri_%C3%9Cniversitesi_logo.png",
    "agri.edu.tr": "https://upload.wikimedia.org/wikipedia/tr/b/be/A%C4%9Fr%C4%B1%C4%B0brahim%C3%87e%C3%A7en%C3%9Cniversitesi-logo.png",
    "ahievran.edu.tr": "https://upload.wikimedia.org/wikipedia/commons/4/46/K%C4%B1r%C5%9Fehir_Ahi_Evran_University_logo.svg",
    "aile.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/d/de/T.C._Aile_ve_Sosyal_Hizmetler_Bakanl%C4%B1%C4%9F%C4%B1_logo.svg",
    "akmb.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/4/43/AKMB_logo.png",
    "alanya.edu.tr": "https://upload.wikimedia.org/wikipedia/tr/2/2e/Alkulogo.png",
    "amasyaozelidare.gov.tr": "https://www.amasyaozelidare.gov.tr/kurumlar/amasyaozelidare.gov.tr/%C4%B0say/logo/amasya_logo.png",
    "antakya.bel.tr": "https://upload.wikimedia.org/wikipedia/en/1/1e/Antakya_Belediyesi_logo.png",
    "aoc.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/0/0b/Atat%C3%BCrk_Orman_%C3%87iftli%C4%9Fi_logo.svg",
    "artuklu.edu.tr": "https://upload.wikimedia.org/wikipedia/commons/2/20/Mardin_Artuklu_University_logo.svg",
    "asbu.edu.tr": "https://upload.wikimedia.org/wikipedia/tr/b/ba/ASB%C3%9C_logo.png",
    "atauni.edu.tr": "https://upload.wikimedia.org/wikipedia/tr/c/cc/Ataturkuni_logo.png",
    "atk.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/4/48/Adli_T%C4%B1p_Kurumu_logo.png",
    "aybu.edu.tr": "https://upload.wikimedia.org/wikipedia/commons/a/a6/Ankara_Y%C4%B1ld%C4%B1r%C4%B1m_Beyaz%C4%B1t_University_logo.svg",
    "balikesir.edu.tr": "https://upload.wikimedia.org/wikipedia/tr/6/69/Bal%C4%B1kesir_%C3%9Cniversitesi_logo.png",
    "bandirma.edu.tr": "https://www.bandirma.edu.tr/Content/v2/images/logo_banu.png",
    "bartin.bel.tr": "https://upload.wikimedia.org/wikipedia/de/0/03/Bart%C4%B1n_Logo.svg",
    "bilecik.edu.tr": "https://www.bilecik.edu.tr/dosya/1/SiteLogoDosya_92c6_edebali-logo.png",
    "bingol.edu.tr": "https://upload.wikimedia.org/wikipedia/tr/9/9d/Bing%C3%B6l_%C3%9Cniversitesi_Logo.png",
    "catak.bel.tr": "https://catak.bel.tr/wp-content/uploads/2026/08/catak-belediyesi-logo.png",
    "cerkezkoy.bel.tr": "https://upload.wikimedia.org/wikipedia/commons/b/bf/%C3%87erkezk%C3%B6y_Belediyesi_logo.svg",
    "comu.edu.tr": "https://upload.wikimedia.org/wikipedia/de/2/28/%C3%87OM%C3%9C_Logo.svg",
    "csb.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/d/d9/%C3%87evre%2C_%C5%9Eehircilik_ve_%C4%B0klim_De%C4%9Fi%C5%9Fikli%C4%9Fi_Bakanl%C4%B1%C4%9F%C4%B1_logo.png",
    "csgb.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/c/c6/T.C._%C3%87al%C4%B1%C5%9Fma_ve_Sosyal_G%C3%BCvenlik_Bakanl%C4%B1%C4%9F%C4%B1_logo.svg",
    "dhmi.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/9/92/DHM%C4%B0_logo.png",
    "diyanet.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/4/46/Diyanet_%C4%B0%C5%9Fleri_Ba%C5%9Fkanl%C4%B1%C4%9F%C4%B1_yeni_logo.svg",
    "dmo.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/0/0b/Devlet_Malzemel_Ofisi_logo.svg",
    "dsi.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/0/00/Logo_-_T%C3%BCrkisches_Amt_f%C3%BCr_Wasserwirtschaft.svg",
    "ege.edu.tr": "https://upload.wikimedia.org/wikipedia/commons/2/2d/Ege_University_logo.svg",
    "egm.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/a/ac/Logo_of_General_Directorate_of_Security_%28Turkey%29.svg",
    "enerji.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/2/2d/Enerji_tabii_kaynaklar_bakanligi_logo.png",
    "ercis.bel.tr": "https://upload.wikimedia.org/wikipedia/en/7/74/Erci%C5%9F_Belediyesi_logo.png",
    "erciyes.edu.tr": "https://upload.wikimedia.org/wikipedia/commons/e/eb/Erciyes_University_logo.svg",
    "esk.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/8/83/Et_ve_S%C3%BCt_Kurumu_logo.png",
    "etimaden.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/f/fa/Eti_Maden_logo.svg",
    "euas.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/7/76/E%C3%9CA%C5%9E_logo.svg",
    "gib.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/5/50/Gelir_%C4%B0daresi_Ba%C5%9Fkanl%C4%B1%C4%9F%C4%B1_logo.svg",
    "gsb.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/0/04/Gen%C3%A7lik_ve_Spor_Bakanl%C4%B1%C4%9F%C4%B1.svg",
    "gsu.edu.tr": "https://dosya2.gsu.edu.tr/gsu/gsu-logo-1.png",
    "gumushane.edu.tr": "https://upload.wikimedia.org/wikipedia/commons/b/bf/G%C3%BCm%C3%BC%C5%9Fhane_University_logo.svg",
    "hmb.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/5/5d/Hmb_logo.png",
    "hsk.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/4/41/HSK_logo.png",
    "ibb.istanbul": "https://upload.wikimedia.org/wikipedia/commons/d/d3/%C4%B0stanbul_B%C3%BCy%C3%BCk%C5%9Fehir_Belediyesi.svg",
    "icisleri.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/3/34/InteriorMinistryTR.png",
    "inonu.edu.tr": "https://upload.wikimedia.org/wikipedia/commons/a/a9/%C4%B0n%C3%B6n%C3%BC_University_logo.svg",
    "iski.istanbul": "https://upload.wikimedia.org/wikipedia/tr/e/e3/Iski-logo.png",
    "iskur.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/1/19/T%C3%BCrkiye_%C4%B0%C5%9F_Kurumu_logo.svg",
    "iuc.edu.tr": "https://upload.wikimedia.org/wikipedia/commons/7/78/%C4%B0stanbul_%C3%9Cniversitesi-Cerrahpa%C5%9Fa_logo.svg",
    "izmir-dikili.bel.tr": "https://www.izmir-dikili.bel.tr/uploads/dikili-belediyesi-logo-1.png",
    "jandarma.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/6/6e/Jandarma_Genel_Komutanl%C4%B1%C4%9F%C4%B1_logo.png",
    "kadikoy.bel.tr": "https://upload.wikimedia.org/wikipedia/commons/c/c7/Kad%C4%B1k%C3%B6y_Belediyesi_logo.svg",
    "karabuk.edu.tr": "https://upload.wikimedia.org/wikipedia/tr/2/2c/Karab%C3%BCk_%C3%9Cniversitesi_logosu.png",
    "kastamonuozelidare.gov.tr": "https://www.kastamonuozelidare.gov.tr/kurumlar/kastamonuozelidare.gov.tr/logo/kastamonu_ilozelidaresi_logo.png",
    "kdb.gov.tr": "https://kdb.gov.tr/assets/images/kdblogo2.svg",
    "kgk.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/4/41/Kamu_G%C3%B6zetimi_Kurumu_logo.svg",
    "kgm.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/e/ea/KGM_logo.svg",
    "kirklareliilozelidaresi.gov.tr": "https://www.kirklareliilozelidaresi.gov.tr/kurumlar/kirklareliilozelidaresi.gov.tr/Header/kirklareli_ilozelidaresi.png",
    "kocaeli.edu.tr": "https://upload.wikimedia.org/wikipedia/tr/1/1a/Kouyenilogo.png",
    "konya.bel.tr": "https://upload.wikimedia.org/wikipedia/tr/2/2c/Konya_B%C3%BCy%C3%BCk%C5%9Fehir_Belediyesi_logosu.png",
    "ktb.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/9/90/Ministry_of_Culture_and_Tourism_%28Turkey%29_logo.svg",
    "ktu.edu.tr": "https://upload.wikimedia.org/wikipedia/commons/b/b7/Karadeniz_Technical_University_logo.svg",
    "kucukcekmece.bel.tr": "https://upload.wikimedia.org/wikipedia/commons/e/e2/K%C3%BC%C3%A7%C3%BCk%C3%A7ekmece_Belediyesi_logo.svg",
    "mapeg.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/2/25/Mapegbuyuk.png",
    "mcbu.edu.tr": "https://upload.wikimedia.org/wikipedia/tr/f/f3/Celal_bayar_%C3%BCniversitesi_yeni_logosu.png",
    "meb.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/c/cc/Milli_E%C4%9Fitim_Bakanl%C4%B1%C4%9F%C4%B1_Logo.svg",
    "mersin.bel.tr": "https://upload.wikimedia.org/wikipedia/commons/b/b9/Emblem_of_Mersin.svg",
    "mfa.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/c/c6/Republic_of_T%C3%BCrkiye_Ministry_of_Foreign_Affairs_logo.svg",
    "mgk.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/a/a9/Milli_G%C3%BCvenlik_Kurulu_amblem.png",
    "mgu.edu.tr": "https://upload.wikimedia.org/wikipedia/tr/3/33/Ankara_M%C3%BCzik_ve_G%C3%BCzel_Sanatlar_%C3%9Cniversitesi_logosu.png",
    "mku.edu.tr": "https://upload.wikimedia.org/wikipedia/tr/1/17/Hmku_logo.png",
    "mpi.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/b/bc/Mill%C3%AE_Piyango_%C4%B0daresi_logo.svg",
    "msb.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/e/e9/MSB-Logo.png",
    "nevsehir.edu.tr": "https://upload.wikimedia.org/wikipedia/tr/c/c9/Nev%C5%9Fehir_%C3%9Cniversitesi_logo.png",
    "odu.edu.tr": "https://upload.wikimedia.org/wikipedia/commons/9/9d/Ordu_University_logo.svg",
    "ogu.edu.tr": "https://upload.wikimedia.org/wikipedia/tr/6/6d/Esogu_logo.png",
    "oib.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/1/13/Ozellestirmeidaresi_logo.png",
    "osym.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/3/33/%C3%96SYM.svg",
    "palandoken.bel.tr": "https://upload.wikimedia.org/wikipedia/commons/3/33/Paland%C3%B6ken_Belediyesi_logo.svg",
    "pau.edu.tr": "https://upload.wikimedia.org/wikipedia/commons/9/9c/Pamukkale_University_logo.svg",
    "polatli.bel.tr": "https://upload.wikimedia.org/wikipedia/en/f/fc/Polatl%C4%B1_Belediyesi_logo.png",
    "ptt.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/a/a7/Ptt_yenilogo.png",
    "reyhanli.bel.tr": "https://upload.wikimedia.org/wikipedia/en/2/2b/Reyhanl%C4%B1_Belediyesi_logo.png",
    "rtuk.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/7/7d/RT%C3%9CK_logo.svg",
    "saglik.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/thumb/2/2c/Logo_of_Ministry_of_Health_%28Turkey%29.png/250px-Logo_of_Ministry_of_Health_%28Turkey%29.png",
    "sanayi.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/a/ac/Sanayi_ve_Teknoloji_Bakanl%C4%B1%C4%9F%C4%B1_logo.svg",
    "sanliurfa.bel.tr": "https://upload.wikimedia.org/wikipedia/tr/4/4d/%C5%9Eanl%C4%B1urfa_B%C3%BCy%C3%BCk%C5%9Fehir_Belediyesi_logosu.png",
    "sayistay.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/8/8c/Sayistay.png",
    "seben.bel.tr": "https://upload.wikimedia.org/wikipedia/commons/b/b7/Seben_Belediyesi_logo.svg",
    "selcuk.edu.tr": "https://upload.wikimedia.org/wikipedia/tr/f/f5/Sel%C3%A7uk_%C3%9Cniversitesi_logosu.png",
    "sg.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/e/e5/Sahil_G%C3%BCvenlik_Komutanl%C4%B1%C4%9F%C4%B1_Br%C3%B6vesi.png",
    "sgk.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/0/00/T.C._Sosyal_G%C3%BCvenlik_Kurumu_logo.svg",
    "sinopozelidare.gov.tr": "https://www.sinopozelidare.gov.tr/kurumlar/sinopozelidare.gov.tr/isay/sinop_ilozelidare_logo.png",
    "sivas.edu.tr": "https://upload.wikimedia.org/wikipedia/tr/4/4c/Sivas_Bilim_ve_Teknoloji_%C3%9Cniversitesi_logosu.png",
    "tarimorman.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/6/6d/Tar%C4%B1m_ve_Orman_Bakanl%C4%B1%C4%9F%C4%B1_logo.svg",
    "taskesti.bel.tr": "https://www.taskesti.bel.tr/tema/genel/uploads/logo/logo_200_1.png",
    "taskomuru.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/6/6a/TTK_Logo.png",
    "tccb.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/d/d8/Emblem_of_the_President_of_Turkey.png",
    "tcdd.gov.tr": "https://upload.wikimedia.org/wikipedia/en/6/68/Tcdd_logo.png",
    "tcddtasimacilik.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/c/c0/TCDD_Ta%C5%9F%C4%B1mac%C4%B1l%C4%B1k_Logo.png",
    "tcmb.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/5/58/TCMB_logo.svg",
    "teias.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/9/9d/TE%C4%B0A%C5%9E_logo.svg",
    "thssgm.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/5/53/HSSGM_logo.png",
    "ticaret.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/c/c5/Ticaret_Bakanl%C4%B1%C4%9F%C4%B1_logo.svg",
    "tigem.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/4/4a/Tigem.png",
    "tihek.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/1/1f/T%C3%BCrkiye_%C4%B0nsan_Haklar%C4%B1_ve_E%C5%9Fitlik_Kurumu_logo.svg",
    "titck.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/0/09/T%C4%B0TCK_Logo.svg",
    "tkgm.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/a/ac/Logo273x87.png",
    "tmo.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/2/28/TMO_logo.svg",
    "toroslar-bld.gov.tr": "https://www.toroslar-bld.gov.tr/images/logo.png",
    "trakya.edu.tr": "https://upload.wikimedia.org/wikipedia/de/7/7e/Trakya_Universitesi.svg",
    "ttk.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/1/1f/T%C3%BCrk_Tarih_Kurumu_logo.png",
    "tua.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/2/27/Logo_of_Turkish_Space_Agency_%28Turkish%29.svg",
    "tubitak.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/0/05/T%C3%9CB%C4%B0TAK_logo.svg",
    "tuik.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/a/a4/T%C3%9C%C4%B0K_logo.svg",
    "turasas.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/f/f4/T%C3%9CRASA%C5%9E_logo.svg",
    "turhal.bel.tr": "https://upload.wikimedia.org/wikipedia/en/e/e8/Turhal_Belediyesi_logo.png",
    "turkpatent.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/5/55/T%C3%BCrk_Patent_ve_Marka_Kurumu_logo.svg",
    "turkseker.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/e/e1/T%C3%BCrk%C5%9Feker_logo.svg",
    "uab.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/f/f1/T%C3%BCrkiye_Cumhuriyeti_Ula%C5%9Ft%C4%B1rma%2C_Denizcilik_ve_Haberle%C5%9Fme_Bakanl%C4%B1%C4%9F%C4%B1_logo.png",
    "uak.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/a/ae/%C3%9Cniversiteler_Aras%C4%B1_Kurul_Ba%C5%9Fkanl%C4%B1%C4%9F%C4%B1_logosu.png",
    "uludag.edu.tr": "https://upload.wikimedia.org/wikipedia/commons/2/2b/Bursa_Uluda%C4%9F_University_logo.svg",
    "yek.gov.tr": "https://upload.wikimedia.org/wikipedia/tr/9/9c/YEK_logo.png",
    "yenisehir.bel.tr": "https://www.yenisehir.bel.tr/assets/img/logo.webp",
    "yok.gov.tr": "https://upload.wikimedia.org/wikipedia/commons/9/9c/Logo_-_T%C3%BCrkischer_Hochschulrat.svg",
}

# Özgül kurum/genel müdürlük/üniversite eşleşmeleri üst bakanlıklardan ÖNCE gelir.
_INSTITUTION_KEYWORD_DOMAINS: tuple[tuple[tuple[str, ...], str], ...] = (
    # Üniversiteler (en özgül isimler başta; "afyonkarahisar sağlık" sağlık bakanlığından önce!)
    (("afyonkarahisar sağlık", "afsü"), "afsu.edu.tr"),
    (("ankara müzik ve güzel sanatlar", "mgsü"), "mgu.edu.tr"),
    (("ankara sosyal bilimler", "asbü"), "asbu.edu.tr"),
    (("ankara yıldırım beyazıt", "aybü"), "aybu.edu.tr"),
    (("atatürk üniversitesi",), "atauni.edu.tr"),
    (("aydın adnan menderes", "adnan menderes"), "adu.edu.tr"),
    (("ağrı ibrahim çeçen", "ibrahim çeçen"), "agri.edu.tr"),
    (("balıkesir üniversitesi", "baün"), "balikesir.edu.tr"),
    (("bandırma onyedi eylül", "banü"), "bandirma.edu.tr"),
    (("bursa uludağ", "uludağ üniversitesi"), "uludag.edu.tr"),
    (("bilecik şeyh edebali", "şeyh edebali"), "bilecik.edu.tr"),
    (("bingöl üniversitesi",), "bingol.edu.tr"),
    (("çanakkale onsekiz mart", "çomü"), "comu.edu.tr"),
    (("ege üniversitesi",), "ege.edu.tr"),
    (("erciyes üniversitesi",), "erciyes.edu.tr"),
    (("eskişehir osmangazi", "esogü"), "ogu.edu.tr"),
    (("galatasaray üniversitesi", "gsü"), "gsu.edu.tr"),
    (("gümüşhane üniversitesi",), "gumushane.edu.tr"),
    (("hatay mustafa kemal", "mustafa kemal üniversitesi"), "mku.edu.tr"),
    (("inönü üniversitesi",), "inonu.edu.tr"),
    (("cerrahpaşa",), "iuc.edu.tr"),
    (("karabük üniversitesi",), "karabuk.edu.tr"),
    (("karadeniz teknik", "ktü"), "ktu.edu.tr"),
    (("kırşehir ahi evran", "ahi evran"), "ahievran.edu.tr"),
    (("kocaeli üniversitesi",), "kocaeli.edu.tr"),
    (("manisa celal bayar", "celal bayar"), "mcbu.edu.tr"),
    (("mardin artuklu",), "artuklu.edu.tr"),
    (("nevşehir hacı bektaş", "hacı bektaş veli"), "nevsehir.edu.tr"),
    (("ordu üniversitesi",), "odu.edu.tr"),
    (("pamukkale üniversitesi",), "pau.edu.tr"),
    (("selçuk üniversitesi",), "selcuk.edu.tr"),
    (("sivas bilim ve teknoloji",), "sivas.edu.tr"),
    (("trakya üniversitesi",), "trakya.edu.tr"),
    (("alanya alaaddin keykubat",), "alanya.edu.tr"),
    # Yükseköğretim ve Bilim Kurulları
    (("üniversitelerarası kurul", "üak"), "uak.gov.tr"),
    (("yök", "yükseköğretim kurulu"), "yok.gov.tr"),
    (("ösym", "ölçme, seçme ve yerleştirme"), "osym.gov.tr"),
    (("tübitak",), "tubitak.gov.tr"),
    (("türkiye uzay ajansı", "tua"), "tua.gov.tr"),
    # Bölge Kalkınma İdareleri (her biri ayrı domain!)
    (("doğu anadolu projesi", "dap bölge"), "dap.gov.tr"),
    (("doğu karadeniz projesi", "dokap"), "dokap.gov.tr"),
    (("konya ovası projesi", "kop bölge"), "kop.gov.tr"),
    # Sağlık Kurumları (bağlı kurumlar Sağlık Bakanlığından ÖNCE gelir!)
    (("türkiye ilaç ve tıbbi cihaz", "titck", "tıbbi cihaz kurumu"), "titck.gov.tr"),
    (("türkiye hudut ve sahiller sağlık", "hudut ve sahiller"), "thssgm.gov.tr"),
    (("sağlık bakanlığı", "halk sağlığı"), "saglik.gov.tr"),
    # Belediyeler ve Su İdareleri (spesifik ilçe/su idareleri büyükşehirden ÖNCE!)
    (("istanbul su ve kanalizasyon", "iski"), "iski.istanbul"),
    (("istanbul büyükşehir", "ibb"), "ibb.istanbul"),
    (("mersin yenişehir",), "yenisehir.bel.tr"),
    (("mersin büyükşehir",), "mersin.bel.tr"),
    (("konya büyükşehir",), "konya.bel.tr"),
    (("şanlıurfa büyükşehir",), "sanliurfa.bel.tr"),
    (("küçükçekmece belediye",), "kucukcekmece.bel.tr"),
    (("kadıköy belediye",), "kadikoy.bel.tr"),
    (("antakya belediye",), "antakya.bel.tr"),
    (("bartın belediye",), "bartin.bel.tr"),
    (("dikili (izmir) belediye", "dikili belediye"), "izmir-dikili.bel.tr"),
    (("erciş belediye",), "ercis.bel.tr"),
    (("palandöken belediye",), "palandoken.bel.tr"),
    (("polatlı belediye",), "polatli.bel.tr"),
    (("reyhanlı belediye",), "reyhanli.bel.tr"),
    (("seben belediye",), "seben.bel.tr"),
    (("taşkesti belediye",), "taskesti.bel.tr"),
    (("toroslar belediye",), "toroslar-bld.gov.tr"),
    (("turhal belediye",), "turhal.bel.tr"),
    (("çatak belediye",), "catak.bel.tr"),
    (("çerkezköy belediye",), "cerkezkoy.bel.tr"),
    # İl Özel İdareleri
    (("amasya il özel idaresi",), "amasyaozelidare.gov.tr"),
    (("bilecik il özel idaresi",), "bilecikozelidare.gov.tr"),
    (("kastamonu il özel idaresi",), "kastamonuozelidare.gov.tr"),
    (("kırklareli il özel idaresi",), "kirklareliilozelidaresi.gov.tr"),
    (("sinop il özel idaresi",), "sinopozelidare.gov.tr"),
    # Ulaştırma ve Demiryolları (bağlı kuruluşlar Ulaştırma Bakanlığından ÖNCE!)
    (("devlet hava meydanları", "dhmi"), "dhmi.gov.tr"),
    (("tcdd taşımacılık", "devlet demiryolları taşımacılık"), "tcddtasimacilik.gov.tr"),
    (("türkiye raylı sistem araçları", "türasaş"), "turasas.gov.tr"),
    (("karayolları",), "kgm.gov.tr"),
    (("tcdd", "devlet demiryolları"), "tcdd.gov.tr"),
    (("ptt", "posta ve telgraf"), "ptt.gov.tr"),
    (("kıyı emniyeti",), "kiyiemniyeti.gov.tr"),
    (("türksat",), "turksat.com.tr"),
    (("ulaştırma ve altyapı",), "uab.gov.tr"),
    # Gelir, Hazine, Maliye, Denetim ve İstatistik Kurumları
    (("gelir idaresi",), "gib.gov.tr"),
    (("devlet malzeme ofisi", "dmo"), "dmo.gov.tr"),
    (("özelleştirme idaresi", "öib"), "oib.gov.tr"),
    (("kamu gözetimi", "kgk"), "kgk.gov.tr"),
    (("milli piyango idaresi", "millî piyango", "mpi"), "mpi.gov.tr"),
    (("tüik", "türkiye istatistik"), "tuik.gov.tr"),
    (("bddk", "bankacılık düzenleme"), "bddk.gov.tr"),
    (("spk", "sermaye piyasası"), "spk.gov.tr"),
    (("merkez bankası", "tcmb"), "tcmb.gov.tr"),
    (("rekabet kurumu", "rekabet"), "rekabet.gov.tr"),
    (("sayıştay",), "sayistay.gov.tr"),
    (("hazine ve maliye",), "hmb.gov.tr"),
    # Enerji, Maden, Su ve KİT'ler (TTK: Türk Tarih vs Türkiye Taşkömürü ayrık!)
    (("türk tarih kurumu",), "ttk.gov.tr"),
    (("türkiye taşkömürü", "taşkömürü kurumu"), "taskomuru.gov.tr"),
    (("maden ve petrol işleri", "mapeg"), "mapeg.gov.tr"),
    (("eti maden",), "etimaden.gov.tr"),
    (("türkiye elektrik dağıtım", "tedaş"), "tedas.gov.tr"),
    (("türkiye elektrik iletim", "teiaş", "teias"), "teias.gov.tr"),
    (("elektrik üretim", "eüaş", "euas"), "euas.gov.tr"),
    (("botaş", "botas"), "botas.gov.tr"),
    (("tpao", "türkiye petrolleri"), "tpao.gov.tr"),
    (("devlet su işleri", "dsi"), "dsi.gov.tr"),
    (("enerji ve tabii",), "enerji.gov.tr"),
    # Tarım, Orman, Gıda ve Şeker
    (("atatürk orman çiftliği", "aoç"), "aoc.gov.tr"),
    (("et ve süt kurumu", "esk"), "esk.gov.tr"),
    (("tarım işletmeleri", "tigem"), "tigem.gov.tr"),
    (("toprak mahsulleri", "tmo"), "tmo.gov.tr"),
    (("türkiye şeker fabrikaları", "türkşeker"), "turkseker.gov.tr"),
    (("çaykur", "caykur"), "caykur.gov.tr"),
    (("tarım ve orman", "doğa koruma", "orman genel"), "tarimorman.gov.tr"),
    # Adalet, İnsan Hakları ve Yüksek Yargı
    (("hakimler ve savcılar", "hsk"), "hsk.gov.tr"),
    (("adli tıp",), "atk.gov.tr"),
    (("türkiye insan hakları ve eşitlik", "tihek"), "tihek.gov.tr"),
    (("danıştay",), "danistay.gov.tr"),
    (("yargıtay",), "yargitay.gov.tr"),
    (("adalet bakanlığı",), "adalet.gov.tr"),
    # İçişleri, Afet ve Güvenlik
    (("milli güvenlik kurulu", "millî güvenlik kurulu", "mgk"), "mgk.gov.tr"),
    (("emniyet genel", "polis"), "egm.gov.tr"),
    (("jandarma",), "jandarma.gov.tr"),
    (("sahil güvenlik",), "sg.gov.tr"),
    (("afad", "afet ve acil durum"), "afad.gov.tr"),
    (("içişleri",), "icisleri.gov.tr"),
    # Millî Savunma ve Savunma Sanayii
    (("mke", "makine ve kimya"), "mke.gov.tr"),
    (("milli savunma", "millî savunma"), "msb.gov.tr"),
    # Kültür, Sanat, Tarih, Patent ve Medya
    (("atatürk kültür merkezi", "akmb"), "akmb.gov.tr"),
    (("türkiye yazma eserler", "yazma eserler"), "yek.gov.tr"),
    (("türk patent", "türkpatent"), "turkpatent.gov.tr"),
    (("radyo ve televizyon üst kurulu", "rtük"), "rtuk.gov.tr"),
    (("trt", "türkiye radyo"), "trt.net.tr"),
    (("kültür ve turizm",), "ktb.gov.tr"),
    # Eğitim
    (("milli eğitim", "millî eğitim"), "meb.gov.tr"),
    # Çevre, Kentsel Dönüşüm, Tapu ve Meteoroloji
    (("kentsel dönüşüm başkanlığı",), "kdb.gov.tr"),
    (("tapu ve kadastro", "tkgm"), "tkgm.gov.tr"),
    (("meteoroloji",), "mgm.gov.tr"),
    (("çevre, şehircilik", "çevre şehircilik", "çevre ve şehircilik"), "csb.gov.tr"),
    # Çalışma, Sosyal Güvenlik ve Aile (Bakanlık eşleşmesi SGK'dan önce gelmeli)
    (("çalışma ve sosyal",), "csgb.gov.tr"),
    (("sgk", "sosyal güvenlik"), "sgk.gov.tr"),
    (("işkur", "türkiye iş kurumu"), "iskur.gov.tr"),
    (("aile ve sosyal",), "aile.gov.tr"),
    # Dışişleri, Avrupa Birliği, Ticaret, Sanayi, Gençlik, Diyanet, Cumhurbaşkanlığı
    (("avrupa birliği",), "ab.gov.tr"),
    (("helal akreditasyon",), "hak.gov.tr"),
    (("ticaret bakanlığı",), "ticaret.gov.tr"),
    (("sanayi ve teknoloji",), "sanayi.gov.tr"),
    (("gençlik ve spor",), "gsb.gov.tr"),
    (("dışişleri",), "mfa.gov.tr"),
    (("diyanet",), "diyanet.gov.tr"),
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
        (
            "üniversite",
            "rektörlük",
            "rektörlüğü",
            "yüksek teknoloji enstitü",
            "yükseköğretim",
            "yök",
            "üniversitelerarası kurul",
        ),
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
            "insan hakları ve eşitlik",
        ),
    ),
    (
        "health",
        (
            "sağlık bakanlığı",
            "halk sağlığı",
            "hastane",
            "sağlık müdürlüğü",
            "kızılay",
            "türkiye ilaç ve tıbbi cihaz",
            "hudut ve sahiller sağlık",
        ),
    ),
    (
        "security",
        (
            "emniyet",
            "polis",
            "jandarma",
            "sahil güvenlik",
            "milli savunma",
            "millî savunma",
            "makine ve kimya",
            "mke",
            "afad",
            "afet ve acil durum",
            "içişleri",
            "göç idaresi",
            "milli güvenlik kurulu",
            "millî güvenlik kurulu",
        ),
    ),
    (
        "energy_water",
        (
            "devlet su işleri",
            "dsi",
            "eti maden",
            "maden ve petrol",
            "enerji ve tabii",
            "botaş",
            "botas",
            "tpao",
            "türkiye petrolleri",
            "teiaş",
            "teias",
            "tedaş",
            "elektrik dağıtım",
            "elektrik iletim",
            "elektrik üretim",
            "eüaş",
            "euas",
            "taşkömürü",
            "maden tetkik",
            "su ve kanalizasyon",
            "iski",
        ),
    ),
    (
        "agriculture",
        (
            "tarım ve orman",
            "doğa koruma",
            "orman genel",
            "atatürk orman çiftliği",
            "toprak mahsulleri",
            "tmo",
            "çaykur",
            "caykur",
            "tarım işletmeleri",
            "et ve süt",
            "şeker fabrikaları",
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
            "devlet malzeme ofisi",
            "kamu gözetimi",
            "özelleştirme idaresi",
            "milli piyango",
            "millî piyango",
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
            "raylı sistem",
            "ptt",
            "dhmi",
            "devlet hava meydanları",
            "kıyı emniyeti",
            "çevre",
            "kentsel dönüşüm",
            "tapu ve kadastro",
            "meteoroloji",
            "gençlik ve spor",
            "aile ve sosyal",
            "kültür ve turizm",
            "sanayi ve teknoloji",
            "tübitak",
            "uzay ajansı",
            "milli eğitim",
            "millî eğitim",
            "ösym",
            "dışişleri",
            "trt",
            "radyo ve televizyon",
            "türk patent",
            "türk tarih",
            "yazma eserler",
            "atatürk kültür merkezi",
            "bölge kalkınma idaresi",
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


_CANONICAL_EXACT_NAMES: dict[str, str] = {
    "hakimler": "Hakimler ve Savcılar Kurulu Başkanlığı",
    "mersin": "Mersin Büyükşehir Belediyesi",
    "dikili (izmir) belediye başkanlığı doğu anadolu": "DİKİLİ (İZMİR) BELEDİYE BAŞKANLIĞI",
    "projesi bölge kalkınma idaresi başkanlığı": "DOĞU ANADOLU PROJESİ BÖLGE KALKINMA İDARESİ BAŞKANLIĞI",
    "t.c.devlet demiryolları işletmesi genel müdürlüğü": "T.C. DEVLET DEMİRYOLLARI İŞLETMESİ GENEL MÜDÜRLÜĞÜ",
    "devlet demiryolları taşımacılık a.ş genel müdürlüğü": "TCDD TAŞIMACILIK A.Ş. GENEL MÜDÜRLÜĞÜ",
    "devlet demiryolları taşımacılık a.ş. genel müdürlüğü": "TCDD TAŞIMACILIK A.Ş. GENEL MÜDÜRLÜĞÜ",
}

_TR_UPPER_MAP = str.maketrans({"i": "İ", "ı": "I", "ğ": "Ğ", "ü": "Ü", "ş": "Ş", "ö": "Ö", "ç": "Ç"})


def _tr_upper(text: str) -> str:
    return text.translate(_TR_UPPER_MAP).upper()


_MONOGRAM_RULES: tuple[tuple[tuple[str, ...], str], ...] = (
    # Üniversiteler
    (("afyonkarahisar sağlık", "afsü"), "AFSÜ"),
    (("ankara müzik ve güzel sanatlar", "mgsü"), "MGSÜ"),
    (("ankara sosyal bilimler", "asbü"), "ASBÜ"),
    (("ankara yıldırım beyazıt", "aybü"), "AYBÜ"),
    (("atatürk üniversitesi",), "ATÜ"),
    (("aydın adnan menderes", "adnan menderes"), "ADÜ"),
    (("ağrı ibrahim çeçen", "ibrahim çeçen"), "AİÇÜ"),
    (("balıkesir üniversitesi", "baün"), "BAÜN"),
    (("bandırma onyedi eylül", "banü"), "BANÜ"),
    (("bursa uludağ", "uludağ üniversitesi"), "BUÜ"),
    (("bilecik şeyh edebali", "şeyh edebali"), "BŞEÜ"),
    (("bingöl üniversitesi",), "BÜ"),
    (("çanakkale onsekiz mart", "çomü"), "ÇOMÜ"),
    (("ege üniversitesi",), "EGE"),
    (("erciyes üniversitesi",), "ERÜ"),
    (("eskişehir osmangazi", "esogü"), "ESOGÜ"),
    (("galatasaray üniversitesi", "gsü"), "GSÜ"),
    (("gümüşhane üniversitesi",), "GÜ"),
    (("hatay mustafa kemal", "mustafa kemal üniversitesi"), "MKÜ"),
    (("inönü üniversitesi",), "İNÜ"),
    (("cerrahpaşa",), "İÜC"),
    (("karabük üniversitesi",), "KBÜ"),
    (("karadeniz teknik", "ktü"), "KTÜ"),
    (("kırşehir ahi evran", "ahi evran"), "KAEÜ"),
    (("kocaeli üniversitesi",), "KOÜ"),
    (("manisa celal bayar", "celal bayar"), "MCBÜ"),
    (("mardin artuklu",), "MAÜ"),
    (("nevşehir hacı bektaş", "hacı bektaş veli"), "NEVÜ"),
    (("ordu üniversitesi",), "ODÜ"),
    (("pamukkale üniversitesi",), "PAÜ"),
    (("selçuk üniversitesi",), "SÜ"),
    (("sivas bilim ve teknoloji",), "SBTÜ"),
    (("trakya üniversitesi",), "TÜ"),
    (("alanya alaaddin keykubat",), "ALKÜ"),
    # Belediyeler ve Su İdareleri
    (("istanbul su ve kanalizasyon", "iski"), "İSKİ"),
    (("istanbul büyükşehir", "ibb"), "İBB"),
    (("konya büyükşehir",), "KBB"),
    (("şanlıurfa büyükşehir",), "ŞBB"),
    (("mersin yenişehir",), "MYB"),
    (("mersin büyükşehir",), "MBB"),
    # Bölge Kalkınma İdareleri
    (("doğu anadolu projesi",), "DAP"),
    (("doğu karadeniz projesi",), "DOKAP"),
    (("konya ovası projesi",), "KOP"),
    # Kamu Kurumları & KİT'ler (2-5 karakter keskin kısaltmalar)
    (("devlet hava meydanları", "dhmi"), "DHMİ"),
    (("devlet malzeme ofisi", "dmo"), "DMO"),
    (("devlet su işleri", "dsi"), "DSİ"),
    (("tcdd taşımacılık", "devlet demiryolları taşımacılık"), "TCDD"),
    (("türkiye raylı sistem", "türasaş"), "TÜR"),
    (("tcdd", "devlet demiryolları"), "TCDD"),
    (("elektrik üretim", "eüaş", "euas"), "EÜAŞ"),
    (("türkiye elektrik dağıtım", "tedaş"), "TEDAŞ"),
    (("türkiye elektrik iletim", "teiaş", "teias"), "TEİAŞ"),
    (("et ve süt kurumu", "esk"), "ESK"),
    (("eti maden",), "ETİ"),
    (("kamu gözetimi", "kgk"), "KGK"),
    (("maden ve petrol işleri", "mapeg"), "MAPEG"),
    (("milli güvenlik kurulu", "millî güvenlik kurulu", "mgk"), "MGK"),
    (("milli piyango idaresi", "millî piyango", "mpi"), "MPİ"),
    (("radyo ve televizyon üst kurulu", "rtük"), "RTÜK"),
    (("tapu ve kadastro", "tkgm"), "TKGM"),
    (("tarım işletmeleri", "tigem"), "TİGEM"),
    (("toprak mahsulleri", "tmo"), "TMO"),
    (("türk patent", "türkpatent"), "TPMK"),
    (("türk tarih kurumu",), "TTK"),
    (("türkiye taşkömürü", "taşkömürü kurumu"), "TTK"),
    (("türkiye uzay ajansı", "tua"), "TUA"),
    (("türkiye ilaç ve tıbbi cihaz", "titck"), "TİTCK"),
    (("türkiye insan hakları ve eşitlik", "tihek"), "TİHEK"),
    (("türkiye istatistik", "tüik"), "TÜİK"),
    (("türkiye iş kurumu", "işkur"), "İŞKUR"),
    (("türkiye yazma eserler", "yazma eserler"), "TYE"),
    (("türkiye hudut ve sahiller sağlık", "hudut ve sahiller"), "THSS"),
    (("türkiye şeker fabrikaları", "türkşeker"), "TŞF"),
    (("yükseköğretim kurulu", "yök"), "YÖK"),
    (("özelleştirme idaresi", "öib"), "ÖİB"),
    (("üniversitelerarası kurul", "üak"), "ÜAK"),
    (("atatürk kültür merkezi", "akmb"), "AKM"),
    (("atatürk orman çiftliği", "aoç"), "AOÇ"),
    (("kentsel dönüşüm başkanlığı",), "KDB"),
    (("sosyal güvenlik kurumu", "sgk"), "SGK"),
    (("karayolları",), "KGM"),
    (("posta ve telgraf", "ptt"), "PTT"),
    (("afet ve acil durum", "afad"), "AFAD"),
    (("merkez bankası", "tcmb"), "TCMB"),
    (("hakimler ve savcılar", "hsk"), "HSK"),
    (("adli tıp",), "ATK"),
    (("emniyet genel", "polis"), "EGM"),
    (("jandarma",), "JGK"),
    (("sahil güvenlik",), "SG"),
    (("milli savunma", "millî savunma"), "MSB"),
    (("milli eğitim", "millî eğitim"), "MEB"),
    (("ölçme, seçme ve yerleştirme", "ösym"), "ÖSYM"),
    (("tübitak",), "TBTK"),
    (("diyanet",), "DİB"),
    (("türkiye radyo", "trt"), "TRT"),
    (("gelir idaresi",), "GİB"),
    (("hazine ve maliye",), "HMB"),
    (("avrupa birliği",), "ABB"),
    (("sayıştay",), "SAY"),
    (("çevre, şehircilik", "çevre şehircilik", "çevre ve şehircilik"), "ÇŞİDB"),
    (("kültür ve turizm",), "KTB"),
    (("ulaştırma ve altyapı",), "UAB"),
    (("tarım ve orman",), "TOB"),
    (("ticaret bakanlığı",), "TB"),
    (("dışişleri bakanlığı",), "DB"),
    (("içişleri bakanlığı",), "İB"),
    (("adalet bakanlığı",), "AB"),
    (("sağlık bakanlığı",), "SB"),
)

_MONOGRAM_STOPWORDS = frozenset(
    {
        "T.C.",
        "TC",
        "VE",
        "İLE",
        "BAŞKANLIĞI",
        "GENEL",
        "MÜDÜRLÜĞÜ",
        "REKTÖRLÜĞÜ",
        "BELEDİYE",
        "BELEDİYESİ",
        "İL",
        "ÖZEL",
        "İDARESİ",
        "KURUMU",
        "ANONİM",
        "ŞİRKETİ",
        "A.Ş.",
        "A.Ş",
        "DAİRESİ",
        "SEKRETERLİĞİ",
    }
)


def resolve_institution_monogram(institution_name: str) -> str:
    """Kurum adı için keskin 2-5 karakterlik Türkçe kısaltma / monogram döndürür (asla boş olmaz)."""
    normalized = normalize_institution_name(institution_name)
    inst_low = tr_lower(normalized)

    for keywords, code in _MONOGRAM_RULES:
        if any(_matches_keyword(inst_low, kw) for kw in keywords):
            return code

    # Parantez içi il notlarını (ör. "(İZMİR)") kaldır ve Türkçe büyük harfe çevir
    stripped = re.sub(r"\([^)]*\)", " ", normalized)
    raw_tokens = re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşü.]+", stripped)
    tokens = [
        _tr_upper(tok).strip(".")
        for tok in raw_tokens
        if _tr_upper(tok) not in _MONOGRAM_STOPWORDS
        and _tr_upper(tok).strip(".") not in _MONOGRAM_STOPWORDS
        and len(_tr_upper(tok).strip(".")) >= 2
    ]

    if not tokens:
        fallback = re.sub(r"[^A-Za-zÇĞİÖŞÜçğıöşü]", "", _tr_upper(normalized))
        return (fallback[:4] if len(fallback) >= 2 else "KP")

    if len(tokens) == 1:
        word = tokens[0]
        return word[:4] if len(word) >= 4 else word.ljust(2, word[-1])

    initials = "".join(tok[0] for tok in tokens[:5])
    return initials if len(initials) >= 2 else tokens[0][:3]


def normalize_institution_name(raw: str | None) -> str:
    cleaned = " ".join((raw or "").split()).strip().rstrip(":-–—").strip()
    if not cleaned:
        return _FALLBACK_INSTITUTION_NAME

    low = tr_lower(cleaned)
    if low in _CANONICAL_EXACT_NAMES:
        return _CANONICAL_EXACT_NAMES[low]

    cleaned = cleaned.replace("T.C.DEVLET", "T.C. DEVLET")
    cleaned = re.sub(r"A\.Ş(?!\.)(?=\s|$)", "A.Ş.", cleaned)
    low = tr_lower(cleaned)
    if low in _CANONICAL_EXACT_NAMES:
        return _CANONICAL_EXACT_NAMES[low]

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
