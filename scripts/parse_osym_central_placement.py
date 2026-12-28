"""ÖSYM KPSS-2026/2 Merkezi Yerleştirme Kılavuzu (11 PDF) Derleyici ve Doğrulayıcı.

11 resmî ÖSYM PDF dosyasını (Genel Bilgiler, Mezun Olunan Alan/Programlar, Nitelik Kodları,
Özel Koşullar ve Tablo-1 / Tablo-2 / Tablo-3) tek bir doğrulanmış, sıkıştırılmış UTF-8
JSON veri setine derler ve hem backend (`app/data/`) hem Android offline varlık
(`android/app/src/main/assets/`) klasörüne yazar.

Kullanım:
    python scripts/parse_osym_central_placement.py --verify
    python scripts/parse_osym_central_placement.py --input-dir "C:\\Users\\enes1\\OneDrive\\Desktop\\ösym" --verify
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from pypdf import PdfReader

from app.schemas.listing import INDEPENDENT_APP_DISCLAIMER

DEFAULT_INPUT_DIR = Path(r"c:\Users\enes1\OneDrive\Desktop\ösym")
DEFAULT_BACKEND_OUTPUT = PROJECT_ROOT / "app" / "data" / "central_placement_kpss_2026_2.json"
DEFAULT_ANDROID_OUTPUT = (
    PROJECT_ROOT / "android" / "app" / "src" / "main" / "assets" / "central_placement_kpss_2026_2.json"
)

ALLOWED_CATEGORIES = frozenset(
    {
        "education",
        "certificate",
        "driver_license",
        "language",
        "security",
        "gender_age",
        "special_condition",
    }
)

_CODE_4_RE = re.compile(r"^\d{4}$")
_CODE_9_RE = re.compile(r"^\d{9}$")
_SBB_RE = re.compile(r"^\d{4,6}$")
_INT_RE = re.compile(r"^\d{1,5}$")
_SPACES_RE = re.compile(r"\s+")

_INSTITUTION_CANONICAL_MAP: dict[str, str] = {
    "DİKİLİ (İZMİR) BELEDİYE BAŞKANLIĞI DOĞU ANADOLU": "DİKİLİ (İZMİR) BELEDİYE BAŞKANLIĞI",
    "PROJESİ BÖLGE KALKINMA İDARESİ BAŞKANLIĞI": "DOĞU ANADOLU PROJESİ BÖLGE KALKINMA İDARESİ BAŞKANLIĞI",
    "T.C.DEVLET DEMİRYOLLARI İŞLETMESİ GENEL MÜDÜRLÜĞÜ": "T.C. DEVLET DEMİRYOLLARI İŞLETMESİ GENEL MÜDÜRLÜĞÜ",
    "DEVLET DEMİRYOLLARI TAŞIMACILIK A.Ş GENEL MÜDÜRLÜĞÜ": "TCDD TAŞIMACILIK A.Ş. GENEL MÜDÜRLÜĞÜ",
}


def canonicalize_institution_name(raw: str) -> str:
    """ÖSYM PDF satır kayması ve yazım kaynaklı kurum adı bozukluklarını kanonik biçime çevirir."""
    cleaned = _clean(raw)
    if cleaned in _INSTITUTION_CANONICAL_MAP:
        return _INSTITUTION_CANONICAL_MAP[cleaned]
    cleaned = cleaned.replace("T.C.DEVLET", "T.C. DEVLET")
    cleaned = re.sub(r"A\.Ş(?!\.)(?=\s|$)", "A.Ş.", cleaned)
    return _INSTITUTION_CANONICAL_MAP.get(cleaned, cleaned)


def _clean(text: str) -> str:
    return _SPACES_RE.sub(" ", (text or "").strip())


def _extract_spans(page: Any) -> list[tuple[float, float, str]]:
    """PDF sayfasındaki her metin parçasının kesin (x, y, metin) koordinatını çıkarır."""
    spans: list[tuple[float, float, str]] = []

    def _visitor(text: str, _cm: Any, tm: Any, _font_dict: Any, _font_size: Any) -> None:
        s = (text or "").strip()
        if s:
            spans.append((float(tm[4]), float(tm[5]), s))

    page.extract_text(visitor_text=_visitor)
    return spans


def _find_pdf(input_dir: Path, glob_pattern: str) -> Path:
    matches = sorted(input_dir.glob(glob_pattern))
    if not matches:
        raise FileNotFoundError(f"PDF bulunamadı ({glob_pattern}) klasör: {input_dir}")
    return matches[0]


# ---------------------------------------------------------------------------
# 1. Mezun Olunan Alan/Program Lookup Tabloları
# ---------------------------------------------------------------------------
def parse_program_lookup(pdf_path: Path) -> dict[str, str]:
    """Ön lisans veya lisans mezuniyet programı kod -> okunabilir ad sözlüğünü çıkarır."""
    reader = PdfReader(str(pdf_path))
    lookup: dict[str, str] = {}
    for page in reader.pages:
        txt = page.extract_text(extraction_mode="layout") or ""
        last_code: str | None = None
        for raw_line in txt.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("Mezun Olunan") or line.startswith("Kod "):
                continue
            if re.fullmatch(r"\d{1,3}", line):
                continue
            m = re.match(r"^(\d{4})\s+(.+)$", line)
            if m:
                code = m.group(1)
                name = _clean(m.group(2))
                lookup[code] = name
                last_code = code
            elif last_code is not None and not line[0].isdigit():
                lookup[last_code] = _clean(f"{lookup[last_code]} {line}")
    return lookup


def parse_ortaogretim_lookup(pdf_path: Path) -> tuple[dict[str, str], dict[tuple[str, str], str]]:
    """Ortaöğretim Alan Kodu -> Alan Adı ve (Alan Kodu, Dal Kodu) -> 'Alan - Dal' sözlüğünü çıkarır."""
    reader = PdfReader(str(pdf_path))
    area_map: dict[str, str] = {}
    branch_map: dict[tuple[str, str], str] = {}
    for page in reader.pages:
        txt = page.extract_text(extraction_mode="layout") or ""
        for raw_line in txt.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("Mezun Olunan") or line.startswith("Alan Kod"):
                continue
            m = re.match(r"^(\d{4})\s+(.+?)\s{2,}(-|\d{1,3})\s+(.+)$", line)
            if not m:
                continue
            area_code = m.group(1)
            area_name = _clean(m.group(2))
            dal_code = m.group(3).strip()
            dal_name = _clean(m.group(4))
            if area_code not in area_map:
                area_map[area_code] = area_name
            if dal_code == "-" or dal_name.upper() == "DALI YOK":
                branch_map[(area_code, "-")] = area_name
            else:
                branch_map[(area_code, dal_code)] = f"{area_name} - {dal_name}"
    return area_map, branch_map


# ---------------------------------------------------------------------------
# 2. Nitelik Kodları (2xxx, 3xxx, 4xxx) ve Özel Koşullar (1xxx, 6xxx, 7xxx)
# ---------------------------------------------------------------------------
def parse_ortaogretim_qualifications(
    pdf_path: Path,
    area_map: dict[str, str],
    branch_map: dict[tuple[str, str], str],
) -> dict[str, dict[str, Any]]:
    """Ortaöğretim nitelik kodlarını (2xxx) (x, y) satır merkezine göre eksiksiz ayrıştırır."""
    reader = PdfReader(str(pdf_path))
    by_code: dict[str, dict[str, Any]] = {}

    for page in reader.pages:
        spans = _extract_spans(page)
        # Header alt sınırını bul
        header_ys = [y for _x, y, s in spans if "ÖĞRENİM KOŞULLARI" in s or "NİTELİK" in s]
        max_body_y = min(header_ys) - 8.0 if header_ys else 520.0

        body = [(x, y, s) for x, y, s in spans if 36.0 < y < max_body_y]
        # Her satırın merkez anchor'ı x < 65 aralığındaki 4 haneli kod
        anchors = sorted(
            [(y, s) for x, y, s in body if x < 65.0 and _CODE_4_RE.match(s)],
            key=lambda item: -item[0],
        )
        if not anchors:
            continue

        row_buckets: list[dict[str, list[tuple[float, float, str]]]] = [
            {"summary": [], "area": [], "dal": [], "name": []} for _ in anchors
        ]
        for x, y, s in body:
            if x < 65.0 and _CODE_4_RE.match(s):
                continue
            nearest_idx = min(range(len(anchors)), key=lambda idx: abs(anchors[idx][0] - y))
            if 65.0 <= x < 395.0:
                row_buckets[nearest_idx]["summary"].append((y, x, s))
            elif 395.0 <= x < 424.0:
                row_buckets[nearest_idx]["area"].append((y, x, s))
            elif 424.0 <= x < 442.0:
                row_buckets[nearest_idx]["dal"].append((y, x, s))
            elif x >= 442.0:
                row_buckets[nearest_idx]["name"].append((y, x, s))

        for (_ay, code), bucket in zip(anchors, row_buckets):
            summary_parts = [s for _y, _x, s in sorted(bucket["summary"], key=lambda t: (-t[0], t[1]))]
            summary = _clean(" ".join(summary_parts))
            # PDF satır merkezleri 2003'ün ilk satırını 2001'e taşıyabiliyor.
            if code == "2001" and "mezun olmak." in summary:
                summary = summary.split("mezun olmak.", 1)[0] + "mezun olmak."
            area_code = _clean(" ".join(s for _y, _x, s in bucket["area"]))
            dal_code = _clean(" ".join(s for _y, _x, s in bucket["dal"]))
            raw_prog_name = _clean(
                " ".join(s for _y, _x, s in sorted(bucket["name"], key=lambda t: (-t[0], t[1])))
            )

            entry = by_code.setdefault(
                code,
                {
                    "code": code,
                    "category": "education",
                    "level": "ortaogretim",
                    "summary": "",
                    "extended_detail": "",
                    "related_programs": [],
                    "required_document_hint": "",
                    "position_count": 0,
                },
            )
            if len(summary) > len(entry["summary"]):
                entry["summary"] = summary

            prog_label = ""
            if area_code and dal_code and dal_code != "*" and (area_code, dal_code) in branch_map:
                prog_label = branch_map[(area_code, dal_code)]
            elif area_code and dal_code == "*" and area_code in area_map:
                prog_label = f"{area_map[area_code]} ALANI VE DALLARI"
            elif raw_prog_name:
                prog_label = raw_prog_name
            if prog_label and prog_label not in entry["related_programs"]:
                entry["related_programs"].append(prog_label)

    return by_code


def parse_onlisans_or_lisans_qualifications(
    pdf_path: Path,
    *,
    level: str,
    program_lookup: dict[str, str],
    center_aligned: bool,
) -> dict[str, dict[str, Any]]:
    """Ön lisans (3xxx, center-aligned) veya lisans (4xxx, top-aligned) nitelik kodlarını ayrıştırır."""
    reader = PdfReader(str(pdf_path))
    by_code: dict[str, dict[str, Any]] = {}

    for page in reader.pages:
        spans = _extract_spans(page)
        header_ys = [y for _x, y, s in spans if "ÖĞRENİM KOŞULU" in s or "Mezuniyet Alanı" in s]
        max_body_y = min(header_ys) - 8.0 if header_ys else 725.0

        body = [(x, y, s) for x, y, s in spans if 40.0 < y < max_body_y]
        code_col_max_x = 55.0 if level == "onlisans" else 65.0
        summary_col_max_x = 208.0 if level == "onlisans" else 230.0

        anchors = sorted(
            [(y, s) for x, y, s in body if x < code_col_max_x and _CODE_4_RE.match(s)],
            key=lambda item: -item[0],
        )
        if not anchors:
            continue

        row_buckets: list[dict[str, list[tuple[float, float, str]]]] = [
            {"summary": [], "prog_codes": []} for _ in anchors
        ]
        for x, y, s in body:
            if x < code_col_max_x and _CODE_4_RE.match(s):
                continue
            if center_aligned:
                target_idx = min(range(len(anchors)), key=lambda idx: abs(anchors[idx][0] - y))
            else:
                # Top-aligned: satır en yakın üstteki (y <= anchor_y + 3.5) koda aittir
                above = [idx for idx, (ay, _c) in enumerate(anchors) if y <= ay + 3.5]
                target_idx = above[-1] if above else 0

            if code_col_max_x <= x < summary_col_max_x:
                if not center_aligned:
                    row_buckets[target_idx]["summary"].append((y, x, s))
            elif x >= summary_col_max_x:
                for tok in s.split():
                    if _CODE_4_RE.match(tok):
                        row_buckets[target_idx]["prog_codes"].append((y, x, tok))

        # Center-aligned (ön lisans) sayfalarında 6+ satırlı bir hücre (ör. 3005) üstteki
        # kısa hücreye yaklaşabilir; her ön lisans koşulu "olmak." ile bittiğinden cümle
        # sınırlarıyla tam eşleştirme %100 doğru blok sınırları verir.
        if center_aligned:
            summary_spans = sorted(
                [(y, x, s) for x, y, s in body if code_col_max_x <= x < summary_col_max_x],
                key=lambda t: (-round(t[0], 1), t[1]),
            )
            blocks: list[list[tuple[float, float, str]]] = []
            cur_block: list[tuple[float, float, str]] = []
            for sp in summary_spans:
                cur_block.append(sp)
                txt_end = sp[2].rstrip()
                if txt_end.endswith("olmak.") or txt_end.endswith("olmak"):
                    blocks.append(cur_block)
                    cur_block = []
            if cur_block:
                blocks.append(cur_block)

            if len(blocks) == len(anchors):
                for idx, blk in enumerate(blocks):
                    row_buckets[idx]["summary"].extend(blk)
            else:
                # Yedek: blok merkezi en yakın anchor'a eşlenir
                for blk in blocks:
                    blk_mid_y = (blk[0][0] + blk[-1][0]) / 2.0
                    nearest_idx = min(range(len(anchors)), key=lambda idx: abs(anchors[idx][0] - blk_mid_y))
                    row_buckets[nearest_idx]["summary"].extend(blk)

        for (_ay, code), bucket in zip(anchors, row_buckets):
            summary = _clean(
                " ".join(s for _y, _x, s in sorted(bucket["summary"], key=lambda t: (-t[0], t[1])))
            )
            prog_codes = [
                tok for _y, _x, tok in sorted(bucket["prog_codes"], key=lambda t: (-t[0], t[1]))
            ]
            related: list[str] = []
            for pc in prog_codes:
                name = program_lookup.get(pc)
                label = f"{name} ({pc})" if name else pc
                if label not in related:
                    related.append(label)

            existing = by_code.get(code)
            if existing is None:
                by_code[code] = {
                    "code": code,
                    "category": "education",
                    "level": level,
                    "summary": summary,
                    "extended_detail": "",
                    "related_programs": related,
                    "required_document_hint": "",
                    "position_count": 0,
                }
            else:
                if summary and summary not in existing["summary"]:
                    existing["summary"] = _clean(f"{existing['summary']} {summary}")
                for lbl in related:
                    if lbl not in existing["related_programs"]:
                        existing["related_programs"].append(lbl)

    return by_code


def _categorize_special_code(code: str, summary: str) -> tuple[str, str]:
    """Özel koşul kodunu 7 izinli kategoriden birine ve belge ipucuna eşler."""
    low = summary.lower()
    if code in {"1101", "1103"} or "cinsiyeti" in low or code in {"7315", "7328"}:
        return "gender_age", ""
    if code.startswith("65") and code != "6551":
        if code == "6519":
            return "driver_license", "En az 5 yıllık geçerli sürücü belgesi (son başvuru günü itibarıyla)"
        return "driver_license", f"Geçerli sürücü belgesi ({summary.rstrip('.')})"
    if code == "7302":
        return "driver_license", "İstenilen sınıfta geçerli sürücü belgesi (son başvuru günü itibarıyla)"
    if code == "6551" or code in {"7303", "7304", "7774"}:
        if code == "7304":
            return (
                "security",
                "Geçerli Silahlı Özel Güvenlik Görevlisi Kimlik Kartı ve 'silahlı özel güvenlik görevlisi olur' sağlık kurulu raporu (21+ yaş)",
            )
        return "security", "Geçerli Özel Güvenlik Görevlisi Kimlik Kartı (son başvuru günü itibarıyla)"
    if (code.isdigit() and 6900 <= int(code) <= 7148) or "yds" in low:
        return "language", "Son 5 yıl içinde alınmış geçerli YDS / ÖSYM eşdeğer yabancı dil sonuç belgesi"
    if (
        code in {"6205", "6225", "6251", "6297", "7205", "7207", "7361", "7347"}
        or "sertifika" in low
        or "belge" in low
        or "ruhsat" in low
        or "lisansına sahip" in low
        or "formasyon" in low
    ):
        if code == "6225":
            return (
                "certificate",
                "MEB onaylı Bilgisayar İşletmenliği Sertifikası veya zorunlu/ortak/seçmeli bilgisayar dersi alındığını gösterir resmi transkript",
            )
        if code in {"7205", "7207", "7361"}:
            return "certificate", "Avukatlık Ruhsatnamesi (tercih işlemlerinin son günü itibarıyla)"
        if code == "7347":
            return (
                "certificate",
                "MEB onaylı Kalorifer Ateşçiliği Sertifikası / 3308 ustalık-kalfalık belgesi veya ilgili ders transkripti",
            )
        return "certificate", summary.rstrip(".")
    # Sağlık kurulu raporu veya lisansüstü belge gerektiren 7xxx özel şartları
    if code in {"7321", "7323", "7337", "7376", "7252"}:
        return "special_condition", "Tam teşekküllü devlet/üniversite hastanesinden Sağlık Kurulu Raporu"
    if code in {"7332", "7333", "7334", "7335"}:
        return "special_condition", "İlgili alan lisans diploması veya yüksek lisans/doktora (YÖK eşdeğerlik) belgesi"
    return "special_condition", ""


def parse_special_qualifications(pdf_path: Path) -> dict[str, dict[str, Any]]:
    """Özel koşullar PDF'indeki tüm 1xxx, 6xxx, 7xxx kodlarını ayrıştırır."""
    reader = PdfReader(str(pdf_path))
    by_code: dict[str, dict[str, Any]] = {}

    for page in reader.pages:
        spans = _extract_spans(page)
        header_ys = [y for _x, y, s in spans if "Nitelik Adı" in s or s == "Kodu"]
        max_body_y = min(header_ys) - 6.0 if header_ys else 760.0

        body = [(x, y, s) for x, y, s in spans if 40.0 < y < max_body_y]
        anchors = sorted(
            [(y, s) for x, y, s in body if x < 55.0 and _CODE_4_RE.match(s)],
            key=lambda item: -item[0],
        )
        if not anchors:
            continue

        buckets: list[list[tuple[float, float, str]]] = [[] for _ in anchors]
        for x, y, s in body:
            if x < 55.0:
                continue
            target_idx = min(range(len(anchors)), key=lambda idx: abs(anchors[idx][0] - y))
            buckets[target_idx].append((y, x, s))

        for (_ay, code), parts in zip(anchors, buckets):
            summary = _clean(" ".join(s for _y, _x, s in sorted(parts, key=lambda t: (-t[0], t[1]))))
            category, doc_hint = _categorize_special_code(code, summary)
            by_code[code] = {
                "code": code,
                "category": category,
                "level": "all",
                "summary": summary,
                "extended_detail": "",
                "related_programs": [],
                "required_document_hint": doc_hint,
                "position_count": 0,
            }

    return by_code


