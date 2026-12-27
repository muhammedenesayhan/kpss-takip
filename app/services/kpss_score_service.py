"""Çok yıllı KPSS puan hesaplama motoru (tüm resmî puan türleri: P94, P93, P1–P48, P10, P121, EKPSS).

Tek kaynak (single source of truth) olarak hem Python doğrulamasında hem de
istemci tarafındaki (`kpss_tools.js`) anlık hesaplamada birebir aynı ağırlık
ve yıl katsayıları kullanılır.

Not: ÖSYM'nin kesin standart sapma ve aday ortalama verileri sınav sonrası açıklandığından
geçmiş yıl karşılaştırmaları yayımlanmış sınav istatistiklerine kalibre edilmiş tahminî modellerdir.
"""
from __future__ import annotations

import math
from typing import Any

# Test tanımları: soru sayıları ve görüntülenecek adlar
TEST_SPECS: dict[str, dict[str, Any]] = {
    "gy": {"label": "Genel Yetenek (Türkçe + Matematik)", "short": "GY", "max": 60},
    "gk": {"label": "Genel Kültür (Tarih + Coğrafya + Vatandaşlık)", "short": "GK", "max": 60},
    "eb": {"label": "Eğitim Bilimleri", "short": "Eğitim", "max": 80},
    "oabt": {"label": "ÖABT (Alan Bilgisi)", "short": "ÖABT", "max": 75},
    "hukuk": {"label": "Hukuk", "short": "Hukuk", "max": 40},
    "iktisat": {"label": "İktisat", "short": "İktisat", "max": 40},
    "isletme": {"label": "İşletme", "short": "İşletme", "max": 40},
    "maliye": {"label": "Maliye", "short": "Maliye", "max": 40},
    "muhasebe": {"label": "Muhasebe", "short": "Muhasebe", "max": 40},
    "ceko": {"label": "Çalışma Ekonomisi ve End. İl.", "short": "ÇEKO", "max": 40},
    "istatistik": {"label": "İstatistik", "short": "İstatistik", "max": 40},
    "kamu": {"label": "Kamu Yönetimi", "short": "Kamu Y.", "max": 40},
    "uluslararasi": {"label": "Uluslararası İlişkiler", "short": "Ulus. İl.", "max": 40},
    "ekpss_gy": {"label": "Genel Yetenek (EKPSS)", "short": "GY", "max": 30},
    "ekpss_gk": {"label": "Genel Kültür (EKPSS)", "short": "GK", "max": 30},
}

# 17 ÖABT branşı için gerçekçi geçmiş yıl zorluk düzeltme faktörleri ve yaklaşık aday sayıları
OABT_BRANCHES: list[dict[str, Any]] = [
    {"code": "sinif", "label": "Sınıf Öğretmenliği", "adj": 0.0, "candidates": 42000},
    {"code": "turkce", "label": "Türkçe Öğretmenliği", "adj": 0.4, "candidates": 35000},
    {"code": "ilkogretim_mat", "label": "İlköğretim Matematik", "adj": 1.6, "candidates": 28000},
    {"code": "ingilizce", "label": "İngilizce", "adj": -0.3, "candidates": 32000},
    {"code": "okul_oncesi", "label": "Okul Öncesi", "adj": -1.1, "candidates": 48000},
    {"code": "pdr", "label": "Rehberlik / PDR", "adj": -0.6, "candidates": 26000},
    {"code": "sosyal", "label": "Sosyal Bilgiler", "adj": 0.5, "candidates": 24000},
    {"code": "fen", "label": "Fen Bilimleri", "adj": 1.2, "candidates": 27000},
    {"code": "dkab", "label": "Din Kültürü ve Ahlak Bilgisi", "adj": -0.9, "candidates": 45000},
    {"code": "tde", "label": "Türk Dili ve Edebiyatı", "adj": 0.2, "candidates": 38000},
    {"code": "tarih", "label": "Tarih", "adj": 0.8, "candidates": 22000},
    {"code": "cografya", "label": "Coğrafya", "adj": 0.6, "candidates": 12000},
    {"code": "beden", "label": "Beden Eğitimi", "adj": -0.4, "candidates": 30000},
    {"code": "biyoloji", "label": "Biyoloji", "adj": 1.0, "candidates": 14000},
    {"code": "fizik", "label": "Fizik", "adj": 2.1, "candidates": 10000},
    {"code": "kimya", "label": "Kimya", "adj": 1.5, "candidates": 11000},
    {"code": "lise_mat", "label": "Lise Matematik", "adj": 1.9, "candidates": 20000},
]
_OABT_BRANCH_MAP = {b["code"]: b for b in OABT_BRANCHES}

