"""Yapısal ilan alanı çıkarımı ve idempotent backfill servisi (Aşama 3.2).

Mevcut classifier.py (P94 + Lise) karar mantığını DEĞİŞTİRMEZ; yalnızca bir Listing
kaydındaki mevcut alanlardan deterministik olarak şu yapısal filtre sütunlarını üretir:
- provinces_json: Normalize 81 il listesi veya ["TÜRKİYE GENELİ"]
- kpss_codes_json: ["P94"], ["P93"], ["P3"], ["NONE"] (tutarlı kanonik sıralama)
- education_levels_json: ["lise"], ["onlisans"], ["lisans"]
- min_score_numeric: 0.0–100.0 aralığında sayısal taban puan (veya None)
- has_special_conditions: Kısıtlayıcı özel şart bayrağı (bool)
- updated_at: Delta senkronizasyon (Android ?updated_since=) zaman damgası (UTC aware)
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ATTENTION, ELIGIBLE, INELIGIBLE, Listing
from app.utils import BELIRTILMEMIS, PROVINCES_81, extract_provinces, tr_lower

TURKIYE_GENELI_LABEL = "TÜRKİYE GENELİ"

# Sadece açıkça personel sayısını bildiren başlıklar. Yıl, KPSS puanı ve ilan
# numarası gibi bağımsız sayılar veya aralıklar kontenjan olarak yorumlanmaz.
_TITLE_QUOTA = re.compile(
    r"(?<![\w.,/–\-])(?P<number>[1-9]\d{0,2}[. ]\d{3}|[1-9]\d{0,5})\s+"
    r"(?:(?:sözleşmeli|sürekli|geçici|kadrolu|silahlı|özel)\s+)*"
    r"(?:güvenlik görevlisi|personel|işçi|memur|zabıta memuru|büro personeli)"
    r"\s+(?:alacak|alımı|alım ilanı|alınacaktır|istihdamı)\b"
)


def listing_quota(row: Listing) -> str:
    """Kayıtlı değer önceliklidir. Yalnızca tek ve açık bir başlık sayısını kullan."""
    raw = (row.total_count or "").strip()
    if tr_lower(raw) not in {"", "-", tr_lower(BELIRTILMEMIS), "belirtilmemiş"}:
        return raw
    title = " ".join(tr_lower(row.title).split())
    matches = list(_TITLE_QUOTA.finditer(title))
    if len(matches) != 1:
        return raw
    match = matches[0]
    prefix = title[:match.start()].rstrip()
    if re.search(r"(?:\d[\s.,–/-]*|kpss(?: p\d+)?|puan|no[:.]?)$", prefix):
        return raw
    number = int(match["number"].replace(".", "").replace(" ", ""))
    return raw if 1900 <= number <= 2100 else str(number)


_PROVINCE_BY_LOWER: dict[str, str] = {tr_lower(p): p for p in PROVINCES_81}
_PROVINCE_ALIASES: dict[str, str] = {
    "afyon": "Afyonkarahisar",
    "icel": "Mersin",
    "içel": "Mersin",
    "k.maraş": "Kahramanmaraş",
    "k.maras": "Kahramanmaraş",
    "maraş": "Kahramanmaraş",
    "urfa": "Şanlıurfa",
    "antep": "Gaziantep",
}

_TURKIYE_GENELI_RE = re.compile(
    r"(?:türkiye\s*genel\w*|81\s*il(?:de|in|e)?|merkez\s*ve\s*taşra|tüm\s*iller)"
)

_P94_RE = re.compile(r"\b(?:kpss\s*)?p[\-\s]?94\b")
_P93_RE = re.compile(r"\b(?:kpss\s*)?p[\-\s]?93\b")
_P3_RE = re.compile(r"\b(?:kpss\s*)?p[\-\s]?3\b")
_NO_KPSS_TEXT_RE = re.compile(
    r"(?:kpss\s*şartı\s*aranma\w*|kpss\s*puan\w*\s*aranma\w*|kpss\s*şartı\s*yok\w*|kpss['’]?\s*siz)"
)

_LISE_RE = re.compile(
    r"(?:ortaöğretim|orta\s*öğretim|(?<![a-zçğıöşü])lise(?:\s*ve\s*dengi|\s*mezun\w*|\s*düzey\w*|\s*seviye\w*|\s*bölüm\w*|\s*alan\w*)?(?![a-zçğıöşü])|"
    r"anadolu\s*lisesi|meslek\s*lisesi|sağlık\s*meslek\s*lisesi|imam\s*hatip\s*lisesi)"
)
_ONLISANS_RE = re.compile(r"(?:ön\s*lisans|önlisans|meslek\s*yüksekokul\w*|\bmyo\b)")
_LISANS_RE = re.compile(
    r"(?:(?<!ön\s)(?<!ön)(?<!yüksek\s)lisans(?:\s*mezun\w*|\s*program\w*|\s*düzey\w*)?|"
    r"fakülte\w*\s*mezun|dört\s*yıllık\s*yükseköğretim|4\s*yıllık\s*yükseköğretim)"
)

_STRIP_KPSS_CODE_RE = re.compile(r"\bp[\-\s]?\d{1,3}\b")
_STRIP_YEAR_RE = re.compile(r"\b20[1-3]\d\b")
_SCORE_NUM_RE = re.compile(r"(?<![a-zçğıöşü0-9])(\d{1,3}(?:[.,]\d{1,2})?)(?![a-zçğıöşü0-9])")
_NO_MIN_SCORE_RE = re.compile(
    r"(?:taban\s*puan\s*(?:şartı\s*)?(?:aranma\w*|yok\w*)|puan\s*sınırı\s*yok|"
    r"kpss\s*şartı\s*aranma\w*|ilanda\s*belirtilmemiş)"
)

_RESTRICTIVE_CONDITION_RE = re.compile(
    r"(?:ehliyet|sürücü\s*belgesi|ögg|özel\s*güvenlik|silahlı\s*güvenlik|silahsız\s*güvenlik|"
    r"boy|kilo|meslek\s*lisesi|alanından|bölümünden|dalından|sertifika|ustalık|kalfalık|"
    r"ikamet|cinsiyet|kadın\s*aday|erkek\s*aday|tecrübe|deneyim|askerlik|engelli|eski\s*hükümlü|"
    r"vardiya|gece\s*çalış|src\s*belgesi|psikoteknik|daktilo|klavye\s*sınav)"
)

_KPSS_CANONICAL_ORDER = ("P94", "P93", "P3", "NONE")
_EDU_CANONICAL_ORDER = ("lise", "onlisans", "lisans")


@dataclass(frozen=True)
class StructuredListingFields:
    """Bir ilandan deterministik olarak türetilen yapısal filtre alanları."""

    provinces: list[str]
    kpss_codes: list[str]
    education_levels: list[str]
    min_score_numeric: float | None
    has_special_conditions: bool

    @property
    def provinces_json(self) -> str:
        return json.dumps(self.provinces, ensure_ascii=False)

    @property
    def kpss_codes_json(self) -> str:
        return json.dumps(self.kpss_codes, ensure_ascii=False)

    @property
    def education_levels_json(self) -> str:
        return json.dumps(self.education_levels, ensure_ascii=False)


def extract_provinces_structured(
    *,
    locations: str = "",
    title: str = "",
    institution: str = "",
    raw_text: str = "",
    positions_data: list[dict[str, Any]] | None = None,
) -> list[str]:
    """81 il normalizasyonu veya Türkiye Geneli tespiti (deterministik, tekrarsız)."""
    loc_text = (locations or "").strip()
    loc_low = tr_lower(loc_text)

    if loc_low and _TURKIYE_GENELI_RE.search(loc_low):
        return [TURKIYE_GENELI_LABEL]

    found: list[str] = []

    def _add(name: str) -> None:
        if name and name not in found:
            found.append(name)

    # 1) Önce açık locations ve positions_data.locations alanlarını tokenize ederek çözümle
    candidate_loc_chunks: list[str] = []
    if loc_text and loc_low != tr_lower(BELIRTILMEMIS):
        candidate_loc_chunks.append(loc_text)
    for pos in positions_data or []:
        for p_loc in pos.get("locations") or []:
            if isinstance(p_loc, str) and p_loc.strip():
                candidate_loc_chunks.append(p_loc.strip())

    for chunk in candidate_loc_chunks:
        chunk_low = tr_lower(chunk)
        if _TURKIYE_GENELI_RE.search(chunk_low):
            return [TURKIYE_GENELI_LABEL]
        # Virgül/noktalı virgül/tire/slash ayrılmış token'larda kesin il adı veya takma ad eşleşmesi
        for token in re.split(r"[,;/|\-\n()]+", chunk):
            t_low = tr_lower(token).strip()
            if not t_low:
                continue
            if t_low in _PROVINCE_BY_LOWER:
                _add(_PROVINCE_BY_LOWER[t_low])
            elif t_low in _PROVINCE_ALIASES:
                _add(_PROVINCE_ALIASES[t_low])
        # Kısa location metninde tam il adlarını tara (ör. "Ankara Merkez", "Şanlıurfa İli")
        for p in extract_provinces(chunk, chunk):
            _add(p)

    # 2) Açık konum alanından il bulunamadıysa başlık/kurum ve ham metinden güvenli çıkarım yap
    if not found:
        head = f"{institution or ''} {title or ''}".strip()
        for p in extract_provinces(raw_text or "", head):
            _add(p)

    # 3) Hâlâ spesifik il yoksa ve metin/başlık Türkiye Geneli diyorsa
    if not found:
        combined_low = tr_lower(f"{title or ''}\n{raw_text or ''}")
        if _TURKIYE_GENELI_RE.search(combined_low):
            return [TURKIYE_GENELI_LABEL]

    return found


def extract_kpss_codes(
    *,
    kpss_type: str = "",
    kpss_required: str = "unknown",
    eligibility: str = "",
    title: str = "",
    raw_text: str = "",
    eligibility_reasons: str = "",
    positions_data: list[dict[str, Any]] | None = None,
) -> list[str]:
    """KPSS puan türü kodlarını (P94, P93, P3, NONE) deterministik olarak çıkarır."""
    codes: set[str] = set()
    kt_low = tr_lower(kpss_type or "")
    req = (kpss_required or "unknown").strip().lower()

    # Önce yapısal kpss_type ve alt kadrolardan çıkar
    pos_kt_parts = [
        str(p.get("kpss_type") or "")
        for p in (positions_data or [])
        if isinstance(p, dict)
    ]
    primary_low = tr_lower(" ".join([kpss_type or "", *pos_kt_parts]))

    if _P94_RE.search(primary_low) or "ortaöğretim" in primary_low:
        codes.add("P94")
    if _P93_RE.search(primary_low):
        codes.add("P93")
    if _P3_RE.search(primary_low):
        codes.add("P3")

    if req == "no" or _NO_KPSS_TEXT_RE.search(primary_low):
        codes.add("NONE")

    # Uygun/dikkat ilanında KPSS zorunluysa ve P94 henüz yakalanmadıysa P94'ü garanti et
    if eligibility in (ELIGIBLE, ATTENTION):
        if req == "yes" and "P94" not in codes:
            codes.add("P94")
        elif req == "no" and not codes:
            codes.add("NONE")

    # Uygun değil (ineligible) veya henüz kod çıkmamış kayıtlarda başlık/gerekçe/metinden oku
    if not codes or eligibility == INELIGIBLE:
        fallback_low = tr_lower(f"{eligibility_reasons or ''}\n{title or ''}\n{raw_text or ''}")
        if eligibility != INELIGIBLE and _P94_RE.search(fallback_low):
            codes.add("P94")
        if _P93_RE.search(fallback_low):
            codes.add("P93")
        if _P3_RE.search(fallback_low):
            codes.add("P3")
        if not codes and (req == "no" or _NO_KPSS_TEXT_RE.search(fallback_low)):
            codes.add("NONE")

    # Uygun olmayan (ineligible) saf P3/P93 ilanında asla P94 üretme
    if eligibility == INELIGIBLE and "P94" in codes and not _P94_RE.search(kt_low):
        codes.discard("P94")

    return [c for c in _KPSS_CANONICAL_ORDER if c in codes]


def extract_education_levels(
    *,
    education_req: str = "",
    eligibility: str = "",
    kpss_codes: list[str] | None = None,
    title: str = "",
    raw_text: str = "",
    eligibility_reasons: str = "",
    positions_data: list[dict[str, Any]] | None = None,
) -> list[str]:
    """Eğitim düzeylerini ('lise', 'onlisans', 'lisans') deterministik olarak çıkarır."""
    levels: set[str] = set()
    codes = set(kpss_codes or [])

    pos_edu_parts = [
        str(p.get("education") or "")
        for p in (positions_data or [])
        if isinstance(p, dict)
    ]
    primary_low = tr_lower(" ".join([education_req or "", *pos_edu_parts]))

    if eligibility in (ELIGIBLE, ATTENTION) or "P94" in codes or _LISE_RE.search(primary_low):
        levels.add("lise")
    if "P93" in codes or _ONLISANS_RE.search(primary_low):
        levels.add("onlisans")
    if "P3" in codes or _LISANS_RE.search(primary_low):
        levels.add("lisans")

    # Ineligible veya education_req belirtilmemiş kayıtlarda başlık/gerekçe/metne bak
    if not levels or eligibility == INELIGIBLE:
        fallback_low = tr_lower(f"{eligibility_reasons or ''}\n{title or ''}\n{raw_text or ''}")
        if _ONLISANS_RE.search(fallback_low):
            levels.add("onlisans")
        if _LISANS_RE.search(fallback_low):
            levels.add("lisans")
        if eligibility != INELIGIBLE and _LISE_RE.search(fallback_low):
            levels.add("lise")

    # Ineligible (ör. saf P3/P93) kayıtlarda yanlışlıkla 'lise' eklenmesini engelle
    if eligibility == INELIGIBLE and "P94" not in codes:
        levels.discard("lise")

    return [lvl for lvl in _EDU_CANONICAL_ORDER if lvl in levels]


def extract_min_score_numeric(
    *,
    min_score: str = "",
    kpss_required: str = "unknown",
) -> float | None:
    """min_score metninden 0.0–100.0 aralığında sayısal taban puan çıkarır; yoksa None döner."""
    req = (kpss_required or "unknown").strip().lower()
    if req == "no":
        return None

    low = tr_lower(min_score or "").strip()
    if not low or _NO_MIN_SCORE_RE.search(low):
        return None

    # Önce P94/P93/P3 gibi puan kodlarını ve 2024/2026 gibi yılları temizle
    cleaned = _STRIP_KPSS_CODE_RE.sub(" ", low)
    cleaned = _STRIP_YEAR_RE.sub(" ", cleaned)

    candidates: list[float] = []
    for match in _SCORE_NUM_RE.finditer(cleaned):
        raw_num = match.group(1).replace(",", ".")
        try:
            val = float(raw_num)
        except ValueError:
            continue
        if 0.0 <= val <= 100.0:
            candidates.append(round(val, 2))

    if not candidates:
        return None
    # Birden fazla alt kadro taban puanı varsa ("60 / 70") başvuruya en düşük taban puan esas alınır
    return min(candidates)


def detect_has_special_conditions(
    *,
    eligibility: str = "",
    special_conditions: str = "",
) -> bool:
    """İlanın kısıtlayıcı özel başvuru koşulu içerip içermediğini belirler."""
    if eligibility == ATTENTION:
        return True
    low = tr_lower(special_conditions or "").strip()
    if not low or low == tr_lower(BELIRTILMEMIS):
        return False
    if low.startswith("genel başvuru şartları"):
        # Sadece genel şart notu varsa özel kısıt sayılmaz; içinde açık kısıt anahtar kelimesi yoksa False
        return bool(_RESTRICTIVE_CONDITION_RE.search(low))
    return bool(_RESTRICTIVE_CONDITION_RE.search(low))


def extract_structured_fields(
    *,
    locations: str = "",
    title: str = "",
    institution: str = "",
    raw_text: str = "",
    education_req: str = "",
    kpss_type: str = "",
    min_score: str = "",
    kpss_required: str = "unknown",
    special_conditions: str = "",
    eligibility: str = "",
    eligibility_reasons: str = "",
    positions_data: list[dict[str, Any]] | None = None,
) -> StructuredListingFields:
    """Verilen ham/sınıflandırılmış alanlardan tüm yapısal alanları tek çağrıda üretir."""
    provinces = extract_provinces_structured(
        locations=locations,
        title=title,
        institution=institution,
        raw_text=raw_text,
        positions_data=positions_data,
    )
    kpss_codes = extract_kpss_codes(
        kpss_type=kpss_type,
        kpss_required=kpss_required,
        eligibility=eligibility,
        title=title,
        raw_text=raw_text,
        eligibility_reasons=eligibility_reasons,
        positions_data=positions_data,
    )
    education_levels = extract_education_levels(
        education_req=education_req,
        eligibility=eligibility,
        kpss_codes=kpss_codes,
        title=title,
        raw_text=raw_text,
        eligibility_reasons=eligibility_reasons,
        positions_data=positions_data,
    )
    min_score_num = extract_min_score_numeric(
        min_score=min_score,
        kpss_required=kpss_required,
    )
    has_special = detect_has_special_conditions(
        eligibility=eligibility,
        special_conditions=special_conditions,
    )
    return StructuredListingFields(
        provinces=provinces,
        kpss_codes=kpss_codes,
        education_levels=education_levels,
        min_score_numeric=min_score_num,
        has_special_conditions=has_special,
    )


def extract_structured_fields_from_listing(row: Listing) -> StructuredListingFields:
    """Mevcut bir Listing ORM nesnesinden yapısal alanları çıkarır."""
    return extract_structured_fields(
        locations=row.locations or "",
        title=row.title or "",
        institution=row.institution or "",
        raw_text=row.raw_text or "",
        education_req=row.education_req or "",
        kpss_type=row.kpss_type or "",
        min_score=row.min_score or "",
        kpss_required=row.kpss_required or "unknown",
        special_conditions=row.special_conditions or "",
        eligibility=row.eligibility or "",
        eligibility_reasons=row.eligibility_reasons or "",
        positions_data=row.positions,
    )


def apply_structured_fields(
    row: Listing,
    *,
    now_utc: datetime | None = None,
    force_touch_updated_at: bool = False,
) -> bool:
    """Listing satırının yapısal alanlarını günceller; değişiklik yapıldıysa True döner.

    Mevcut hiçbir eski sütunu (eligibility, status, locations, kpss_type, raw_text vb.)
    değiştirmez. Tekrar çağrıldığında veri aynıysa False döner (idempotent).
    """
    fields = extract_structured_fields_from_listing(row)
    new_provinces_json = fields.provinces_json
    new_kpss_codes_json = fields.kpss_codes_json
    new_edu_levels_json = fields.education_levels_json
    new_min_score = fields.min_score_numeric
    new_has_special = fields.has_special_conditions

    changed = (
        row.provinces_json != new_provinces_json
        or row.kpss_codes_json != new_kpss_codes_json
        or row.education_levels_json != new_edu_levels_json
        or row.min_score_numeric != new_min_score
        or bool(row.has_special_conditions) != bool(new_has_special)
    )

    if changed:
        row.provinces_json = new_provinces_json
        row.kpss_codes_json = new_kpss_codes_json
        row.education_levels_json = new_edu_levels_json
        row.min_score_numeric = new_min_score
        row.has_special_conditions = new_has_special

    if changed or force_touch_updated_at or row.updated_at is None:
        ts = now_utc or datetime.now(timezone.utc)
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        row.updated_at = ts
        return True

    return False


def backfill_listings_structured(
    session: Session,
    *,
    dry_run: bool = False,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Veritabanındaki tüm Listing kayıtlarını veri kaybı olmadan idempotent biçimde doldurur."""
    rows = session.scalars(select(Listing).order_by(Listing.id.asc())).all()
    ts = now_utc or datetime.now(timezone.utc)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)

    updated = 0
    unchanged = 0
    for row in rows:
        fields = extract_structured_fields_from_listing(row)
        needs_update = (
            row.provinces_json != fields.provinces_json
            or row.kpss_codes_json != fields.kpss_codes_json
            or row.education_levels_json != fields.education_levels_json
            or row.min_score_numeric != fields.min_score_numeric
            or bool(row.has_special_conditions) != bool(fields.has_special_conditions)
            or row.updated_at is None
        )
        if needs_update:
            updated += 1
            if not dry_run:
                apply_structured_fields(row, now_utc=ts, force_touch_updated_at=False)
        else:
            unchanged += 1

    if not dry_run:
        session.flush()

    return {
        "total_rows": len(rows),
        "updated_rows": updated,
        "unchanged_rows": unchanged,
        "dry_run": dry_run,
    }