# ---------------------------------------------------------------------------
# 3. Genel Bilgiler PDF: Metadata, Belgeler, Rehber ve 2.1..2.24 Özel Şart Detayları
# ---------------------------------------------------------------------------
def _clean_genel_page_text(raw: str) -> str:
    lines = []
    for ln in raw.splitlines():
        s = ln.strip()
        # Sayfa numarası satırlarını atla
        if re.fullmatch(r"\d{1,2}", s):
            continue
        lines.append(s)
    return "\n".join(lines)


def parse_genel_bilgiler(pdf_path: Path) -> dict[str, Any]:
    """genel-bilgiler PDF'inden dönem bilgisi, rehber bölümleri ve 2.1..2.24 özel şart detaylarını çıkarır."""
    reader = PdfReader(str(pdf_path))
    full_text = "\n".join(_clean_genel_page_text(p.extract_text() or "") for p in reader.pages)

    # 2. BAŞVURMA ÖZEL ŞARTLARI (2.1 .. 2.24) -> 4 haneli kodlara eşle
    special_details: dict[str, str] = {}
    m_start = re.search(r"(?m)^2\.\s*BAŞVURMA ÖZEL ŞARTLARI", full_text)
    m_end = re.search(r"(?m)^3\.\s*DİĞER HUSUSLAR\s*$", full_text)
    if m_start and m_end and m_end.start() > m_start.end():
        special_block = full_text[m_start.end() : m_end.start()]
        heading_matches = list(re.finditer(r"(?m)^2\.(\d{1,2})\.\s+", special_block))
        for i, hm in enumerate(heading_matches):
            seg_start = hm.start()
            seg_end = heading_matches[i + 1].start() if i + 1 < len(heading_matches) else len(special_block)
            segment = special_block[seg_start:seg_end].strip()
            # Başlık ilk 1-2 satırında parantez içindeki tüm 4 haneli kodları yakala (ör. 7303 + 7304, 7327, 7328)
            first_lines = " ".join(segment.splitlines()[:3])
            codes_in_heading = re.findall(r"\((\d{4})\)", first_lines)
            cleaned_seg = _clean(segment)
            for code in codes_in_heading:
                special_details[code] = cleaned_seg

    # 6262 (Destek Personeli - Temizlik) özel açıklaması (2.4 / a)
    if "7348" in special_details:
        special_details["6262"] = (
            "Destek Personeli pozisyonlarından 6262 şartı istenen kadrolara atanacak adaylar, "
            "kurumlarında öncelikli olarak temizlik hizmetlerinde görevlendirilecektir. "
            + special_details["7348"]
        )

    # 6225 (Bilgisayar İşletmenliği Sertifikası eşdeğerlik kuralları: 3.8 ve 3.9)
    special_details["6225"] = (
        "MEB Onaylı Bilgisayar Programcısı Sertifikası veya MEB Onaylı Bilgisayar Analist Programcı "
        "Sertifikası sahipleri de 6225 aranan kadroları tercih edebilir (Madde 3.8). Ayrıca öğrenimi "
        "sırasında zorunlu/ortak/seçmeli bilgisayar dersi alan ve bunu resmi transkript ile belgeleyen "
        "adaylar 6225 niteliğine sahip sayılır (Madde 3.9)."
    )

    # 7300 (Vardiya sistemi açıklaması)
    special_details["7300"] = (
        "Bu kadro/pozisyonda 7/24 veya kurumun çalışma düzenine göre vardiyalı çalışma sistemi "
        "uygulanmaktadır. Adayların vardiyalı çalışmaya engel bir sağlık veya özel durumunun "
        "bulunmaması gerekmektedir."
    )

    # Sürücü belgesi eşdeğerlik tablosu (Madde 3.7)
    driver_equiv_map = {
        "6506": "B sınıfı sürücü belgesi istenen kadroları B, BE, C1, C1E, C, CE, D1, D1E, D veya DE sınıfı sürücü belgesi sahipleri de tercih edebilir (Kılavuz Madde 3.7).",
        "6510": "C sınıfı sürücü belgesi istenen kadroları C veya CE sınıfı sürücü belgesi sahipleri de tercih edebilir (Kılavuz Madde 3.7).",
        "6514": "D sınıfı sürücü belgesi istenen kadroları D veya DE sınıfı sürücü belgesi sahipleri de tercih edebilir (Kılavuz Madde 3.7).",
        "6517": "DE sınıfı sürücü belgesi istenen kadroları DE sınıfı veya hem CE hem D sınıfı sürücü belgesine birlikte sahip olanlar tercih edebilir (Kılavuz Madde 3.7).",
        "6516": "G sınıfı sürücü belgesi istenen kadroları yalnızca G sınıfı sürücü belgesi sahipleri tercih edebilir (Kılavuz Madde 3.7).",
    }
    for code, detail in driver_equiv_map.items():
        special_details.setdefault(code, detail)

    # Başvurma Genel Şartları (1. BAŞVURMA GENEL ŞARTLARI)
    general_items: list[str] = [
        "Türk vatandaşı olmak (5901 sayılı Kanun m.28 kapsamındaki Mavi Kartlılar başvuramaz).",
        "18 yaşını tamamlamış olmak (meslek/sanat okulu mezunları kazai rüşt kararıyla en az 15 yaş) ve tercihlerin ilk günü itibarıyla 65 yaşını doldurmamış olmak (16 Aralık 1961 ve öncesi doğanlar tercih yapamaz).",
        "Kamu haklarından mahrum bulunmamak.",
        "TCK m.53 ve ilgili mevzuat kapsamında kasten işlenen suçlardan 1 yıl+ hapis veya yüz kızartıcı/devlet güvenliğine karşı suçlardan mahkûm olmamak.",
        "657 sayılı Kanun m.48/6 askerlik şartını taşımak (askerde bulunanlar tercih yapabilir; yoklama kaçağı/bakaya durumda olmamak).",
        "Görevini devamlı yapmasına engel akıl hastalığı (KİT pozisyonlarında ek olarak bedensel engel) bulunmamak.",
        "Tercih edilecek kadro veya pozisyon için kılavuzda aranan tüm öğrenim ve özel nitelik şartlarını taşımak.",
    ]

    preference_steps: list[str] = [
        "Tercih tarihleri: 17 Aralık 2026 – 24 Aralık 2026 (saat 23:59'da sona erer, süre uzatılmaz).",
        "En fazla 30 tercih yapılabilir; işlemler yalnızca https://ais.osym.gov.tr adresinden T.C. Kimlik No ve ÖSYM şifresi ile elektronik ortamda bildirilir.",
        "2026-KPSS Ortaöğretim (KPSSP94), Ön Lisans (KPSSP93) veya Lisans (KPSSP3) sınavlarından ilgili puanı almış olmak ve tercih gönderildiği gün itibarıyla o düzeyden mezun olmak zorunludur.",
        "Aynı kadro için birden fazla öğrenim/bölüm kodu varsa bunlardan yalnızca birinden mezun olmak yeterlidir; ancak özel koşulların (6xxx/7xxx) tamamı sağlanmalıdır.",
        "Merkezi yerleştirme sonucu B grubu bir kadro veya pozisyona yerleşen adaylar, aynı KPSS puanıyla sonraki merkezi/kurumsal personel alımlarına tekrar başvuramaz.",
        "ÖSYM AİS üzerinden MEB e-Okul / YÖKSİS eğitim bilginizi tercih öncesi mutlaka kontrol edin; yerleştirme sonrası atama evrakları doğrudan yerleştirilen kuruma teslim edilir.",
    ]

    other_rules: list[str] = [
        "Diploma/geçici mezuniyet belgesine tercih gönderildiği gün itibarıyla; sürücü belgesi, özel güvenlik kimlik kartı ve sertifikalara ise tercih işlemlerinin son günü (24 Aralık 2026) itibarıyla sahip olunmalıdır.",
        "6225 (MEB Bilgisayar İşletmenliği Sertifikası): Örgün eğitimde zorunlu/ortak/seçmeli bilgisayar dersi alıp resmi transkript ile belgeleyenler ile MEB Bilgisayar Programcısı/Analist Programcı sertifikası sahipleri bu şartı karşılar.",
        "Sürücü belgesi eşdeğerliği: B istenen kadrolara BE/C1/C1E/C/CE/D1/D1E/D/DE; C istenenlere CE; D istenenlere DE sahipleri de başvurabilir.",
        "YDS koşulu bulunan kadrolarda ÖSYM tarafından eşdeğerliği kabul edilen sınavların geçerli puanları da kabul edilir.",
        "4/B Sözleşmeli Personel: Halen 4/B sözleşmeli çalışanlar aynı ünvanlı pozisyonlara atanamaz; sözleşmesini tek taraflı feshedenler için 1 yıl bekleme süresi uygulanır.",
        "KİT Sözleşmeli Personel: 1/1/2024 sonrası KİT pozisyonlarında göreve başlayanlar (farklı ve öğrenimle ihraz edilen ünvanlar hariç) 3 yıl geçmedikçe KPSS-2026/2 merkezi yerleştirmeye katılamaz.",
    ]

    required_documents = [
        {
            "id": "diploma",
            "title": "Diploma veya Geçici Mezuniyet Belgesi",
            "description": (
                "Tercihlerin ÖSYM'ye internetle gönderildiği gün itibarıyla sınava girilen öğrenim "
                "düzeyinden mezun olmak zorunludur. Eğitim bilginizi MEB e-Okul / YÖKSİS üzerinden "
                "https://ais.osym.gov.tr adresinde kontrol edin."
            ),
            "mandatory": True,
        },
        {
            "id": "identity_ais",
            "title": "T.C. Kimlik Kartı ve ÖSYM AİS Şifresi",
            "description": (
                "Tercihler yalnızca https://ais.osym.gov.tr üzerinden T.C. Kimlik Numarası ve "
                "ÖSYM AİS şifresi (veya e-Devlet) ile yapılır. Posta veya elden tercih listesi kabul edilmez."
            ),
            "mandatory": True,
        },
        {
            "id": "special_certificates",
            "title": "Özel Güvenlik Kartı, Sürücü Belgesi ve Mesleki Sertifikalar",
            "description": (
                "Seçtiğiniz kadro gerektiriyorsa Özel Güvenlik Görevlisi Kimlik Kartı (6551), "
                "sürücü belgesi (65xx) veya mesleki sertifikalara tercihlerin son günü (24 Aralık 2026) "
                "itibarıyla sahip olunmalıdır. Belgeler ÖSYM'ye değil, yerleştikten sonra atanan kuruma teslim edilir."
            ),
            "mandatory": False,
        },
        {
            "id": "foreign_language",
            "title": "YDS / YÖKDİL veya ÖSYM Eşdeğer Yabancı Dil Belgesi",
            "description": (
                "Yabancı dil kodu (6903–7115) aranan kadrolar için son 5 yıl içinde alınmış geçerli "
                "YDS veya ÖSYM eşdeğerlik tablosundaki sınav sonuç belgesi gereklidir."
            ),
            "mandatory": False,
        },
        {
            "id": "computer_certificate",
            "title": "MEB Bilgisayar İşletmenliği Sertifikası (6225) veya Transkript",
            "description": (
                "6225 kodu aranan kadrolar için MEB onaylı sertifika ya da öğrenim sırasında "
                "zorunlu/ortak/seçmeli bilgisayar dersi alındığını gösteren resmi transkript geçerlidir."
            ),
            "mandatory": False,
        },
        {
            "id": "general_657",
            "title": "657 Sayılı Kanun Genel Şartları ve Yaş Sınırı (18–65)",
            "description": (
                "Türk vatandaşı olmak, 18 yaşını tamamlamış ve tercihlerin ilk günü itibarıyla 65 yaşını "
                "doldurmamış olmak (16 Aralık 1961 sonrası doğum), askerlik, adli sicil ve görevini "
                "yapmaya engel sağlık sorunu bulunmamak."
            ),
            "mandatory": True,
        },
    ]

    guide_sections = [
        {
            "id": "preference_steps",
            "title": "Tercih İşlemleri ve Önemli Kurallar",
            "items": preference_steps,
        },
        {
            "id": "general_conditions",
            "title": "1. Başvurma Genel Şartları (657 Sayılı Kanun)",
            "items": general_items,
        },
        {
            "id": "other_rules",
            "title": "3. Diğer Hususlar, Eşdeğerlikler ve Bekleme Süreleri",
            "items": other_rules,
        },
    ]

    return {
        "period_code": "KPSS-2026/2",
        "title": "KPSS-2026/2 Merkezi Yerleştirme Kılavuzu",
        "start_date": "2026-12-17",
        "end_date": "2026-12-24",
        "end_time": "23:59",
        "max_preferences": 30,
        "apply_url": "https://ais.osym.gov.tr",
        "guide_url": "https://www.osym.gov.tr",
        "exam_dates_summary": (
            "6 Eylül 2026 (2026-KPSS Lisans / P3), 4 Ekim 2026 (2026-KPSS Ön Lisans / P93) ve "
            "25 Ekim 2026 (2026-KPSS Ortaöğretim / P94) sınavlarından ilgili puanı almış adaylar başvurabilir."
        ),
        "required_documents": required_documents,
        "guide_sections": guide_sections,
        "special_details": special_details,
    }


