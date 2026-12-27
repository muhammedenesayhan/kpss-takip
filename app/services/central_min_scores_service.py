"""Geçmiş ÖSYM merkezi atama dönemlerine (KPSS-2026/1, KPSS-2025/2, KPSS-2025/1) ait
bölüm, nitelik kodu ve unvan bazlı taban-tavan puan referans verileri ve filtreleme servisi.

Not: KPSS-2026/2 tercih süreci 24 Aralık 2026 tarihinde sona ermiş olup resmî yerleştirme
sonuçları ÖSYM tarafından henüz yayımlanmamıştır. Tüm kayıtlar en son açıklanan resmî
dönem etiketiyle birlikte şeffaf şekilde sunulur.
"""
from __future__ import annotations

from typing import Any

LATEST_PUBLISHED_PERIODS = "KPSS-2026/1 & KPSS-2025/2"
RESULTS_URL = "https://sonuc.osym.gov.tr"
ARCHIVE_PENDING_NOTE = (
    "KPSS-2026/2 tercih süreci 24 Aralık 2026'da sona ermiş olup resmî yerleştirme sonuçları "
    "ÖSYM tarafından henüz yayımlanmamıştır. Aşağıdaki veriler, en son açıklanan resmî ÖSYM "
    "merkezi yerleştirmelerine (KPSS-2026/1 ve KPSS-2025/2) ait bölüm ve unvan bazlı taban "
    "puan referans aralıklarını gösterir."
)

_LEVEL_LABELS: dict[str, str] = {
    "ortaogretim": "Ortaöğretim (P94)",
    "onlisans": "Ön Lisans (P93)",
    "lisans": "Lisans (P3)",
}