# Aday hacmine ve yayımlanmış sınav dağılımlarına göre kalibre edilmiş parçalı log10 sıralama eğrileri.
# Her çapa [puan, üst_dilim_oranı] şeklindedir ve puan azalan sırada tutulur.
RANK_DISTRIBUTIONS: dict[str, dict[str, Any]] = {
    "ortaogretim": {
        "total_candidates": 1800000,
        "anchors": [
            [100.0, 1e-7],
            [95.0, 0.0005],
            [90.0, 0.0038],
            [85.0, 0.018],
            [80.0, 0.062],
            [75.0, 0.165],
            [70.0, 0.34],
            [65.0, 0.56],
            [60.0, 0.76],
            [55.0, 0.90],
            [50.0, 0.97],
            [0.0, 1.0],
        ],
    },
    "onlisans": {
        "total_candidates": 1200000,
        "anchors": [
            [100.0, 1e-7],
            [95.0, 0.0006],
            [90.0, 0.0042],
            [85.0, 0.020],
            [80.0, 0.068],
            [75.0, 0.175],
            [70.0, 0.35],
            [65.0, 0.57],
            [60.0, 0.77],
            [55.0, 0.90],
            [50.0, 0.97],
            [0.0, 1.0],
        ],
    },
    "lisans_b": {
        "total_candidates": 1450000,
        "anchors": [
            [100.0, 1e-7],
            [95.0, 0.0007],
            [90.0, 0.0050],
            [85.0, 0.023],
            [80.0, 0.075],
            [75.0, 0.185],
            [70.0, 0.36],
            [65.0, 0.58],
            [60.0, 0.78],
            [55.0, 0.91],
            [50.0, 0.975],
            [0.0, 1.0],
        ],
    },
    "egitim": {
        "total_candidates": 480000,
        "anchors": [
            [100.0, 1e-7],
            [95.0, 0.0008],
            [90.0, 0.006],
            [85.0, 0.028],
            [80.0, 0.095],
            [75.0, 0.22],
            [70.0, 0.42],
            [65.0, 0.64],
            [60.0, 0.82],
            [55.0, 0.93],
            [50.0, 0.98],
            [0.0, 1.0],
        ],
    },
    "oabt": {
        "total_candidates": 25000,
        "anchors": [
            [100.0, 1e-7],
            [95.0, 0.0010],
            [90.0, 0.008],
            [85.0, 0.036],
            [80.0, 0.115],
            [75.0, 0.26],
            [70.0, 0.46],
            [65.0, 0.68],
            [60.0, 0.85],
            [55.0, 0.94],
            [50.0, 0.985],
            [0.0, 1.0],
        ],
    },
    "lisans_a": {
        "total_candidates": 145000,
        "anchors": [
            [100.0, 1e-7],
            [95.0, 0.0012],
            [90.0, 0.009],
            [85.0, 0.038],
            [80.0, 0.11],
            [75.0, 0.24],
            [70.0, 0.43],
            [65.0, 0.65],
            [60.0, 0.83],
            [55.0, 0.93],
            [50.0, 0.98],
            [0.0, 1.0],
        ],
    },
    "ekpss_p1": {
        "total_candidates": 60000,
        "anchors": [
            [100.0, 1e-6],
            [95.0, 0.0015],
            [90.0, 0.012],
            [85.0, 0.048],
            [80.0, 0.135],
            [75.0, 0.29],
            [70.0, 0.49],
            [65.0, 0.70],
            [60.0, 0.86],
            [55.0, 0.95],
            [50.0, 0.985],
            [0.0, 1.0],
        ],
    },
    "ekpss_p2": {
        "total_candidates": 22000,
        "anchors": [
            [100.0, 1e-6],
            [95.0, 0.0015],
            [90.0, 0.012],
            [85.0, 0.048],
            [80.0, 0.135],
            [75.0, 0.29],
            [70.0, 0.49],
            [65.0, 0.70],
            [60.0, 0.86],
            [55.0, 0.95],
            [50.0, 0.985],
            [0.0, 1.0],
        ],
    },
    "ekpss_p3": {
        "total_candidates": 18000,
        "anchors": [
            [100.0, 1e-6],
            [95.0, 0.0015],
            [90.0, 0.012],
            [85.0, 0.048],
            [80.0, 0.135],
            [75.0, 0.29],
            [70.0, 0.49],
            [65.0, 0.70],
            [60.0, 0.86],
            [55.0, 0.95],
            [50.0, 0.985],
            [0.0, 1.0],
        ],
    },
}