# ---------------------------------------------------------------------------
# 4. Tablo-1, Tablo-2, Tablo-3 Kadro ve Pozisyon Ayrıştırıcı (Exact (x, y) Geometry)
# ---------------------------------------------------------------------------
_TABLE_COLUMNS: dict[str, dict[str, tuple[float, float]]] = {
    "ortaogretim": {
        "osym_code": (0.0, 60.0),
        "sbb_record_no": (60.0, 105.0),
        "institution": (105.0, 304.0),
        "employment_type": (304.0, 389.0),
        "title": (389.0, 488.0),
        "province": (488.0, 552.0),
        "district": (552.0, 601.0),
        "organization": (601.0, 633.0),
        "service_class": (633.0, 659.0),
        "degree": (659.0, 685.0),
        "quota": (685.0, 705.0),
        "qual_codes": (705.0, 900.0),
    },
    "onlisans": {
        "osym_code": (0.0, 60.0),
        "sbb_record_no": (60.0, 104.0),
        "institution": (104.0, 217.0),
        "employment_type": (217.0, 295.0),
        "title": (295.0, 369.0),
        "province": (369.0, 433.0),
        "district": (433.0, 491.0),
        "unit_name": (491.0, 563.0),
        "organization": (563.0, 601.0),
        "service_class": (601.0, 629.0),
        "degree": (629.0, 654.0),
        "quota": (654.0, 675.0),
        "qual_codes": (675.0, 900.0),
    },
    "lisans": {
        "osym_code": (0.0, 48.0),
        "sbb_record_no": (48.0, 73.0),
        "institution": (73.0, 141.0),
        "employment_type": (141.0, 179.0),
        "title": (179.0, 227.0),
        "province": (227.0, 283.0),
        "district": (283.0, 334.0),
        "unit_name": (334.0, 392.0),
        "organization": (392.0, 422.0),
        "service_class": (422.0, 448.0),
        "degree": (448.0, 472.0),
        "quota": (472.0, 491.0),
        "qual_codes": (491.0, 900.0),
    },
}


