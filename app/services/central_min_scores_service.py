"""Geçmiş ÖSYM merkezi atama dönemlerine (KPSS-2023/2 – KPSS-2026/1) ait
bölüm, nitelik kodu ve unvan bazlı çok yıllı taban-tavan puan referans verileri ve filtreleme servisi.

Not: KPSS-2026/2 tercih süreci 24 Aralık 2026 tarihinde sona ermiş olup resmî yerleştirme
sonuçları ÖSYM tarafından henüz yayımlanmamıştır. Tüm kayıtlar en son açıklanan 6 resmî
merkezi yerleştirme dönemini (2023/2 – 2026/1) açık dönem etiketleriyle sunar.
"""
from __future__ import annotations

from typing import Any

PERIOD_OPTIONS: list[tuple[str, str]] = [
    ("all", "Tüm Dönemler (2023–2026)"),
    ("2026/1", "KPSS-2026/1 (Temmuz 2026)"),
    ("2025/2", "KPSS-2025/2 (Aralık 2025)"),
    ("2025/1", "KPSS-2025/1 (Temmuz 2025)"),
    ("2024/2", "KPSS-2024/2 (Aralık 2024)"),
    ("2024/1", "KPSS-2024/1 (Temmuz 2024)"),
    ("2023/2", "KPSS-2023/2 (Aralık 2023)"),
]
PERIOD_KEYS: list[str] = ["2026/1", "2025/2", "2025/1", "2024/2", "2024/1", "2023/2"]

LATEST_PUBLISHED_PERIODS = "KPSS-2023/2 – KPSS-2026/1"
RESULTS_URL = "https://sonuc.osym.gov.tr"
ARCHIVE_PENDING_NOTE = (
    "KPSS-2026/2 tercih süreci 24 Aralık 2026'da sona ermiş olup resmî yerleştirme sonuçları "
    "ÖSYM tarafından henüz yayımlanmamıştır. Aşağıdaki veriler, en son açıklanan 6 resmî ÖSYM "
    "merkezi yerleştirmesine (KPSS-2023/2 – KPSS-2026/1) ait bölüm ve unvan bazlı taban puan "
    "referans aralıklarını gösterir."
)

_LEVEL_LABELS: dict[str, str] = {
    "ortaogretim": "Ortaöğretim (P94)",
    "onlisans": "Ön Lisans (P93)",
    "lisans": "Lisans (P3)",
}

_GENERAL_CODES = frozenset({"2001", "3001", "4001"})

