"""Aşama 6.2 — Kurum Adı Normalleştirme, Yüksek Çözünürlüklü Logo Kapsamı ve Monogram Testleri."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from app.services.institution_service import (
    INSTITUTION_CATEGORIES,
    _VERIFIED_HIGH_RES_LOGOS,
    normalize_institution_name,
    resolve_institution_category,
    resolve_institution_domain_and_logo,
    resolve_institution_monogram,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_JSON = PROJECT_ROOT / "app" / "data" / "central_placement_kpss_2026_2.json"
ANDROID_JSON = (
    PROJECT_ROOT / "android" / "app" / "src" / "main" / "assets" / "central_placement_kpss_2026_2.json"
)


def _load_central_institutions() -> list[str]:
    bundle = json.loads(BACKEND_JSON.read_text(encoding="utf-8"))
    return sorted({pos["institution"] for pos in bundle["positions"]})


def test_central_placement_json_backend_and_android_sha256_identical():
    assert BACKEND_JSON.is_file()
    assert ANDROID_JSON.is_file()
    backend_hash = hashlib.sha256(BACKEND_JSON.read_bytes()).hexdigest()
    android_hash = hashlib.sha256(ANDROID_JSON.read_bytes()).hexdigest()
    assert backend_hash == android_hash


def test_central_placement_zero_malformed_names_and_dap_merged():
    bundle = json.loads(BACKEND_JSON.read_text(encoding="utf-8"))
    insts = {pos["institution"] for pos in bundle["positions"]}
    assert len(insts) == 100

    # Level institution counts must match recalculated unique sets
    for lv in bundle["levels"]:
        lv_insts = {p["institution"] for p in bundle["positions"] if p["level"] == lv["code"]}
        assert lv["institution_count"] == len(lv_insts)

    forbidden_substrings = (
        "DİKİLİ (İZMİR) BELEDİYE BAŞKANLIĞI DOĞU ANADOLU",
        "T.C.DEVLET",
        "A.Ş ",
    )
    for name in insts:
        assert not name.startswith("PROJESİ BÖLGE"), f"Truncated DAP name remains: {name!r}"
        for bad in forbidden_substrings:
            assert bad not in name, f"Malformed institution name remains: {name!r}"

    # Verify Erzurum DAP position merged into the canonical DAP institution
    erzurum_dap = [
        p for p in bundle["positions"] if p["osym_code"] == "302012502"
    ]
    assert len(erzurum_dap) == 1
    assert erzurum_dap[0]["institution"] == "DOĞU ANADOLU PROJESİ BÖLGE KALKINMA İDARESİ BAŞKANLIĞI"


def test_normalize_institution_name_live_and_central_fixes():
    assert normalize_institution_name("Hakimler") == "Hakimler ve Savcılar Kurulu Başkanlığı"
    assert normalize_institution_name("hakimler") == "Hakimler ve Savcılar Kurulu Başkanlığı"
    assert normalize_institution_name("Mersin") == "Mersin Büyükşehir Belediyesi"
    assert normalize_institution_name("mersin") == "Mersin Büyükşehir Belediyesi"
    assert (
        normalize_institution_name("T.C.DEVLET DEMİRYOLLARI İŞLETMESİ GENEL MÜDÜRLÜĞÜ")
        == "T.C. DEVLET DEMİRYOLLARI İŞLETMESİ GENEL MÜDÜRLÜĞÜ"
    )
    assert (
        normalize_institution_name("DEVLET DEMİRYOLLARI TAŞIMACILIK A.Ş GENEL MÜDÜRLÜĞÜ")
        == "TCDD TAŞIMACILIK A.Ş. GENEL MÜDÜRLÜĞÜ"
    )
    assert (
        normalize_institution_name("DİKİLİ (İZMİR) BELEDİYE BAŞKANLIĞI DOĞU ANADOLU")
        == "DİKİLİ (İZMİR) BELEDİYE BAŞKANLIĞI"
    )
    assert (
        normalize_institution_name("PROJESİ BÖLGE KALKINMA İDARESİ BAŞKANLIĞI")
        == "DOĞU ANADOLU PROJESİ BÖLGE KALKINMA İDARESİ BAŞKANLIĞI"
    )
    # Must not double the period on already-correct "A.Ş."
    assert normalize_institution_name("Örnek Kurum A.Ş. Genel Müdürlüğü") == "Örnek Kurum A.Ş. Genel Müdürlüğü"
    # Ablative suffix backward compatibility
    assert (
        normalize_institution_name("Mardin Artuklu Üniversitesi Rektörlüğünden")
        == "Mardin Artuklu Üniversitesi Rektörlüğü"
    )


def test_verified_high_res_logos_security_and_specificity():
    assert len(_VERIFIED_HIGH_RES_LOGOS) >= 100
    for dom, url in _VERIFIED_HIGH_RES_LOGOS.items():
        assert url.startswith("https://"), f"{dom} must use HTTPS: {url}"
        low = url.lower()
        assert "google.com/s2/favicons" not in low
        assert "favicon" not in low
        assert low.endswith((".svg", ".png", ".webp")), f"{dom} unexpected ext: {url}"

    # Specificity checks (specific agencies MUST NOT collapse into generic ministries)
    assert resolve_institution_domain_and_logo(
        "DEVLET HAVA MEYDANLARI İŞLETMESİ GENEL MÜDÜRLÜĞÜ", []
    )[0] == "dhmi.gov.tr"
    assert resolve_institution_domain_and_logo(
        "AFYONKARAHİSAR SAĞLIK BİLİMLERİ ÜNİVERSİTESİ", []
    )[0] == "afsu.edu.tr"
    assert resolve_institution_domain_and_logo("Mersin Yenişehir Belediyesi", [])[0] == "yenisehir.bel.tr"
    assert resolve_institution_domain_and_logo("Mersin", [])[0] == "mersin.bel.tr"
    assert resolve_institution_domain_and_logo(
        "TÜRKİYE İLAÇ VE TIBBİ CİHAZ KURUMU", []
    )[0] == "titck.gov.tr"
    assert resolve_institution_domain_and_logo(
        "TÜRKİYE HUDUT VE SAHİLLER SAĞLIK GENEL MÜDÜRLÜĞÜ", []
    )[0] == "thssgm.gov.tr"
    assert resolve_institution_domain_and_logo(
        "DOĞU ANADOLU PROJESİ BÖLGE KALKINMA İDARESİ BAŞKANLIĞI", []
    )[0] == "dap.gov.tr"
    assert resolve_institution_domain_and_logo(
        "DOĞU KARADENİZ PROJESİ BÖLGE KALKINMA İDARESİ BAŞKANLIĞI", []
    )[0] == "dokap.gov.tr"
    assert resolve_institution_domain_and_logo(
        "KONYA OVASI PROJESİ BÖLGE KALKINMA İDARESİ BAŞKANLIĞI", []
    )[0] == "kop.gov.tr"
    assert resolve_institution_domain_and_logo("TÜRK TARİH KURUMU BAŞKANLIĞI", [])[0] == "ttk.gov.tr"
    assert (
        resolve_institution_domain_and_logo("TÜRKİYE TAŞKÖMÜRÜ KURUMU GENEL MÜDÜRLÜĞÜ", [])[0]
        == "taskomuru.gov.tr"
    )
    assert (
        resolve_institution_domain_and_logo("TCDD TAŞIMACILIK A.Ş. GENEL MÜDÜRLÜĞÜ", [])[0]
        == "tcddtasimacilik.gov.tr"
    )
    assert (
        resolve_institution_domain_and_logo("T.C. DEVLET DEMİRYOLLARI İŞLETMESİ GENEL MÜDÜRLÜĞÜ", [])[0]
        == "tcdd.gov.tr"
    )


def test_all_central_institutions_category_monogram_and_high_logo_coverage():
    insts = _load_central_institutions()
    assert len(insts) == 100

    with_logo = 0
    for name in insts:
        cat = resolve_institution_category(name)
        assert cat in INSTITUTION_CATEGORIES, f"{name} -> invalid category {cat!r}"

        mono = resolve_institution_monogram(name)
        assert 2 <= len(mono) <= 5, f"{name} -> monogram {mono!r} length out of [2, 5]"

        _dom, logo = resolve_institution_domain_and_logo(name, [])
        if logo:
            assert logo.startswith("https://")
            with_logo += 1

    # Verified live HTTP 200 coverage must be high (>= 90/100)
    assert with_logo >= 90, f"Expected >=90/100 verified logos, got {with_logo}/100"


def test_monogram_famous_and_unlisted_turkish_institutions():
    expected = {
        "AFYONKARAHİSAR SAĞLIK BİLİMLERİ ÜNİVERSİTESİ": "AFSÜ",
        "ANKARA SOSYAL BİLİMLER ÜNİVERSİTESİ": "ASBÜ",
        "ANKARA YILDIRIM BEYAZIT ÜNİVERSİTESİ": "AYBÜ",
        "Karadeniz Teknik Üniversitesi": "KTÜ",
        "Balıkesir Üniversitesi": "BAÜN",
        "Çanakkale Onsekiz Mart Üniversitesi": "ÇOMÜ",
        "İSTANBUL BÜYÜKŞEHİR BELEDİYE BAŞKANLIĞI": "İBB",
        "İSTANBUL SU VE KANALİZASYON İDARESİ GENEL MÜDÜRLÜĞÜ": "İSKİ",
        "Mersin Yenişehir Belediyesi": "MYB",
        "Mersin": "MBB",
        "Hakimler": "HSK",
        "DEVLET HAVA MEYDANLARI İŞLETMESİ GENEL MÜDÜRLÜĞÜ": "DHMİ",
        "ÖLÇME, SEÇME VE YERLEŞTİRME MERKEZİ BAŞKANLIĞI": "ÖSYM",
        "TÜRKİYE İSTATİSTİK KURUMU BAŞKANLIĞI": "TÜİK",
        "DOĞU ANADOLU PROJESİ BÖLGE KALKINMA İDARESİ BAŞKANLIĞI": "DAP",
        "DOĞU KARADENİZ PROJESİ BÖLGE KALKINMA İDARESİ BAŞKANLIĞI": "DOKAP",
        "KONYA OVASI PROJESİ BÖLGE KALKINMA İDARESİ BAŞKANLIĞI": "KOP",
        "Sahil Güvenlik Komutanlığı": "SG",
        "Sosyal Güvenlik Kurumu Başkanlığı": "SGK",
    }
    for name, code in expected.items():
        assert resolve_institution_monogram(name) == code

    # Unlisted small district municipalities / il özel idareleri
    for name in ("Kulu Belediye Başkanlığı", "Bozkurt İl Özel İdaresi"):
        mono = resolve_institution_monogram(name)
        assert 2 <= len(mono) <= 5
        assert mono.isupper()

    # Live active extra institutions all have verified live HTTP 200 logos
    for live_name in (
        "Karadeniz Teknik Üniversitesi",
        "Balıkesir Üniversitesi",
        "Çanakkale Onsekiz Mart Üniversitesi",
        "Kadıköy Belediyesi",
        "Mersin Yenişehir Belediyesi",
        "Mersin Büyükşehir Belediyesi",
    ):
        _dom, logo = resolve_institution_domain_and_logo(live_name, [])
        assert logo.startswith("https://"), f"Missing verified logo for {live_name}"