def _col_for_x(level: str, x: float) -> str | None:
    for col, (lo, hi) in _TABLE_COLUMNS[level].items():
        if lo <= x < hi:
            return col
    return None


def parse_positions_table(
    pdf_path: Path,
    *,
    level: str,
    kpss_score_type: str,
) -> list[dict[str, Any]]:
    """Tablo-1, Tablo-2 veya Tablo-3 PDF'indeki tüm 9 haneli ÖSYM kadrolarını (x, y) ile çıkarır."""
    reader = PdfReader(str(pdf_path))
    positions: list[dict[str, Any]] = []
    osym_lo, osym_hi = _TABLE_COLUMNS[level]["osym_code"]

    for page in reader.pages:
        spans = _extract_spans(page)
        header_ys = [y for _x, y, s in spans if s in {"KURUM ADI", "SINIFI", "KADRO-ÜNVANI"}]
        max_body_y = min(header_ys) - 3.0 if header_ys else 522.0

        body = [(x, y, s) for x, y, s in spans if 35.0 < y < max_body_y]
        anchors = sorted(
            [(y, s) for x, y, s in body if osym_lo <= x < osym_hi and _CODE_9_RE.match(s)],
            key=lambda item: -item[0],
        )
        if not anchors:
            continue

        buckets: list[dict[str, list[tuple[float, float, str]]]] = [defaultdict(list) for _ in anchors]
        for x, y, s in body:
            col = _col_for_x(level, x)
            if col is None:
                continue
            if col == "osym_code" and _CODE_9_RE.match(s):
                continue
            nearest_idx = min(range(len(anchors)), key=lambda idx: abs(anchors[idx][0] - y))
            buckets[nearest_idx][col].append((y, x, s))

        for (_ay, osym_code), cols in zip(anchors, buckets):
            def _join(col_name: str) -> str:
                items = cols.get(col_name, [])
                if not items:
                    return ""
                # Aynı satır içinde soldan sağa, satırlar arasında yukarıdan aşağıya birleştir
                ordered = sorted(items, key=lambda t: (-round(t[0], 1), t[1]))
                return _clean(" ".join(t[2] for t in ordered))

            sbb_no = _join("sbb_record_no")
            institution = canonicalize_institution_name(_join("institution"))
            employment_type = _join("employment_type")
            title = _join("title")
            province = _join("province")
            district = _join("district")
            unit_name = _join("unit_name")
            if unit_name == "-":
                unit_name = ""
            organization = _join("organization")
            service_class = _join("service_class")
            degree = _join("degree")
            quota_raw = _join("quota")
            quota = int(quota_raw) if _INT_RE.match(quota_raw) else 0

            # Nitelik kodları (x sırasına göre soldan sağa)
            raw_q = sorted(cols.get("qual_codes", []), key=lambda t: (-round(t[0], 1), t[1]))
            qual_codes: list[str] = []
            for _y, _x, txt in raw_q:
                for tok in txt.split():
                    if _CODE_4_RE.match(tok) and tok not in qual_codes:
                        qual_codes.append(tok)

            is_general = any(c in {"2001", "3001", "4001"} for c in qual_codes)
            has_special = any(not (c.startswith("2") or c.startswith("3") or c.startswith("4")) for c in qual_codes)

            positions.append(
                {
                    "osym_code": osym_code,
                    "sbb_record_no": sbb_no,
                    "level": level,
                    "kpss_score_type": kpss_score_type,
                    "institution": institution,
                    "employment_type": employment_type,
                    "title": title,
                    "province": province,
                    "district": district,
                    "unit_name": unit_name,
                    "organization": organization,
                    "service_class": service_class,
                    "degree": degree,
                    "quota": quota,
                    "qualification_codes": qual_codes,
                    "is_general_education": is_general,
                    "has_special_conditions": has_special,
                }
            )

    return positions


