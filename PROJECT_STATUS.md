# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 13.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Python FastAPI/PostgreSQL Backend + Native Android Kotlin/Jetpack Compose Uygulaması)  
**Aktif Aşama:** **Aşama 5.7 — Onboarding, `Bana Uygun` Filtre, Tema Seçici, Paylaş/Takvim, Shimmer, Hatalı İlan Bildirimi & Scraper Sağlık Kontrolü (`feature/stage-5-ux-polish-and-reports` — Doğrulandı, `develop` Birleştirme Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Üretim Dalı (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor; final `v2.0.0` yalnızca canlı bulut doğrulaması ve açık onay ile birleştirilecek)* |
| **Entegrasyon Dalı (`develop`)** | `develop@e31364d` — **`v2.0.0-rc.1`** Release Candidate *(henüz dokunulmadı; Aşama 5.5 + 5.6 + 5.7 birleştirme onayı bekliyor)* |
| **Aktif Aşama 5.7 Dalı** | `feature/stage-5-ux-polish-and-reports` *(Aşama 5.6 `feature/stage-5-institution-hub-design@b9db68d` tabanından dallandı; Python CI + Android CI yeşil)* |

---

## 2. Aşama 5.7 Kapsamında Tamamlanan UX İyileştirmeleri, İlan Bildirimleri ve Scraper Sağlığı

1. **Backend Hatalı İlan Bildirimi & Admin Moderasyon API'si (`alembic/versions/0008_add_listing_reports.py`, `app/models.py`, `app/schemas/report.py`, `app/repositories/report_repository.py`, `app/services/report_service.py`):**
   - `listing_reports` tablosu (Alembic `0008_add_listing_reports`, SQLite + PostgreSQL 16 `alembic check` = `0` fark, `ON DELETE CASCADE` / `SET NULL`, SHA-256 `ip_hash`).
   - `POST /api/v1/listings/{listing_id}/report` (`201 Created`, herkese açık + opsiyonel Bearer, sıkı `5/dk` hız sınırı, ham IP / `ip_hash` dönmez, PII'siz `listing_reported` audit).
   - `GET /api/v1/admin/reports` ve `PATCH /api/v1/admin/reports/{report_id}` (RBAC `admin`, `listing_report_updated` audit) — toplam **37** OpenAPI yolu (`0` sır/PII sızıntısı).
2. **Canlı Scraper Sağlık Kontrolü CLI Aracı (`scripts/check_scrapers_health.py`):**
   - `source_status` ve `scan_runs` tablolarını okuyarak hata oranı (`--max-fail-ratio=0.30`), tarama tazeliği (`--max-age-hours=36`) ve hatalı kaynak adlarını düz metin veya `--json` olarak raporlar; veritabanı URL'si/parola sızdırmaz.
3. **Android UX Tamamlama ve Kişiselleştirme (`OnboardingScreen`, `AppPreferencesStore`, `ListingActionHelpers`, `SkeletonComponents`, `AppCrashReporter`):**
   - 2 adımlı ilk açılış tercih sihirbazı (feragatname + KPSS/puan/81 il tercihi, girişli kullanıcıda `/api/v1/preferences` senkronu, Ayarlar'dan yeniden açılabilir).
   - Ana sayfada tek dokunuşla kişisel profili uygulayan **`Bana Uygun`** çipi ve Ayarlar ekranında **`Sistem | Açık | Koyu`** tema seçicisi.
   - Keşfet, Kurum Detay ve İlan Detay ekranlarında `DESIGN.md` uyumlu border-first shimmer iskelet yükleyiciler.
   - İlan Detay ekranında **Paylaş** (doğrulanmış URL), **Takvime Ekle** (`CalendarContract`) ve **`Hatalı / Kırık İlan Bildir`** (`ModalBottomSheet` &rarr; `POST /api/v1/listings/{id}/report`).

---

## 3. Doğrulanmış Test, Derleme ve Güvenlik Durumu

- **Python Backend Testleri (`python -m pytest -v`, SQLite + PG16):** **`117 / 117 PASSED`** (`0 failed`, `0 skipped`, `0 warnings`; CI fresh-runner simülasyonu `6/6 PASSED`).
- **Alembic Doğrulaması (`SQLite` & `PostgreSQL 16`):** **`0008_add_listing_reports (head)`** (`alembic check` = **0 fark**).
- **Android Birim Testleri (`.\gradlew.bat :app:testDebugUnitTest`):** **`42 / 42 PASSED`** (`0 failures`, `0 errors`, `0 skipped`, `0` Kotlin uyarısı).
- **Android Debug Derlemesi (`.\gradlew.bat :app:assembleDebug`):** **`BUILD SUCCESSFUL`** (`app-debug.apk`, `19.89 MB`).
- **Gizli Dosya & Artifakt Taraması (`git ls-files`):** **`0` yasaklı dosya**.

---

## 4. Sonraki Adımlar (Kullanıcı Onayı Bekleniyor)

1. Onayınızla `feature/stage-5-ux-polish-and-reports` (Aşama 5.5 + 5.6 + 5.7) dalı `develop` dalına birleştirilip **`v2.0.0-rc.2`** etiketi oluşturulabilir.
2. Canlı bulut PostgreSQL 16 sunucusu + Firebase (`google-services.json`, `FIREBASE_CREDENTIALS_JSON`) + opsiyonel işlemsel SMTP (`AUTH_MAIL_ENABLED=true`) + yerel upload keystore (`android/keystore.properties`) kurulumunun ardından `develop` &rarr; `main` birleştirilip final **`v2.0.0`** yayını yapılacaktır.