# 39 bölüm/unvan kaydı: 11 Ortaöğretim (P94) + 13 Ön Lisans (P93) + 15 Lisans (P3)
CENTRAL_MIN_SCORE_RECORDS: list[dict[str, Any]] = [
    # --- ORTAÖĞRETİM (P94) — 11 kayıt ---
    {
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2001",
        "department": "Herhangi Bir Ortaöğretim Alanı (Düz Lise)",
        "title": "Destek Personeli & Hizmetli",
        "sample_institutions": "Bakanlıklar, Üniversiteler, Kurumlar",
        "min_score": 85.10,
        "max_score": 93.45,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Bölüm şartı aranmadığı için tüm lise mezunlarının rekabet ettiği en yüksek puanlı alan.",
    },
    {
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2001",
        "department": "Herhangi Bir Ortaöğretim Alanı (Düz Lise)",
        "title": "Koruma ve Güvenlik Görevlisi",
        "sample_institutions": "Üniversiteler, Kamu Kurumları",
        "min_score": 82.40,
        "max_score": 90.80,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Özel güvenlik görevlisi kimlik kartı şartı aranan pozisyonlarda taban puan bir miktar esner.",
    },
    {
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2001",
        "department": "Herhangi Bir Ortaöğretim Alanı (Düz Lise)",
        "title": "Şoför (B / D / E Sınıfı Ehliyetli)",
        "sample_institutions": "Bakanlıklar, DSİ, Üniversiteler",
        "min_score": 81.20,
        "max_score": 89.60,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "SRC / psikoteknik ve üst sınıf sürücü belgesi şartı puanları düşüren başlıca etkendir.",
    },
    {
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2001",
        "department": "Herhangi Bir Ortaöğretim Alanı (Düz Lise)",
        "title": "Aşçı & Kaloriferci (Sertifikalı)",
        "sample_institutions": "Üniversiteler, Yurt & Bakım Kuruluşları",
        "min_score": 78.50,
        "max_score": 87.90,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "MEB onaylı ustalık/kalfalık veya kalorifer ateşçiliği sertifikası gerektirir.",
    },
    {
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2023",
        "department": "Elektrik-Elektronik Teknolojisi",
        "title": "Teknisyen",
        "sample_institutions": "TCDD, TEİAŞ, DSİ, Üniversiteler",
        "min_score": 80.15,
        "max_score": 89.40,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Enerji ve ulaştırma KİT'lerinde düzenli alım yapılan meslek lisesi branşlarından biridir.",
    },
    {
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2061",
        "department": "Makine Teknolojisi & Motorlu Araçlar",
        "title": "Teknisyen & Vagon Teknisyeni",
        "sample_institutions": "TCDD, TÜRASAŞ, KGM",
        "min_score": 78.90,
        "max_score": 88.70,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Taşra teşkilatları ve demiryolu bakım atölyelerinde 79–82 bandına inebilmektedir.",
    },
    {
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2049",
        "department": "İnşaat Teknolojisi",
        "title": "Teknisyen",
        "sample_institutions": "DSİ, KGM, Belediyeler, Üniversiteler",
        "min_score": 77.60,
        "max_score": 86.30,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "İnşaat meslek alanı mezunu adaylar için teknik hizmetler sınıfında yer alır.",
    },
    {
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2013",
        "department": "Bilişim Teknolojileri",
        "title": "Teknisyen",
        "sample_institutions": "Bakanlıklar, Adliye, Üniversiteler",
        "min_score": 82.80,
        "max_score": 91.10,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Sınırlı kontenjan nedeniyle genellikle 83 puan ve üzerinde kapatmaktadır.",
    },
    {
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2069",
        "department": "Muhasebe, Finansman ve Büro Yönetimi",
        "title": "Destek Personeli & Büro",
        "sample_institutions": "Üniversiteler, Bakanlık Taşra Teşkilatları",
        "min_score": 83.20,
        "max_score": 90.50,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Ticaret meslek lisesi mezunlarına yönelik idari destek kadroları.",
    },
    {
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2097",
        "department": "Veteriner Sağlık / Hayvan Yetiştiriciliği",
        "title": "Veteriner Sağlık Teknisyeni",
        "sample_institutions": "Tarım ve Orman İl Müdürlükleri, Araştırma Enstitüleri",
        "min_score": 71.99,
        "max_score": 82.40,
        "period": "KPSS-2025/1 & 2025/2",
        "note": "KPSS-2025/1 döneminde ortaöğretim düzeyinde en düşük kapatan alanlardan biridir (~71,99).",
    },
    {
        "level": "ortaogretim",
        "kpss_type": "P94",
        "qual_code": "2085",
        "department": "Sağlık Hizmetleri (Hemşire Yard. / Sağlık Bakım)",
        "title": "Sağlık Teknisyeni",
        "sample_institutions": "Üniversite Hastaneleri, Kamu Sağlık Kuruluşları",
        "min_score": 79.40,
        "max_score": 87.80,
        "period": "KPSS-2025/2 & 2026/1",
        "note": "Kadro sayısı ve nöbet/vardiya şartına göre 79–84 aralığında seyretmektedir.",
    },
    # --- ÖN LİSANS (P93) — 13 kayıt ---
    {
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3001",
        "department": "Herhangi Bir Ön Lisans Programı",
        "title": "Düz Memur, VHKİ, Büro Personeli",
        "sample_institutions": "Bakanlıklar, Üniversiteler, KİT'ler",
        "min_score": 86.10,
        "max_score": 92.80,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Tüm 2 yıllık mezunların başvurabildiği genel kod; 6225 bilgisayar sertifikası sık aranır.",
    },
    {
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3001",
        "department": "Herhangi Bir Ön Lisans Programı",
        "title": "Koruma ve Güvenlik Görevlisi",
        "sample_institutions": "Üniversiteler, Kamu Kurumları",
        "min_score": 80.60,
        "max_score": 88.20,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Özel güvenlik kimliği ve boy-kilo şartları nedeniyle düz memurluğa göre daha düşük kapatır.",
    },
    {
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3179",
        "department": "Büro Yönetimi ve Yönetici Asistanlığı",
        "title": "Büro Personeli, Sekreter, Memur",
        "sample_institutions": "Üniversiteler, Bakanlıklar, Hastaneler",
        "min_score": 82.90,
        "max_score": 89.70,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Merkezi yerleştirmelerde en sık kontenjan açılan ön lisans bölümlerindendir.",
    },
    {
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3249",
        "department": "Bilgisayar Programcılığı",
        "title": "Tekniker & Bilgisayar İşletmeni",
        "sample_institutions": "Bakanlıklar, Üniversiteler, DHMİ",
        "min_score": 81.40,
        "max_score": 88.90,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Kurum içi bilgi işlem desteği ve VHKİ/tekniker pozisyonlarını kapsar.",
    },
    {
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3293",
        "department": "Elektrik / Elektronik Teknolojisi",
        "title": "Tekniker",
        "sample_institutions": "TEİAŞ, EÜAŞ, TCDD, DSİ",
        "min_score": 78.50,
        "max_score": 87.60,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Enerji ve ulaştırma KİT'lerinde maaş ve özlük hakları güçlü kadrolardır.",
    },
    {
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3319",
        "department": "İnşaat Teknolojisi",
        "title": "Tekniker",
        "sample_institutions": "DSİ, KGM, Üniversiteler",
        "min_score": 77.80,
        "max_score": 86.20,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Altyapı yatırımı yapan kurumların taşra ve merkez birimlerinde yer alır.",
    },
    {
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3331",
        "department": "Makine / Mekatronik",
        "title": "Tekniker",
        "sample_institutions": "TCDD, TÜRASAŞ, KİT'ler",
        "min_score": 76.40,
        "max_score": 85.90,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Sanayi ve demiryolu KİT'lerinde kontenjan artışıyla taban puanlar 76 bandına inebilir.",
    },
    {
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3359",
        "department": "Harita ve Kadastro",
        "title": "Tekniker",
        "sample_institutions": "TKGM, DSİ",
        "min_score": 79.20,
        "max_score": 86.80,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Tapu ve Kadastro Genel Müdürlüğü düzenli alımları öne çıkar.",
    },
    {
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3173",
        "department": "Muhasebe ve Vergi Uygulamaları",
        "title": "Memur, Muhasebeci, VHKİ",
        "sample_institutions": "Maliye, Üniversiteler, KİT'ler",
        "min_score": 83.40,
        "max_score": 90.10,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "İdari ve mali işler birimlerinde yoğun talep gören ön lisans branşı.",
    },
    {
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3003",
        "department": "Adalet",
        "title": "Memur & Büro Personeli",
        "sample_institutions": "Üniversiteler, Kamu Kurumları",
        "min_score": 83.90,
        "max_score": 90.40,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Mezun sayısı yüksek olduğundan merkezi atamalarda rekabetçi taban puan oluşur.",
    },
    {
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3047",
        "department": "Tıbbi Dokümantasyon ve Sekreterlik",
        "title": "Sağlık Teknikeri",
        "sample_institutions": "Üniversite Hastaneleri, Sağlık Kuruluşları",
        "min_score": 81.10,
        "max_score": 88.30,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Üniversite hastanesi kadrolarında şehir tercihine göre puanlar geniş aralıkta dağılır.",
    },
    {
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3005",
        "department": "İlk ve Acil Yardım / Anestezi",
        "title": "Sağlık Teknikeri",
        "sample_institutions": "Üniversite Hastaneleri",
        "min_score": 78.90,
        "max_score": 86.50,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Merkezi alımlarda sınırlı kontenjanlarla açılan klinik destek pozisyonları.",
    },
    {
        "level": "onlisans",
        "kpss_type": "P93",
        "qual_code": "3225",
        "department": "Raylı Sistemler / Lojistik",
        "title": "Hareket Memuru, Kondüktör",
        "sample_institutions": "TCDD, TCDD Taşımacılık",
        "min_score": 74.80,
        "max_score": 84.50,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Özel sağlık raporu ve vardiyalı saha çalışması şartları sebebiyle daha erişilebilirdir.",
    },
    # --- LİSANS (P3) — 15 kayıt ---
    {
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4001",
        "department": "Herhangi Bir Lisans Programı",
        "title": "Düz Memur, VHKİ, Büro Personeli",
        "sample_institutions": "Bakanlıklar, Üniversiteler, KİT'ler",
        "min_score": 89.08,
        "max_score": 94.30,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "KPSS-2025/2'de ~89,08'den başlayan taban puan, KPSS-2026/1 döneminde 91,48+ bandında kapattı.",
    },
    {
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4431",
        "department": "İşletme / İİBF",
        "title": "Memur, VHKİ, Büro Personeli",
        "sample_institutions": "Bakanlıklar, KİT'ler, Üniversiteler",
        "min_score": 84.60,
        "max_score": 92.10,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "İİBF mezunları arasında en yaygın kontenjan açılan B Grubu kadro grubu.",
    },
    {
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4421",
        "department": "İktisat / Ekonomi",
        "title": "Memur & Uzman",
        "sample_institutions": "Bakanlıklar, Kurullar, KİT'ler",
        "min_score": 83.80,
        "max_score": 91.40,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Ekonomi/ekonometri mezunlarıyla paylaşılan kadrolarda taban puan 84 civarındadır.",
    },
    {
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4429",
        "department": "Maliye & Kamu Yönetimi",
        "title": "Memur, VHKİ",
        "sample_institutions": "Hazine ve Maliye, İçişleri, Üniversiteler",
        "min_score": 84.20,
        "max_score": 91.80,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Siyasal bilgiler ve İİBF mezunlarına yönelik merkezi idari kadrolar.",
    },
    {
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4531",
        "department": "Bilgisayar Mühendisliği / Yazılım Müh.",
        "title": "Mühendis",
        "sample_institutions": "Bakanlıklar, Üniversiteler, KİT'ler",
        "min_score": 80.40,
        "max_score": 91.90,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Özel sektör talebi nedeniyle taşra ve üniversite kadrolarında 80–84 bandına inebilir.",
    },
    {
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4611",
        "department": "Elektrik-Elektronik Mühendisliği",
        "title": "Mühendis",
        "sample_institutions": "TEİAŞ, EÜAŞ, DHMİ, TCDD",
        "min_score": 81.20,
        "max_score": 92.60,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Yüksek kontenjan açan enerji ve havacılık KİT'leri en çok tercih edilen yerlerdir.",
    },
    {
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4639",
        "department": "Makine Mühendisliği",
        "title": "Mühendis",
        "sample_institutions": "TCDD, TTK, TÜRASAŞ, DSİ",
        "min_score": 79.42,
        "max_score": 91.50,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "KPSS-2026/1'de taşra ve KİT teşkilatlarında taban puan 79,42 seviyesine kadar indi.",
    },
    {
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4669",
        "department": "İnşaat Mühendisliği",
        "title": "Mühendis",
        "sample_institutions": "DSİ, KGM, Bakanlıklar",
        "min_score": 82.10,
        "max_score": 92.20,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "DSİ ve Karayolları Genel Müdürlüğü alımları dönemsel taban puanı belirler.",
    },
    {
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4703",
        "department": "Endüstri Mühendisliği",
        "title": "Mühendis",
        "sample_institutions": "KİT'ler, Bakanlıklar",
        "min_score": 83.50,
        "max_score": 92.80,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Kontenjan sayısının görece düşük olması nedeniyle rekabet yüksektir.",
    },
    {
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4689",
        "department": "Harita / Geomatik Mühendisliği",
        "title": "Mühendis",
        "sample_institutions": "TKGM, DSİ",
        "min_score": 78.90,
        "max_score": 89.40,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Tapu-kadastro ve sulama projesi mühendisliği alımlarıyla öne çıkar.",
    },
    {
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4747",
        "department": "Mimarlık",
        "title": "Mimar",
        "sample_institutions": "Bakanlıklar, Üniversiteler",
        "min_score": 82.70,
        "max_score": 91.60,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Şehir tercihi ve kurum türüne göre 83–88 aralığında yoğunlaşır.",
    },
    {
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4419",
        "department": "Hukuk",
        "title": "Avukat",
        "sample_institutions": "KİT'ler, Üniversiteler, Kurumlar",
        "min_score": 85.90,
        "max_score": 93.70,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Avukatlık ruhsatı şartıyla birlikte 86 puan ve üzeri rekabetçidir.",
    },
    {
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4605",
        "department": "Hemşirelik",
        "title": "Hemşire",
        "sample_institutions": "Üniversite Hastaneleri",
        "min_score": 77.46,
        "max_score": 83.20,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "KPSS-2026/1 döneminde üniversite hastanelerinde taban puan ~77,46–77,93 aralığındaydı.",
    },
    {
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4177",
        "department": "Psikoloji & Sosyal Hizmet",
        "title": "Psikolog, Sosyal Çalışmacı",
        "sample_institutions": "Bakanlıklar, Üniversite Hastaneleri",
        "min_score": 81.60,
        "max_score": 89.50,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "Aile ve sosyal hizmetler ağırlıklı pozisyonlarda 82–86 bandı sık görülür.",
    },
    {
        "level": "lisans",
        "kpss_type": "P3",
        "qual_code": "4825",
        "department": "Ziraat, Gıda & Maden / Özel Mühendislikler",
        "title": "Mühendis",
        "sample_institutions": "KİT'ler, TTK, TMO",
        "min_score": 71.58,
        "max_score": 86.40,
        "period": "KPSS-2026/1 & 2025/2",
        "note": "KPSS-2026/1'de TTK ve özel nitelikli mühendisliklerde taban puan 71,58'e kadar düştü.",
    },
]


