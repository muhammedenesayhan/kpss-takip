"""Kurum kartları ve ilan araması için ortak ad normalizasyonu."""
from __future__ import annotations

import re
import unicodedata

from app.utils import tr_lower

_FALLBACK_INSTITUTION_NAME = "Diğer Kamu Kurumları"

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


def normalize_institution_name(raw: str | None) -> str:
    cleaned = " ".join(unicodedata.normalize("NFC", raw or "").split()).strip().rstrip(":-–—").strip()
    if not cleaned:
        return _FALLBACK_INSTITUTION_NAME

    cleaned = re.sub(r"['’](?=n?d[ae]n$)", "", cleaned, flags=re.I)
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