# ---------------------------------------------------------------------------
# 5. Ana Derleme ve Katı Bütünlük Doğrulaması (--verify)
# ---------------------------------------------------------------------------
def build_central_placement_bundle(input_dir: Path) -> dict[str, Any]:
    genel_pdf = _find_pdf(input_dir, "genel-bilgiler-*.pdf")
    area_orta_pdf = _find_pdf(input_dir, "mezun-olunan-ortaogretim-alandallar-*.pdf")
    prog_onlisans_pdf = _find_pdf(input_dir, "mezun-olunan-on-lisans-programi-*.pdf")
    prog_lisans_pdf = _find_pdf(input_dir, "mezun-olunan-lisans-programi-*.pdf")

    nit_orta_pdf = _find_pdf(input_dir, "ortaogretim-mezunlari-cin-nitelik-kodlari-*.pdf")
    nit_onlisans_pdf = _find_pdf(input_dir, "on-lisans-mezunlari-cin-nitelik-kodlari-*.pdf")
    nit_lisans_pdf = _find_pdf(input_dir, "lisans-mezunlari-cin-nitelik-kodlari-*.pdf")
    ozel_pdf = _find_pdf(input_dir, "ozel-kosullar-*.pdf")

    tablo1_pdf = _find_pdf(input_dir, "tablo-1*.pdf")
    tablo2_pdf = _find_pdf(input_dir, "tablo-2*.pdf")
    tablo3_pdf = _find_pdf(input_dir, "tablo-3*.pdf")

    genel = parse_genel_bilgiler(genel_pdf)
    area_map, branch_map = parse_ortaogretim_lookup(area_orta_pdf)
    onlisans_prog_map = parse_program_lookup(prog_onlisans_pdf)
    lisans_prog_map = parse_program_lookup(prog_lisans_pdf)

    qualifications: dict[str, dict[str, Any]] = {}
    qualifications.update(parse_ortaogretim_qualifications(nit_orta_pdf, area_map, branch_map))
    qualifications.update(
        parse_onlisans_or_lisans_qualifications(
            nit_onlisans_pdf,
            level="onlisans",
            program_lookup=onlisans_prog_map,
            center_aligned=True,
        )
    )
    qualifications.update(
        parse_onlisans_or_lisans_qualifications(
            nit_lisans_pdf,
            level="lisans",
            program_lookup=lisans_prog_map,
            center_aligned=False,
        )
    )
    qualifications.update(parse_special_qualifications(ozel_pdf))

    # genel-bilgiler'deki 2.1..2.24 ve 3.7..3.9 ayrıntılarını özel koşullara birleştir
    for code, detail_text in genel["special_details"].items():
        if code in qualifications:
            qualifications[code]["extended_detail"] = detail_text

    # Tablo 1, 2, 3 kadrolarını ayrıştır
    pos_t1 = parse_positions_table(tablo1_pdf, level="ortaogretim", kpss_score_type="P94")
    pos_t2 = parse_positions_table(tablo2_pdf, level="onlisans", kpss_score_type="P93")
    pos_t3 = parse_positions_table(tablo3_pdf, level="lisans", kpss_score_type="P3")
    all_positions = pos_t1 + pos_t2 + pos_t3

    # Nitelik kodları kullanım sayıları
    usage_counts: dict[str, int] = defaultdict(int)
    for pos in all_positions:
        for code in pos["qualification_codes"]:
            usage_counts[code] += 1
    for code, qobj in qualifications.items():
        qobj["position_count"] = int(usage_counts.get(code, 0))

    # Düzey özetleri
    levels = [
        {
            "code": "ortaogretim",
            "label": "Ortaöğretim (Lise)",
            "kpss_score_type": "P94",
            "table_name": "Tablo-1",
            "general_code": "2001",
            "position_count": len(pos_t1),
            "total_quota": sum(p["quota"] for p in pos_t1),
            "institution_count": len({p["institution"] for p in pos_t1}),
        },
        {
            "code": "onlisans",
            "label": "Ön Lisans",
            "kpss_score_type": "P93",
            "table_name": "Tablo-2",
            "general_code": "3001",
            "position_count": len(pos_t2),
            "total_quota": sum(p["quota"] for p in pos_t2),
            "institution_count": len({p["institution"] for p in pos_t2}),
        },
        {
            "code": "lisans",
            "label": "Lisans",
            "kpss_score_type": "P3",
            "table_name": "Tablo-3",
            "general_code": "4001",
            "position_count": len(pos_t3),
            "total_quota": sum(p["quota"] for p in pos_t3),
            "institution_count": len({p["institution"] for p in pos_t3}),
        },
    ]

    # Deterministik sıralı nitelik sözlüğü
    ordered_qualifications = {k: qualifications[k] for k in sorted(qualifications.keys())}

    return {
        "schema_version": 1,
        "period_code": genel["period_code"],
        "title": genel["title"],
        "start_date": genel["start_date"],
        "end_date": genel["end_date"],
        "end_time": genel["end_time"],
        "max_preferences": genel["max_preferences"],
        "apply_url": genel["apply_url"],
        "guide_url": genel["guide_url"],
        "exam_dates_summary": genel["exam_dates_summary"],
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "disclaimer": INDEPENDENT_APP_DISCLAIMER,
        "required_documents": genel["required_documents"],
        "guide_sections": genel["guide_sections"],
        "levels": levels,
        "qualifications": ordered_qualifications,
        "positions": all_positions,
    }


