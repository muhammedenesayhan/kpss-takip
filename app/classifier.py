"""KPSS Ortaöğretim (P94) & Lise Mezunu Kamu İlanları Filtreleme, Alan Çıkarımı
ve Doğrulama Motoru.

Kurallar:
- P3 (Lisans), P93 (Ön Lisans) veya A Grubu (P1-P48) zorunlu kadroları ASLA P94/uygun göstermez.
- Karma ilanlarda (aynı ilanda hem Lisans/Ön Lisans hem Lise kadrosu varsa) yalnızca Lise
  mezunlarının başvurabildiği alt kadroları ayıklar, ilanı kaçırmaz.
- KPSS taban puanı sınırı yoktur (50, 55, 60, 65, 70, 75, 80, 85+ veya taban puansız hepsi dahil).
- KPSS şartı aranmayan lise mezunu kamu personeli / sürekli-geçici işçi alımları dahildir.
- Özel şartlı (meslek lisesi bölümü, ehliyet, ÖGG kartı, boy-kilo, ikamet, cinsiyet, sertifika,
  engelli/eski hükümlü kontenjanı vb.) lise ilanlarını gizlemez; ATTENTION olarak işaretler ve
  hangi özel şartların gerektiğini açıkça listeler.
- İlanda bulunmayan hiçbir bilgiyi tahmin etmez; 'İlanda belirtilmemiş' yazar.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime

from .config import get_settings
from .models import (
    ATTENTION,
    ELIGIBLE,
    INELIGIBLE,
    NOT_JOB,
    ST_ACTIVE,
    ST_CANCELLED,
    ST_EXPIRED,
    ST_UNKNOWN,
    ST_UPCOMING,
    UNCERTAIN,
)
from .schemas import RawListing, RawPosition
from .utils import (
    BELIRTILMEMIS,
    clean_whitespace,
    extract_application_dates,
    extract_provinces,
    tr_lower,
)

# ---------------------------------------------------------------------------
# Anahtar kelime ve kalıp tanımları (tamamı tr_lower uygulanmış metin üzerinde)
# ---------------------------------------------------------------------------

# İhale / mal-hizmet alımı / satış / akademik olmayan dışlama kalıpları
_TENDER_RE = re.compile(
    r"(?:4734\s*sayılı|2886\s*sayılı|açık\s*ihale\s*usulü|pazarlık\s*usulü|"
    r"mal\s*alımı\s*ihale|hizmet\s*alımı\s*ihale|yapım\s*işi\s*ihale|ekap\s*üzerinden|"
    r"taşınmaz\s*satış|kiralama\s*ihalesi|doğrudan\s*temin\s*ilan|"
    r"ihale\s*kayıt\s*numarası|geçici\s*teminat)"
)

# Kurum içi / sonuç duyurusu dışlama kalıpları (yeni dış başvuru ilanı olmayanlar)
_INTERNAL_ONLY_RE = re.compile(
    r"(?:görevde\s*yükselme|unvan\s*değişikliği|ünvan\s*değişikliği|"
    r"kurum\s*içi\s*nakil|naklen\s*atama\s*duyuru|becayiş|yurt\s*dışına\s*gönderilecek\s*.*\s*personel)"
)

_RESULT_ONLY_TITLE_RE = re.compile(
    r"(?:sınav\s*sonuç\w*|mülakat\s*sonuç\w*|yerleştirme\s*sonuç\w*|başvuru\s*sonuç\w*|"
    r"değerlendirme\s*sonuç\w*|kura\s*sonuç\w*|yedek\s*sonuç\w*|yedek\s*aday\w*|"
    r"kazanan\w*\s*liste\w*|asil\s*ve\s*yedek|evrak\s*teslim|belge\s*teslim|"
    r"göreve\s*başla\w*|atama\s*sonuç\w*|sözlü\s*sınav\s*tarih\w*\s*ve\s*yer\w*|"
    r"kesin\s*olmayan\s*başvuru\s*sonuç|\d+\.\s*yedek)"
)

_CANCELLATION_RE = re.compile(
    r"(?:\biptal\s*ilanı\b|\biptal\s*duyurusu\b|ilan\w*\s*iptal\s*edilmiştir|"
    r"alım\w*\s*iptal\s*edilmiştir|yürürlükten\s*kaldırılmıştır)"
)

_ACADEMIC_ONLY_RE = re.compile(
    r"(?:2547\s*sayılı\s*yükseköğretim|öğretim\s*üyesi\s*alım|öğretim\s*elemanı\s*alım|"
    r"profesör\s*,\s*doçent|doktor\s*öğretim\s*üyesi|araştırma\s*görevlisi\s*ve\s*öğretim\s*görevlisi|"
    r"öğretim\s*üyeliğine\s*yükseltilme)"
)

_JOB_SIGNAL_RE = re.compile(
    r"(?:personel\s*alım|işçi\s*alım|memur\s*alım|sözleşmeli\s*personel|sürekli\s*işçi|"
    r"geçici\s*işçi|mevsimlik\s*işçi|destek\s*personeli|büro\s*personeli|koruma\s*ve\s*güvenlik|"
    r"güvenlik\s*görevlisi|hizmetli|şoför|teknisyen|itfaiye\s*eri|zabıta\s*memuru|"
    r"zabıta\s*alım|itfaiye\s*alım|mübaşir|zabıt\s*katibi|infaz\s*ve\s*koruma|"
    r"çarşı\s*ve\s*mahalle\s*bekçi|uzman\s*erbaş|sözleşmeli\s*er|devlet\s*memuru\s*temini|"
    r"istihdam\s*edilmek\s*üzere|giriş\s*sınav\w*\s*duyuru|tercih\s*kılavuzu|açık\s*iş\s*ilan)"
)

# Lise / Ortaöğretim pozitif eğitim kalıpları
_HS_POSITIVE_RE = re.compile(
    r"(?:ortaöğretim|orta\s*öğretim|"
    r"(?<![a-zçğıöşü])lise(?:\s*ve\s*dengi|\s*mezun\w*|\s*düzey\w*|\s*seviye\w*|\s*diploma\w*|\s*bölüm\w*|\s*alan\w*)?(?![a-zçğıöşü])|"
    r"anadolu\s*lisesi|meslek\s*lisesi|mesleki\s*ve\s*teknik\s*anadolu\s*lisesi|"
    r"endüstri\s*meslek\s*lisesi|ticaret\s*meslek\s*lisesi|ticaret\s*lisesi|"
    r"imam\s*hatip\s*lisesi|sağlık\s*meslek\s*lisesi|teknik\s*lise|genel\s*lise|"
    r"kız\s*meslek\s*lisesi|çok\s*programlı\s*anadolu\s*lisesi|"
    r"en\s*az\s*lise|en\s*az\s*ortaöğretim)"
)

# "Lise öğreniminde hazırlık sınıfı okuyanlar" / "yurt dışındaki lise veya üniversite denklik" gibi yan cümleleri temizle
_HS_FALSE_CONTEXT_RE = re.compile(
    r"(?:(?:ortaöğretimde|lisede)\s*(?:normal\s*öğrenim\s*süresinden\s*fazla\s*)?hazırlık\s*sınıfı|"
    r"ortaöğrenim\w*\s*yurt\s*dışında|yurt\s*dışındaki\s*lise\s*ve(?:ya)?\s*üniversite)"
)

# Tekil bir kadroda yükseköğretim ibaresi de geçiyorsa, lisenin gerçekten mezuniyet şartı olduğunu doğrulayan kalıp
_HS_EXPLICIT_GRAD_RE = re.compile(
    r"(?:ortaöğretim\s*kurumlarının[^\n.;]{0,120}?mezun|"
    r"lise\s*ve\s*dengi\s*okul\w*\s*mezun|"
    r"meslek\w*\s*lise\w*[^\n.;]{0,100}?mezun|"
    r"en\s*az\s*(?:lise|ortaöğretim)\s*mezun|"
    r"\bkpss\s*p[\-\s]?94\b)"
)

# Yükseköğretim (ön lisans / lisans / lisansüstü) kalıpları
_HIGHER_ED_RE = re.compile(
    r"(?:lisans\s*mezun\w*|lisans\s*program\w*|fakülte\w*\s*mezun|fakültelerinin|"
    r"dört\s*yıllık\s*yükseköğretim|4\s*yıllık\s*yükseköğretim|en\s*az\s*lisans|"
    r"en\s*az\s*dört\s*yıllık|ön\s*lisans|önlisans|meslek\s*yüksekokul\w*|"
    r"yüksek\s*lisans|doktora\s*derece|hukuk\s*fakültesi|mühendislik\s*fakültesi|"
    r"iktisadi\s*ve\s*idari\s*bilimler\s*fakültesi|siyasal\s*bilgiler\s*fakültesi|"
    r"uzman\s*yardımcılığı\s*giriş\s*sınavı|müfettiş\s*yardımcılığı\s*giriş\s*sınavı)"
)

# İlköğretim (en fazla ilköğretim vs en az ilköğretim)
_PRIMARY_ONLY_MAX_RE = re.compile(
    r"en\s*fazla\s*öğrenim\s*seviyesi\s*[:\-]?\s*(?:ilkokul|ilköğretim|okur\s*yazar)"
)
_PRIMARY_AT_LEAST_RE = re.compile(
    r"(?:en\s*az\s*ilkokul|en\s*az\s*ilköğretim|ilköğretim\s*veya\s*ortaöğretim|"
    r"ilkokul\s*/\s*ortaokul\s*/\s*lise|en\s*fazla\s*öğrenim\s*seviyesi\s*[:\-]?\s*ortaöğretim)"
)

# KPSS puan türleri
_P94_RE = re.compile(r"\b(?:kpss\s*)?p[\-\s]?94\b")
_P93_RE = re.compile(r"\b(?:kpss\s*)?p[\-\s]?93\b")
_P3_RE = re.compile(r"\b(?:kpss\s*)?p[\-\s]?3\b")
_PA_GROUP_RE = re.compile(r"\b(?:kpss\s*)?p[\-\s]?(?:[124-9]|[1-4]\d|121)\b")
_KPSS_WORD_RE = re.compile(r"\bkpss\b")

_NO_KPSS_RE = re.compile(
    r"(?:kpss\s*şartı\s*aranma\w*|kpss\s*puan\w*\s*aranma\w*|kpss\s*şartı\s*yok\w*|"
    r"kpss['’]?\s*siz|kpss\s*puanı\s*esas\s*alınmaksızın|"
    r"yazılı\s*ve\s*sözlü\s*sınav\s*yapılmaksızın\s*noter\s*kurası|"
    r"noter\s*huzurunda\s*(?:çekilecek\s*)?kura\s*ile)"
)

# Kadro adları sözlüğü (özet çıkarma için)
TRACKED_ROLES: list[tuple[str, re.Pattern[str]]] = [
    ("Memur", re.compile(r"\b(?:düz\s*memur|veri\s*hazırlama\s*ve\s*kontrol\s*işletmeni|vhki|memur)\b")),
    ("Büro Personeli", re.compile(r"\bbüro\s*(?:personel\w*|görevli\w*|işçi\w*)\b")),
    ("Destek Personeli", re.compile(r"\bdestek\s*personel\w*\b")),
    ("Hizmetli / Temizlik", re.compile(r"\b(?:hizmetli|temizlik\s*görevli\w*|temizlik\s*personel\w*|kaloriferci|aşçı|bahçıvan)\b")),
    ("Koruma ve Güvenlik Görevlisi", re.compile(r"\b(?:koruma\s*ve\s*güvenlik\s*görevli\w*|özel\s*güvenlik\s*görevli\w*|güvenlik\s*görevli\w*)\b")),
    ("Şoför", re.compile(r"\bşoför\w*\b")),
    ("Teknisyen", re.compile(r"\bteknisyen\w*\b")),
    ("Sağlık Personeli (Lise)", re.compile(r"\b(?:hemşire\s*yardımcısı|ebe\s*yardımcısı|sağlık\s*bakım\s*teknisyeni|acil\s*tıp\s*teknisyeni|att|sağlık\s*teknisyeni)\b")),
    ("İtfaiye Eri", re.compile(r"\bitfaiye\s*er\w*\b")),
    ("Zabıta Memuru", re.compile(r"\bzabıta\s*memur\w*\b")),
    ("Zabıt Katibi / Mübaşir / İKM", re.compile(r"\b(?:zabıt\s*katib\w*|mübaşir\w*|infaz\s*ve\s*koruma\s*memur\w*)\b")),
    ("Bekçi", re.compile(r"\b(?:çarşı\s*ve\s*mahalle\s*bekçi\w*)\b")),
    ("Uzman Erbaş / Sözleşmeli Er", re.compile(r"\b(?:uzman\s*erbaş\w*|sözleşmeli\s*er\b|uzman\s*onbaşı)\b")),
    ("Sürekli İşçi", re.compile(r"\b(?:sürekli\s*işçi\w*|daimi\s*işçi\w*)\b")),
    ("Geçici İşçi", re.compile(r"\b(?:geçici\s*işçi\w*|mevsimlik\s*işçi\w*)\b")),
    ("İşçi", re.compile(r"\b(?:beden\s*işçi\w*|işçi)\b")),
    ("Sözleşmeli Personel", re.compile(r"\b(?:4/b\s*sözleşmeli|sözleşmeli\s*personel)\b")),
]

# Özel şart yakalayıcıları -> (etiket, regex, dikkat_gerektirir_mi)
_VOCATIONAL_BRANCH_RE = re.compile(
    r"(?:ortaöğretim\s*kurumlarının|meslek\w*\s*lise\w*|anadolu\s*lise\w*|liselerin)\s*"
    r"([a-zçğıöşü0-9,\-\s/()]{4,140}?)\s*(?:alanı|alanından|bölümü|bölümünden|bölümlerinden|dalı|dalından)\s*mezun"
)
_ANY_HS_AREA_RE = re.compile(
    r"(?:ortaöğretim\s*kurumlarının\s*herhangi\s*bir\s*alanından|"
    r"herhangi\s*bir\s*ortaöğretim\s*kurumundan|"
    r"lise\s*ve\s*dengi\s*okul\s*mezunu\s*olmak)"
)


@dataclass
class ClassificationResult:
    eligibility: str
    reasons: list[str] = field(default_factory=list)
    position_summary: str = BELIRTILMEMIS
    positions_data: list[dict] = field(default_factory=list)
    total_count: str = BELIRTILMEMIS
    locations: str = BELIRTILMEMIS
    education_req: str = BELIRTILMEMIS
    kpss_type: str = BELIRTILMEMIS
    min_score: str = BELIRTILMEMIS
    kpss_required: str = "unknown"  # "yes" | "no" | "unknown"
    age_req: str = BELIRTILMEMIS
    special_conditions: str = BELIRTILMEMIS
    application_method: str = BELIRTILMEMIS
    start_date: datetime | None = None
    end_date: datetime | None = None
    status: str = ST_UNKNOWN


def _clean_text_has_hs(low: str) -> bool:
    scrubbed = _HS_FALSE_CONTEXT_RE.sub(" ", low)
    return bool(_HS_POSITIVE_RE.search(scrubbed))


def _extract_min_score(low: str, prefer_p94: bool = True) -> str:
    """Metinden KPSS taban puanını çıkarır; tahmin yapmaz."""
    if re.search(r"(?:taban\s*puan\s*şartı\s*aranma\w*|puan\s*barajı\s*aranma\w*)", low):
        return "Taban puan şartı yok"

    patterns = []
    if prefer_p94:
        patterns.append(
            re.compile(
                r"p[\-\s]?94\s*puan\s*türünden[^\n.;]{0,70}?(?:en\s*az\s*)?([4-9]\d(?:[.,]\d+)?)\s*(?:\([^)]+\)\s*)?(?:ve\s*üzeri\s*)?puan"
            )
        )
        patterns.append(
            re.compile(
                r"(?:ortaöğretim|p[\-\s]?94)[^\n.;]{0,90}?(?:en\s*az\s*)([4-9]\d(?:[.,]\d+)?)\s*(?:\([^)]+\)\s*)?(?:ve\s*üzeri\s*)?puan"
            )
        )
    patterns.extend([
        re.compile(r"kpss[^\n.;]{0,90}?(?:en\s*az|asgari)\s*([4-9]\d(?:[.,]\d+)?)\s*(?:\([^)]+\)\s*)?(?:ve\s*üzeri\s*)?puan"),
        re.compile(r"(?:en\s*az|asgari)\s*([4-9]\d(?:[.,]\d+)?)\s*(?:\([^)]+\)\s*)?(?:ve\s*üzeri\s*)?kpss\s*puan"),
        re.compile(r"\b([5-9]\d)\s*(?:\([^)]+\)\s*)?ve\s*(?:üzeri|üstü)\s*puan\s*almış\s*olmak"),
        re.compile(r"taban\s*puan\w*\s*[:\-]?\s*([4-9]\d(?:[.,]\d+)?)\b"),
    ])
    scores: list[str] = []
    for pat in patterns:
        for m in pat.finditer(low):
            val = m.group(1).replace(",", ".")
            if val not in scores:
                scores.append(val)
        if scores and prefer_p94 and pat in patterns[:2]:
            break
    if not scores:
        # Yazıyla puan (yetmiş (70), altmış (60), elli (50))
        wm = re.search(r"en\s*az\s*(?:elli|altmış|yetmiş|seksen)\s*\(\s*([5-9]\d)\s*\)\s*puan", low)
        if wm:
            return wm.group(1)
        if _P94_RE.search(low) and "puan sıralaması" in low:
            return "Taban puan belirtilmemiş (puan sıralaması)"
        return BELIRTILMEMIS
    return " / ".join(scores[:3])


def _extract_age_req(text: str) -> str:
    if not text:
        return BELIRTILMEMIS
    low = tr_lower(text)
    patterns = [
        r"(\d{2}\s*yaş\w*\s*(?:ile|\-)\s*\d{2}\s*yaş[^\n.;]{0,60})",
        r"(\d{2}\s*\([^)]+\)\s*yaşını\s*doldurmamış\s*olmak)",
        r"(\d{2}\s*yaşını\s*(?:doldurmamış|bitirmemiş|aşmamış|tamamlamamış)\s*olmak)",
        r"(18\s*yaşını\s*(?:doldurmuş|tamamlamış)[^\n.;]{0,80}?yaşını\s*(?:doldurmamış|bitirmemiş)\s*olmak)",
        r"(yaş\s*şartı\s*[:\-]\s*[^\n.;]{3,70})",
    ]
    found: list[str] = []
    for pat in patterns:
        for m in re.finditer(pat, low):
            seg = clean_whitespace(m.group(1))
            if seg and seg not in found:
                found.append(seg)
    if not found:
        return BELIRTILMEMIS
    return "; ".join(found[:2])


def _extract_special_conditions(text: str) -> tuple[list[str], bool]:
    """Özel başvuru koşullarını ve bunların kısıtlayıcı (ATTENTION) olup olmadığını döndürür."""
    if not text:
        return [], False
    low = tr_lower(text)
    conds: list[str] = []
    restrictive = False

    # 1) Meslek lisesi / belirli lise alanı şartı
    if not _ANY_HS_AREA_RE.search(low):
        branches: list[str] = []
        for m in _VOCATIONAL_BRANCH_RE.finditer(low):
            b = clean_whitespace(m.group(1))
            if b and "herhangi bir" not in b and len(b) <= 130 and b not in branches:
                branches.append(b)
        if branches:
            conds.append(f"Lise bölüm/alan şartı: {'; '.join(branches[:3])}")
            restrictive = True
        elif re.search(r"(?:meslek\s*lisesi|mesleki\s*ve\s*teknik\s*anadolu\s*lisesi|imam\s*hatip\s*lisesi|sağlık\s*meslek\s*lisesi)", low):
            conds.append("Meslek / alan lisesi mezuniyet şartı")
            restrictive = True

    # 2) Ehliyet / SRC / Psikoteknik
    lic_matches = re.findall(
        r"\b(?:en\s*az\s*)?([abcde12]{1,3}(?:\s*veya\s*[abcde12]{1,3})?)\s*sınıfı\s*sürücü\s*belgesi",
        low,
    )
    if lic_matches:
        classes = ", ".join(dict.fromkeys(x.upper() for x in lic_matches))
        conds.append(f"Sürücü belgesi şartı ({classes} sınıfı)")
        restrictive = True
    elif "sürücü belgesi" in low or "ehliyet" in low:
        conds.append("Sürücü belgesi (ehliyet) şartı")
        restrictive = True

    if re.search(r"\bsrc[\-\s]?[1-5]?\b", low):
        conds.append("SRC belgesi şartı")
        restrictive = True
    if "psikoteknik" in low:
        conds.append("Psikoteknik belgesi şartı")
        restrictive = True

    # 3) Özel güvenlik kimlik kartı
    if re.search(r"(?:5188\s*sayılı|özel\s*güvenlik\s*(?:görevlisi\s*)?kimlik\s*kartı)", low):
        kind = "silahlı" if "silahlı" in low and "silahsız" not in low else (
            "silahsız" if "silahsız" in low and "silahlı" not in low else "silahlı/silahsız"
        )
        conds.append(f"Özel güvenlik görevlisi kimlik kartı ({kind})")
        restrictive = True

    # 4) Sertifika / ustalık / deneyim / uygulama-klavye
    if re.search(r"(?:meb\s*onaylı\s*[^\n.;]{0,50}?sertifika|ustalık\s*belgesi|kalfalık\s*belgesi|hijyen\s*belgesi|mesleki\s*yeterlilik\s*belgesi)", low):
        conds.append("Sertifika / ustalık / mesleki yeterlilik belgesi şartı")
        restrictive = True
    if re.search(r"(?:sgk\s*hizmet\s*dökümü|en\s*az\s*\d+\s*(?:yıl|gün)\s*(?:deneyim|tecrübe|çalışmış\s*olmak))", low):
        conds.append("İş deneyimi (SGK belgelemeli) şartı")
        restrictive = True
    if re.search(r"(?:uygulama\w*\s*klavye|dakikada\s*(?:en\s*az\s*)?90\s*kelime)", low):
        conds.append("Uygulamalı klavye sınavı şartı")

    # 5) Boy / kilo
    if re.search(r"(?:boy\s*ve\s*kilo|1[567]\d\s*cm['’]?\s*den\s*kısa\s*olmamak|beden\s*kitle\s*endeksi)", low):
        conds.append("Boy ve kilo ölçümü şartı")
        restrictive = True

    # 6) Cinsiyet kısıtı
    has_male = bool(re.search(r"(?:yalnızca\s*erkek|erkek\s*aday\w*\s*başvur|cinsiyeti\s*erkek\s*olmak)", low))
    has_female = bool(re.search(r"(?:yalnızca\s*kadın|kadın\s*aday\w*\s*başvur|cinsiyeti\s*kadın\s*olmak)", low))
    if has_male and not has_female:
        conds.append("Cinsiyet şartı: Erkek aday")
        restrictive = True
    elif has_female and not has_male:
        conds.append("Cinsiyet şartı: Kadın aday")
        restrictive = True

    # 7) Askerlik şartı (yalnızca "fiilen yapmış olmak" katı şartsa dikkat)
    if re.search(r"askerlik\s*hizmetini\s*fiilen\s*yapmış\s*olmak", low):
        conds.append("Askerlik hizmetini fiilen yapmış olma şartı")
        restrictive = True
    elif "askerlikle ilişiği bulunmamak" in low or "askerlik durumu itibarıyla" in low:
        conds.append("Askerlikle ilişiği bulunmamak (yapmış/tecilli/muaf)")

    # 8) İkamet şartı
    if re.search(r"(?:ikamet\s*ediyor\s*olmak|ikametgah\w*\s*bulunmak|adrese\s*dayalı\s*nüfus\s*kayıt\s*sisteminde)", low):
        conds.append("Belirtilen il/ilçede ikamet etme şartı")
        restrictive = True

    # 9) Engelli / Eski hükümlü özel kontenjanı
    if re.search(r"(?:ekpss|engelli\s*işçi\s*alım|en\s*az\s*%\s*40\s*engelli)", low):
        conds.append("Engelli personel/işçi özel kontenjanı")
        restrictive = True
    if re.search(r"(?:eski\s*hükümlü|terörle\s*mücadelede\s*malul\s*sayılmayacak)", low):
        conds.append("Eski hükümlü / TMY özel kontenjanı")
        restrictive = True

    # 10) Vardiyalı çalışma / sağlık raporu (bilgilendirici, engelleyici değil)
    if "vardiyalı" in low:
        conds.append("Vardiyalı çalışma düzenine engel durumu bulunmamak")

    return conds, restrictive


def _extract_application_method(text: str, apply_url: str, source: str) -> str:
    low = tr_lower(text or "")
    au = (apply_url or "").lower()
    if "kariyerkapisi" in au or "kariyer kapısı" in low or "turkiye.gov.tr" in au:
        return "e-Devlet / Kariyer Kapısı üzerinden çevrim içi başvuru"
    if source == "iskur" or "esube.iskur.gov.tr" in au or "esube.iskur.gov.tr" in low or "alo 170" in low:
        return "İŞKUR e-Şube (esube.iskur.gov.tr), İŞKUR İl Müdürlükleri veya ALO 170"
    if "ais.osym.gov.tr" in low or "ais.osym.gov.tr" in au:
        return "ÖSYM Aday İşlemleri Sistemi (ais.osym.gov.tr)"
    if "vatandas.jandarma.gov.tr" in low or "personeltemin.msb.gov.tr" in low:
        return "Kurum personel temin sistemi (e-Devlet girişli çevrim içi başvuru)"
    if re.search(r"şahsen\s*veya\s*posta", low):
        return "Şahsen veya posta yoluyla başvuru"
    if "şahsen başvuru" in low or "şahsen müracaat" in low:
        return "İlgili kuruma şahsen başvuru"
    if "çevrim içi" in low or "online başvuru" in low or "elektronik ortamda" in low:
        return "Elektronik ortamda (çevrim içi) başvuru"
    return BELIRTILMEMIS


def _extract_education_summary(text: str) -> str:
    low = tr_lower(text)
    if _ANY_HS_AREA_RE.search(low):
        return "Ortaöğretim (lise ve dengi) kurumlarının herhangi bir alanından mezun olmak"
    branches = []
    for m in _VOCATIONAL_BRANCH_RE.finditer(low):
        b = clean_whitespace(m.group(1))
        if b and len(b) <= 120 and b not in branches:
            branches.append(b)
    if branches:
        return f"Ortaöğretim / Meslek Lisesi ({'; '.join(branches[:3])} alanı/bölümü)"
    for label, pat in [
        ("Mesleki ve Teknik Anadolu Lisesi / Meslek Lisesi mezunu", r"mesleki\s*ve\s*teknik\s*anadolu\s*lisesi|meslek\s*lisesi"),
        ("İmam Hatip Lisesi mezunu", r"imam\s*hatip\s*lisesi"),
        ("Sağlık Meslek Lisesi mezunu", r"sağlık\s*meslek\s*lisesi"),
        ("En az lise / ortaöğretim mezunu", r"en\s*az\s*(?:lise|ortaöğretim)"),
        ("İlköğretim / Ortaöğretim (Lise ve dengi) mezunu", r"ilköğretim\s*veya\s*ortaöğretim|en\s*az\s*ilköğretim.*en\s*fazla.*ortaöğretim"),
        ("Lise / Ortaöğretim mezunu", r"ortaöğretim|(?<![a-zçğıöşü])lise(?![a-zçğıöşü])"),
    ]:
        if re.search(pat, low):
            return label
    return BELIRTILMEMIS


def _extract_role_names(text: str) -> list[str]:
    low = tr_lower(text)
    roles: list[str] = []
    for label, pat in TRACKED_ROLES:
        if pat.search(low) and label not in roles:
            roles.append(label)
    return roles


def _extract_headcount(text: str, hint: str = "") -> str:
    if hint and hint.strip() and hint.strip() != "0":
        return hint.strip()
    low = tr_lower(text)
    patterns = [
        r"toplam\s*(\d{1,5})\s*(?:\([^)]+\)\s*)?(?:adet\s*)?(?:sözleşmeli\s*|sürekli\s*|geçici\s*)?(?:personel|işçi|memur|kadro)",
        r"\b(\d{1,5})\s*(?:\([^)]+\)\s*)?(?:adet\s*)?(?:sözleşmeli\s*personel|sürekli\s*işçi|geçici\s*işçi|memur|destek\s*personeli|hizmetli|şoför|güvenlik\s*görevlisi|zabıt\s*katibi|itfaiye\s*eri|zabıta\s*memuru)\s*alım",
        r"açık\s*iş\s*sayısı\s*[:\-]?\s*(\d{1,5})\b",
    ]
    for pat in patterns:
        m = re.search(pat, low)
        if m:
            return m.group(1)
    return BELIRTILMEMIS


def _evaluate_single_position(pos: RawPosition, parent_text_low: str) -> tuple[bool, dict]:
    """Tek bir alt kadronun (ör. Kariyer Kapısı altIlan) lise/ortaöğretim için uygun olup olmadığını değerlendirir."""
    combined = f"{pos.title}\n{pos.education}\n{pos.kpss_type}\n{pos.text}"
    low = tr_lower(combined)

    has_hs = _clean_text_has_hs(low)
    has_p94 = bool(_P94_RE.search(low))
    has_p3 = bool(_P3_RE.search(low))
    has_p93 = bool(_P93_RE.search(low))
    has_pa = bool(_PA_GROUP_RE.search(low))
    has_higher = bool(_HIGHER_ED_RE.search(low))
    primary_max = bool(_PRIMARY_ONLY_MAX_RE.search(low))
    primary_plus_hs = bool(_PRIMARY_AT_LEAST_RE.search(low)) and not primary_max

    if primary_max:
        return False, {"reason": "En fazla ilköğretim düzeyi (lise başvuramaz)"}

    # Tekil kadroda yükseköğretim (fakülte / lisans / ön lisans) şartı varsa ve açık lise mezuniyeti / P94 yoksa yan cümledeki 'lise' kelimesine aldanma
    if has_higher and not (has_p94 or _HS_EXPLICIT_GRAD_RE.search(low)):
        return False, {"reason": "Yükseköğretim (ön lisans / lisans) mezuniyet şartı"}

    # Açıkça P3 / P93 / A grubu veya yükseköğretim isteyip lise/P94 seçeneği sunmayan alt kadro
    if (has_p3 or has_p93 or has_pa or has_higher) and not (has_hs or has_p94):
        return False, {"reason": "Ön lisans / lisans veya P3/P93 şartı"}

    # Alt kadroda ne lise ne P94 ne de ilköğretim+lise varsa: üst metne bak, ama üst metinde de sadece yükseköğretim varsa ele
    if not (has_hs or has_p94 or primary_plus_hs):
        if _HIGHER_ED_RE.search(parent_text_low) and not _clean_text_has_hs(parent_text_low):
            return False, {"reason": "Eğitim şartı yükseköğretim"}
        return False, {"reason": "Alt kadroda lise/ortaöğretim ibaresi yok"}

    # Bu alt kadro LİSE mezununa uygun! Üst ilan metnindeki P94 bilgisini de miras alabilir.
    parent_has_p94 = bool(_P94_RE.search(parent_text_low))
    parent_has_kpss_b = "kpss (b) grubu" in parent_text_low or "kpss b grubu" in parent_text_low
    no_kpss = bool(_NO_KPSS_RE.search(low)) or bool(_NO_KPSS_RE.search(parent_text_low))
    if has_p94 or parent_has_p94 or parent_has_kpss_b:
        kpss_type = "KPSS P94"
        kpss_req = "yes"
        min_score = pos.min_score or _extract_min_score(low, prefer_p94=True)
        if min_score == BELIRTILMEMIS:
            min_score = _extract_min_score(parent_text_low, prefer_p94=True)
    elif no_kpss or (not _KPSS_WORD_RE.search(low) and not _KPSS_WORD_RE.search(parent_text_low)):
        kpss_type = "KPSS şartı aranmamaktadır"
        kpss_req = "no"
        min_score = "KPSS şartı aranmamaktadır"
    elif _KPSS_WORD_RE.search(low):
        kpss_type = "KPSS Ortaöğretim (P94)"
        kpss_req = "yes"
        min_score = pos.min_score or _extract_min_score(low, prefer_p94=True)
    else:
        kpss_type = BELIRTILMEMIS
        kpss_req = "unknown"
        min_score = BELIRTILMEMIS

    conds, restrictive = _extract_special_conditions(combined)
    edu = pos.education or _extract_education_summary(combined)
    age = _extract_age_req(combined)

    return True, {
        "title": clean_whitespace(pos.title) or "Kadro",
        "count": pos.count,
        "locations": pos.locations,
        "education": edu,
        "kpss_type": kpss_type,
        "kpss_req": kpss_req,
        "min_score": min_score,
        "age": age,
        "conds": conds,
        "restrictive": restrictive,
    }


def compute_status(
    start_date: datetime | None,
    end_date: datetime | None,
    now_local: datetime,
    is_cancelled: bool = False,
    hint: str = "",
) -> str:
    if is_cancelled or "iptal" in tr_lower(hint):
        return ST_CANCELLED
    now_naive = now_local.replace(tzinfo=None)
    if end_date is not None and end_date < now_naive:
        return ST_EXPIRED
    if start_date is not None and start_date > now_naive:
        return ST_UPCOMING
    if end_date is not None:
        return ST_ACTIVE
    if "aktif" in tr_lower(hint):
        return ST_ACTIVE
    return ST_ACTIVE


def classify_listing(raw: RawListing, now_local: datetime | None = None) -> ClassificationResult:
    """Ham ilanı analiz eder, uygunluk sınıfını ve 18 raporlama alanını üretir."""
    settings = get_settings()
    if now_local is None:
        now_local = datetime.now(settings.tz)

    head_text = f"{raw.institution} {raw.title}"
    full_text = clean_whitespace(f"{raw.title}\n{raw.education_hint}\n{raw.kpss_type_hint}\n{raw.special_hint}\n{raw.raw_text}")
    title_low = tr_lower(raw.title)
    full_low = tr_lower(full_text)

    # 0) İptal ilanı kontrolü
    if raw.is_cancellation or _CANCELLATION_RE.search(title_low) or (
        len(full_low) < 900 and _CANCELLATION_RE.search(full_low)
    ):
        return ClassificationResult(
            eligibility=NOT_JOB,
            reasons=["İptal duyurusu"],
            status=ST_CANCELLED,
        )

    # 1) İhale / akademik / kurum içi / yalnızca sonuç duyurusu filtreleri
    if _TENDER_RE.search(full_low) and not _P94_RE.search(full_low):
        return ClassificationResult(eligibility=NOT_JOB, reasons=["Mal/hizmet/yapım ihalesi (4734/2886)"])

    if _ACADEMIC_ONLY_RE.search(title_low) or (
        _ACADEMIC_ONLY_RE.search(full_low) and not _clean_text_has_hs(full_low) and not _P94_RE.search(full_low)
    ):
        return ClassificationResult(eligibility=INELIGIBLE, reasons=["Akademik personel ilanı (yükseköğretim zorunlu)"])

    if _INTERNAL_ONLY_RE.search(title_low):
        return ClassificationResult(eligibility=INELIGIBLE, reasons=["Kurum içi (görevde yükselme / unvan değişikliği / nakil)"])

    if _RESULT_ONLY_TITLE_RE.search(title_low):
        return ClassificationResult(eligibility=NOT_JOB, reasons=["Geçmiş ilan sonuç / değerlendirme duyurusu"])

    if raw.source not in ("kariyerkapisi", "iskur") and not _JOB_SIGNAL_RE.search(full_low) and not _P94_RE.search(full_low):
        return ClassificationResult(eligibility=NOT_JOB, reasons=["Personel alım ilanı sinyali bulunamadı"])

    # Tarihler ve başvuru yöntemi
    ext_start, ext_end = extract_application_dates(full_text, raw.published_date)
    start_dt = raw.start_date or ext_start
    end_dt = raw.end_date or ext_end
    status = compute_status(start_dt, end_dt, now_local, raw.is_cancellation, raw.status_hint)
    app_method = raw.application_method_hint or _extract_application_method(full_text, raw.apply_url or raw.official_url, raw.source)

    # ------------------------------------------------------------------
    # 2) Yapılandırılmış alt kadrolar varsa (ör. Kariyer Kapısı altIlan)
    # ------------------------------------------------------------------
    if raw.positions:
        eligible_positions: list[dict] = []
        rejected_reasons: list[str] = []
        for pos in raw.positions:
            ok, info = _evaluate_single_position(pos, full_low)
            if ok:
                eligible_positions.append(info)
            else:
                rejected_reasons.append(f"{pos.title}: {info.get('reason')}")

        if not eligible_positions:
            return ClassificationResult(
                eligibility=INELIGIBLE,
                reasons=rejected_reasons[:5] or ["Hiçbir alt kadro lise/ortaöğretim mezununa uygun değil"],
                start_date=start_dt,
                end_date=end_dt,
                status=status,
            )

        # Uygun alt kadroları birleştir
        pos_titles = list(dict.fromkeys(p["title"] for p in eligible_positions))
        total_cnt_num = sum(p["count"] for p in eligible_positions if isinstance(p["count"], int) and p["count"] > 0)
        locs: list[str] = []
        for p in eligible_positions:
            for loc in p["locations"]:
                if loc and loc not in locs:
                    locs.append(loc)
        if not locs:
            locs = extract_provinces(full_text, head_text) or list(raw.locations_hint)

        edus = list(dict.fromkeys(p["education"] for p in eligible_positions if p["education"] != BELIRTILMEMIS))
        kpss_types = list(dict.fromkeys(p["kpss_type"] for p in eligible_positions if p["kpss_type"] != BELIRTILMEMIS))
        scores = list(dict.fromkeys(p["min_score"] for p in eligible_positions if p["min_score"] != BELIRTILMEMIS))
        ages = list(dict.fromkeys(p["age"] for p in eligible_positions if p["age"] != BELIRTILMEMIS))
        all_conds: list[str] = []
        for p in eligible_positions:
            for c in p["conds"]:
                if c not in all_conds:
                    all_conds.append(c)

        # En az bir uygun kadro kısıtsızsa genel uygunluk ELIGIBLE olabilir; tamamı kısıtlıysa ATTENTION
        any_unrestricted = any(not p["restrictive"] for p in eligible_positions)
        any_restrictive = any(p["restrictive"] for p in eligible_positions)
        elig = ELIGIBLE if any_unrestricted else ATTENTION
        if any_restrictive and any_unrestricted:
            all_conds.append("Not: Bazı alt kadrolarda ek özel şartlar bulunmaktadır")

        kpss_reqs = {p["kpss_req"] for p in eligible_positions}
        kpss_req = "yes" if "yes" in kpss_reqs else ("no" if "no" in kpss_reqs else "unknown")

        age_val = "; ".join(ages[:2]) if ages else (raw.age_hint or _extract_age_req(full_text))
        return ClassificationResult(
            eligibility=elig,
            reasons=[f"{len(eligible_positions)}/{len(raw.positions)} alt kadro lise düzeyine uygun"],
            position_summary=", ".join(pos_titles[:6]),
            positions_data=eligible_positions,
            total_count=str(total_cnt_num) if total_cnt_num > 0 else _extract_headcount(full_text, raw.count_hint),
            locations=", ".join(locs[:25]) + (f" (+{len(locs)-25} yer)" if len(locs) > 25 else "") if locs else BELIRTILMEMIS,
            education_req="; ".join(edus[:3]) if edus else BELIRTILMEMIS,
            kpss_type=" / ".join(kpss_types) if kpss_types else BELIRTILMEMIS,
            min_score=" / ".join(scores[:3]) if scores else BELIRTILMEMIS,
            kpss_required=kpss_req,
            age_req=age_val,
            special_conditions="; ".join(all_conds) if all_conds else (raw.special_hint or "Genel başvuru şartları (657/48 veya ilgili mevzuat)"),
            application_method=app_method,
            start_date=start_dt,
            end_date=end_dt,
            status=status,
        )

    # ------------------------------------------------------------------
    # 3) Serbest metinli ilan analizi (Resmî Gazete PDF, İŞKUR, Kurum duyurusu, ÖSYM)
    # ------------------------------------------------------------------
    has_hs = _clean_text_has_hs(full_low)
    has_p94 = bool(_P94_RE.search(full_low))
    has_p3 = bool(_P3_RE.search(full_low))
    has_p93 = bool(_P93_RE.search(full_low))
    has_pa = bool(_PA_GROUP_RE.search(full_low))
    has_higher = bool(_HIGHER_ED_RE.search(full_low))
    primary_max = bool(_PRIMARY_ONLY_MAX_RE.search(full_low))
    primary_plus_hs = bool(_PRIMARY_AT_LEAST_RE.search(full_low)) and not primary_max

    if primary_max and not has_hs:
        return ClassificationResult(
            eligibility=INELIGIBLE,
            reasons=["En fazla ilköğretim mezunu şartı (lise mezunları başvuramaz)"],
            start_date=start_dt,
            end_date=end_dt,
            status=status,
        )

    # Yalnızca P3 / P93 / A Grubu / Ön Lisans / Lisans isteyip Lise veya P94 içermeyen ilanlar -> KESİN ELE
    if (has_p3 or has_p93 or has_pa or has_higher) and not (has_hs or has_p94 or primary_plus_hs):
        bad_parts = []
        if has_p3:
            bad_parts.append("KPSS P3 (Lisans)")
        if has_p93:
            bad_parts.append("KPSS P93 (Ön Lisans)")
        if has_pa and not has_p3:
            bad_parts.append("KPSS A Grubu (Lisans)")
        if has_higher:
            bad_parts.append("Ön lisans / Lisans mezuniyet şartı")
        return ClassificationResult(
            eligibility=INELIGIBLE,
            reasons=[", ".join(bad_parts) + " zorunlu; lise/P94 kadrosu yok"],
            start_date=start_dt,
            end_date=end_dt,
            status=status,
        )

    # Lise / P94 / İlköğretim+Lise açıkça yoksa -> UNCERTAIN (asla uydurma, ayrı tut)
    if not (has_hs or has_p94 or primary_plus_hs):
        roles = _extract_role_names(full_text)
        locs = list(raw.locations_hint) or extract_provinces(full_text, head_text)
        return ClassificationResult(
            eligibility=UNCERTAIN,
            reasons=["Personel alım duyurusu ancak eğitim/KPSS detayı metinde açık değil (ek kılavuz/tablo kontrol edilmeli)"],
            position_summary=", ".join(roles[:4]) if roles else (clean_whitespace(raw.title)[:120] or BELIRTILMEMIS),
            total_count=_extract_headcount(full_text, raw.count_hint),
            locations=", ".join(locs[:20]) if locs else BELIRTILMEMIS,
            education_req=raw.education_hint or BELIRTILMEMIS,
            kpss_type=raw.kpss_type_hint or BELIRTILMEMIS,
            min_score=raw.min_score_hint or BELIRTILMEMIS,
            kpss_required=raw.kpss_required_hint or "unknown",
            age_req=raw.age_hint or _extract_age_req(full_text),
            special_conditions=raw.special_hint or BELIRTILMEMIS,
            application_method=app_method,
            start_date=start_dt,
            end_date=end_dt,
            status=status,
        )

    # Buraya geldiysek ilan LİSE / ORTAÖĞRETİM mezunlarının başvurabileceği kadro içeriyor!
    no_kpss = (
        raw.kpss_required_hint == "no"
        or bool(_NO_KPSS_RE.search(full_low))
        or (raw.source == "iskur" and not has_p94 and not _KPSS_WORD_RE.search(full_low))
    )

    if has_p94 or "p94" in tr_lower(raw.kpss_type_hint):
        kpss_type = "KPSS P94"
        kpss_req = "yes"
        min_score = raw.min_score_hint or _extract_min_score(full_low, prefer_p94=True)
    elif no_kpss:
        kpss_type = "KPSS şartı aranmamaktadır"
        kpss_req = "no"
        min_score = "KPSS şartı aranmamaktadır"
    elif _KPSS_WORD_RE.search(full_low) or raw.kpss_required_hint == "yes":
        kpss_type = raw.kpss_type_hint or "KPSS Ortaöğretim (P94)"
        kpss_req = "yes"
        min_score = raw.min_score_hint or _extract_min_score(full_low, prefer_p94=True)
    else:
        # Metinde hiç KPSS geçmeyen sürekli/geçici işçi veya belediye/askeri temin ilanı
        if any(k in full_low for k in ("sürekli işçi", "geçici işçi", "uzman erbaş", "sözleşmeli er", "noter kurası", "işkur")):
            kpss_type = "KPSS şartı aranmamaktadır"
            kpss_req = "no"
            min_score = "KPSS şartı aranmamaktadır"
        else:
            kpss_type = raw.kpss_type_hint or BELIRTILMEMIS
            kpss_req = "unknown"
            min_score = raw.min_score_hint or BELIRTILMEMIS

    conds, restrictive = _extract_special_conditions(full_text)
    if raw.special_hint and raw.special_hint not in conds:
        conds.insert(0, clean_whitespace(raw.special_hint))

    # Karma ilansa (hem P3/P93 hem P94/Lise geçiyorsa) kullanıcıya bilgi notu ekle
    reasons = ["Lise / Ortaöğretim mezuniyetine uygun kadro tespit edildi"]
    if has_p3 or has_p93 or has_higher:
        reasons.append("Karma ilan: İlanda ön lisans/lisans kadroları da var; yalnızca lise/P94 kadrolarını inceleyiniz")

    roles = _extract_role_names(full_text)
    locs = list(raw.locations_hint) or extract_provinces(full_text, head_text)
    if not locs and ("türkiye geneli" in full_low or "merkez ve taşra" in full_low):
        locs = ["Türkiye Geneli (Merkez / Taşra)"]

    edu_summary = raw.education_hint or _extract_education_summary(full_text)
    age_summary = raw.age_hint or _extract_age_req(full_text)

    return ClassificationResult(
        eligibility=ATTENTION if restrictive else ELIGIBLE,
        reasons=reasons,
        position_summary=", ".join(roles[:6]) if roles else (clean_whitespace(raw.title)[:120] or BELIRTILMEMIS),
        positions_data=[],
        total_count=_extract_headcount(full_text, raw.count_hint),
        locations=", ".join(locs[:25]) + (f" (+{len(locs)-25} il)" if len(locs) > 25 else "") if locs else BELIRTILMEMIS,
        education_req=edu_summary,
        kpss_type=kpss_type,
        min_score=min_score,
        kpss_required=kpss_req,
        age_req=age_summary,
        special_conditions="; ".join(conds) if conds else "Genel başvuru şartları (ilanda ek özel kısıt belirtilmemiş)",
        application_method=app_method,
        start_date=start_dt,
        end_date=end_dt,
        status=status,
    )
