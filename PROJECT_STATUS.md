# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 13.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Python FastAPI/PostgreSQL Backend + Native Android Kotlin/Jetpack Compose Uygulaması)  
**Aktif Aşama:** **Aşama 5.9 — Kurum Kartları ve Başlıklarda Resmî Kurum Logoları (`feature/stage-5-institution-logos` — Doğrulandı, `develop` Birleştirme Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Üretim Dalı (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor; final `v2.0.0` yalnızca canlı bulut doğrulaması ve açık onay ile birleştirilecek)* |
| **Entegrasyon Dalı (`develop`)** | `develop@e31364d` — **`v2.0.0-rc.1`** Release Candidate *(henüz dokunulmadı; Aşama 5.5–5.9 birleştirme onayı bekliyor)* |
| **Aktif Aşama 5.9 Dalı** | `feature/stage-5-institution-logos` *(Aşama 5.8 `feature/stage-5-design-language-oled@137d8f4` tabanından dallandı; Python CI + Android CI yeşil)* |

---

## 2. Aşama 5.9 Kapsamında Tamamlanan Resmî Kurum Logoları (Backend + Android Coil)

1. **Backend Kurum Alan Adı & Logo Çözümleyici (`app/schemas/institution.py`, `app/services/institution_service.py` — Yeni Migrasyon Yok):**
   - `InstitutionSummaryResponse` şemasına geriye dönük uyumlu `official_domain: str = ""` ve `logo_url: str = ""` alanları eklendi (`GET /api/v1/institutions` ve `GET /api/v1/institutions/detail`).
   - 50+ Türk kamu kurumu/bakanlık Türkçe duyarlı (`tr_lower`) anahtar kelime tablosu + `.gov.tr`/`.edu.tr`/`.bel.tr`/`.pol.tr`/`.tsk.tr`/`.org.tr`/`.net.tr` URL alan adı çıkarımı (toplayıcı portalları `kariyerkapisi`/`resmigazete`/`ilan.gov.tr`/`esube.iskur` atlar; katı hostname doğrulaması ve `https://www.google.com/s2/favicons?domain=...&sz=128`).
2. **Android Coil Compose + `InstitutionLogoBadge` (`libs.versions.toml`, `InstitutionDtos.kt`, `InstitutionGrouper.kt`, `InstitutionLogoBadge.kt`, `DiscoverScreen.kt`, `InstitutionDetailScreen.kt`, `CommonComponents.kt`):**
   - Coil Compose `2.7.0` eklendi; `InstitutionLogoBadge` katı `https://` + `SafeUrlOpener` kontrolüyle logoyu `#FFFFFF` beyaz iç zemin + `1dp` `hairline` kenarlık içinde gösterir (Açık, Koyu ve AMOLED `#000000` modlarda yüksek okunaklılık) ve yüklenme/hata/çevrimdışı durumda sorunsuz monograma düşer.
   - `InstitutionCard` (`44dp`), `InstitutionHeroCard` (`52dp`) ve `ListingSummaryCard` (`32dp`) bileşenlerine sol kurum logosu eklendi; `InstitutionGrouper` çevrimdışı Room kayıtları için de alan adı/logo çözümü yapar.

---

## 3. Doğrulanmış Test, Derleme ve Güvenlik Durumu

- **Python Backend Testleri (`SQLite + PG16`):** Hedefli Aşama 5.9 + regresyon (`tests/test_institutions_api_stage5_6.py`, `tests/test_system.py`) **`12 / 12 PASSED`** (`0` uyarı) + tam CI paketi **`118 / 118 PASSED`**.
- **Alembic Doğrulaması (`SQLite` & `PostgreSQL 16`):** **`0008_add_listing_reports (head)`** (`alembic check` = **0 fark**; yeni migrasyon yok).
- **Android Birim Testleri (`.\gradlew.bat :app:testDebugUnitTest --rerun-tasks`):** **`47 / 47 PASSED`** (`0 failures`, `0 errors`, `0 skipped`, `0` Kotlin uyarısı).
- **Android Debug Derlemesi (`.\gradlew.bat :app:assembleDebug`):** **`BUILD SUCCESSFUL`** (`app-debug.apk`, `20.83 MB`).
- **Gizli Dosya & Artifakt Taraması (`git ls-files`):** **`0` yasaklı dosya**.

---

## 4. Sonraki Adımlar (Kullanıcı Onayı Bekleniyor)

1. Onayınızla `feature/stage-5-institution-logos` (Aşama 5.5–5.9) dalı `develop` dalına birleştirilip **`v2.0.0-rc.2`** etiketi oluşturulabilir.
2. Canlı bulut PostgreSQL 16 sunucusu + Firebase (`google-services.json`, `FIREBASE_CREDENTIALS_JSON`) + opsiyonel işlemsel SMTP (`AUTH_MAIL_ENABLED=true`) + yerel upload keystore (`android/keystore.properties`) kurulumunun ardından `develop` &rarr; `main` birleştirilip final **`v2.0.0`** yayını yapılacaktır.
