"""ÖSYM KPSS konuları, ders soru dağılımları ve sınav müfredatı veri servisi.

Her konuya benzersiz ve kalıcı bir `id` atanır; böylece girişsiz web kullanıcıları
`localStorage` üzerinden kendi çalışma ilerlemelerini kalıcı olarak takip edebilir.
"""
from __future__ import annotations

from typing import Any

KPSS_EXAM_LEVELS_OVERVIEW: list[dict[str, str]] = [
    {
        "level": "KPSS Ortaöğretim (Lise)",
        "score_type": "P94",
        "questions": "120 soru (60 GY + 60 GK)",
        "duration": "130 dakika",
        "frequency": "2 yılda bir (çift yıllar)",
        "validity": "2 yıl",
    },
    {
        "level": "KPSS Ön Lisans",
        "score_type": "P93",
        "questions": "120 soru (60 GY + 60 GK)",
        "duration": "130 dakika",
        "frequency": "2 yılda bir (çift yıllar)",
        "validity": "2 yıl",
    },
    {
        "level": "KPSS Lisans (B Grubu)",
        "score_type": "P1, P2, P3",
        "questions": "120 soru (60 GY + 60 GK)",
        "duration": "130 dakika",
        "frequency": "Her yıl (B grubu merkezi atama çift yıl)",
        "validity": "2 yıl",
    },
    {
        "level": "Eğitim Bilimleri",
        "score_type": "P10",
        "questions": "80 soru (+ GY-GK 120)",
        "duration": "100 dakika",
        "frequency": "Her yıl",
        "validity": "1 yıl",
    },
    {
        "level": "ÖABT (Öğretmenlik Alan)",
        "score_type": "P121",
        "questions": "75 soru (+ GY-GK + EB)",
        "duration": "120–150 dakika",
        "frequency": "Her yıl",
        "validity": "1 yıl",
    },
    {
        "level": "Lisans A Grubu (Alan Bilgisi)",
        "score_type": "P4–P48",
        "questions": "9 ders × 40 soru (isteğe bağlı oturumlar)",
        "duration": "Ders başına ~50–60 dakika",
        "frequency": "Her yıl",
        "validity": "2 yıl",
    },
    {
        "level": "EKPSS",
        "score_type": "EKPSSP1 / P2 / P3",
        "questions": "60 soru (30 GY + 30 GK)",
        "duration": "60 dakika (engel durumuna göre ek süre)",
        "frequency": "2 yılda bir (çift yıllar)",
        "validity": "4 yıl",
    },
]