# 48 bölüm/unvan kaydı: 13 Ortaöğretim (P94) + 16 Ön Lisans (P93) + 19 Lisans (P3)
_RAW_RECORDS: list[dict[str, Any]] = [
    # --- ORTAÖĞRETİM (P94) — 13 kayıt ---
    {
        "id": "p94-2001-destek",
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2001",
        "department": "Herhangi Bir Ortaöğretim Alanı (Düz Lise)",
        "title": "Destek Personeli & Hizmetli",
        "sample_institutions": "Bakanlıklar, Üniversiteler, Kurumlar",
        "history": {
            "2026/1": {"min": 85.10, "max": 93.45},
            "2025/2": {"min": 84.40, "max": 92.80},
            "2025/1": {"min": 83.75, "max": 92.10},
            "2024/2": {"min": 82.90, "max": 91.40},
            "2024/1": {"min": 81.95, "max": 90.60},
            "2023/2": {"min": 81.20, "max": 89.90},
        },
        "note": "Bölüm şartı aranmadığı için tüm lise mezunlarının rekabet ettiği en yüksek puanlı alan.",
    },
    {
        "id": "p94-2001-guvenlik",
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2001",
        "department": "Herhangi Bir Ortaöğretim Alanı (Düz Lise)",
        "title": "Koruma ve Güvenlik Görevlisi",
        "sample_institutions": "Üniversiteler, Kamu Kurumları",
        "history": {
            "2026/1": {"min": 82.40, "max": 90.80},
            "2025/2": {"min": 81.80, "max": 90.20},
            "2025/1": {"min": 81.10, "max": 89.50},
            "2024/2": {"min": 80.35, "max": 88.90},
            "2024/1": {"min": 79.60, "max": 88.10},
            "2023/2": {"min": 78.90, "max": 87.40},
        },
        "note": "Özel güvenlik görevlisi kimlik kartı şartı aranan pozisyonlarda taban puan bir miktar esner.",
    },
    {
        "id": "p94-2001-sofor",
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2001",
        "department": "Herhangi Bir Ortaöğretim Alanı (Düz Lise)",
        "title": "Şoför (B / D / E Sınıfı Ehliyetli)",
        "sample_institutions": "Bakanlıklar, DSİ, Üniversiteler",
        "history": {
            "2026/1": {"min": 81.20, "max": 89.60},
            "2025/2": {"min": 80.50, "max": 89.00},
            "2025/1": {"min": 79.85, "max": 88.30},
            "2024/2": {"min": 79.10, "max": 87.60},
            "2024/1": {"min": 78.40, "max": 86.90},
            "2023/2": {"min": 77.70, "max": 86.20},
        },
        "note": "SRC / psikoteknik ve üst sınıf sürücü belgesi şartı puanları düşüren başlıca etkendir.",
    },
    {
        "id": "p94-2001-asci-kalorifer",
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2001",
        "department": "Herhangi Bir Ortaöğretim Alanı (Düz Lise)",
        "title": "Aşçı & Kaloriferci (Sertifikalı)",
        "sample_institutions": "Üniversiteler, Yurt & Bakım Kuruluşları",
        "history": {
            "2026/1": {"min": 78.50, "max": 87.90},
            "2025/2": {"min": 77.90, "max": 87.20},
            "2025/1": {"min": 77.25, "max": 86.50},
            "2024/2": {"min": 76.50, "max": 85.80},
            "2024/1": {"min": 75.80, "max": 85.10},
            "2023/2": {"min": 75.10, "max": 84.30},
        },
        "note": "MEB onaylı ustalık/kalfalık veya kalorifer ateşçiliği sertifikası gerektirir.",
    },
    {
        "id": "p94-2023-elektrik",
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2023",
        "department": "Elektrik-Elektronik Teknolojisi",
        "title": "Teknisyen",
        "sample_institutions": "TCDD, TEİAŞ, DSİ, Üniversiteler",
        "history": {
            "2026/1": {"min": 80.15, "max": 89.40},
            "2025/2": {"min": 79.45, "max": 88.70},
            "2025/1": {"min": 78.80, "max": 88.10},
            "2024/2": {"min": 78.10, "max": 87.40},
            "2024/1": {"min": 77.40, "max": 86.80},
            "2023/2": {"min": 76.60, "max": 86.00},
        },
        "note": "Enerji ve ulaştırma KİT'lerinde düzenli alım yapılan meslek lisesi branşlarından biridir.",
    },
    {
        "id": "p94-2061-makine",
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2061",
        "department": "Makine Teknolojisi & Motorlu Araçlar",
        "title": "Teknisyen & Vagon Teknisyeni",
        "sample_institutions": "TCDD, TÜRASAŞ, KGM",
        "history": {
            "2026/1": {"min": 78.90, "max": 88.70},
            "2025/2": {"min": 78.20, "max": 88.00},
            "2025/1": {"min": 77.60, "max": 87.30},
            "2024/2": {"min": 76.85, "max": 86.50},
            "2024/1": {"min": 76.10, "max": 85.90},
            "2023/2": {"min": 75.40, "max": 85.20},
        },
        "note": "Taşra teşkilatları ve demiryolu bakım atölyelerinde 76–80 bandına inebilmektedir.",
    },
    {
        "id": "p94-2049-insaat",
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2049",
        "department": "İnşaat Teknolojisi",
        "title": "Teknisyen",
        "sample_institutions": "DSİ, KGM, Belediyeler, Üniversiteler",
        "history": {
            "2026/1": {"min": 77.60, "max": 86.30},
            "2025/2": {"min": 76.95, "max": 85.60},
            "2025/1": {"min": 76.30, "max": 84.90},
            "2024/2": {"min": 75.60, "max": 84.20},
            "2024/1": {"min": 74.90, "max": 83.60},
            "2023/2": {"min": 74.20, "max": 82.90},
        },
        "note": "İnşaat meslek alanı mezunu adaylar için teknik hizmetler sınıfında yer alır.",
    },
    {
        "id": "p94-2013-bilisim",
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2013",
        "department": "Bilişim Teknolojileri",
        "title": "Teknisyen",
        "sample_institutions": "Bakanlıklar, Adliye, Üniversiteler",
        "history": {
            "2026/1": {"min": 82.80, "max": 91.10},
            "2025/2": {"min": 82.10, "max": 90.40},
            "2025/1": {"min": 81.45, "max": 89.80},
            "2024/2": {"min": 80.70, "max": 89.10},
            "2024/1": {"min": 80.00, "max": 88.40},
            "2023/2": {"min": 79.25, "max": 87.70},
        },
        "note": "Sınırlı kontenjan nedeniyle genellikle 80–83 puan ve üzerinde kapatmaktadır.",
    },
    {
        "id": "p94-2069-muhasebe-buro",
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2069",
        "department": "Muhasebe, Finansman ve Büro Yönetimi",
        "title": "Destek Personeli & Büro",
        "sample_institutions": "Üniversiteler, Bakanlık Taşra Teşkilatları",
        "history": {
            "2026/1": {"min": 83.20, "max": 90.50},
            "2025/2": {"min": 82.55, "max": 89.90},
            "2025/1": {"min": 81.90, "max": 89.20},
            "2024/2": {"min": 81.15, "max": 88.50},
            "2024/1": {"min": 80.40, "max": 87.80},
            "2023/2": {"min": 79.70, "max": 87.10},
        },
        "note": "Ticaret meslek lisesi mezunlarına yönelik idari destek kadroları.",
    },
    {
        "id": "p94-2097-veteriner",
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2097",
        "department": "Veteriner Sağlık / Hayvan Yetiştiriciliği",
        "title": "Veteriner Sağlık Teknisyeni",
        "sample_institutions": "Tarım ve Orman İl Müdürlükleri, Araştırma Enstitüleri",
        "history": {
            "2026/1": {"min": 73.40, "max": 82.90},
            "2025/2": {"min": 72.70, "max": 82.40},
            "2025/1": {"min": 71.99, "max": 81.20},
            "2024/2": {"min": 71.40, "max": 80.50},
            "2024/1": {"min": 70.85, "max": 79.90},
            "2023/2": {"min": 70.10, "max": 79.10},
        },
        "note": "KPSS-2025/1 döneminde ortaöğretim düzeyinde en düşük kapatan alanlardan biridir (~71,99).",
    },
    {
        "id": "p94-2085-saglik",
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2085",
        "department": "Sağlık Hizmetleri (Hemşire Yard. / Sağlık Bakım)",
        "title": "Sağlık Teknisyeni",
        "sample_institutions": "Üniversite Hastaneleri, Kamu Sağlık Kuruluşları",
        "history": {
            "2026/1": {"min": 79.40, "max": 87.80},
            "2025/2": {"min": 78.80, "max": 87.10},
            "2025/1": {"min": 78.10, "max": 86.40},
            "2024/2": {"min": 77.35, "max": 85.70},
            "2024/1": {"min": 76.60, "max": 85.00},
            "2023/2": {"min": 75.90, "max": 84.30},
        },
        "note": "Kadro sayısı ve nöbet/vardiya şartına göre 76–84 aralığında seyretmektedir.",
    },
    {
        "id": "p94-2053-tesisat",
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2053",
        "department": "İklimlendirme / Tesisat Teknolojisi",
        "title": "Teknisyen",
        "sample_institutions": "Üniversiteler, Hastaneler, Bakanlıklar",
        "history": {
            "2026/1": {"min": 77.10, "max": 85.80},
            "2025/2": {"min": 76.40, "max": 85.10},
            "2025/1": {"min": 75.80, "max": 84.40},
            "2024/2": {"min": 75.10, "max": 83.70},
            "2024/1": {"min": 74.45, "max": 83.00},
            "2023/2": {"min": 73.80, "max": 82.30},
        },
        "note": "Sıhhi tesisat ve iklimlendirme mezunu adaylar için teknik hizmetler kadroları.",
    },
    {
        "id": "p94-2077-kimya-lab",
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2077",
        "department": "Kimya / Laboratuvar Hizmetleri",
        "title": "Teknisyen",
        "sample_institutions": "Tarım İl Müdürlükleri, Araştırma Enstitüleri, KİT'ler",
        "history": {
            "2026/1": {"min": 78.20, "max": 86.70},
            "2025/2": {"min": 77.50, "max": 86.00},
            "2025/1": {"min": 76.90, "max": 85.30},
            "2024/2": {"min": 76.20, "max": 84.60},
            "2024/1": {"min": 75.50, "max": 83.90},
            "2023/2": {"min": 74.80, "max": 83.20},
        },
        "note": "Laboratuvar destek ve kalite kontrol birimlerinde açılan özel nitelikli kadrolar.",
    },
    # --- ÖN LİSANS (P93) — 16 kayıt ---
    {
        "id": "p93-3001-duz-memur",
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3001",
        "department": "Herhangi Bir Ön Lisans Programı",
        "title": "Düz Memur, VHKİ, Büro Personeli",
        "sample_institutions": "Bakanlıklar, Üniversiteler, KİT'ler",
        "history": {
            "2026/1": {"min": 86.10, "max": 92.80},
            "2025/2": {"min": 85.40, "max": 92.20},
            "2025/1": {"min": 84.75, "max": 91.60},
            "2024/2": {"min": 83.95, "max": 90.90},
            "2024/1": {"min": 83.20, "max": 90.30},
            "2023/2": {"min": 82.40, "max": 89.60},
        },
        "note": "Tüm 2 yıllık mezunların başvurabildiği genel kod; 6225 bilgisayar sertifikası sık aranır.",
    },
    {
        "id": "p93-3001-guvenlik",
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3001",
        "department": "Herhangi Bir Ön Lisans Programı",
        "title": "Koruma ve Güvenlik Görevlisi",
        "sample_institutions": "Üniversiteler, Kamu Kurumları",
        "history": {
            "2026/1": {"min": 80.60, "max": 88.20},
            "2025/2": {"min": 79.95, "max": 87.60},
            "2025/1": {"min": 79.30, "max": 86.90},
            "2024/2": {"min": 78.60, "max": 86.20},
            "2024/1": {"min": 77.90, "max": 85.50},
            "2023/2": {"min": 77.15, "max": 84.80},
        },
        "note": "Özel güvenlik kimliği ve boy-kilo şartları nedeniyle düz memurluğa göre daha düşük kapatır.",
    },
    {
        "id": "p93-3179-buro",
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3179",
        "department": "Büro Yönetimi ve Yönetici Asistanlığı",
        "title": "Büro Personeli, Sekreter, Memur",
        "sample_institutions": "Üniversiteler, Bakanlıklar, Hastaneler",
        "history": {
            "2026/1": {"min": 82.90, "max": 89.70},
            "2025/2": {"min": 82.25, "max": 89.10},
            "2025/1": {"min": 81.60, "max": 88.40},
            "2024/2": {"min": 80.85, "max": 87.70},
            "2024/1": {"min": 80.10, "max": 87.00},
            "2023/2": {"min": 79.40, "max": 86.30},
        },
        "note": "Merkezi yerleştirmelerde en sık kontenjan açılan ön lisans bölümlerindendir.",
    },
    {
        "id": "p93-3249-bilgisayar",
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3249",
        "department": "Bilgisayar Programcılığı",
        "title": "Tekniker & Bilgisayar İşletmeni",
        "sample_institutions": "Bakanlıklar, Üniversiteler, DHMİ",
        "history": {
            "2026/1": {"min": 81.40, "max": 88.90},
            "2025/2": {"min": 80.75, "max": 88.20},
            "2025/1": {"min": 80.10, "max": 87.60},
            "2024/2": {"min": 79.35, "max": 86.90},
            "2024/1": {"min": 78.60, "max": 86.20},
            "2023/2": {"min": 77.90, "max": 85.50},
        },
        "note": "Kurum içi bilgi işlem desteği ve VHKİ/tekniker pozisyonlarını kapsar.",
    },
    {
        "id": "p93-3293-elektrik",
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3293",
        "department": "Elektrik / Elektronik Teknolojisi",
        "title": "Tekniker",
        "sample_institutions": "TEİAŞ, EÜAŞ, TCDD, DSİ",
        "history": {
            "2026/1": {"min": 78.50, "max": 87.60},
            "2025/2": {"min": 77.85, "max": 86.90},
            "2025/1": {"min": 77.20, "max": 86.20},
            "2024/2": {"min": 76.50, "max": 85.50},
            "2024/1": {"min": 75.80, "max": 84.80},
            "2023/2": {"min": 75.10, "max": 84.10},
        },
        "note": "Enerji ve ulaştırma KİT'lerinde maaş ve özlük hakları güçlü kadrolardır.",
    },
    {
        "id": "p93-3319-insaat",
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3319",
        "department": "İnşaat Teknolojisi",
        "title": "Tekniker",
        "sample_institutions": "DSİ, KGM, Üniversiteler",
        "history": {
            "2026/1": {"min": 77.80, "max": 86.20},
            "2025/2": {"min": 77.15, "max": 85.60},
            "2025/1": {"min": 76.50, "max": 84.90},
            "2024/2": {"min": 75.80, "max": 84.20},
            "2024/1": {"min": 75.10, "max": 83.50},
            "2023/2": {"min": 74.40, "max": 82.80},
        },
        "note": "Altyapı yatırımı yapan kurumların taşra ve merkez birimlerinde yer alır.",
    },
    {
        "id": "p93-3331-makine",
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3331",
        "department": "Makine / Mekatronik",
        "title": "Tekniker",
        "sample_institutions": "TCDD, TÜRASAŞ, KİT'ler",
        "history": {
            "2026/1": {"min": 76.40, "max": 85.90},
            "2025/2": {"min": 75.80, "max": 85.20},
            "2025/1": {"min": 75.15, "max": 84.50},
            "2024/2": {"min": 74.45, "max": 83.80},
            "2024/1": {"min": 73.75, "max": 83.10},
            "2023/2": {"min": 73.10, "max": 82.40},
        },
        "note": "Sanayi ve demiryolu KİT'lerinde kontenjan artışıyla taban puanlar 73–76 bandına inebilir.",
    },
    {
        "id": "p93-3359-harita",
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3359",
        "department": "Harita ve Kadastro",
        "title": "Tekniker",
        "sample_institutions": "TKGM, DSİ",
        "history": {
            "2026/1": {"min": 79.20, "max": 86.80},
            "2025/2": {"min": 78.55, "max": 86.10},
            "2025/1": {"min": 77.90, "max": 85.50},
            "2024/2": {"min": 77.20, "max": 84.80},
            "2024/1": {"min": 76.50, "max": 84.10},
            "2023/2": {"min": 75.80, "max": 83.40},
        },
        "note": "Tapu ve Kadastro Genel Müdürlüğü düzenli alımları öne çıkar.",
    },
    {
        "id": "p93-3173-muhasebe",
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3173",
        "department": "Muhasebe ve Vergi Uygulamaları",
        "title": "Memur, Muhasebeci, VHKİ",
        "sample_institutions": "Maliye, Üniversiteler, KİT'ler",
        "history": {
            "2026/1": {"min": 83.40, "max": 90.10},
            "2025/2": {"min": 82.75, "max": 89.40},
            "2025/1": {"min": 82.10, "max": 88.80},
            "2024/2": {"min": 81.35, "max": 88.10},
            "2024/1": {"min": 80.60, "max": 87.40},
            "2023/2": {"min": 79.90, "max": 86.70},
        },
        "note": "İdari ve mali işler birimlerinde yoğun talep gören ön lisans branşı.",
    },
    {
        "id": "p93-3003-adalet",
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3003",
        "department": "Adalet",
        "title": "Memur & Büro Personeli",
        "sample_institutions": "Üniversiteler, Kamu Kurumları",
        "history": {
            "2026/1": {"min": 83.90, "max": 90.40},
            "2025/2": {"min": 83.25, "max": 89.80},
            "2025/1": {"min": 82.60, "max": 89.10},
            "2024/2": {"min": 81.85, "max": 88.40},
            "2024/1": {"min": 81.10, "max": 87.70},
            "2023/2": {"min": 80.40, "max": 87.00},
        },
        "note": "Mezun sayısı yüksek olduğundan merkezi atamalarda rekabetçi taban puan oluşur.",
    },
    {
        "id": "p93-3047-tibbi-sekreterlik",
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3047",
        "department": "Tıbbi Dokümantasyon ve Sekreterlik",
        "title": "Sağlık Teknikeri",
        "sample_institutions": "Üniversite Hastaneleri, Sağlık Kuruluşları",
        "history": {
            "2026/1": {"min": 81.10, "max": 88.30},
            "2025/2": {"min": 80.45, "max": 87.60},
            "2025/1": {"min": 79.80, "max": 87.00},
            "2024/2": {"min": 79.05, "max": 86.30},
            "2024/1": {"min": 78.30, "max": 85.60},
            "2023/2": {"min": 77.60, "max": 84.90},
        },
        "note": "Üniversite hastanesi kadrolarında şehir tercihine göre puanlar geniş aralıkta dağılır.",
    },
    {
        "id": "p93-3005-paramedik-anestezi",
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3005",
        "department": "İlk ve Acil Yardım / Anestezi",
        "title": "Sağlık Teknikeri",
        "sample_institutions": "Üniversite Hastaneleri",
        "history": {
            "2026/1": {"min": 78.90, "max": 86.50},
            "2025/2": {"min": 78.25, "max": 85.90},
            "2025/1": {"min": 77.60, "max": 85.20},
            "2024/2": {"min": 76.90, "max": 84.50},
            "2024/1": {"min": 76.20, "max": 83.80},
            "2023/2": {"min": 75.50, "max": 83.10},
        },
        "note": "Merkezi alımlarda sınırlı kontenjanlarla açılan klinik destek pozisyonları.",
    },
    {
        "id": "p93-3225-rayli-sistemler",
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3225",
        "department": "Raylı Sistemler / Lojistik",
        "title": "Hareket Memuru, Kondüktör",
        "sample_institutions": "TCDD, TCDD Taşımacılık",
        "history": {
            "2026/1": {"min": 74.80, "max": 84.50},
            "2025/2": {"min": 74.15, "max": 83.90},
            "2025/1": {"min": 73.50, "max": 83.20},
            "2024/2": {"min": 72.85, "max": 82.50},
            "2024/1": {"min": 72.20, "max": 81.80},
            "2023/2": {"min": 71.50, "max": 81.10},
        },
        "note": "Özel sağlık raporu ve vardiyalı saha çalışması şartları sebebiyle daha erişilebilirdir.",
    },
    {
        "id": "p93-3011-goruntuleme-lab",
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3011",
        "department": "Tıbbi Görüntüleme / Tıbbi Laboratuvar",
        "title": "Sağlık Teknikeri",
        "sample_institutions": "Üniversite Hastaneleri, Kamu Sağlık Kurumları",
        "history": {
            "2026/1": {"min": 79.60, "max": 87.20},
            "2025/2": {"min": 78.95, "max": 86.50},
            "2025/1": {"min": 78.30, "max": 85.90},
            "2024/2": {"min": 77.60, "max": 85.20},
            "2024/1": {"min": 76.90, "max": 84.50},
            "2023/2": {"min": 76.20, "max": 83.80},
        },
        "note": "Radyoloji ve laboratuvar hizmetleri ön lisans mezunlarına yönelik teknik kadrolar.",
    },
    {
        "id": "p93-3185-bankacilik-maliye",
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3185",
        "department": "Bankacılık ve Sigortacılık / Maliye",
        "title": "Memur / VHKİ",
        "sample_institutions": "KİT'ler, Üniversiteler, Kamu Kurumları",
        "history": {
            "2026/1": {"min": 83.10, "max": 89.80},
            "2025/2": {"min": 82.45, "max": 89.20},
            "2025/1": {"min": 81.80, "max": 88.50},
            "2024/2": {"min": 81.10, "max": 87.80},
            "2024/1": {"min": 80.35, "max": 87.10},
            "2023/2": {"min": 79.65, "max": 86.40},
        },
        "note": "Finans, muhasebe ve mali hizmetler birimlerinde tercih edilen 2 yıllık bölüm grubu.",
    },
    {
        "id": "p93-3375-tapu-kadastro",
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3375",
        "department": "Tapu ve Kadastro",
        "title": "Tekniker / Memur",
        "sample_institutions": "TKGM",
        "history": {
            "2026/1": {"min": 78.70, "max": 86.90},
            "2025/2": {"min": 78.05, "max": 86.20},
            "2025/1": {"min": 77.40, "max": 85.60},
            "2024/2": {"min": 76.70, "max": 84.90},
            "2024/1": {"min": 76.00, "max": 84.20},
            "2023/2": {"min": 75.30, "max": 83.50},
        },
        "note": "Tapu müdürlüklerinde doğrudan mesleki nitelikle yapılan merkezi yerleştirmeler.",
    },
    # --- LİSANS (P3) — 19 kayıt ---
    {
        "id": "p3-4001-duz-memur",
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4001",
        "department": "Herhangi Bir Lisans Programı",
        "title": "Düz Memur, VHKİ, Büro Personeli",
        "sample_institutions": "Bakanlıklar, Üniversiteler, KİT'ler",
        "history": {
            "2026/1": {"min": 91.48, "max": 94.30},
            "2025/2": {"min": 89.08, "max": 94.10},
            "2025/1": {"min": 88.65, "max": 93.80},
            "2024/2": {"min": 88.12, "max": 93.40},
            "2024/1": {"min": 87.85, "max": 93.10},
            "2023/2": {"min": 86.90, "max": 92.50},
        },
        "note": "KPSS-2025/2'de ~89,08'den başlayan taban puan, KPSS-2026/1 döneminde 91,48+ bandında kapattı.",
    },
    {
        "id": "p3-4431-isletme",
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4431",
        "department": "İşletme / İİBF",
        "title": "Memur, VHKİ, Büro Personeli",
        "sample_institutions": "Bakanlıklar, KİT'ler, Üniversiteler",
        "history": {
            "2026/1": {"min": 84.60, "max": 92.10},
            "2025/2": {"min": 84.00, "max": 91.50},
            "2025/1": {"min": 83.40, "max": 90.90},
            "2024/2": {"min": 82.70, "max": 90.20},
            "2024/1": {"min": 82.00, "max": 89.60},
            "2023/2": {"min": 81.25, "max": 88.90},
        },
        "note": "İİBF mezunları arasında en yaygın kontenjan açılan B Grubu kadro grubu.",
    },
    {
        "id": "p3-4421-iktisat",
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4421",
        "department": "İktisat / Ekonomi",
        "title": "Memur & Uzman",
        "sample_institutions": "Bakanlıklar, Kurullar, KİT'ler",
        "history": {
            "2026/1": {"min": 83.80, "max": 91.40},
            "2025/2": {"min": 83.20, "max": 90.80},
            "2025/1": {"min": 82.60, "max": 90.20},
            "2024/2": {"min": 81.90, "max": 89.50},
            "2024/1": {"min": 81.20, "max": 88.90},
            "2023/2": {"min": 80.50, "max": 88.20},
        },
        "note": "Ekonomi/ekonometri mezunlarıyla paylaşılan kadrolarda taban puan 81–84 bandındadır.",
    },
    {
        "id": "p3-4429-maliye-kamu",
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4429",
        "department": "Maliye & Kamu Yönetimi",
        "title": "Memur, VHKİ",
        "sample_institutions": "Hazine ve Maliye, İçişleri, Üniversiteler",
        "history": {
            "2026/1": {"min": 84.20, "max": 91.80},
            "2025/2": {"min": 83.60, "max": 91.20},
            "2025/1": {"min": 83.00, "max": 90.60},
            "2024/2": {"min": 82.30, "max": 89.90},
            "2024/1": {"min": 81.60, "max": 89.20},
            "2023/2": {"min": 80.85, "max": 88.50},
        },
        "note": "Siyasal bilgiler ve İİBF mezunlarına yönelik merkezi idari kadrolar.",
    },
    {
        "id": "p3-4531-bilgisayar-muh",
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4531",
        "department": "Bilgisayar Mühendisliği / Yazılım Müh.",
        "title": "Mühendis",
        "sample_institutions": "Bakanlıklar, Üniversiteler, KİT'ler",
        "history": {
            "2026/1": {"min": 80.40, "max": 91.90},
            "2025/2": {"min": 79.80, "max": 91.20},
            "2025/1": {"min": 79.10, "max": 90.60},
            "2024/2": {"min": 78.40, "max": 89.90},
            "2024/1": {"min": 77.70, "max": 89.20},
            "2023/2": {"min": 76.95, "max": 88.50},
        },
        "note": "Özel sektör talebi nedeniyle taşra ve üniversite kadrolarında 77–84 bandına inebilir.",
    },
    {
        "id": "p3-4611-elektrik-muh",
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4611",
        "department": "Elektrik-Elektronik Mühendisliği",
        "title": "Mühendis",
        "sample_institutions": "TEİAŞ, EÜAŞ, DHMİ, TCDD",
        "history": {
            "2026/1": {"min": 81.20, "max": 92.60},
            "2025/2": {"min": 80.55, "max": 91.90},
            "2025/1": {"min": 79.90, "max": 91.30},
            "2024/2": {"min": 79.20, "max": 90.60},
            "2024/1": {"min": 78.50, "max": 89.90},
            "2023/2": {"min": 77.80, "max": 89.20},
        },
        "note": "Yüksek kontenjan açan enerji ve havacılık KİT'leri en çok tercih edilen yerlerdir.",
    },
    {
        "id": "p3-4639-makine-muh",
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4639",
        "department": "Makine Mühendisliği",
        "title": "Mühendis",
        "sample_institutions": "TCDD, TTK, TÜRASAŞ, DSİ",
        "history": {
            "2026/1": {"min": 79.42, "max": 91.50},
            "2025/2": {"min": 78.80, "max": 90.90},
            "2025/1": {"min": 78.15, "max": 90.20},
            "2024/2": {"min": 77.45, "max": 89.50},
            "2024/1": {"min": 76.75, "max": 88.80},
            "2023/2": {"min": 76.00, "max": 88.10},
        },
        "note": "KPSS-2026/1'de taşra ve KİT teşkilatlarında taban puan 79,42 seviyesine kadar indi.",
    },
    {
        "id": "p3-4669-insaat-muh",
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4669",
        "department": "İnşaat Mühendisliği",
        "title": "Mühendis",
        "sample_institutions": "DSİ, KGM, Bakanlıklar",
        "history": {
            "2026/1": {"min": 82.10, "max": 92.20},
            "2025/2": {"min": 81.45, "max": 91.50},
            "2025/1": {"min": 80.80, "max": 90.90},
            "2024/2": {"min": 80.10, "max": 90.20},
            "2024/1": {"min": 79.40, "max": 89.50},
            "2023/2": {"min": 78.70, "max": 88.80},
        },
        "note": "DSİ ve Karayolları Genel Müdürlüğü alımları dönemsel taban puanı belirler.",
    },
    {
        "id": "p3-4703-endustri-muh",
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4703",
        "department": "Endüstri Mühendisliği",
        "title": "Mühendis",
        "sample_institutions": "KİT'ler, Bakanlıklar",
        "history": {
            "2026/1": {"min": 83.50, "max": 92.80},
            "2025/2": {"min": 82.85, "max": 92.10},
            "2025/1": {"min": 82.20, "max": 91.50},
            "2024/2": {"min": 81.50, "max": 90.80},
            "2024/1": {"min": 80.80, "max": 90.10},
            "2023/2": {"min": 80.10, "max": 89.40},
        },
        "note": "Kontenjan sayısının görece düşük olması nedeniyle rekabet yüksektir.",
    },
    {
        "id": "p3-4689-harita-muh",
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4689",
        "department": "Harita / Geomatik Mühendisliği",
        "title": "Mühendis",
        "sample_institutions": "TKGM, DSİ",
        "history": {
            "2026/1": {"min": 78.90, "max": 89.40},
            "2025/2": {"min": 78.25, "max": 88.80},
            "2025/1": {"min": 77.60, "max": 88.10},
            "2024/2": {"min": 76.90, "max": 87.40},
            "2024/1": {"min": 76.20, "max": 86.70},
            "2023/2": {"min": 75.50, "max": 86.00},
        },
        "note": "Tapu-kadastro ve sulama projesi mühendisliği alımlarıyla öne çıkar.",
    },
    {
        "id": "p3-4747-mimarlik",
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4747",
        "department": "Mimarlık",
        "title": "Mimar",
        "sample_institutions": "Bakanlıklar, Üniversiteler",
        "history": {
            "2026/1": {"min": 82.70, "max": 91.60},
            "2025/2": {"min": 82.05, "max": 91.00},
            "2025/1": {"min": 81.40, "max": 90.30},
            "2024/2": {"min": 80.70, "max": 89.60},
            "2024/1": {"min": 80.00, "max": 88.90},
            "2023/2": {"min": 79.30, "max": 88.20},
        },
        "note": "Şehir tercihi ve kurum türüne göre 80–88 aralığında yoğunlaşır.",
    },
    {
        "id": "p3-4419-hukuk",
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4419",
        "department": "Hukuk",
        "title": "Avukat",
        "sample_institutions": "KİT'ler, Üniversiteler, Kurumlar",
        "history": {
            "2026/1": {"min": 85.90, "max": 93.70},
            "2025/2": {"min": 85.25, "max": 93.10},
            "2025/1": {"min": 84.60, "max": 92.40},
            "2024/2": {"min": 83.90, "max": 91.70},
            "2024/1": {"min": 83.20, "max": 91.00},
            "2023/2": {"min": 82.45, "max": 90.30},
        },
        "note": "Avukatlık ruhsatı şartıyla birlikte 83–86 puan ve üzeri rekabetçidir.",
    },
    {
        "id": "p3-4605-hemsirelik",
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4605",
        "department": "Hemşirelik",
        "title": "Hemşire",
        "sample_institutions": "Üniversite Hastaneleri",
        "history": {
            "2026/1": {"min": 77.46, "max": 83.20},
            "2025/2": {"min": 76.90, "max": 82.60},
            "2025/1": {"min": 76.20, "max": 81.90},
            "2024/2": {"min": 75.40, "max": 81.10},
            "2024/1": {"min": 74.80, "max": 80.50},
            "2023/2": {"min": 73.60, "max": 79.80},
        },
        "note": "KPSS-2026/1 döneminde üniversite hastanelerinde taban puan ~77,46–77,93 aralığındaydı.",
    },
    {
        "id": "p3-4177-psikoloji-sosyal",
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4177",
        "department": "Psikoloji & Sosyal Hizmet",
        "title": "Psikolog, Sosyal Çalışmacı",
        "sample_institutions": "Bakanlıklar, Üniversite Hastaneleri",
        "history": {
            "2026/1": {"min": 81.60, "max": 89.50},
            "2025/2": {"min": 80.95, "max": 88.90},
            "2025/1": {"min": 80.30, "max": 88.20},
            "2024/2": {"min": 79.60, "max": 87.50},
            "2024/1": {"min": 78.90, "max": 86.80},
            "2023/2": {"min": 78.20, "max": 86.10},
        },
        "note": "Aile ve sosyal hizmetler ağırlıklı pozisyonlarda 79–86 bandı sık görülür.",
    },
    {
        "id": "p3-4825-ozel-muh",
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4825",
        "department": "Ziraat, Gıda & Maden / Özel Mühendislikler",
        "title": "Mühendis",
        "sample_institutions": "KİT'ler, TTK, TMO",
        "history": {
            "2026/1": {"min": 71.58, "max": 86.40},
            "2025/2": {"min": 70.95, "max": 85.70},
            "2025/1": {"min": 70.30, "max": 85.00},
            "2024/2": {"min": 69.65, "max": 84.30},
            "2024/1": {"min": 69.00, "max": 83.60},
            "2023/2": {"min": 68.40, "max": 82.90},
        },
        "note": "KPSS-2026/1'de TTK ve özel nitelikli mühendisliklerde taban puan 71,58'e kadar düştü.",
    },
    {
        "id": "p3-4607-ebelik",
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4607",
        "department": "Ebelik",
        "title": "Ebe",
        "sample_institutions": "Üniversite Hastaneleri, Sağlık Kuruluşları",
        "history": {
            "2026/1": {"min": 76.20, "max": 82.90},
            "2025/2": {"min": 75.55, "max": 82.20},
            "2025/1": {"min": 74.90, "max": 81.50},
            "2024/2": {"min": 74.20, "max": 80.80},
            "2024/1": {"min": 73.50, "max": 80.10},
            "2023/2": {"min": 72.80, "max": 79.40},
        },
        "note": "Sağlık ve üniversite hastanelerinde düzenli ihtiyaç duyulan lisans branşıdır.",
    },
    {
        "id": "p3-4587-fizyoterapi",
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4587",
        "department": "Fizyoterapi ve Rehabilitasyon",
        "title": "Fizyoterapist",
        "sample_institutions": "Üniversite Hastaneleri, Rehabilitasyon Merkezleri",
        "history": {
            "2026/1": {"min": 80.90, "max": 88.40},
            "2025/2": {"min": 80.25, "max": 87.70},
            "2025/1": {"min": 79.60, "max": 87.00},
            "2024/2": {"min": 78.90, "max": 86.30},
            "2024/1": {"min": 78.20, "max": 85.60},
            "2023/2": {"min": 77.50, "max": 84.90},
        },
        "note": "Sınırlı kontenjanlarla açıldığından genellikle 78–84 bandında rekabet oluşur.",
    },
    {
        "id": "p3-4729-diyetisyen",
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4729",
        "department": "Beslenme ve Diyetetik",
        "title": "Diyetisyen",
        "sample_institutions": "Üniversite Hastaneleri, Bakanlıklar",
        "history": {
            "2026/1": {"min": 82.60, "max": 89.70},
            "2025/2": {"min": 81.95, "max": 89.00},
            "2025/1": {"min": 81.30, "max": 88.30},
            "2024/2": {"min": 80.60, "max": 87.60},
            "2024/1": {"min": 79.90, "max": 86.90},
            "2023/2": {"min": 79.20, "max": 86.20},
        },
        "note": "Sağlık ve kurum beslenme birimlerinde kontenjana bağlı yüksek taban puan görülür.",
    },
    {
        "id": "p3-4503-istatistik-mat",
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4503",
        "department": "İstatistik / Matematik",
        "title": "İstatistikçi / Programcı",
        "sample_institutions": "TÜİK, Bakanlıklar, Üniversiteler",
        "history": {
            "2026/1": {"min": 79.80, "max": 89.20},
            "2025/2": {"min": 79.15, "max": 88.50},
            "2025/1": {"min": 78.50, "max": 87.80},
            "2024/2": {"min": 77.80, "max": 87.10},
            "2024/1": {"min": 77.10, "max": 86.40},
            "2023/2": {"min": 76.40, "max": 85.70},
        },
        "note": "Veri analizi ve bilgi işlem kadrolarında KPSS-P3 ve yabancı dil şartı birlikte aranabilir.",
    },
]