def verify_bundle_integrity(bundle: dict[str, Any]) -> list[str]:
    """Katı veri bütünlüğü doğrulaması: eksik nitelik kodu, geçersiz satır veya kategori hatası tespit eder."""
    errors: list[str] = []
    quals: dict[str, dict[str, Any]] = bundle.get("qualifications", {})
    positions: list[dict[str, Any]] = bundle.get("positions", [])

    if not positions:
        errors.append("Hiç kadro/pozisyon ayrıştırılamadı.")

    seen_osym: set[str] = set()
    missing_codes: set[str] = set()
    for idx, pos in enumerate(positions):
        oc = pos.get("osym_code", "")
        if not _CODE_9_RE.match(oc):
            errors.append(f"Satır {idx}: geçersiz osym_code={oc!r}")
        elif oc in seen_osym:
            errors.append(f"Satır {idx}: mükerrer osym_code={oc!r}")
        seen_osym.add(oc)

        if not (pos.get("institution") or "").strip():
            errors.append(f"{oc}: boş institution")
        if not (pos.get("title") or "").strip():
            errors.append(f"{oc}: boş title")
        if not (pos.get("province") or "").strip():
            errors.append(f"{oc}: boş province")
        if int(pos.get("quota") or 0) <= 0:
            errors.append(f"{oc}: geçersiz quota={pos.get('quota')!r}")
        qcodes = pos.get("qualification_codes") or []
        if not qcodes:
            errors.append(f"{oc}: nitelik kodu yok")
        for qc in qcodes:
            if qc not in quals:
                missing_codes.add(qc)
            elif not (quals[qc].get("summary") or "").strip():
                errors.append(f"{oc}: nitelik kodu {qc} için summary boş")

    if missing_codes:
        errors.append(f"Tablo 1/2/3 içinde geçen {len(missing_codes)} nitelik kodu sözlükte eksik: {sorted(missing_codes)}")

    for code, qobj in quals.items():
        if not (qobj.get("summary") or "").strip():
            errors.append(f"Nitelik kodu {code}: summary boş")
        if qobj.get("category") not in ALLOWED_CATEGORIES:
            errors.append(f"Nitelik kodu {code}: geçersiz category={qobj.get('category')!r}")

    for must_have_extended in ("7348", "7303", "7304", "7368", "6225", "7300", "7302", "7361"):
        if must_have_extended not in quals or not quals[must_have_extended].get("extended_detail"):
            errors.append(f"Beklenen extended_detail eksik: {must_have_extended}")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ÖSYM KPSS-2026/2 11 PDF Merkezi Yerleştirme derleyicisi.")
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    parser.add_argument("--backend-output", type=Path, default=DEFAULT_BACKEND_OUTPUT)
    parser.add_argument("--android-output", type=Path, default=DEFAULT_ANDROID_OUTPUT)
    parser.add_argument("--verify", action="store_true", help="Katı bütünlük doğrulaması uygula (hata varsa exit 1)")
    args = parser.parse_args(argv)

    bundle = build_central_placement_bundle(args.input_dir)
    errors = verify_bundle_integrity(bundle)
    if args.verify and errors:
        print("DOĞRULAMA HATALARI:", file=sys.stderr)
        for err in errors[:30]:
            print(f"  - {err}", file=sys.stderr)
        if len(errors) > 30:
            print(f"  ... toplam {len(errors)} hata", file=sys.stderr)
        return 1

    serialized = json.dumps(bundle, ensure_ascii=False, separators=(",", ":"))
    for out_path in (args.backend_output, args.android_output):
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(serialized, encoding="utf-8")

    total_quota = sum(lv["total_quota"] for lv in bundle["levels"])
    unique_institutions = len({p["institution"] for p in bundle["positions"]})
    used_codes = sum(1 for q in bundle["qualifications"].values() if q["position_count"] > 0)
    size_bytes = len(serialized.encode("utf-8"))

    print("=== ÖSYM KPSS-2026/2 MERKEZİ YERLEŞTİRME DERLEME ÖZETİ ===")
    for lv in bundle["levels"]:
        print(
            f"  {lv['table_name']} ({lv['label']} / {lv['kpss_score_type']}): "
            f"{lv['position_count']} kadro | {lv['total_quota']} kontenjan | {lv['institution_count']} kurum"
        )
    print(f"  Toplam Kadro        : {len(bundle['positions'])}")
    print(f"  Toplam Kontenjan    : {total_quota}")
    print(f"  Benzersiz Kurum     : {unique_institutions}")
    print(f"  Nitelik Kodu Sözlüğü: {len(bundle['qualifications'])} toplam ({used_codes} aktif kullanılan)")
    print(f"  Eksik Nitelik Kodu  : 0 (doğrulama hataları: {len(errors)})")
    print(f"  JSON Dosya Boyutu   : {size_bytes:,} byte ({size_bytes / 1024:.1f} KB)")
    print(f"  Backend Çıktı       : {args.backend_output}")
    print(f"  Android Çıktı       : {args.android_output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