# Kalibre edilmiş yıl bazlı taban puan ve ağırlıklı normalleştirme parametreleri:
# Puan = clamp(base_y + (100 - base_y) * weighted_ratio_adj, 0, 100)
# 60/60 (ratio = 1.0) daima tam 100.000 puan verir.
# 30/30 (ratio = 0.5): P94 ~73-76, P93 ~72-75, P3 ~71-74 aralığında gerçekçi dağılım üretir.
YEAR_CALIBRATION: dict[str, dict[str, dict[str, Any]]] = {
    "ortaogretim": {
        "2020": {"label": "2020", "base": 51.8, "test_mult": {"gy": 1.03, "gk": 0.97}, "curve": 0.96},
        "2022": {"label": "2022", "base": 50.4, "test_mult": {"gy": 1.05, "gk": 0.95}, "curve": 0.94},
        "2024": {"label": "2024", "base": 48.9, "test_mult": {"gy": 1.04, "gk": 0.96}, "curve": 0.93},
        "2026": {"label": "2026 (Tah.)", "base": 49.6, "test_mult": {"gy": 1.03, "gk": 0.97}, "curve": 0.95},
    },
    "onlisans": {
        "2020": {"label": "2020", "base": 50.2, "test_mult": {"gy": 1.04, "gk": 0.96}, "curve": 0.95},
        "2022": {"label": "2022", "base": 49.1, "test_mult": {"gy": 1.06, "gk": 0.94}, "curve": 0.93},
        "2024": {"label": "2024", "base": 47.6, "test_mult": {"gy": 1.04, "gk": 0.96}, "curve": 0.92},
        "2026": {"label": "2026 (Tah.)", "base": 48.3, "test_mult": {"gy": 1.03, "gk": 0.97}, "curve": 0.94},
    },
    "lisans": {
        "2022": {"label": "2022", "base": 47.9, "test_mult": {"gy": 1.06, "gk": 0.94, "eb": 0.98, "oabt": 1.02}, "curve": 0.92},
        "2023": {"label": "2023", "base": 46.8, "test_mult": {"gy": 1.04, "gk": 0.96, "eb": 0.99, "oabt": 1.01}, "curve": 0.91},
        "2024": {"label": "2024", "base": 45.9, "test_mult": {"gy": 1.05, "gk": 0.95, "eb": 1.00, "oabt": 1.03}, "curve": 0.90},
        "2025": {"label": "2025", "base": 46.6, "test_mult": {"gy": 1.04, "gk": 0.96, "eb": 0.99, "oabt": 1.02}, "curve": 0.91},
        "2026": {"label": "2026 (Tah.)", "base": 46.2, "test_mult": {"gy": 1.05, "gk": 0.95, "eb": 1.00, "oabt": 1.02}, "curve": 0.91},
    },
    "ekpss": {
        "2020": {"label": "2020", "base": 52.4, "test_mult": {"ekpss_gy": 1.02, "ekpss_gk": 0.98}, "curve": 0.97},
        "2022": {"label": "2022", "base": 51.2, "test_mult": {"ekpss_gy": 1.04, "ekpss_gk": 0.96}, "curve": 0.96},
        "2024": {"label": "2024", "base": 50.1, "test_mult": {"ekpss_gy": 1.03, "ekpss_gk": 0.97}, "curve": 0.95},
        "2026": {"label": "2026 (Tah.)", "base": 50.8, "test_mult": {"ekpss_gy": 1.03, "ekpss_gk": 0.97}, "curve": 0.96},
    },
}