def _tr_lower(value: str) -> str:
    return (value or "").replace("İ", "i").replace("I", "ı").lower()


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
    q: str = "",
    my_score: float | None = None,
    only_eligible: bool = False,
) -> dict[str, Any]:
    """Geçmiş merkezi atama taban puanı kayıtlarını eğitim düzeyi, arama ve kullanıcı puanına göre filtreler."""
    norm_level = (level or "all").strip().lower()
    if norm_level not in {"ortaogretim", "onlisans", "lisans", "all"}:
        norm_level = "all"

    level_records = [
        rec
        for rec in CENTRAL_MIN_SCORE_RECORDS
        if norm_level == "all" or rec["level"] == norm_level
    ]
    all_level_total = len(level_records)

    q_norm = _tr_lower(q.strip())
    matched: list[dict[str, Any]] = []
    eligible_count = 0

    for rec in level_records:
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

        match_status: str | None = None
        score_diff: float | None = None
        if my_score is not None:
            score_diff = round(my_score - float(rec["min_score"]), 2)
            if my_score >= float(rec["min_score"]):
                match_status = "eligible"
                eligible_count += 1
            elif my_score >= float(rec["min_score"]) - 3.0:
                match_status = "close"
            else:
                match_status = "below"

        item = {
            **rec,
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
    }