_CURRICULUM_GROUPS: list[dict[str, Any]] = [
    {
        "id": "gy",
        "label": "Genel Yetenek",
        "question_total": 60,
        "badge": "GY · 60 Soru",
        "description": "Ortaöğretim (P94), Ön Lisans (P93) ve Lisans (P3) sınavlarının tamamında ortaktır.",
        "subjects": [
            {
                "id": "gy-turkce",
                "name": "Türkçe",
                "question_count": 30,
                "note": "Paragraf ve sözel mantık toplamda sınavın yarısından fazlasını oluşturur.",
                "topics": [
                    {"id": "gy-tr-01", "title": "Sözcükte Anlam", "weight": "2–3 soru"},
                    {"id": "gy-tr-02", "title": "Cümlede Anlam", "weight": "2–3 soru"},
                    {"id": "gy-tr-03", "title": "Paragrafta Anlam (Ana Düşünce, Yardımcı Düşünce, Yapı)", "weight": "14–16 soru"},
                    {"id": "gy-tr-04", "title": "Ses Bilgisi", "weight": "1 soru"},
                    {"id": "gy-tr-05", "title": "Yazım Kuralları", "weight": "1–2 soru"},
                    {"id": "gy-tr-06", "title": "Noktalama İşaretleri", "weight": "1 soru"},
                    {"id": "gy-tr-07", "title": "Sözcükte Yapı ve Ekler", "weight": "1 soru"},
                    {"id": "gy-tr-08", "title": "Sözcük Türleri (İsim, Sıfat, Zamir, Zarf, Edat, Bağlaç, Fiil)", "weight": "1–2 soru"},
                    {"id": "gy-tr-09", "title": "Cümlenin Ögeleri", "weight": "1 soru"},
                    {"id": "gy-tr-10", "title": "Cümle Türleri", "weight": "0–1 soru"},
                    {"id": "gy-tr-11", "title": "Anlatım Bozuklukları", "weight": "0–1 soru"},
                    {"id": "gy-tr-12", "title": "Sözel Mantık ve Muhakeme", "weight": "4 soru"},
                ],
            },
            {
                "id": "gy-mat",
                "name": "Matematik ve Geometri",
                "question_count": 30,
                "note": "Problemler, sayısal mantık ve temel cebir en yüksek getirili konulardır.",
                "topics": [
                    {"id": "gy-ma-01", "title": "Temel Kavramlar ve Sayı Basamakları", "weight": "1–2 soru"},
                    {"id": "gy-ma-02", "title": "Bölme, Bölünebilme ve EBOB–EKOK", "weight": "1 soru"},
                    {"id": "gy-ma-03", "title": "Rasyonel ve Ondalık Sayılar", "weight": "2–3 soru"},
                    {"id": "gy-ma-04", "title": "Basit Eşitsizlikler ve Mutlak Değer", "weight": "1–2 soru"},
                    {"id": "gy-ma-05", "title": "Üslü ve Köklü Sayılar", "weight": "2–3 soru"},
                    {"id": "gy-ma-06", "title": "Çarpanlara Ayırma", "weight": "1 soru"},
                    {"id": "gy-ma-07", "title": "Oran–Orantı ve Denklem Çözme", "weight": "1–2 soru"},
                    {"id": "gy-ma-08", "title": "Problemler (Sayı, Kesir, Yaş, İşçi, Hareket, Yüzde–Kâr–Zarar, Karışım, Grafik)", "weight": "10–12 soru"},
                    {"id": "gy-ma-09", "title": "Kümeler, Fonksiyonlar, İşlem ve Modüler Aritmetik", "weight": "2 soru"},
                    {"id": "gy-ma-10", "title": "Permütasyon, Kombinasyon ve Olasılık", "weight": "1–2 soru"},
                    {"id": "gy-ma-11", "title": "Sayısal Mantık", "weight": "3–4 soru"},
                    {"id": "gy-ma-12", "title": "Geometri (Açılar, Üçgenler, Çokgen–Dörtgen, Çember–Daire, Analitik, Katı Cisimler)", "weight": "3–4 soru"},
                ],
            },
        ],
    },
    {
        "id": "gk",
        "label": "Genel Kültür",
        "question_total": 60,
        "badge": "GK · 60 Soru",
        "description": "Tüm B Grubu, Öğretmenlik ve A Grubu adayları için ortak 60 soruluk oturumdur.",
        "subjects": [
            {
                "id": "gk-tarih",
                "name": "Tarih",
                "question_count": 27,
                "note": "Kurtuluş Savaşı, Atatürk İlke ve İnkılapları ile Osmanlı Tarihi belirleyicidir.",
                "topics": [
                    {"id": "gk-ta-01", "title": "İslamiyet Öncesi Türk Tarihi ve Kültür–Uygarlık", "weight": "1 soru"},
                    {"id": "gk-ta-02", "title": "İlk Türk–İslam Devletleri ve Türkiye Tarihi", "weight": "2 soru"},
                    {"id": "gk-ta-03", "title": "Osmanlı Devleti Kültür ve Medeniyeti", "weight": "3 soru"},
                    {"id": "gk-ta-04", "title": "Osmanlı Siyasi Tarihi (Kuruluş, Yükselme, Duraklama, Gerileme, Dağılma)", "weight": "6 soru"},
                    {"id": "gk-ta-05", "title": "20. Yüzyıl Başlarında Osmanlı ve I. Dünya Savaşı", "weight": "2 soru"},
                    {"id": "gk-ta-06", "title": "Kurtuluş Savaşı Hazırlık Dönemi ve Cepheler", "weight": "5 soru"},
                    {"id": "gk-ta-07", "title": "Atatürk İlke ve İnkılapları", "weight": "4 soru"},
                    {"id": "gk-ta-08", "title": "Atatürk Dönemi Türk Dış Politikası", "weight": "1 soru"},
                    {"id": "gk-ta-09", "title": "Çağdaş Türk ve Dünya Tarihi", "weight": "3 soru"},
                ],
            },
            {
                "id": "gk-cografya",
                "name": "Coğrafya",
                "question_count": 18,
                "note": "Sadece Türkiye Coğrafyası kapsamındaki güncel TÜİK ve harita verileri sorulur.",
                "topics": [
                    {"id": "gk-co-01", "title": "Türkiye'nin Coğrafi Konumu ve Matematik/Özel Sonuçları", "weight": "1–2 soru"},
                    {"id": "gk-co-02", "title": "Türkiye'nin Yer Şekilleri (Dağlar, Ovalar, Platolar, Akarsular, Göller)", "weight": "3–4 soru"},
                    {"id": "gk-co-03", "title": "Türkiye'nin İklimi ve Bitki Örtüsü", "weight": "2 soru"},
                    {"id": "gk-co-04", "title": "Toprak Tipleri, Doğal Afetler ve Çevre", "weight": "1 soru"},
                    {"id": "gk-co-05", "title": "Türkiye'de Nüfus, Göç ve Yerleşme", "weight": "2–3 soru"},
                    {"id": "gk-co-06", "title": "Tarım, Hayvancılık ve Ormancılık", "weight": "2–3 soru"},
                    {"id": "gk-co-07", "title": "Madenler, Enerji Kaynakları ve Sanayi", "weight": "2–3 soru"},
                    {"id": "gk-co-08", "title": "Ulaşım, Ticaret ve Turizm", "weight": "2 soru"},
                    {"id": "gk-co-09", "title": "Bölgesel Kalkınma Projeleri (GAP, DAP, DOKAP, KOP, ZBK)", "weight": "1 soru"},
                ],
            },
            {
                "id": "gk-vatandaslik",
                "name": "Vatandaşlık ve Güncel Bilgiler",
                "question_count": 15,
                "note": "9 soru Anayasa/İdare Hukuku, 6 soru Türkiye ve dünya güncel bilgilerinden gelir.",
                "topics": [
                    {"id": "gk-va-01", "title": "Temel Hukuk Kavramları", "weight": "2 soru"},
                    {"id": "gk-va-02", "title": "Türk Anayasa Tarihi", "weight": "1 soru"},
                    {"id": "gk-va-03", "title": "1982 Anayasası Temel İlkeler ve Temel Hak–Ödevler", "weight": "2 soru"},
                    {"id": "gk-va-04", "title": "Yasama, Yürütme ve Yargı Organları", "weight": "3 soru"},
                    {"id": "gk-va-05", "title": "İdare Hukuku (Merkezi Yönetim, Yerel Yönetimler, Devlet Memurları)", "weight": "2 soru"},
                    {"id": "gk-va-06", "title": "Uluslararası Kuruluşlar (BM, NATO, AB, AGİT, Türk Devletleri Teşkilatı)", "weight": "2 soru"},
                    {"id": "gk-va-07", "title": "Güncel Bilgiler (Kültür, Sanat, Bilim, Spor, UNESCO, Yıl İçi Olaylar)", "weight": "3–4 soru"},
                ],
            },
        ],
    },
    {
        "id": "egitim",
        "label": "Eğitim Bilimleri",
        "question_total": 80,
        "badge": "EB · 80 Soru",
        "description": "Öğretmen adayları (P10 ve P121) için uygulanan 80 soruluk oturum.",
        "subjects": [
            {
                "id": "eb-gelisim",
                "name": "Gelişim Psikolojisi",
                "question_count": 10,
                "note": "Kuramcılar (Piaget, Vygotsky, Kohlberg, Erikson) sık sorulur.",
                "topics": [
                    {"id": "eb-ge-01", "title": "Gelişimin Temel Kavramları ve İlkeleri", "weight": "2 soru"},
                    {"id": "eb-ge-02", "title": "Bedensel ve Bilişsel Gelişim (Piaget, Vygotsky, Bruner)", "weight": "3 soru"},
                    {"id": "eb-ge-03", "title": "Dil Gelişimi", "weight": "1 soru"},
                    {"id": "eb-ge-04", "title": "Kişilik, Psikoseksüel ve Psikososyal Gelişim (Freud, Erikson)", "weight": "2 soru"},
                    {"id": "eb-ge-05", "title": "Ahlak Gelişimi (Piaget, Kohlberg)", "weight": "2 soru"},
                ],
            },
            {
                "id": "eb-ogrenme",
                "name": "Öğrenme Psikolojisi",
                "question_count": 12,
                "note": "Koşullanma kuramları günlük örneklerle yorumlanır.",
                "topics": [
                    {"id": "eb-og-01", "title": "Öğrenmenin Temel Kavramları ve Etkileyen Faktörler", "weight": "2 soru"},
                    {"id": "eb-og-02", "title": "Klasik ve Bitişiklik Koşullanması (Pavlov, Watson, Guthrie)", "weight": "3 soru"},
                    {"id": "eb-og-03", "title": "Edimsel Koşullanma (Skinner, Thorndike)", "weight": "3 soru"},
                    {"id": "eb-og-04", "title": "Sosyal Öğrenme Kuramı (Bandura)", "weight": "2 soru"},
                    {"id": "eb-og-05", "title": "Bilişsel ve Bilgi İşleme Kuramları (Gestalt, Tolman, Bilgi İşleme)", "weight": "2 soru"},
                ],
            },
            {
                "id": "eb-olcme",
                "name": "Ölçme ve Değerlendirme",
                "question_count": 12,
                "note": "Geçerlik–güvenirlik ve test istatistikleri yüksek getirili konulardır.",
                "topics": [
                    {"id": "eb-ol-01", "title": "Temel Kavramlar, Ölçek Türleri ve Değerlendirme", "weight": "2 soru"},
                    {"id": "eb-ol-02", "title": "Hata Türleri, Güvenirlik ve Geçerlik", "weight": "4 soru"},
                    {"id": "eb-ol-03", "title": "Geleneksel ve Çağdaş Ölçme Araçları", "weight": "2 soru"},
                    {"id": "eb-ol-04", "title": "Test ve Madde İstatistikleri (Z/T Puanı, Mod–Medyan–Standart Sapma)", "weight": "4 soru"},
                ],
            },
            {
                "id": "eb-oim",
                "name": "Öğretim İlke ve Yöntemleri",
                "question_count": 22,
                "note": "Eğitim Bilimleri oturumunun en yüksek soru ağırlığına sahip dersidir.",
                "topics": [
                    {"id": "eb-oi-01", "title": "Öğretim İlkeleri ve Stratejileri (Sunuş, Buluş, Araştırma–İnceleme)", "weight": "4 soru"},
                    {"id": "eb-oi-02", "title": "Öğretim Modelleri ve Kuramları (Tam Öğrenme, Yapılandırmacılık, Çoklu Zekâ)", "weight": "6 soru"},
                    {"id": "eb-oi-03", "title": "Öğretim Yöntemleri ve Teknikleri (Tartışma, Altı Şapka, İstasyon, Örnek Olay)", "weight": "9 soru"},
                    {"id": "eb-oi-04", "title": "Düşünme Becerileri ve Kavram Öğretimi", "weight": "3 soru"},
                ],
            },
            {
                "id": "eb-pg",
                "name": "Program Geliştirme, Sınıf Yönetimi ve Öğretim Teknolojileri",
                "question_count": 12,
                "note": "Materyal tasarım ilkeleri (Edgar Dale Yaşantı Konisi) düzenli gelir.",
                "topics": [
                    {"id": "eb-pg-01", "title": "Program Geliştirme (Hedefler, Bloom Taksonomisi, İçerik ve Model Tasarımları)", "weight": "5 soru"},
                    {"id": "eb-pg-02", "title": "Sınıf Yönetimi ve İstenmeyen Davranışlarla Baş Etme", "weight": "4 soru"},
                    {"id": "eb-pg-03", "title": "Öğretim Teknolojileri ve Materyal Tasarımı", "weight": "3 soru"},
                ],
            },
            {
                "id": "eb-rehberlik",
                "name": "Rehberlik ve Özel Eğitim",
                "question_count": 12,
                "note": "Rehberlik hizmet alanları ve okul içi görev paylaşımları sık sorulur.",
                "topics": [
                    {"id": "eb-re-01", "title": "Rehberliğin Temelleri, İlkeleri ve Çağdaş Eğitim Anlayışı", "weight": "2 soru"},
                    {"id": "eb-re-02", "title": "Rehberlik Hizmet Alanları ve Türleri", "weight": "4 soru"},
                    {"id": "eb-re-03", "title": "Bireyi Tanıma Teknikleri ve Mesleki Rehberlik", "weight": "3 soru"},
                    {"id": "eb-re-04", "title": "Özel Eğitim ve Kaynaştırma Uygulamaları (BEP)", "weight": "3 soru"},
                ],
            },
        ],
    },
    {
        "id": "alan",
        "label": "Alan Bilgisi (A Grubu)",
        "question_total": 360,
        "badge": "9 Ders × 40 Soru",
        "description": "Müfettişlik, uzman yardımcılığı ve denetmenlik (P4–P48) adaylarının girdiği alan testleridir.",
        "subjects": [
            {
                "id": "al-hukuk",
                "name": "Hukuk",
                "question_count": 40,
                "note": "Anayasa, İdare, Ceza, Medeni, Borçlar, Ticaret ve İcra–İflas alt dallarını içerir.",
                "topics": [
                    {"id": "al-hu-01", "title": "Anayasa Hukuku", "weight": "~6 soru"},
                    {"id": "al-hu-02", "title": "İdare Hukuku ve İdari Yargılama", "weight": "~6 soru"},
                    {"id": "al-hu-03", "title": "Ceza Hukuku ve Ceza Muhakemesi", "weight": "~6 soru"},
                    {"id": "al-hu-04", "title": "Medeni Hukuk (Başlangıç, Kişiler, Aile, Miras, Eşya)", "weight": "~6 soru"},
                    {"id": "al-hu-05", "title": "Borçlar Hukuku (Genel & Özel Hükümler)", "weight": "~6 soru"},
                    {"id": "al-hu-06", "title": "Ticaret Hukuku (Ticari İşletme, Şirketler, Kıymetli Evrak)", "weight": "~6 soru"},
                    {"id": "al-hu-07", "title": "İcra ve İflas Hukuku", "weight": "~4 soru"},
                ],
            },
            {
                "id": "al-iktisat",
                "name": "İktisat",
                "question_count": 40,
                "note": "Mikro ve makro iktisat toplam soruların yarısından fazlasını kapsar.",
                "topics": [
                    {"id": "al-ik-01", "title": "Mikro İktisat (Arz–Talep, Esneklik, Tüketici/Üretici Dengesi, Piyasalar)", "weight": "~12 soru"},
                    {"id": "al-ik-02", "title": "Makro İktisat (Millî Gelir, IS–LM, AS–AD, Enflasyon, İşsizlik)", "weight": "~10 soru"},
                    {"id": "al-ik-03", "title": "Para, Banka ve Kredi", "weight": "~6 soru"},
                    {"id": "al-ik-04", "title": "Uluslararası İktisat", "weight": "~4 soru"},
                    {"id": "al-ik-05", "title": "Büyüme, Kalkınma ve Türkiye Ekonomisi", "weight": "~8 soru"},
                ],
            },
            {
                "id": "al-maliye",
                "name": "Maliye",
                "question_count": 40,
                "note": "P48, P43, P27 gibi vergi ve Hazine kadrolarında belirleyicidir.",
                "topics": [
                    {"id": "al-ml-01", "title": "Kamu Maliyesi ve Teorisi", "weight": "~8 soru"},
                    {"id": "al-ml-02", "title": "Kamu Harcamaları ve Kamu Gelirleri", "weight": "~8 soru"},
                    {"id": "al-ml-03", "title": "Vergi Hukuku ve Türk Vergi Sistemi", "weight": "~10 soru"},
                    {"id": "al-ml-04", "title": "Devlet Bütçesi (5018 Sayılı Kanun)", "weight": "~7 soru"},
                    {"id": "al-ml-05", "title": "Devlet Borçlanması ve Maliye Politikası", "weight": "~7 soru"},
                ],
            },
            {
                "id": "al-muhasebe",
                "name": "Muhasebe",
                "question_count": 40,
                "note": "Tekdüzen Hesap Planı ve dönem sonu işlemleri temel odak noktasıdır.",
                "topics": [
                    {"id": "al-mu-01", "title": "Genel (Finansal) Muhasebe ve Tekdüzen Hesap Planı", "weight": "~24 soru"},
                    {"id": "al-mu-02", "title": "Mali Tablolar Analizi", "weight": "~8 soru"},
                    {"id": "al-mu-03", "title": "Maliyet ve Şirketler Muhasebesi", "weight": "~8 soru"},
                ],
            },
            {
                "id": "al-isletme",
                "name": "İşletme",
                "question_count": 40,
                "note": "Yönetim–organizasyon, pazarlama ve finansal yönetim başlıca bölümlerdir.",
                "topics": [
                    {"id": "al-is-01", "title": "Temel İşletmecilik, Yönetim ve Organizasyon", "weight": "~14 soru"},
                    {"id": "al-is-02", "title": "Üretim ve Pazarlama Yönetimi", "weight": "~14 soru"},
                    {"id": "al-is-03", "title": "Finansal Yönetim ve İnsan Kaynakları", "weight": "~12 soru"},
                ],
            },
            {
                "id": "al-kamu",
                "name": "Kamu Yönetimi",
                "question_count": 40,
                "note": "Siyaset bilimi, Türk idari yapısı ve yerel yönetimler ağırlıklıdır.",
                "topics": [
                    {"id": "al-ka-01", "title": "Siyaset Bilimi ve Siyasi Düşünceler Tarihi", "weight": "~12 soru"},
                    {"id": "al-ka-02", "title": "Yönetim Bilimi ve Kamu Bürokrasisi", "weight": "~12 soru"},
                    {"id": "al-ka-03", "title": "Türk Anayasa, İdare ve Yerel Yönetimler Yapısı", "weight": "~16 soru"},
                ],
            },
            {
                "id": "al-uluslararasi",
                "name": "Uluslararası İlişkiler",
                "question_count": 40,
                "note": "Teoriler, siyasi tarih ve Türk dış politikası ağırlıklıdır.",
                "topics": [
                    {"id": "al-ul-01", "title": "Uluslararası İlişkiler Teorileri ve Kavramları", "weight": "~10 soru"},
                    {"id": "al-ul-02", "title": "Siyasi Tarih ve Türk Dış Politikası", "weight": "~14 soru"},
                    {"id": "al-ul-03", "title": "Uluslararası Hukuk ve Uluslararası Örgütler", "weight": "~16 soru"},
                ],
            },
            {
                "id": "al-ceko",
                "name": "Çalışma Ekonomisi ve Endüstri İlişkileri",
                "question_count": 40,
                "note": "4857 İş Kanunu, sosyal güvenlik ve sendikacılık soruları öne çıkar.",
                "topics": [
                    {"id": "al-ce-01", "title": "İş Hukuku ve Sosyal Güvenlik Hukuku", "weight": "~16 soru"},
                    {"id": "al-ce-02", "title": "Çalışma Ekonomisi ve İstihdam Politikaları", "weight": "~12 soru"},
                    {"id": "al-ce-03", "title": "Endüstri İlişkileri, Sendikacılık ve Sosyal Politika", "weight": "~12 soru"},
                ],
            },
            {
                "id": "al-istatistik",
                "name": "İstatistik",
                "question_count": 40,
                "note": "Olasılık dağılımları, hipotez testleri ve regresyon temel başlıkları oluşturur.",
                "topics": [
                    {"id": "al-st-01", "title": "Betimsel İstatistik ve Olasılık Teorisi", "weight": "~12 soru"},
                    {"id": "al-st-02", "title": "Kesikli ve Sürekli Olasılık Dağılımları", "weight": "~10 soru"},
                    {"id": "al-st-03", "title": "Örnekleme, Tahmin ve Hipotez Testleri", "weight": "~10 soru"},
                    {"id": "al-st-04", "title": "Regresyon, Korelasyon, İndeksler ve Zaman Serileri", "weight": "~8 soru"},
                ],
            },
        ],
    },
]


def get_kpss_curriculum() -> dict[str, Any]:
    """KPSS sınav düzeyleri özeti, ders dağılımları ve tüm konu listesini döndürür."""
    total_topics = sum(
        len(subj["topics"])
        for grp in _CURRICULUM_GROUPS
        for subj in grp["subjects"]
    )
    return {
        "levels_overview": KPSS_EXAM_LEVELS_OVERVIEW,
        "groups": _CURRICULUM_GROUPS,
        "total_topics": total_topics,
    }