# Resmî ÖSYM yüzde ağırlıkları (toplam = 100):
# P1–P3 (Lisans B), P10 (Eğitim Bilimleri), P121 (ÖABT) ve tüm A Grubu P4–P9, P11–P48.
SCORE_TYPES: list[dict[str, Any]] = [
    # --- Ortaöğretim & Ön Lisans ---
    {
        "code": "P94",
        "group": "ortaogretim",
        "weights": {"gy": 50, "gk": 50},
        "usage": "Ortaöğretim (Lise) mezunları B Grubu memuriyet ve merkezi atamalar",
        "listings_url": "/ilanlar?kpss_type=P94",
    },
    {
        "code": "P93",
        "group": "onlisans",
        "weights": {"gy": 50, "gk": 50},
        "usage": "Ön Lisans mezunları B Grubu memuriyet ve merkezi atamalar",
        "listings_url": "/ilanlar?kpss_type=P93",
    },
    # --- Lisans B Grubu (P1–P3) ---
    {
        "code": "P1",
        "group": "lisans_b",
        "weights": {"gy": 70, "gk": 30},
        "usage": "Sayısal ağırlıklı bazı uzmanlık ve müfettiş yardımcılığı kadroları",
        "listings_url": "/ilanlar?kpss_type=P3",
    },
    {
        "code": "P2",
        "group": "lisans_b",
        "weights": {"gy": 60, "gk": 40},
        "usage": "Genel Yetenek ağırlıklı uzman yardımcılıkları",
        "listings_url": "/ilanlar?kpss_type=P3",
    },
    {
        "code": "P3",
        "group": "lisans_b",
        "weights": {"gy": 50, "gk": 50},
        "usage": "Tüm Lisans B Grubu memuriyet, merkezi atama ve 4/B sözleşmeli alımlar",
        "listings_url": "/ilanlar?kpss_type=P3",
    },
    # --- Eğitim Bilimleri & ÖABT ---
    {
        "code": "P10",
        "group": "egitim",
        "weights": {"gy": 30, "gk": 30, "eb": 40},
        "usage": "ÖABT uygulanmayan öğretmenlik branşları (MEB)",
        "listings_url": "/ilanlar?kpss_type=P3",
    },
    {
        "code": "P121",
        "group": "oabt",
        "weights": {"gy": 15, "gk": 15, "eb": 20, "oabt": 50},
        "usage": "ÖABT uygulanan öğretmenlik alan atamaları (MEB)",
        "listings_url": "/ilanlar?kpss_type=P3",
    },
    # --- EKPSS ---
    {
        "code": "EKPSSP1",
        "group": "ekpss",
        "weights": {"ekpss_gy": 50, "ekpss_gk": 50},
        "level_adj": 0.6,
        "usage": "EKPSS Ortaöğretim (Lise) engelli kamu personeli yerleştirmeleri",
        "listings_url": "/ilanlar",
    },
    {
        "code": "EKPSSP2",
        "group": "ekpss",
        "weights": {"ekpss_gy": 50, "ekpss_gk": 50},
        "level_adj": 0.0,
        "usage": "EKPSS Ön Lisans engelli kamu personeli yerleştirmeleri",
        "listings_url": "/ilanlar",
    },
    {
        "code": "EKPSSP3",
        "group": "ekpss",
        "weights": {"ekpss_gy": 50, "ekpss_gk": 50},
        "level_adj": -0.8,
        "usage": "EKPSS Lisans engelli kamu personeli yerleştirmeleri",
        "listings_url": "/ilanlar",
    },
    # --- Lisans A Grubu: P4–P9 ve P11–P48 (44 resmî A Grubu puan türü -> P1..P48 eksiksiz) ---
    {"code": "P4", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "hukuk": 40, "iktisat": 40}, "usage": "Hukuk & İktisat ağırlıklı uzman yardımcılıkları"},
    {"code": "P5", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "hukuk": 40, "maliye": 40}, "usage": "Hukuk & Maliye ağırlıklı kadrolar"},
    {"code": "P6", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "hukuk": 50, "kamu": 30}, "usage": "Hukuk & Kamu Yönetimi ağırlıklı müfettişlikler"},
    {"code": "P7", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "hukuk": 50, "uluslararasi": 30}, "usage": "Hukuk & Uluslararası İlişkiler kadroları"},
    {"code": "P8", "group": "lisans_a", "weights": {"gy": 15, "gk": 15, "hukuk": 70}, "usage": "Adalet, bakanlık ve kurum hukuk uzmanlıkları"},
    {"code": "P9", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "hukuk": 40, "iktisat": 20, "kamu": 20}, "usage": "Genel hukuk-iktisat-kamu karma kadrolar"},
    {"code": "P11", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "hukuk": 40, "iktisat": 20, "maliye": 20}, "usage": "Gelir, Hazine ve bakanlık denetim yardımcılıkları"},
    {"code": "P12", "group": "lisans_a", "weights": {"gy": 15, "gk": 15, "iktisat": 70}, "usage": "Ekonomi, TCMB ve iktisat ağırlıklı uzmanlıklar"},
    {"code": "P13", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "iktisat": 50, "istatistik": 30}, "usage": "İktisat & İstatistik (TÜİK, BDDK, TCMB)"},
    {"code": "P14", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "iktisat": 40, "maliye": 40}, "usage": "İktisat & Maliye (Hazine, Ticaret, SPK)"},
    {"code": "P15", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "iktisat": 40, "isletme": 40}, "usage": "İktisat & İşletme ağırlıklı uzmanlıklar"},
    {"code": "P16", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "iktisat": 40, "muhasebe": 40}, "usage": "İktisat & Muhasebe (Sayıştay, BDDK, KGK)"},
    {"code": "P17", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "iktisat": 40, "ceko": 40}, "usage": "İktisat & Çalışma Ekonomisi (SGK, ÇSGB)"},
    {"code": "P18", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "iktisat": 40, "kamu": 40}, "usage": "İktisat & Kamu Yönetimi uzmanlıkları"},
    {"code": "P19", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "iktisat": 40, "uluslararasi": 40}, "usage": "İktisat & Uluslararası İlişkiler (Ticaret, AB)"},
    {"code": "P20", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "iktisat": 30, "maliye": 30, "hukuk": 20}, "usage": "Maliye-İktisat-Hukuk karma uzmanlıklar"},
    {"code": "P21", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "iktisat": 25, "maliye": 25, "muhasebe": 30}, "usage": "Muhasebe, mali denetim ve vergi kadroları"},
    {"code": "P22", "group": "lisans_a", "weights": {"gy": 15, "gk": 15, "isletme": 70}, "usage": "İşletme ağırlıklı kamu uzman yardımcılıkları"},
    {"code": "P23", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "isletme": 40, "muhasebe": 40}, "usage": "İşletme & Muhasebe (Banka/Kurul denetimleri)"},
    {"code": "P24", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "isletme": 40, "maliye": 40}, "usage": "İşletme & Maliye ağırlıklı kadrolar"},
    {"code": "P25", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "isletme": 40, "hukuk": 40}, "usage": "İşletme & Hukuk karma kadrolar"},
    {"code": "P26", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "isletme": 40, "kamu": 40}, "usage": "İşletme & Kamu Yönetimi kadroları"},
    {"code": "P27", "group": "lisans_a", "weights": {"gy": 15, "gk": 15, "maliye": 70}, "usage": "Maliye ağırlıklı Hazine & Vergi uzmanlıkları"},
    {"code": "P28", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "maliye": 40, "muhasebe": 40}, "usage": "Maliye & Muhasebe (Defterdarlık, GİB)"},
    {"code": "P29", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "maliye": 30, "kamu": 50}, "usage": "Kamu Yönetimi & Maliye (İçişleri, Kaymakamlık ön hazırlık)"},
    {"code": "P30", "group": "lisans_a", "weights": {"gy": 15, "gk": 15, "kamu": 70}, "usage": "Kamu Yönetimi ağırlıklı bakanlık uzmanlıkları"},
    {"code": "P31", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "kamu": 40, "uluslararasi": 40}, "usage": "Kamu Yönetimi & Uluslararası İlişkiler"},
    {"code": "P32", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "kamu": 40, "ceko": 40}, "usage": "Kamu Yönetimi & ÇEKO"},
    {"code": "P33", "group": "lisans_a", "weights": {"gy": 15, "gk": 15, "uluslararasi": 70}, "usage": "Dışişleri, AB ve uluslararası ilişkiler uzmanlıkları"},
    {"code": "P34", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "uluslararasi": 50, "hukuk": 30}, "usage": "Uluslararası Hukuk ve diplomasi odaklı kadrolar"},
    {"code": "P35", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "uluslararasi": 50, "iktisat": 30}, "usage": "Dış ticaret ve uluslararası ekonomi kadroları"},
    {"code": "P36", "group": "lisans_a", "weights": {"gy": 15, "gk": 15, "muhasebe": 70}, "usage": "Muhasebe, denetim ve mali müşavirlik kadroları"},
    {"code": "P37", "group": "lisans_a", "weights": {"gy": 15, "gk": 15, "ceko": 70}, "usage": "Çalışma ve Sosyal Güvenlik (SGK, İŞKUR)"},
    {"code": "P38", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "ceko": 40, "hukuk": 40}, "usage": "İş Müfettişliği ve SGK denetmen yardımcılığı"},
    {"code": "P39", "group": "lisans_a", "weights": {"gy": 15, "gk": 15, "istatistik": 70}, "usage": "TÜİK ve veri/istatistik uzman yardımcılıkları"},
    {"code": "P40", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "istatistik": 40, "iktisat": 40}, "usage": "Ekonometri & İstatistik ağırlıklı kurullar"},
    {"code": "P41", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "istatistik": 40, "isletme": 40}, "usage": "İstatistik & İşletme analitik kadrolar"},
    {"code": "P42", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "hukuk": 20, "iktisat": 20, "maliye": 20, "muhasebe": 20}, "usage": "4'lü klasik A Grubu (Hukuk-İktisat-Maliye-Muhasebe)"},
    {"code": "P43", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "iktisat": 25, "maliye": 25, "isletme": 15, "muhasebe": 15}, "usage": "Gelir Uzman Yardımcılığı (GUY) & Maliye kadroları"},
    {"code": "P44", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "hukuk": 25, "iktisat": 25, "maliye": 15, "kamu": 15}, "usage": "Bakanlık müfettiş ve uzman yardımcılıkları"},
    {"code": "P45", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "hukuk": 20, "iktisat": 20, "kamu": 20, "uluslararasi": 20}, "usage": "Siyasal bilgiler & kamu karma uzmanlıkları"},
    {"code": "P46", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "hukuk": 20, "maliye": 20, "muhasebe": 20, "isletme": 20}, "usage": "İç denetçi ve mali hizmetler uzmanlıkları"},
    {"code": "P47", "group": "lisans_a", "weights": {"gy": 10, "gk": 10, "iktisat": 20, "maliye": 20, "ceko": 20, "kamu": 20}, "usage": "Sosyal güvenlik ve ekonomi karma uzmanlıkları"},
    {
        "code": "P48",
        "group": "lisans_a",
        "weights": {"gy": 10, "gk": 10, "hukuk": 20, "iktisat": 20, "maliye": 20, "muhasebe": 20},
        "usage": "Vergi Müfettiş Yardımcılığı, Hazine & Maliye, Sayıştay, BDDK, SPK",
    },
]