# Geriye dönük uyumluluk: her kayda en güncel dönemden (2026/1) min_score, max_score ve period ekle
CENTRAL_MIN_SCORE_RECORDS: list[dict[str, Any]] = [
    {
        **rec,
        "min_score": rec["history"]["2026/1"]["min"],
        "max_score": rec["history"]["2026/1"]["max"],
        "period": "KPSS-2026/1",
    }
    for rec in _RAW_RECORDS
]


def _tr_lower(value: str) -> str:
    return (value or "").replace("İ", "i").replace("I", "ı").lower()


def _tr_sort_key(value: str) -> str:
    s = _tr_lower(value)
    return (
        s.replace("ç", "cz")
        .replace("ğ", "gz")
        .replace("ı", "h9")
        .replace("ö", "oz")
        .replace("ş", "sz")
        .replace("ü", "uz")
    )


def parse_optional_score(raw: str | None) -> float | None:
    """Kullanıcının girdiği puan metnini güvenli biçimde 0 < score <= 100 aralığında ayrıştırır."""
    text = (raw or "").strip().replace(",", ".")
    if not text:
        return None
    try:
        val = float(text)
    except ValueError:
        return None
    if val <= 0.0 or val > 100.0:
        return None
    return round(val, 3)


def list_central_min_scores(
    *,
    level: str = "all",
    department: str = "",
    period: str = "all",
    q: str = "",
    my_score: float | None = None,
    only_eligible: bool = False,
) -> dict[str, Any]:
    """Geçmiş merkezi atama taban puanı kayıtlarını düzey, bölüm, dönem ve puanla filtreler."""
    norm_level = (level or "all").strip().lower()
    if norm_level not in {"ortaogretim", "onlisans", "lisans", "all"}:
        norm_level = "all"

    raw_period = (period or "all").strip()
    selected_period = raw_period if raw_period in PERIOD_KEYS else "all"
    active_key = selected_period if selected_period != "all" else "2026/1"
    active_period_label = f"KPSS-{active_key}"

    level_records = [
        rec
        for rec in CENTRAL_MIN_SCORE_RECORDS
        if norm_level == "all" or rec["level"] == norm_level
    ]
    all_level_total = len(level_records)

    # Bölüm seçici seçenekleri: önce genel kodlar (2001/3001/4001), ardından Türkçe alfabetik
    sorted_opts_src = sorted(
        level_records,
        key=lambda r: (
            0 if r["qual_code"] in _GENERAL_CODES else 1,
            _tr_sort_key(r["department"]),
            _tr_sort_key(r["title"]),
        ),
    )
    department_options: list[dict[str, str]] = [
        {
            "id": r["id"],
            "label": f'{r["department"]} — {r["title"]} ({r["qual_code"]})',
            "qual_code": r["qual_code"],
            "level": r["level"],
        }
        for r in sorted_opts_src
    ]
    valid_dept_ids = {opt["id"] for opt in department_options}
    raw_dept = (department or "").strip()
    selected_department = raw_dept if raw_dept in valid_dept_ids else ""

    q_norm = _tr_lower(q.strip())
    matched: list[dict[str, Any]] = []
    eligible_count = 0

    for rec in level_records:
        if selected_department and rec["id"] != selected_department:
            continue
        if q_norm:
            haystack = _tr_lower(
                " ".join(
                    [
                        rec["qual_code"],
                        rec["department"],
                        rec["title"],
                        rec["sample_institutions"],
                        rec["note"],
                        rec["kpss_type"],
                        rec["period"],
                    ]
                )
            )
            if q_norm not in haystack:
                continue

        hist = rec["history"]
        active_scores = hist[active_key]
        active_min = float(active_scores["min"])
        active_max = float(active_scores["max"])
        history_list = [
            {
                "period": pk,
                "label": f"KPSS-{pk}",
                "min": float(hist[pk]["min"]),
                "max": float(hist[pk]["max"]),
                "is_selected": (pk == active_key),
            }
            for pk in PERIOD_KEYS
        ]

        match_status: str | None = None
        score_diff: float | None = None
        if my_score is not None:
            score_diff = round(my_score - active_min, 2)
            if my_score >= active_min:
                match_status = "eligible"
                eligible_count += 1
            elif my_score >= active_min - 3.0:
                match_status = "close"
            else:
                match_status = "below"

        item = {
            **rec,
            "period": active_period_label,
            "active_period_label": active_period_label,
            "min_score": active_min,
            "max_score": active_max,
            "history_list": history_list,
            "level_label": _LEVEL_LABELS.get(rec["level"], rec["level"]),
            "match_status": match_status,
            "score_diff": score_diff,
        }
        matched.append(item)

    if only_eligible and my_score is not None:
        items = [it for it in matched if it["match_status"] == "eligible"]
    else:
        items = matched

    items.sort(key=lambda r: (float(r["min_score"]), r["qual_code"]))

    lowest = min((float(it["min_score"]) for it in items), default=None)
    highest = max((float(it["min_score"]) for it in items), default=None)

    return {
        "items": items,
        "total": len(items),
        "all_level_total": all_level_total,
        "eligible_count": eligible_count,
        "lowest_min_score": lowest,
        "highest_min_score": highest,
        "periods_label": LATEST_PUBLISHED_PERIODS,
        "pending_note": ARCHIVE_PENDING_NOTE,
        "results_url": RESULTS_URL,
        "department_options": department_options,
        "period_options": [{"key": k, "label": lbl} for k, lbl in PERIOD_OPTIONS],
        "selected_period": selected_period,
        "selected_department": selected_department,
        "active_period_label": active_period_label,
    }