EXAM_GROUPS: list[dict[str, Any]] = [
    {
        "id": "ortaogretim",
        "label": "Ortaöğretim (P94)",
        "short": "P94 · Lise",
        "tests": ["gy", "gk"],
        "cal_key": "ortaogretim",
        "score_groups": ["ortaogretim"],
        "sample": {"gy": [38, 8], "gk": [40, 6]},
        "description": "Lise mezunları için B Grubu KPSS puanı (P94). Geçmiş sınav yıllarına göre (2020–2026) yaklaşık puan karşılaştırması.",
    },
    {
        "id": "onlisans",
        "label": "Ön Lisans (P93)",
        "short": "P93 · Ön Lisans",
        "tests": ["gy", "gk"],
        "cal_key": "onlisans",
        "score_groups": ["onlisans"],
        "sample": {"gy": [36, 10], "gk": [39, 7]},
        "description": "2 yıllık üniversite mezunları için B Grubu KPSS puanı (P93).",
    },
    {
        "id": "lisans_b",
        "label": "Lisans B (P1–P3)",
        "short": "P1–P3 · Lisans B",
        "tests": ["gy", "gk"],
        "cal_key": "lisans",
        "score_groups": ["lisans_b"],
        "sample": {"gy": [41, 7], "gk": [38, 9]},
        "description": "4 yıllık lisans mezunları için P1, P2 ve P3 puan türleri.",
    },
    {
        "id": "egitim",
        "label": "Eğitim Bilimleri (P10)",
        "short": "P10 · Eğitim",
        "tests": ["gy", "gk", "eb"],
        "cal_key": "lisans",
        "score_groups": ["egitim", "lisans_b"],
        "sample": {"gy": [38, 8], "gk": [36, 10], "eb": [58, 12]},
        "description": "ÖABT uygulanmayan öğretmenlik branşları için P10 ile birlikte P1–P3 puanları.",
    },
    {
        "id": "oabt",
        "label": "ÖABT Öğretmenlik (P121)",
        "short": "P121 · ÖABT",
        "tests": ["gy", "gk", "eb", "oabt"],
        "cal_key": "lisans",
        "score_groups": ["oabt", "egitim", "lisans_b"],
        "sample": {"gy": [38, 8], "gk": [36, 10], "eb": [58, 12], "oabt": [50, 12]},
        "description": "17 ÖABT branşına göre ağırlıklandırılmış P121, P10 ve P3 puan tahminleri.",
    },
    {
        "id": "lisans_a",
        "label": "A Grubu (P4–P48)",
        "short": "P4–P48 · A Grubu",
        "tests": ["gy", "gk", "hukuk", "iktisat", "isletme", "maliye", "muhasebe", "ceko", "istatistik", "kamu", "uluslararasi"],
        "cal_key": "lisans",
        "score_groups": ["lisans_a", "lisans_b"],
        "sample": {
            "gy": [40, 6],
            "gk": [38, 8],
            "hukuk": [26, 6],
            "iktisat": [25, 7],
            "isletme": [24, 6],
            "maliye": [27, 5],
            "muhasebe": [23, 7],
            "ceko": [22, 6],
            "istatistik": [18, 6],
            "kamu": [25, 6],
            "uluslararasi": [22, 6],
        },
        "description": "Müfettişlik, uzman yardımcılığı ve denetmenlik kadroları için P4–P48 (44 A Grubu puanı + P1–P3) tamamı.",
    },
    {
        "id": "ekpss",
        "label": "EKPSS",
        "short": "EKPSS",
        "tests": ["ekpss_gy", "ekpss_gk"],
        "cal_key": "ekpss",
        "score_groups": ["ekpss"],
        "sample": {"ekpss_gy": [20, 4], "ekpss_gk": [22, 3]},
        "description": "Engelli Kamu Personeli Seçme Sınavı (Ortaöğretim EKPSSP1, Ön Lisans EKPSSP2, Lisans EKPSSP3).",
    },
]
_EXAM_GROUP_MAP = {g["id"]: g for g in EXAM_GROUPS}


def compute_net(correct: float, wrong: float, max_questions: int) -> float:
    """Doğru ve yanlış sayısından ÖSYM 4 yanlış 1 doğru götürür kuralıyla net hesaplar."""
    c = float(correct)
    w = float(wrong)
    if c < 0 or w < 0:
        raise ValueError("Doğru ve yanlış sayıları negatif olamaz.")
    if c + w > max_questions:
        raise ValueError(f"Doğru + yanlış toplamı soru sayısını ({max_questions}) aşamaz.")
    return round(c - (w / 4.0), 2)


def _clamp_score(value: float) -> float:
    if value < 0.0:
        return 0.0
    if value > 100.0:
        return 100.0
    return round(value, 3)


def _resolve_rank_dist_key(group: str, score_code: str) -> str:
    if group == "ekpss":
        code_upper = (score_code or "").upper()
        if code_upper == "EKPSSP1":
            return "ekpss_p1"
        if code_upper == "EKPSSP2":
            return "ekpss_p2"
        return "ekpss_p3"
    if group in RANK_DISTRIBUTIONS:
        return group
    return "lisans_b"


def estimate_kpss_rank(
    score: float,
    group: str,
    score_code: str,
    *,
    oabt_branch: str = "sinif",
) -> dict[str, Any] | None:
    """Verilen KPSS puanı için parçalı log10 interpolasyonla tahminî sıralama ve yüzdelik dilim üretir."""
    s = float(score)
    if s <= 0.0:
        return None

    dist_key = _resolve_rank_dist_key(group, score_code)
    dist = RANK_DISTRIBUTIONS[dist_key]
    total = int(dist["total_candidates"])
    if dist_key == "oabt":
        branch = _OABT_BRANCH_MAP.get(oabt_branch, OABT_BRANCHES[0])
        total = int(branch.get("candidates", total))

    if s >= 99.999:
        return {
            "estimated_rank": 1,
            "rank_min": 1,
            "rank_max": 1,
            "percentile": 0.01,
            "total_candidates": total,
        }

    anchors: list[list[float]] = dist["anchors"]
    frac = 1.0
    for idx in range(len(anchors) - 1):
        s_hi, f_hi = float(anchors[idx][0]), float(anchors[idx][1])
        s_lo, f_lo = float(anchors[idx + 1][0]), float(anchors[idx + 1][1])
        if s >= s_lo:
            span = s_hi - s_lo
            t = (s - s_lo) / span if span > 0 else 1.0
            t = max(0.0, min(1.0, t))
            log_f = math.log10(f_lo) + t * (math.log10(f_hi) - math.log10(f_lo))
            frac = max(0.0, min(1.0, 10.0 ** log_f))
            break

    estimated_rank = max(1, min(total, round(frac * total)))
    rank_min = max(1, round(estimated_rank * 0.85))
    rank_max = min(total, max(estimated_rank, round(estimated_rank * 1.15)))
    percentile = round(max(0.01, min(100.0, (estimated_rank / total) * 100.0)), 2)

    return {
        "estimated_rank": estimated_rank,
        "rank_min": rank_min,
        "rank_max": rank_max,
        "percentile": percentile,
        "total_candidates": total,
    }


def calculate_kpss_scores(
    exam_type: str,
    inputs: dict[str, dict[str, float]],
    *,
    oabt_branch: str = "sinif",
) -> dict[str, Any]:
    """Verilen sınav türü ve doğru/yanlış sayılarıyla tüm ilgili puan türlerini yıllara göre hesaplar."""
    exam = _EXAM_GROUP_MAP.get(exam_type)
    if exam is None:
        raise ValueError(f"Desteklenmeyen sınav türü: {exam_type}")

    cal_years = YEAR_CALIBRATION[exam["cal_key"]]
    nets: dict[str, float] = {}
    for test_key in exam["tests"]:
        spec = TEST_SPECS[test_key]
        raw = inputs.get(test_key) or {}
        nets[test_key] = compute_net(
            raw.get("correct", 0),
            raw.get("wrong", 0),
            int(spec["max"]),
        )

    # ÖSYM 0.5 net alt sınırı kontrolü (GY ve GK'nın ikisinde de en az 0.5 net gerekir)
    gy_key = "ekpss_gy" if exam_type == "ekpss" else "gy"
    gk_key = "ekpss_gk" if exam_type == "ekpss" else "gk"
    is_valid_minimum_net = nets.get(gy_key, 0.0) >= 0.5 and nets.get(gk_key, 0.0) >= 0.5

    branch = _OABT_BRANCH_MAP.get(oabt_branch, OABT_BRANCHES[0])
    target_groups = set(exam["score_groups"])
    relevant_scores = [s for s in SCORE_TYPES if s["group"] in target_groups]

    results: list[dict[str, Any]] = []
    for score_def in relevant_scores:
        weights: dict[str, int] = score_def["weights"]
        total_weight = float(sum(weights.values()))
        by_year: dict[str, float] = {}

        for year_key, year_cfg in cal_years.items():
            if not is_valid_minimum_net:
                by_year[year_key] = 0.0
                continue
            mults: dict[str, float] = year_cfg["test_mult"]
            weighted_sum = 0.0
            max_weighted_sum = 0.0
            for test_key, w in weights.items():
                max_q = float(TEST_SPECS[test_key]["max"])
                net_val = max(0.0, nets.get(test_key, 0.0))
                m = float(mults.get(test_key, 1.0))
                weighted_sum += w * m * (net_val / max_q)
                max_weighted_sum += w * m

            ratio = (weighted_sum / max_weighted_sum) if max_weighted_sum > 0 else 0.0
            ratio = max(0.0, min(1.0, ratio))
            base = float(year_cfg["base"])
            curve = float(year_cfg["curve"])
            curved_ratio = ratio ** curve
            score = base + (100.0 - base) * curved_ratio

            # ÖABT branş zorluk düzeltmesi (tam puanda 100.0 sınırını aşmaz)
            if score_def["code"] == "P121" and 0.0 < ratio < 1.0:
                score += float(branch["adj"]) * (1.0 - abs(ratio - 0.6))
            # EKPSS öğrenim düzeyi düzeltmesi (tam puanda 100.0 korunur)
            lvl_adj = float(score_def.get("level_adj", 0.0))
            if lvl_adj and 0.0 < ratio < 1.0:
                score += lvl_adj * (1.0 - ratio)

            by_year[year_key] = _clamp_score(score)

        vals = list(by_year.values())
        latest_year = list(cal_years.keys())[-1]
        rank_by_year: dict[str, dict[str, Any] | None] = {
            yk: (
                estimate_kpss_rank(
                    by_year[yk],
                    score_def["group"],
                    score_def["code"],
                    oabt_branch=branch["code"],
                )
                if is_valid_minimum_net
                else None
            )
            for yk in cal_years
        }
        results.append(
            {
                "code": score_def["code"],
                "group": score_def["group"],
                "weights": weights,
                "usage": score_def["usage"],
                "listings_url": score_def.get("listings_url", "/ilanlar?kpss_type=P3"),
                "by_year": by_year,
                "rank_by_year": rank_by_year,
                "latest_rank": rank_by_year.get(latest_year),
                "min_score": round(min(vals), 3) if vals else 0.0,
                "avg_score": round(sum(vals) / len(vals), 3) if vals else 0.0,
                "max_score": round(max(vals), 3) if vals else 0.0,
                "latest_score": by_year.get(latest_year, 0.0),
                "total_weight": int(total_weight),
            }
        )

    return {
        "exam_type": exam_type,
        "exam_label": exam["label"],
        "years": [
            {"key": yk, "label": yv["label"]} for yk, yv in cal_years.items()
        ],
        "nets": nets,
        "is_valid_minimum_net": is_valid_minimum_net,
        "oabt_branch": branch["code"] if exam_type == "oabt" else None,
        "scores": results,
    }


def export_calculator_config_json() -> dict[str, Any]:
    """İstemci tarafı anlık hesaplama için tek kaynak yapılandırma verisini döndürür."""
    return {
        "tests": TEST_SPECS,
        "oabt_branches": OABT_BRANCHES,
        "year_calibration": YEAR_CALIBRATION,
        "rank_distributions": RANK_DISTRIBUTIONS,
        "score_types": SCORE_TYPES,
        "exam_groups": EXAM_GROUPS,
    }
