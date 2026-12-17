# CHANGELOG.md — Sürüm Geçmişi ve Geri Alma Kayıtları

Bu proje [Keep a Changelog](https://keepachangelog.com/tr/1.1.0/) ve [Semantic Versioning](https://semver.org/) ilkelerini izler.

---

## [2.2.0] — 2026-12-17 (Halka Açık Web Sitesi, PWA, SEO & Google AdSense — `main` / GitHub Release `v2.2.0`)

### Öne Çıkanlar (`v2.2.0`)
- **Halka Açık, Girişsiz Kamu Fırsat SSR Web Sitesi (`app/web/public_routes.py`, `app/templates/web/`, `app/main.py`):**
  - `GET /` tarayıcı isteklerinde (`Accept: text/html`) HTTP Basic Auth sormadan doğrudan halka açık ana sayfayı açar; API JSON yanıtı ve `/dashboard` yönetim paneli şifre koruması (`verify_admin`) %100 korunur.
  - `/merkezi-atama` ve `/merkezi-atama/rehber`: ÖSYM `KPSS-2026/2` kapsamındaki **1.822 kadro**, **3.778 kontenjan**, **101 kurum**, il / `2001/3001/4001` / özel şartsız filtreleri, 1 dokunuşla **ÖSYM Kodu kopyalama**, detaylı **Gerekli Belgeler Kontrol Listesi** ve her kadro altında tek tek nitelik kodu açıklamaları.
  - `/nitelik-kodlari` & `/nitelik-kodu/{code}`: **1.223 nitelik kodunun** her biri için Google SEO uyumlu özel açıklama sayfası ve isteyen kadrolar listesi.
  - `/ilanlar`, `/kurumlar` & `/ilan/{id}`: Canlı taranan tüm kamu ilanları, kurum logoları, 18 alanlı detay ve Schema.org `JobPosting` JSON-LD.
- **DESIGN.md v3.0 Web Arayüzü, Girişsiz Favoriler & PWA (`app/static/`):**
  - Açık, Koyu ve Saf Siyah (`#000000`) **AMOLED** tema modları + 4 renk paleti, mobilde alt menü çubuğu, `localStorage` tabanlı **Favorilerim** çekmecesi, `manifest.webmanifest`, `sw.js` ve PNG PWA ikonları (`192x192`, `512x512`).
- **SEO & Google AdSense Uyumluluğu:**
  - `GET /sitemap.xml`, `GET /robots.txt`, `GET /ads.txt`, KVKK **"Çerez ve Reklam Tercihleri"** çubuğu, güncellenmiş `/legal/privacy` & `/legal/kvkk` ve `docs/ADSENSE_SETUP.md`.
- **Doğrulama:** Python **`127 / 127 PASSED`** (SQLite + PostgreSQL 16), Alembic **`0008`** (`0` fark), JS sözdizimi temiz, OpenAPI şeması **41** API yolu (`0` web sayfası sızıntısı).

### Geri Alma (Rollback) Adımları
- Bir önceki kararlı üretim sürümüne (`v2.1.0`) dönmek için: `git checkout v2.1.0` (`c2d6576`, şema değişikliği yoktur — `0008` korunur).
- Eski sürümler: `git checkout v2.0.0` (`a7620ea`) ve `git checkout v1.0.0` (`b46ed72`).

---

## [2.1.0] — 2026-12-17 (ÖSYM KPSS-2026/2 Merkezi Atama, Google AdMob + UMP & Üretim İyileştirmeleri — `main` / GitHub Release `v2.1.0`)

### Öne Çıkanlar (`v2.1.0`)
- **ÖSYM KPSS-2026/2 Merkezi Atama Modülü (Backend API + Android 5. `Merkezi` Sekmesi):**
  - `scripts/parse_osym_central_placement.py`: 11 resmî ÖSYM KPSS-2026/2 kılavuz PDF'ini deterministik derleyerek **1.822 kadro** (`184` Ortaöğretim/P94 + `656` Ön Lisans/P93 + `982` Lisans/P3), **3.778 kontenjan**, **101 kurum** (81/81 il) ve **1.223 nitelik kodunu** (`0` eksik kod, `genel-bilgiler` Bölüm `2.1–2.24` uzun özel şart metinleri dâhil) tek doğrulanmış JSON paketine (`app/data/` + Android `assets/`) dönüştürür.
  - 4 yeni kamuya açık REST API ucu (`/api/v1/central-placement/{overview,institutions,positions,qualifications}`, toplam **41** OpenAPI yolu).
  - Android 5 sekmeli alt gezinme (`Keşfet`, **`Merkezi`**, `Favoriler`, `Bildirimler`, `Ayarlar`), 0 ms çevrimdışı açılış, `Kurumlar | Kadrolar | Kod Sözlüğü` modları, dinamik `Sadece 2001/3001/4001` ve `Özel Şartsız` filtreleri, 1 dokunuşla **ÖSYM Kodu kopyalama**, **Gerekli Belgeler Kontrol Listesi** ve kadro altında tek tek çözümlenmiş nitelik kodları + uzun özel şart açıklamaları.
- **Google AdMob + UMP (Gizlilik Rızası) + `app-ads.txt`:**
  - `play-services-ads:23.6.0` ve Google UMP (`user-messaging-platform:3.1.0`), `debug` derlemelerde zorunlu Google test reklam kimlikleri, `release` için güvenli `local.properties`/env yapılandırması, alt çubuk üstü tek sabit `AdaptiveBannerAd`, frekans sınırlı `InterstitialAdController` (her 4 ilanda 1, en az 3 dk aralık, oturum başı en fazla 3), Ayarlar -> *"Reklam ve Gizlilik Tercihleri"*, `GET /app-ads.txt` (`ADMOB_PUBLISHER_ID`), güncellenmiş `/legal/privacy` & `/legal/kvkk` sayfaları ve `docs/ADMOB_SETUP.md`.
- **Canlı Üretim Düzeltmeleri (Tek Özet Bildirim + Hız + Eksik Logolar):**
  - `FCM_CONSOLIDATED_DIGEST=true`: Sabah taramalarında cihaz başına **en fazla 1 akıllı özet push** + Android bildirim gruplama (`setGroup` + `setGroupSummary`).
  - Android `NetworkFactory` zaman aşımları `connect=30 sn / read=60 sn / write=30 sn`, 3 sn sonrası *"Sunucu uyanıyor..."* bilgi bandı ve `.github/workflows/keep_alive.yml` (`07:00–00:59 TR` her 12 dk Render canlı tutma).
  - `sivas.edu.tr`, `artuklu.edu.tr`, `tccb.gov.tr` resmî logoları, Resmî Gazete kurum adlarındaki `-nden/-ndan` ek temizliği ve Coil `maxRequestsPerHost=2` + HTTP `429/503` koruyucu + `25 MB` kalıcı disk önbelleği.
- **Sürüm & Doğrulama:** Backend `APP_VERSION = 2.1.0`, Android `versionCode = 4`, `versionName = "2.1.0"`, Python **`125 / 125 PASSED`**, Alembic **`0008`** (`0` fark), Android **`65 / 65 PASSED`** (`0` Kotlin uyarısı).

### Geri Alma (Rollback) Adımları
- Bir önceki kararlı üretim sürümüne (`v2.0.0`) dönmek için: `git checkout v2.0.0` (`a7620ea`, şema değişikliği yoktur — `0008` korunur).
- İlk kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0` (`b46ed72`).

---

## [2.0.0] — 2026-12-13 (Final Üretim Sürümü — `main` / GitHub Release `v2.0.0`)

### Öne Çıkanlar (`v2.0.0`)
- **Final Üretim Sürüm Hizalaması:** Backend `APP_VERSION` (`app/core/config.py`, `app/schemas/health.py`, `.env.example`) ve Android (`versionCode = 3`, `versionName = "2.0.0"`) final **`2.0.0`** sürümüne yükseltildi ve `develop` &rarr; `main` (`--no-ff`) birleştirilerek **`v2.0.0`** Git tag + GitHub Release yayınlandı.
- **Tam Yığın Kapsam (Aşama 1 – Aşama 5.9):**
  - **PostgreSQL 16 + Alembic (`0001`–`0008`):** 13 üretim tablosu, `pg_try_advisory_lock` dağıtık tarama kilidi, yedekleme/geri yükleme ve `alembic check` = `0` fark.
  - **FastAPI REST API v1 (37 OpenAPI yolu):** Argon2id + JWT access/refresh rotation & reuse detection, RBAC, sliding-window + opsiyonel Redis rate limiting, brute-force kilit, IDOR koruması, `security_audit_logs`, parola sıfırlama/e-posta doğrulama (`0007`), kurum gruplama & yüksek çözünürlüklü kurum logoları/kategorileri, hatalı ilan bildirimleri (`0008`), KVKK silme ayrımı (`/devices/me` vs `/users/me`), Google Play yasal HTML sayfaları (`/legal/*`) ve FCM v1 atomik claim-before-send push motoru.
  - **Native Android Uygulaması (`com.kamufirsat.app`, Jetpack Compose Material 3 + Room + Coil SVG + FCM + WorkManager):** `DESIGN.md` v3.0 tasarım sistemi, 6 çevrimdışı Türkçe `.ttf` yazı tipi (`Plus Jakarta Sans` + `Inter`), 4 tema modu (gerçek `#000000` **AMOLED Saf Siyah** dahil), 4 canlı renk paleti, 2 adımlı Onboarding, `Bana Uygun` filtresi, 40 doğrulanmış yüksek çözünürlüklü SVG/PNG kurum logosu + `<64px` anti-blur kapısı + 10 kategorili vektör rozet, Infinite Scroll, Paylaş/Takvim, Shimmer, Hatalı İlan Bildirimi ve R8 küçültülmüş imzalı Release APK.
  - **Doğrulama:** Python **`118 / 118 PASSED`** (SQLite + PG16, `0` uyarı), Alembic **`0008_add_listing_reports`** (`0` fark), Android **`47 / 47 PASSED`** (`0` Kotlin uyarısı), `git ls-files` gizli dosya taraması **`0`**.

### Geri Alma (Rollback) Adımları
- Bir önceki Release Candidate sürümüne dönmek için: `git checkout v2.0.0-rc.2` (`0f87353`, şema değişikliği yoktur — `0008` korunur).
- İlk kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0` (`b46ed72`, etiket dokunulmadan korunmaktadır).

---

## [2.0.0-rc.2] — 2026-12-13 (Doğrulanmış Release Candidate — `develop`, Aşama 5.5–5.9 Birleşimi)

### Öne Çıkanlar (`v2.0.0-rc.2`)
- **Sürüm Hizalaması:** Backend `APP_VERSION` (`app/core/config.py`, `app/schemas/health.py`, `.env.example`) ve Android (`versionCode = 2`, `versionName = "2.0.0-rc.2"`) **`2.0.0-rc.2`** olarak güncellendi.
- **Birleştirilen Aşamalar (`develop@v2.0.0-rc.2`):**
  - **Aşama 5.5:** Parola sıfırlama & e-posta doğrulama (`0007_add_auth_action_tokens`, izole `AuthMailTransport`), Android Infinite Scroll, özgün Adaptive İkon & Android 12+ Splash Screen.
  - **Aşama 5.6:** Kurum odaklı ana sayfa (`GET /api/v1/institutions`) ve ayrı Pozisyonlar/İller sekmeli Kurum Detay (`GET /api/v1/institutions/detail`).
  - **Aşama 5.7:** 2 adımlı Onboarding sihirbazı, `Bana Uygun` kişiselleştirilmiş filtre, Paylaş/Takvim, Shimmer iskelet yükleyiciler, Hatalı İlan Bildirimi (`0008_add_listing_reports`, 37 OpenAPI yolu) & `scripts/check_scrapers_health.py` CLI.
  - **Aşama 5.8:** `DESIGN.md` v3.0 (Linear/Vercel/Stripe/Apple/Raycast/InspoAI/Figma benchmark), 6 çevrimdışı Türkçe `.ttf` yazı tipi (`Plus Jakarta Sans` + `Inter`), 4 tema modu (gerçek `#000000` **AMOLED Saf Siyah** dahil) ve 4 canlı renk paleti.
  - **Aşama 5.9:** 40 canlı doğrulanmış yüksek çözünürlüklü SVG/PNG resmi kurum logosu, `coil-svg:2.7.0`, `<64px` anti-blur kapısı, 10 kategorili keskin Material vektör amblem yedeği ve `kariyerkapisi.gov.tr`/`turkiye.gov.tr` toplayıcı filtrelemesi.

### Geri Alma (Rollback) Adımları
- Bir önceki RC noktasına dönmek için: `python -m alembic downgrade 0006_devices_and_push_deliveries` ve `git checkout v2.0.0-rc.1`.
- Kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0` (`main@b46ed727` dokunulmadan korunur).

---

## [Aşama 5.9] — 2026-12-13 (Kurum Kartları ve Başlıklarda Resmî Kurum Logoları — `feature/stage-5-institution-logos`)

### Eklenenler (Aşama 5.9)
- **Backend Kurum Alan Adı, Kategori & Doğrulanmış Yüksek Çözünürlüklü Logo Çözümleyici (`app/schemas/institution.py`, `app/services/institution_service.py`):**
  - `InstitutionSummaryResponse` şemasına geriye dönük uyumlu `official_domain: str = ""`, `logo_url: str = ""` ve `institution_category: str = "public"` (`health`, `justice`, `university`, `security`, `economy`, `agriculture`, `energy_water`, `ministry`, `municipality`, `public`) eklendi (`GET /api/v1/institutions` ve `GET /api/v1/institutions/detail`; yeni Alembic migrasyonu yok).
  - 50+ Türk bakanlık/kurum/üniversite için Türkçe duyarlı (`tr_lower`) alan adı eşlemesi + toplayıcı portalları (`kariyerkapisi.gov.tr`, `*.kariyerkapisi.gov.tr`, `turkiye.gov.tr`, `resmigazete.gov.tr`, `ilan.gov.tr`, `esube.iskur.gov.tr`) hariç tutan URL çıkarımı eklendi.
  - Düşük çözünürlüklü favicon servisi yerine 40 canlı doğrulanmış yüksek çözünürlüklü HTTPS SVG/PNG (`>=250px`) kurum logosu kataloğu (`_VERIFIED_HIGH_RES_LOGOS`) kullanıldı; doğrulanmamış kurumlarda `logo_url=""` dönülerek istemcinin keskin vektör kategori rozetine düşmesi sağlandı.
- **Android Coil Compose + Coil SVG & `InstitutionLogoBadge` (`libs.versions.toml`, `app/build.gradle.kts`, `KamuFirsatApplication.kt`, `InstitutionDtos.kt`, `InstitutionGrouper.kt`, `InstitutionLogoBadge.kt`, `DiscoverScreen.kt`, `InstitutionDetailScreen.kt`, `CommonComponents.kt`):**
  - `coil-compose:2.7.0` + `coil-svg:2.7.0` (`SvgDecoder.Factory()` + temiz `User-Agent` başlığı) eklendi.
  - `InstitutionLogoBadge`: Katı `https://` + `SafeUrlOpener` kontrolü, `<64px` bulanık görselleri reddeden **anti-blur kapısı**, yüksek çözünürlüklü SVG/PNG logolar için `#FFFFFF` destek zemini + `1dp` `hairline` (Açık, Koyu ve Saf Siyah `#000000` AMOLED okunaklılığı) ve yüklenme/hata/çevrimdışı/doğrulanmamış durumlarda kategoriye özel keskin Material vektör amblem rozeti (`School`, `Gavel`, `LocalHospital`, `Shield`, `AccountBalance`, `Park`, `WaterDrop`, `LocationCity` veya monogram).
  - `InstitutionCard` (`44dp`), `InstitutionHeroCard` (`52dp`) ve `ListingSummaryCard` (`32dp`) sol tarafına entegre edildi; `InstitutionGrouper` çevrimdışı Room önbelleği için de alan adı, kategori ve doğrulanmış yüksek çözünürlüklü logo çözümü yapar.
- **Testler (`tests/test_institutions_api_stage5_6.py`, `InstitutionGrouperTest.kt`):**
  - Python hedefli + regresyon: **`12 / 12 PASSED`** (`0` uyarı; tam CI paketi `118 / 118 PASSED`), Android `testDebugUnitTest`: **`47 / 47 PASSED`** (`0` Kotlin uyarısı), `assembleDebug`: **`BUILD SUCCESSFUL`** (`20.94 MB`).

### Geri Alma (Rollback) Adımları
- Aşama 5.8 noktasına dönmek için: `git checkout feature/stage-5-design-language-oled` (`137d8f4`) — Aşama 5.9'da veritabanı şema değişikliği yoktur (`0008` korunur).
- Aşama 5.4 RC checkpoint'ine dönmek için: `git checkout v2.0.0-rc.1`.
- Kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0` (`main@b46ed727`).

---

## [Aşama 5.8] — 2026-12-13 (`DESIGN.md` v3.0 Benchmark, Çevrimdışı Font Eşleştirmesi, 4 Renk Paleti & Gerçek AMOLED Saf Siyah — `feature/stage-5-design-language-oled`)

### Eklenenler (Aşama 5.8)
- **Tasarım Sistemi v3.0 & Gerçek Kıyaslama Matrisi (`DESIGN.md`):**
  - `VoltAgent/awesome-design-md` (Linear, Vercel, Stripe, Apple, Raycast, Supabase, Notion), InspoAI mobil renk oranları (80/15/5) ve Figma Font Pairings ilkeleriyle benchmark tablosu, 4 tema modu (AMOLED Saf Siyah dahil), 4 küratörlü renk paleti ve WCAG 2.1 AA kontrast doğrulamaları yazıldı.
- **Çevrimdışı Gömülü Yazı Tipleri (`android/app/src/main/res/font/*.ttf`, `ui/theme/Type.kt`):**
  - SIL OFL 1.1 lisanslı 6 statik `.ttf` dosyası eklendi (`plus_jakarta_sans_medium/semibold/bold.ttf` + `inter_regular/medium/semibold.ttf`; 12/12 Türkçe Latin-Extended glif ve `tnum` doğrulamalı).
- **4 Tema Modu (Gerçek AMOLED Saf Siyah) & 4 Canlı Renk Paleti (`AppPreferencesStore.kt`, `Color.kt`, `DesignTokens.kt`, `Theme.kt`, `MainActivity.kt`, `KamuFirsatApp.kt`, `SettingsViewModel.kt`, `SettingsScreen.kt` + 7 ekran cilası):**
  - `ThemeMode.AMOLED_BLACK` (`#000000` zemin, `#0A0A0D` kart, `#131318` alt yüzey, `#18181F` modal/sheet, `#1F1F26` hairline, `#F4F4F6` halasyonsuz ana metin) ve dinamik edge-to-edge sistem çubuğu kontrastı.
  - 4 küratörlü palet (`CIVIC_COBALT`, `EMERALD_TEAL`, `EDITORIAL_SLATE`, `WARM_TERRACOTTA` [`#FAF8F5` sıcak açık zemin]) ve Ayarlar ekranında 2×2 canlı önizlemeli tema/palet seçici kartlar.
  - `MaterialTheme.kamuColors` (`KamuFirsatExtendedColors`) ile tüm ekranlarda `0.dp` border-first kartlar, tutarlı `hairline` ayırıcılar ve AMOLED-görünür iskelet yükleyiciler.
- **Testler (`android/app/src/test/java/com/kamufirsat/app/ui/theme/ThemeAndPaletteStoreTest.kt`):**
  - 4 yeni JVM birim testi (tüm 4 `ThemeMode`, tüm 4 `AccentPalette`, 12 somut `SurfaceMode × AccentPalette` renk şeması, `#000000` AMOLED ve `#FAF8F5` Warm Light doğrulamaları) — Android `testDebugUnitTest`: **`46 / 46 PASSED`** (`0` Kotlin uyarısı), `assembleDebug`: **`BUILD SUCCESSFUL`** (`20.60 MB`), Python regresyon (`tests/test_system.py`, `tests/test_institutions_api_stage5_6.py`): **`11 / 11 PASSED`**.

### Geri Alma (Rollback) Adımları
- Aşama 5.7 noktasına dönmek için: `git checkout feature/stage-5-ux-polish-and-reports` (`89827d2`) — Aşama 5.8'de Python backend veya Alembic şema değişikliği yoktur (`0008` korunur).
- Aşama 5.4 RC checkpoint'ine dönmek için: `git checkout v2.0.0-rc.1`.
- Kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0` (`main@b46ed727`).

---

## [Aşama 5.7] — 2026-12-13 (Onboarding, Kişiselleştirilmiş Filtre, Tema Seçici, Paylaş/Takvim, Shimmer, İlan Bildirimleri & Scraper Sağlığı — `feature/stage-5-ux-polish-and-reports`)

### Eklenenler (Aşama 5.7)
- **Modül A — Hatalı İlan Bildirimi, Alembic `0008` ve Admin Moderasyonu (`app/models.py`, `alembic/versions/0008_add_listing_reports.py`, `app/schemas/report.py`, `app/repositories/report_repository.py`, `app/services/report_service.py`, `app/api/v1/endpoints/listings.py`, `admin.py`, `app/core/rate_limit.py`):**
  - `listing_reports` tablosu (SQLite + PostgreSQL 16 uyumlu `Uuid` PK, `listings.id` `ON DELETE CASCADE`, `users.id` `ON DELETE SET NULL`, SHA-256 `ip_hash`, `alembic check` = `0` fark).
  - `POST /api/v1/listings/{listing_id}/report` (`201 Created`, herkese açık + opsiyonel Bearer, sıkı `RATE_LIMIT_LISTING_REPORT_PER_MIN=5/dk`, ham IP/`ip_hash` yanıt dışı, `listing_reported` audit).
  - `GET /api/v1/admin/reports` ve `PATCH /api/v1/admin/reports/{report_id}` (RBAC `admin`, `reviewed`/`resolved`/`dismissed` durum güncellemesi, `reviewed_at`, `listing_report_updated` audit) — toplam **37** OpenAPI yolu (`0` sır/PII sızıntısı).
- **Modül B — Canlı Scraper Sağlık Kontrolü CLI (`scripts/check_scrapers_health.py`):**
  - `source_status` ve `scan_runs` tablolarından sağlıklı/hatalı kaynak sayıları, hata oranı (`--max-fail-ratio=0.30`), son tarama yaşı (`--max-age-hours=36`) ve hatalı kaynak adlarını raporlar (`--json` destekli; DB URL/parola/gizli anahtar asla yazdırılmaz).
- **Android UX Tamamlama ve Kişiselleştirme (`AppPreferencesStore.kt`, `AppCrashReporter.kt`, `ListingActionHelpers.kt`, `SkeletonComponents.kt`, `ReportDtos.kt`, `OnboardingViewModel.kt`, `OnboardingScreen.kt` + 13 ekran/altyapı entegrasyonu):**
  - 2 adımlı ilk açılış tercih sihirbazı (feragatname + KPSS/puan/81 il tercihi; girişli kullanıcıda `/api/v1/preferences` senkronu; Ayarlar'dan yeniden açılabilir).
  - 3 seçenekli tema seçici (`Sistem | Açık | Koyu`) ve ana sayfada tek dokunuşla kişisel profili uygulayan **`Bana Uygun`** çipi.
  - Keşfet, Kurum Detay ve İlan Detay ekranlarında border-first shimmer iskelet yükleyiciler.
  - İlan Detay ekranında **Paylaş** (`ACTION_SEND`, doğrulanmış URL), **Takvime Ekle** (`CalendarContract`) ve **`Hatalı / Kırık İlan Bildir`** (`ModalBottomSheet` &rarr; `POST /api/v1/listings/{id}/report`).
  - PII içermeyen `AppCrashReporter` (`NoOpCrashReporter`) tanılama soyutlaması.
- **Testler (`tests/test_listing_reports_and_health_stage5_7.py`, `OnboardingAndPersonalFilterTest.kt`, `ListingActionHelpersAndReportTest.kt`):**
  - Python `pytest -v`: **`117 / 117 PASSED`** (`0` uyarı), Alembic `0008`: **`0` fark**, Android `testDebugUnitTest`: **`42 / 42 PASSED`** (`0` Kotlin uyarısı), `assembleDebug`: **`BUILD SUCCESSFUL`** (`19.89 MB`).

### Geri Alma (Rollback) Adımları
- Veritabanını Aşama 5.6 şemasına geri almak için: `python -m alembic downgrade 0007_add_auth_action_tokens` (`listing_reports` tablosu kaldırılır; diğer tüm tablolar ve veriler korunur).
- Aşama 5.6 noktasına dönmek için: `git checkout feature/stage-5-institution-hub-design` (`b9db68d`).
- Aşama 5.4 RC checkpoint'ine dönmek için: `git checkout v2.0.0-rc.1`.
- Kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0` (`main@b46ed727`).

---

## [Aşama 5.6] — 2026-12-13 (`DESIGN.md` Tasarım Sistemi & Kurum Odaklı Ana Sayfa / Kurum Detay — `feature/stage-5-institution-hub-design`)

### Eklenenler (Aşama 5.6)
- **`DESIGN.md` Tasarım Sistemi & Android Tema Token'ları (`DESIGN.md`, `android/.../ui/theme/`):**
  - `VoltAgent/awesome-design-md` iki katmanlı formatında (YAML front matter token'ları + 9 kanonik bölüm) `DESIGN.md` oluşturuldu.
  - Açık/koyu tema WCAG AA renkleri, `tnum` tipografi ölçeği, `4dp` boşluk ölçeği ve `1dp` border-first kart tasarımı `Color.kt`, `Type.kt`, `DesignTokens.kt` ve `Theme.kt` içinde uygulandı.
- **Backend Kurum Gruplama ve Kurum Detay API'si (`app/schemas/institution.py`, `app/services/institution_service.py`, `app/api/v1/endpoints/institutions.py`):**
  - `GET /api/v1/institutions` (sayfalanmış, filtreli, sıralamalı kurum özetleri) ve `GET /api/v1/institutions/detail?name=...` (ayrı `positions[]`, ayrı `provinces[]` ve `listings[]`, Bearer ile `is_bookmarked`) eklendi — toplam 34 OpenAPI yolu, yeni Alembic migrasyonu gerekmedi (`0007` korundu).
- **Android Kurum Odaklı Ana Sayfa ve Yeni Kurum Detay Ekranı (`InstitutionGrouper.kt`, `DiscoverScreen.kt`, `DiscoverViewModel.kt`, `InstitutionDetailScreen.kt`, `InstitutionDetailViewModel.kt`):**
  - Ana sayfada varsayılan **Kurumlar** görünümü (3 satırlı ferah `InstitutionCard`, `Kurumlar | Tüm İlanlar` seçicisi, her iki modda Infinite Scroll, çevrimdışı Room `InstitutionGrouper`).
  - Yeni `InstitutionDetailScreen` (`institution?name=...&tab=...`): **Pozisyonlar (N)** ve **İller (M)** sekmeleri ayrı listelenir; bir ile dokunulduğunda pozisyonlar o ile göre süzülür, pozisyona dokunulduğunda 18 alanlı `ListingDetailScreen` açılır.
- **Testler (`tests/test_institutions_api_stage5_6.py`, `InstitutionGrouperTest.kt`, `DiscoverInstitutionViewModelTest.kt`, `InstitutionDetailViewModelTest.kt`):**
  - Python `pytest -v`: **`111 / 111 PASSED`** (`0` uyarı), Alembic `0007`: **`0` fark**, Android `testDebugUnitTest`: **`34 / 34 PASSED`** (`0` Kotlin uyarısı), `assembleDebug`: **`BUILD SUCCESSFUL`** (`19.77 MB`).

### Geri Alma (Rollback) Adımları
- Aşama 5.5 noktasına dönmek için: `git checkout feature/stage-5-ux-auth-recovery` (`0a8fd10`) — Aşama 5.6'da veritabanı şema değişikliği yoktur.
- Aşama 5.4 RC checkpoint'ine dönmek için: `git checkout v2.0.0-rc.1`.
- Kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0` (`main@b46ed727`).

---

## [Aşama 5.5] — 2026-12-13 (Kritik UX ve Hesap İyileştirmeleri — `feature/stage-5-ux-auth-recovery`)

### Eklenenler (Aşama 5.5)
- **Modül A — Güvenli Parola Sıfırlama ve E-posta Doğrulama (Backend + Alembic `0007` + Android):**
  - `app/models.py` & `alembic/versions/0007_add_auth_action_tokens.py`: Tek kullanımlık SHA-256 `token_hash` saklayan `auth_action_tokens` tablosu (`ON DELETE CASCADE`, SQLite + PostgreSQL 16 `alembic check` = 0 fark).
  - `app/services/auth_mail_service.py` & `app/core/config.py`: `AUTH_MAIL_ENABLED` (varsayılan `false`) ile izole işlemsel e-posta taşıyıcısı (`ENABLE_LEGACY_NOTIFICATIONS=false` korunur; `AUTH_SMTP_PASSWORD` loglarda maskelenir).
  - `app/api/v1/endpoints/auth.py` & `app/core/rate_limit.py`: 4 yeni uç (`POST /api/v1/auth/password-reset/request` [`3/dk`, user-enumeration korumalı], `/password-reset/confirm` [`5/dk`, Argon2id + tüm oturum iptali + kilit sıfırlama], `/email-verification/request` [`3/dk`, Bearer], `/email-verification/confirm` [`5/dk`]) — toplam 32 OpenAPI yolu.
  - Android: `AuthScreen` / `AuthViewModel` 2 adımlı "Şifremi Unuttum" akışı; `SettingsScreen` / `SettingsViewModel` e-posta doğrulama durumu, kod isteme ve doğrulama diyaloğu.
- **Modül B — Android Keşfet Infinite Scroll Sayfalama (`DiscoverViewModel.kt`, `DiscoverScreen.kt`):**
  - Tek-uçuşlu `loadNextPage()`, `distinctBy { it.id }` tekilleştirme, liste sonuna 4 öğe kala otomatik sonraki sayfa yükleme, 2. sayfa hatasında 1. sayfa verisini koruma ve alt yükleme/yeniden dene/sona ulaşıldı şeridi eklendi.
- **Modül C — Özgün Adaptive Uygulama İkonu ve Android 12+ Splash Screen:**
  - Google Play *Government Apps* uyumlu Adaptive İkon vektör katmanları (`ic_launcher_background`, `ic_launcher_foreground`, `ic_launcher_monochrome`, `mipmap-anydpi-v26/ic_launcher*.xml`) ve `androidx.core:core-splashscreen:1.0.1` (`Theme.KamuFirsat.Starting`, `MainActivity.installSplashScreen()`).
- **Testler (`tests/test_auth_recovery_stage5_5.py`, `DiscoverPaginationTest.kt`, `PasswordResetAndVerificationViewModelTest.kt`):**
  - Python `pytest -v`: **`108 / 108 PASSED`** (`0` uyarı), Alembic `0007`: **`0` fark**, Android `testDebugUnitTest`: **`28 / 28 PASSED`** (`0` Kotlin uyarısı), `assembleDebug`: **`BUILD SUCCESSFUL`**.

### Geri Alma (Rollback) Adımları
- Veritabanını Aşama 5.4 şemasına geri almak için: `python -m alembic downgrade 0006_devices_and_push_deliveries` (`auth_action_tokens` tablosu kaldırılır; diğer tüm tablolar ve veriler korunur).
- Aşama 5.4 RC checkpoint'ine dönmek için: `git checkout v2.0.0-rc.1`.
- Kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0` (dokunulmamış `main@b46ed727`).

---

## [2.0.0-rc.1] — 2026-12-10 (Aşama 5.4 Doğrulanmış Release Candidate — `develop` / `feature/stage-5-production-readiness`)

### Eklenenler (Aşama 5.4)
- **Bulut Dağıtım Manifestoları ve Günlük Tarama Sertleştirmesi (`Dockerfile`, `docker-compose.yml`, `render.yaml`, `railway.toml`, `.github/workflows/daily_scan.yml`):**
  - Sağlık kontrolleri `/health` JSON ucuna geçirildi; güvenli üretim varsayılanları (`APP_ENV=production`, `RUN_SCHEDULER=false`, `CATCH_UP_MISSED_RUN=false`, `AUTO_CREATE_TABLES=false`, `API_DOCS_ENABLED=false`, `ENABLE_LEGACY_NOTIFICATIONS=false`) tanımlandı.
  - `render.yaml` içine üretim gizli ortam değişkenleri (`sync: false`, 0 gerçek sır) eklendi.
  - `daily_scan.yml`: `ENABLE_LEGACY_NOTIFICATIONS="false"` sabitlendi; GitHub Secrets üzerinden opsiyonel `ENABLE_FCM_NOTIFICATIONS` + `FIREBASE_CREDENTIALS_JSON` varsa `--scan --notify-fcm`, yoksa 0 dış bildirimle yalnızca `--scan` çalışır.
- **Üretim Hazırlık Ön-Kontrol Betiği (`scripts/check_production_readiness.py`):**
  - Ortam değişkenlerini, PostgreSQL bağlantısını (`SELECT 1`) ve Alembic head (`0006`) durumunu sıfır sır sızıntısıyla denetleyen CLI aracı eklendi.
- **Google Play Zorunlu Yasal HTML Sayfaları (`app/web/legal_routes.py`, `app/templates/legal_*.html`, `app/main.py`):**
  - Kamuya açık, OpenAPI dışı (`include_in_schema=False`) `GET /legal/privacy`, `GET /legal/kvkk` ve `GET /legal/delete-account` HTML sayfaları eklendi (bağımsız bilgilendirme feragatnamesi, `.gov.tr` kaynakları ve HTTP güvenlik başlıkları dahil).
- **Android Release İmzalama Şablonu & `2.0.0-rc.1` Sürüm Hizalaması (`android/app/build.gradle.kts`, `android/keystore.properties.example`, `SettingsScreen.kt`, `app/core/config.py`, `app/schemas/health.py`, `.env.example`):**
  - Backend `APP_VERSION` ve Android `versionName` `2.0.0-rc.1` ile hizalandı.
  - Yerel gitignored `android/keystore.properties` varsa otomatik release `signingConfig` yüklenir; yoksa debug/CI etkilenmez.
  - Ayarlar ekranına `/legal/privacy` ve `/legal/delete-account` için güvenli `SafeUrlOpener` bağlantıları eklendi.
- **Operasyon Rehberleri ve Testler (`docs/PRODUCTION_DEPLOYMENT_RUNBOOK.md`, `docs/GOOGLE_PLAY_RELEASE_CHECKLIST.md`, `tests/test_production_readiness_stage5_4.py`):**
  - Python `pytest -v` (**104/104 PASSED**, 0 uyarı), Alembic `check` (0 fark, `0006`), Android `testDebugUnitTest` (**24/24 PASSED**, 0 uyarı) ve `assembleDebug` (**BUILD SUCCESSFUL**) doğrulandı.

### Geri Alma (Rollback) Adımları
- Aşama 5.3 beta checkpoint'ine dönmek için: `git checkout v2.0.0-beta.1` (Aşama 5.4'te yeni Alembic migrasyonu yoktur).
- Kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0` (dokunulmamış `main@b46ed727`).

---

## [2.0.0-beta.1] — 2026-12-10 (Aşama 5.3 Doğrulanmış Tam-Yığın Checkpoint — `develop` / `feature/stage-5-android-fcm-workmanager`)

### Eklenenler (Aşama 5.3)
- **Koşullu Firebase & WorkManager Yapılandırması (`android/gradle/libs.versions.toml`, `android/build.gradle.kts`, `android/app/build.gradle.kts`, `proguard-rules.pro`):**
  - Firebase BOM `33.7.0` + `firebase-messaging`, WorkManager `2.10.0` (`work-runtime-ktx` / `work-testing`) eklendi; `versionName = "2.0.0-beta.1"`.
  - `com.google.gms.google-services` yalnızca `file("google-services.json").exists()` doğruysa uygulanır; CI ve Firebase'siz yerel ortamlar çökmeden derlenir (`FirebaseRuntimeHelper` güvenli degraded mod).
- **4 Android Bildirim Kanalı, FCM Servisi ve Token Senkronizasyonu (`core/push/`, `core/security/`, `SettingsScreen.kt`):**
  - `NotificationChannels`: `new_listings`, `deadline_urgent`, `daily_digest`, `status_alerts` kanalları `KamuFirsatApplication.onCreate()` içinde idempotent oluşturulur.
  - `PushPayloadParser`: Backend Aşama 4.2 (`new_listing`, `deadline_3d`, `deadline_1d`, `daily_digest`, `cancelled`) data yüklerini doğru kanala ve doğrulanmış deep link'e ayrıştırır.
  - `DevicePushRegistrar` + `EncryptedTokenStore`: Yeni FCM token'ı şifreli saklar (Logcat'e asla yazmaz), girişli kullanıcıda `PUT /api/v1/devices/fcm-token` (404'te `POST /api/v1/devices/register` fallback), girişte bekleyen token otomatik kaydı ve `DELETE /api/v1/devices/me` sonrası yerel token temizliği.
  - `KamuFirsatMessagingService`: `FLAG_IMMUTABLE | FLAG_UPDATE_CURRENT` PendingIntent ile bildirim gösterir ve yerel Room `notifications` tablosuna önbellekler.
  - `AndroidManifest.xml` & `SettingsScreen.kt`: `POST_NOTIFICATIONS` izni ve Android 13+ çalışma zamanı izin akışı eklendi.
- **Deep Link (`kamufirsat://`) & Pil Dostu WorkManager (`core/navigation/`, `core/sync/`, `MainActivity.kt`, `KamuFirsatApp.kt`):**
  - `DeepLinkParser`: Yalnızca `kamufirsat://listing/{pozitif_id}` ve `kamufirsat://home` hedeflerini kabul eder; geçersiz/negatif/yabancı şemaları güvenle reddeder.
  - `MainActivity` (`launchMode="singleTop"`, `onCreate` & `onNewIntent`) üzerinden `KamuFirsatApp` navigasyonuna deep link iletimi eklendi.
  - `ListingsSyncWorker` + `SyncScheduler`: 6 saatlik `ExistingPeriodicWorkPolicy.KEEP`, `NetworkType.CONNECTED` + `requiresBatteryNotLow = true`, geçici hatalarda sınırlı 3 retry.
- **Android Birim Testleri ve Android GitHub Actions CI (`.github/workflows/android-ci.yml`):**
  - `DeepLinkAndPushPayloadTest` (3/3) ve `DevicePushRegistrarAndSyncTest` (3/3) eklendi — toplam `./gradlew :app:testDebugUnitTest` **24/24 PASSED** (0 uyarı), `./gradlew :app:assembleDebug` **BUILD SUCCESSFUL**, Python `pytest -v` **100/100 PASSED** (0 uyarı).
  - `.github/workflows/android-ci.yml`: Yasaklı gizli/artifakt kontrolü, JDK 17 Temurin, Gradle önbellek, `:app:testDebugUnitTest` ve `:app:assembleDebug`.

### Geri Alma (Rollback) Adımları
- Aşama 5.2 Android UI noktasına dönmek için: `git checkout feature/stage-5-android-ui` (`320efec`).
- Aşama 4 backend checkpoint'ine dönmek için: `git checkout v2.0.0-alpha.4` (Aşama 5'te Python backend veya Alembic şemasında değişiklik yoktur).
- Kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0` (dokunulmamış `main@b46ed727`).

---

## [Aşama 5.2] — Jetpack Compose Material 3 Ekranları, Filtreler, 18 Alanlı Detay, Favoriler ve KVKK Ayarları (`feature/stage-5-android-ui@320efec`, `2.0.0-beta.1` içinde)

### Eklenenler
- **AndroidX UI & Güvenli Tarayıcı Bağımlılıkları (`android/gradle/libs.versions.toml`, `android/app/build.gradle.kts`):**
  - `androidx.navigation:navigation-compose`, `lifecycle-viewmodel-compose`, `lifecycle-runtime-compose`, `material-icons-extended` ve `androidx.browser` (Chrome Custom Tabs) eklendi.
- **Navigasyon, Tema, Güvenli URL Açıcı ve Google Play Uyumu (`core/util/`, `ui/theme/`, `ui/components/`, `ui/navigation/`):**
  - 4 sekmeli Material 3 `NavigationBar` (`discover`, `bookmarks`, `notifications`, `settings`) + `listing/{listingId}` & `auth` rotaları + `SessionEventBus` oturum dinleyicisi (`KamuFirsatApp.kt`, `MainActivity.kt`).
  - `SafeUrlOpener`: Chrome Custom Tabs ile yalnızca geçerli `http://`/`https://` bağlantıları açar; `javascript:`, `file:`, `content:`, `data:`, `intent:` ve boş URL'leri reddeder.
  - `DisclaimerBanner` / `DisclaimerCard` (Google Play *Government Apps* feragatnamesi), `ListingFormatters` (81 il, geri sayım, `positions[]` ayrıştırıcı, `429 Retry-After` formatlayıcı), `PasswordValidator` ve çevrimdışı `ListingLocalFilter`.
- **Ekranlar & MVVM ViewModel Katmanı:**
  - **Keşfet (`ui/discover/`):** Pull-to-Refresh, çevrimdışı Room önbellek bilgi bandı, anlık arama (`q`), 8 kategori çipi, gelişmiş filtre Bottom Sheet'i (81 il + `TÜRKİYE GENELİ`, kurum, KPSS, puan üst sınırı, özel şartlar, sıralama) ve hızlı favori aksiyonu.
  - **18 Alanlı İlan Detay (`ui/detail/`):** Tüm 18 detay alanı, `positions[]` alt kadro dağılımı, özel şartlar uyarı kartı, Chrome Custom Tabs ("Resmî İlanı Aç" & "Doğrudan Başvur"), favori/kişisel not diyaloğu, paylaşım ve resmî doğrulama/feragatname kartı.
  - **Favoriler (`ui/bookmarks/`), Bildirim Merkezi (`ui/notifications/`), Giriş/Kayıt (`ui/auth/`) ve Ayarlar & KVKK (`ui/settings/`):** Profil düzenleme, parola değiştirme, aktif oturumlar + tek oturum iptali + çıkış/tüm cihazlardan çıkış, bildirim/filtre tercihleri, `/api/v1/meta` kaynak sağlığı özeti ve ayrıştırılmış KVKK işlemleri (`DELETE /api/v1/devices/me` [hesap & oturum korunur] vs `DELETE /api/v1/users/me` [parola doğrulamalı kalıcı silme]).
- **Derleme ve Birim Testleri (`android/app/src/test/...`):**
  - `DiscoverViewModelTest` (4/4), `AuthAndSettingsViewModelTest` (3/3), `SafeUrlAndFormattersTest` (4/4) eklendi — toplam `./gradlew :app:testDebugUnitTest` **18/18 PASSED** (0 uyarı), `./gradlew :app:assembleDebug` **BUILD SUCCESSFUL** ve Python `pytest -v` **100/100 PASSED** (0 uyarı).

### Geri Alma (Rollback) Adımları
- Aşama 5.1 Android çekirdek altyapısına dönmek için: `git checkout feature/stage-5-android-foundation` (`d32d84c`).
- Aşama 4 backend checkpoint'ine dönmek için: `git checkout v2.0.0-alpha.4` (Python backend veya Alembic şemasında değişiklik yoktur).
- Kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0`.

---

## [Aşama 5.1] — Android Proje İskeleti, Güvenli Single-Flight JWT Ağ Katmanı ve Offline-First Room (`feature/stage-5-android-foundation@d32d84c`)

### Eklenenler
- **Android Gradle Proje İskeleti (`android/`):**
  - `com.kamufirsat.app` (Kotlin `2.0.21`, AGP `8.7.3`, Gradle Wrapper `8.11.1`, `libs.versions.toml`, KSP, `minSdk = 26`, `compileSdk/targetSdk = 35`, JDK 17).
  - `debug` (`http://10.0.2.2:8000/`) ve `release` (yalnızca `https://` zorunlu + `minifyEnabled = true` + ProGuard/R8 kuralları) yapılandırmaları.
- **Ağ Güvenliği & Android Keystore Token Deposu (`android/app/src/main/res/xml/network_security_config.xml`, `debug/...`, `core/security/`):**
  - Ana yapılandırmada `cleartextTrafficPermitted="false"`, `allowBackup="false"`; yalnızca debug'da yerel emülatör (`10.0.2.2`, `localhost`, `127.0.0.1`) izni.
  - `EncryptedTokenStore` (`AES256-GCM` / `AES256-SIV`) ve `SessionEventBus` (`SessionExpired` akışı).
- **Retrofit / OkHttp & Single-Flight JWT Yenileme (`core/network/`, `data/remote/`):**
  - `docs/API_V1_REFERENCE.md` ile birebir uyumlu 7 Retrofit API arayüzü (`AuthApi`, `UserApi`, `ListingsApi`, `BookmarksApi`, `PreferencesApi`, `DevicesApi`, `NotificationsApi`), `ignoreUnknownKeys = true` Kotlinx Serialization DTO'ları ve `ApiErrorParser` (`401`/`403`/`409`/`422`/`429 Retry-After`).
  - Backend Refresh Token Reuse Detection uyumlu `synchronized(refreshLock)` single-flight `TokenAuthenticator` (ayrı auth'suz refresh istemcisi, en fazla 1 retry, başarısızlıkta oturum temizliği).
- **Offline-First Room & Repository Katmanı (`data/local/`, `data/mapper/`, `data/repository/`):**
  - `KamuFirsatDatabase` (5 Entity/DAO + dışa aktarılan şema `1.json`), `ListingsRepository` (`updated_since` delta sync + offline fallback), `AuthRepository` (çıkış/hesap silme yerel veri temizliği), `UserDataRepository` ve minimal Material 3 açılış iskeleti (`MainActivity`, `KamuFirsatTheme`).
- **Derleme, Birim Testleri ve Dokümantasyon (`android/app/src/test/...`, `android/README.md`):**
  - `./gradlew :app:testDebugUnitTest` (**7/7 PASSED** — 5 paralel 401 &rarr; 1 refresh single-flight testi dahil), `./gradlew :app:assembleDebug` (**BUILD SUCCESSFUL**) ve Python `pytest -v` (**100/100 PASSED**, 0 uyarı).

### Geri Alma (Rollback) Adımları
- Aşama 4 backend checkpoint'ine dönmek için: `git checkout v2.0.0-alpha.4` (bu aşamada Python backend veya Alembic şemasında değişiklik yoktur).
- Kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0`.

---

## [2.0.0-alpha.4] — 2026-12-10 (Aşama 4 Doğrulanmış Backend Checkpoint'i — `develop` / `feature/stage-4-checkpoint`)

### Eklenenler (Aşama 4.3)
- **Aşama 4 Kapanış E2E, Alembic `0001`–`0006` ve OpenAPI Denetim Testleri (`tests/test_stage4_e2e_checkpoint.py`):**
  - Hem SQLite hem izole PostgreSQL 16 üzerinde tam Aşama 4 yaşam döngüsü E2E testi (kayıt &rarr; JWT giriş &rarr; `/preferences` &rarr; `/devices/register` &rarr; `/devices/fcm-token` &rarr; dağıtık kilit altında `run_full_scan(send_fcm=True)` + Android kanalları/deep link &rarr; `/notifications` &rarr; 2. turda `skipped_duplicate` &rarr; `UNREGISTERED` token temizliği &rarr; IDOR `403` + `idor_denied` audit &rarr; `DELETE /api/v1/devices/me` [hesap korunur] &rarr; `DELETE /api/v1/users/me` [Argon2id + CASCADE + PII'siz `account_deleted` audit + eski JWT anında `401`]).
  - Alembic `0001` &rarr; `0006` tam zincir (`upgrade head` &rarr; `check` 0 fark &rarr; `downgrade -1` &rarr; `downgrade base` &rarr; `upgrade head` &rarr; `check` 0 fark; SQLite & PostgreSQL 16).
  - OpenAPI `/openapi.json` tam denetimi (`version == "2.0.0-alpha.4"`, **28** API yolu, sıfır legacy SSR, yanıt şemalarında sıfır `password_hash`/`token_hash`/`fcm_token`) — **100/100 pytest PASSED, 0 uyarı**.
- **KVKK, Google Play Uyum ve Aşama 4 Güvenlik Denetim Dokümantasyonu:**
  - `docs/KVKK_AND_PLAY_STORE_COMPLIANCE.md`: Kişisel veri envanteri, minimizasyon, veri saklama/silme politikası (`DELETE /api/v1/devices/me` vs `DELETE /api/v1/users/me`), Google Play *Government Apps* feragatname & resmî kaynak kuralları ve *Data Safety* / *Account Deletion* kontrol listesi.
  - `docs/SECURITY_CHECKLIST_STAGE4.md`: Aşama 1–4 arası tüm backend güvenlik ve veri bütünlüğü kontrollerinin `VERIFIED` / `OPEN (MANUEL - CANLI DAĞITIM)` / `PLANNED (AŞAMA 5)` tablosu.
- **Sürüm Hizalaması ve Proje Belgeleri:**
  - Varsayılan `APP_VERSION` etiketi `2.0.0-alpha.4` ile hizalandı (`app/core/config.py`, `app/schemas/health.py`, `.env.example`).
  - `docs/API_V1_REFERENCE.md`, `PROJECT_STATUS.md`, `NEXT_STEPS.md`, `CHANGELOG.md` ve `README.md` güncellendi.

### Geri Alma (Rollback) Adımları
- Aşama 4.2 noktasına dönmek için: `git checkout feature/stage-4-fcm-push-engine` (Aşama 4.3'te şema/Alembic değişikliği yoktur).
- Aşama 3 checkpoint'ine dönmek için: `alembic downgrade 0005_listings_structured_and_bookmarks` ve `git checkout v2.0.0-alpha.3`.
- Kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0` (dokunulmamış `main@b46ed727`).

---

## [Aşama 4.2] — Firebase Cloud Messaging (FCM v1) Push Motoru ve Atomik Claim-Before-Send (`feature/stage-4-fcm-push-engine@9a42e09`, `2.0.0-alpha.4` içinde)

### Eklenenler
- **Firebase Bağımlılığı ve Güvenli Yapılandırma (`requirements.txt`, `app/config.py`, `app/core/config.py`, `app/core/logging.py`, `.env.example`):**
  - `firebase-admin>=6.5` eklendi.
  - `ENABLE_FCM_NOTIFICATIONS` (varsayılan `false`), `FIREBASE_CREDENTIALS_JSON` (`repr=False`, ham veya Base64 JSON), `FIREBASE_CREDENTIALS_FILE`, `FCM_MAX_RETRIES` (`3`, aralık `1..5`) ve `FCM_BATCH_SIZE` (`500`, aralık `1..500`) ayarları tanımlandı.
  - `SecretMaskingFilter` içine `client_email` ve `FIREBASE_CREDENTIALS_JSON` ortam değişkeni maskelemesi eklendi.
- **Modüler `app/notifications/` Paketi:**
  - `fcm_client.py`: Test edilebilir `FcmTransport` protokolü, 500'lük toplu `messaging.send_each` destekli `FirebaseAdminTransport`, hata sınıflandırması (`sent` / `token_invalid` / `transient_error` / `permanent_error`), Android kanal eşlemesi (`new_listings`, `deadline_urgent`, `daily_digest`, `status_alerts`) ve tamamı `str` değerlerden oluşan `deep_link` veri yükü.
  - `matcher.py`: Aktif kullanıcı + aktif `fcm_token` dolu cihaz + ana uygun (`eligible`/`attention`) ilan eşleştirmesi (81 il/`TÜRKİYE GENELİ`, KPSS, puan, özel şart, `notify_*` bayrakları, kullanıcının yerel saat dilimine göre `daily_digest`).
  - `fcm_service.py`: Veritabanı düzeyinde atomik `claim-before-send` (`ON CONFLICT DO NOTHING` + `IntegrityError`), sınırlı üstel retry/backoff (enjekte edilebilir `sleep_fn`) ve `token_invalid` yanıtında `devices.is_active=False`, `fcm_token=None`, `fcm_token_hash=None` otomatik temizliği.
- **Pipeline, CLI ve Testler (`app/pipeline.py`, `cli.py`, `tests/test_fcm_push_engine_stage4_2.py`):**
  - `run_full_scan(..., send_fcm=False)` ve `cli.py --notify-fcm` eklendi (`ENABLE_FCM_NOTIFICATIONS=false` iken 0 ağ çağrısı; `ENABLE_LEGACY_NOTIFICATIONS=false` korunur).
  - Gerçek PostgreSQL 16 iki ayrı iş parçacığı / bağlantı eşzamanlı bariyer testi dahil 8 yeni test — **96/96 pytest PASSED, 0 uyarı**, `alembic check` = `0` fark (yeni migrasyon yok).

### Geri Alma (Rollback) Adımları
- Aşama 4.1 noktasına dönmek için: `git checkout feature/stage-4-devices-and-kvkk` (Aşama 4.2'de şema/Alembic değişikliği yoktur).
- Aşama 3 checkpoint'ine dönmek için: `alembic downgrade 0005_listings_structured_and_bookmarks` ve `git checkout v2.0.0-alpha.3` (kararlı üretim tabanı: `git checkout v1.0.0`).

---

## [Aşama 4.1] — Cihaz Kayıt, `push_deliveries` (`UNIQUE`) Şeması (`0006`) ve KVKK Veri Silme API'si (`feature/stage-4-devices-and-kvkk@25b8b45`, `2.0.0-alpha.4` içinde)

### Eklenenler
- **Veritabanı Modelleri ve Alembic `0006_devices_and_push_deliveries` (`app/models.py`, `alembic/versions/0006_devices_and_push_deliveries.py`):**
  - `devices` tablosu (`Uuid` PK, `user_id` FK `ON DELETE CASCADE`, benzersiz `device_install_id`, `fcm_token`, SHA-256 `fcm_token_hash`, `ix_devices_user_active`).
  - `push_deliveries` tablosu (`device_id`/`user_id`/`listing_id` `ON DELETE CASCADE`, `listing_id` `daily_digest` için nullable, deterministik benzersiz `dedup_key` `"{device_id}:{listing_id or 0}:{event_type}:{event_key}"`, `uq_push_deliveries_event` ve `ix_push_deliveries_user_claimed`).
  - Hem SQLite hem PostgreSQL 16 üzerinde `alembic upgrade head` &rarr; `alembic check` (`0` fark) &rarr; `alembic downgrade -1` &rarr; `alembic upgrade head` doğrulandı.
- **Cihaz, Bildirim Geçmişi ve KVKK Veri Silme API (`app/schemas/device.py`, `notification.py`, `user.py`, `app/repositories/device_repository.py`, `notification_repository.py`, `app/services/device_service.py`, `notification_service.py`, `user_service.py`, `app/api/v1/endpoints/devices.py`, `notifications.py`, `users.py`):**
  - `POST /api/v1/devices/register` (`201`/`200` idempotent; cihaz el değiştirdiğinde önceki sahibin cihaz ve `push_deliveries` kayıtları temizlenir + `device_reassigned` audit; ham token dönmez).
  - `PUT /api/v1/devices/fcm-token` (`200`, IDOR korumalı — başka kullanıcıda `403` + `idor_denied` audit).
  - `GET /api/v1/devices` (`200`, ham `fcm_token` olmadan maskeli önizleme).
  - `DELETE /api/v1/devices/me` (`200`, KVKK cihaz/push silme — hesap korunur, `device_deleted` audit).
  - `DELETE /api/v1/users/me` (`200`, KVKK kalıcı hesap silme — Argon2id parola doğrulama + sıkı `5/dk` rate limit + önce kişisel verisiz `account_deleted` audit + `ON DELETE CASCADE` ile tüm çocuk tabloların temizlenmesi + eski JWT anında `401`).
  - `GET /api/v1/notifications` (`200`, sayfalanmış kullanıcı bildirim geçmişi, dahili alan/hata sızıntısı yok).
- **Güvenlik Sertleştirmesi ve Testler (`app/core/logging.py`, `app/core/rate_limit.py`, `app/main.py`, `tests/test_devices_and_kvkk_stage4_1.py`):**
  - PEM / Firebase `private_key`, `private_key_id` ve `fcm_token` log maskeleme kuralları, `/api/v1/devices/*` & `/api/v1/notifications` `Cache-Control: no-store` ve `DELETE /api/v1/users/me` sıkı hız sınırı eklendi.
  - 10 yeni kapsamlı SQLite + PostgreSQL 16 testi — **88/88 pytest PASSED, 0 uyarı**, OpenAPI 28 yol.

### Geri Alma (Rollback) Adımları
- Veritabanı şemasını `0005_listings_structured_and_bookmarks` sürümüne döndürmek için: `alembic downgrade -1`
- Aşama 3 checkpoint'ine dönmek için: `git checkout v2.0.0-alpha.3` (kararlı üretim tabanı: `git checkout v1.0.0`).

---

## [2.0.0-alpha.3] — 2026-12-09 (Aşama 3 Doğrulanmış Backend Checkpoint'i — `develop` / `feature/stage-3-checkpoint`)

### Eklenenler (Aşama 3.4)
- **Opsiyonel Çoklu-Worker Redis Rate Limit Adaptörü (`app/core/rate_limit.py`, `app/core/config.py`, `app/main.py`, `requirements.txt`, `.env.example`):**
  - `redis>=5.0` bağımlılığı eklendi; `RATE_LIMIT_REDIS_URL` (fallback `REDIS_URL`) ve `RATE_LIMIT_REDIS_PREFIX` (`kamu_firsat:rl`) ayarları tanımlandı.
  - Mevcut `RateLimitStore` protokolüyle birebir uyumlu atomik Redis Lua sliding-window (`ZREMRANGEBYSCORE` / `ZCARD` / `ZADD` / `PEXPIRE`) implementasyonu `RedisSlidingWindowStore` ve `build_rate_limit_store()` fabrikası eklendi.
  - Redis erişim/zaman aşımı hatalarında servis çökmeden ve hız sınırı kapanmadan yerel `InMemorySlidingWindowStore` fallback'ine düşülüp parolasız uyarı logu yazılır.
- **Redis Parola Maskeleme ve Logger Güvenliği (`app/core/logging.py`, `alembic/env.py`):**
  - `SecretMaskingFilter` ve `mask_sensitive_text()` içine `redis://` ve `rediss://` URL parolalarını (`user:PASS@` ve `:PASS@`) maskeleyen kural eklendi.
  - `alembic/env.py` içinde `fileConfig(..., disable_existing_loggers=False)` uygulanarak programatik migrasyonlar sonrası uygulama logger'larının devre dışı kalması engellendi.
- **Aşama 3 Kapanış E2E, Paylaşımlı Redis, Alembic Tam Zincir ve OpenAPI Testleri (`tests/test_stage3_e2e_checkpoint.py`):**
  - SQLite ve izole PostgreSQL 16 üzerinde tam Aşama 3 yaşam döngüsü E2E testi (çift-bağlantı `DistributedScanLock` &rarr; `_upsert_listing` &rarr; backfill idempotency &rarr; `/api/v1/meta` &rarr; `/api/v1/listings` &rarr; `/api/v1/listings/{id}` &rarr; JWT &rarr; `/api/v1/bookmarks*` & `/api/v1/preferences` + IDOR &rarr; `ENABLE_LEGACY_NOTIFICATIONS=false` sıfır ağ çağrısı).
  - İki ayrı `create_app()` worker örneğinin ortak Redis deposu üzerinden toplam limiti paylaştığı (`429`), Redis hatasında yerel fallback'in çalıştığı ve `rediss://` parolasının yanıt/loglarda maskelendiği doğrulandı.
  - Alembic `0001`–`0005` tam zincir (`upgrade head` &rarr; `check` 0 fark &rarr; `downgrade -1` &rarr; `downgrade base` &rarr; `upgrade head` &rarr; `check` 0 fark) ve OpenAPI 23-uç denetimi doğrulandı (**78/78 pytest PASSED, 0 uyarı**).
- **Sürüm ve Dokümantasyon Güncellemesi:**
  - Varsayılan `APP_VERSION` etiketi `2.0.0-alpha.3` ile hizalandı (`app/core/config.py`, `app/schemas/health.py`, `.env.example`).
  - `docs/API_V1_REFERENCE.md`, `PROJECT_STATUS.md`, `NEXT_STEPS.md`, `CHANGELOG.md` ve `README.md` güncellendi.

### Geri Alma (Rollback) Adımları
- Aşama 3.3 noktasına dönmek için: `git checkout feature/stage-3-listings-and-bookmarks-api` (Aşama 3.4'te şema/Alembic değişikliği yoktur).
- Aşama 2 checkpoint'ine dönmek için: `alembic downgrade 0004_security_hardening_and_audit_logs` ve `git checkout v2.0.0-alpha.2`.
- Kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0` (dokunulmamış `main@b46ed727`).

---

## [Aşama 3.3] — Mobil İlan Filtreleme, Detay, Meta, Favori ve Tercih REST API'si (`feature/stage-3-listings-and-bookmarks-api@b79f616`, `2.0.0-alpha.3` içinde)

### Eklenenler
- **Opsiyonel Bearer Doğrulama ve Başlık Koruması (`app/api/v1/dependencies.py`, `app/main.py`):**
  - `get_optional_auth`: Başlık yoksa kamuya açık `None`, geçersiz/süresi dolmuş/iptal edilmiş Bearer token gönderilirse katı `401 Unauthorized`.
  - `/api/v1/bookmarks/*` ve `/api/v1/preferences` uçlarına `Cache-Control: no-store` ve `Pragma: no-cache` eklendi.
- **İlan Listeleme, Detay ve Meta API (`app/schemas/listing.py`, `app/repositories/listing_repository.py`, `app/services/listing_service.py`, `app/api/v1/endpoints/listings.py`, `meta.py`):**
  - `GET /api/v1/listings`: `duplicate_of IS NULL` + `eligible`/`attention` (opsiyonel `include_uncertain`), 8 sekme, Türkçe duyarlı şehir (`include_nationwide`), kurum, KPSS, `max_min_score`, `include_special`, `q`, Android delta sync `updated_since` (`last_seen_at` fallback), 3 sıralama, sayfalama (`limit <= 50`), opsiyonel `is_bookmarked`, `days_remaining` ve bağımsız bilgilendirme `disclaimer`.
  - `GET /api/v1/listings/{listing_id}`: Tüm detay alanları, `positions[]`, `official_source_notice`, `disclaimer`, opsiyonel `include_raw_text`; olmayan veya `not_job`/`ineligible` ID için `404`.
  - `GET /api/v1/meta`: 81 il, KPSS türleri, aktif kurumlardan tekil liste, sekme sayaçları, dahili log sızdırmayan `last_scan`, `sources_summary` ve `disclaimer`.
- **Favoriler ve Tercihler API (`app/schemas/bookmark.py`, `preference.py`, `app/repositories/bookmark_repository.py`, `preference_repository.py`, `app/services/bookmark_service.py`, `preference_service.py`, `app/api/v1/endpoints/bookmarks.py`, `preferences.py`):**
  - JWT + IDOR korumalı `GET/POST/PATCH/DELETE /api/v1/bookmarks*` (`201`/`200`/`401`/`404`/`409`/`422`).
  - JWT + tam doğrulamalı `GET/PUT /api/v1/preferences` (81 il/`TÜRKİYE GENELİ`, KPSS, puan 0–100, özet saati 0–23, IANA `ZoneInfo`, `extra="forbid"`).
- **Testler ve Dokümantasyon (`tests/test_listings_bookmarks_preferences_stage3_3.py`, `docs/API_V1_REFERENCE.md`):**
  - 6 yeni kapsamlı SQLite + PostgreSQL 16 testi — **72/72 pytest PASSED, 0 uyarı**, OpenAPI 23 yol, `alembic check` = `0` fark.

### Geri Alma (Rollback) Adımları
- Aşama 3.2 noktasına dönmek için: `git checkout feature/stage-3-listings-schema-p94-shield` (bu aşamada şema/Alembic değişikliği yoktur).
- Aşama 2 checkpoint'ine dönmek için: `git checkout v2.0.0-alpha.2` (kararlı üretim tabanı: `git checkout v1.0.0`)

---

## [Aşama 3.2] — Yapısal İlan Alanları, Favori/Tercih Şeması (`0005` + Backfill) ve P94 Kalkanı (`feature/stage-3-listings-schema-p94-shield@a2f22eb`, `2.0.0-alpha.3` içinde)

### Eklenenler
- **Alembic `0005_listings_structured_and_bookmarks` (`app/models.py`, `alembic/versions/0005_listings_structured_and_bookmarks.py`):**
  - `listings` tablosuna 6 eklemeli yapısal sütun eklendi: `provinces_json`, `kpss_codes_json`, `education_levels_json`, `min_score_numeric` (index), `has_special_conditions` (index) ve `updated_at` (`DateTime(timezone=True)`, index).
  - `user_bookmarks` (`UNIQUE(user_id, listing_id)` `uq_user_bookmarks_user_listing`, `users.id` ve `listings.id` `ON DELETE CASCADE`) ve `user_preferences` (`users.id` PK/FK `ON DELETE CASCADE`) tabloları eklendi (`users.id` ile uyumlu `Uuid` tipi).
  - Hem SQLite hem PostgreSQL 16 üzerinde `alembic upgrade head` &rarr; `alembic check` (`0` fark) &rarr; `alembic downgrade -1` &rarr; `alembic upgrade head` doğrulandı.
- **Yapısal Alan Çıkarımı ve İdempotent Backfill (`app/services/listing_enrichment.py`, `app/pipeline.py`, `scripts/backfill_listings_structured.py`):**
  - 81 il + `TÜRKİYE GENELİ` normalizasyonu, `kpss_codes` (`P94`/`P93`/`P3`/`NONE`), `education_levels` (`lise`/`onlisans`/`lisans`), `min_score_numeric` (`0–100`) ve `has_special_conditions` deterministik çıkarımı.
  - `_upsert_listing` ve durum güncelleme akışlarına otomatik zenginleştirme + `updated_at` güncellemesi eklendi.
  - Eski kayıtları silmeden ve eski sütunları değiştirmeden çalışan idempotent `scripts/backfill_listings_structured.py` CLI aracı eklendi.
- **Geriye Dönük Uyumluluk & P94 Kalkanı (`scripts/migrate_sqlite_to_pg.py`, `tests/test_p94_shield_and_structured_stage3_2.py`):**
  - `migrate_sqlite_to_pg.py` eski (`0001`) SQLite dosyalarını `0005` PostgreSQL hedefine güvenli varsayılanlarla aktaracak ve `Float` alanlarını dönüştürecek şekilde güncellendi.
  - 9 yeni Aşama 3.2 testi (Alembic `0005`, `UNIQUE`/`CASCADE`, eski SQLite aktarımı, idempotent backfill, `_upsert_listing`, P94+Lise regresyon kalkanı, taban puan & 81 il normalizasyonu) — **66/66 pytest PASSED, 0 uyarı**.

### Geri Alma (Rollback) Adımları
- Veritabanı şemasını `0004_security_hardening_and_audit_logs` sürümüne döndürmek için: `alembic downgrade -1`
- Aşama 3.1 kod tabanına dönmek için: `git checkout feature/stage-3-distributed-lock`
- Aşama 2 checkpoint'ine dönmek için: `git checkout v2.0.0-alpha.2` (kararlı üretim tabanı: `git checkout v1.0.0`)

---

## [Aşama 3.1] — Dağıtık Tarama Kilidi (`pg_try_advisory_lock`) ve Eski Bildirim İzolasyonu (`feature/stage-3-distributed-lock@18a7b6b`, `2.0.0-alpha.3` içinde)

### Eklenenler
- **PostgreSQL Dağıtık Tarama Kilidi (`app/core/locks.py`, `app/pipeline.py`):**
  - Deterministik 64-bit anahtarla (`kamu_firsat:full_scan_lock`) `pg_try_advisory_lock` / `pg_advisory_unlock` (dedicated `AUTOCOMMIT` bağlantısı, `idle in transaction` oluşmaz) ve `pg_locks` çapraz bağlantı durum sorgusu.
  - Yerel SQLite geliştirme/test için veritabanı URL + kilit adına bağlı thread-safe `threading.Lock` fallback.
  - `run_full_scan()` kilit başka bir süreç/worker tarafından tutuluyorsa bloklamadan `status="skipped_locked"`, `already_running=True` döner; istisna durumunda da kilit `finally` bloğunda kesinlikle serbest bırakılır.
- **Eski Telegram/SMTP Bildirimlerinin Yapısal İzolasyonu (`app/config.py`, `app/core/config.py`, `app/pipeline.py`, `app/notifier.py`, `app/telegram_notifier.py`, `app/scheduler.py`, `cli.py`, `app/web/legacy_routes.py`, `.env.example`):**
  - `ENABLE_LEGACY_NOTIFICATIONS` ortam değişkeni eklendi (**varsayılan: `false`**).
  - Kapalıyken pipeline, scheduler, CLI ve eski web paneli aksiyonları hiçbir dış SMTP/Telegram isteği yapmadan güvenli `legacy_notifications_disabled` yanıtı döndürür; rapor payload üreticileri ve `tests/test_system.py` korunur.
- **Testler (`tests/test_distributed_lock_stage3_1.py`):**
  - Gerçek çift bağlantılı PostgreSQL 16 advisory lock çakışma & istisna sonrası serbest bırakma, SQLite fallback ve tüm giriş noktalarında Telegram/SMTP izolasyonu testleri — **57/57 pytest PASSED, 0 uyarı**, `alembic check` = `0` fark.

### Geri Alma (Rollback) Adımları
- Aşama 2 checkpoint'ine (`v2.0.0-alpha.2`) dönmek için: `git checkout v2.0.0-alpha.2` (bu aşamada şema/Alembic değişikliği yoktur).
- Kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0`

---

## [2.0.0-alpha.2] — 2026-12-09 (Aşama 2 Doğrulanmış Backend Checkpoint'i — `develop` / `feature/stage-2-checkpoint`)

### Eklenenler
- **Uçtan Uca E2E, OpenAPI, Fail-Closed ve Alembic Tam Zincir Testleri (`tests/test_stage2_e2e_checkpoint.py`):**
  - Hem SQLite hem izole PostgreSQL 16 üzerinde tam Aşama 2 kullanıcı & admin yaşam döngüsü testi.
  - `/openapi.json` tam denetimi (17 uç nokta, `HTTPBearer` şeması, legacy SSR rotalarının sızmaması, sıfır `password_hash`/`token_hash` alanı).
  - `APP_ENV=production` fail-closed toplu doğrulama matrisi (`DATABASE_URL`, `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `ADMIN_PASSWORD`, `CORS_ALLOWED_ORIGINS`).
  - Alembic `0001`–`0004` tam zincir (`upgrade head` &rarr; `check` &rarr; `downgrade -1` &rarr; `downgrade base` &rarr; `upgrade head` &rarr; `check`) doğrulaması.
- **API ve Güvenlik Dokümantasyonu:**
  - `docs/API_V1_REFERENCE.md`: Tüm `/api/v1/*` uçları, hata zarfı/kodları, rate limitler ve Android (`Retrofit`/`OkHttp`) single-flight JWT yenileme rehberi.
  - `docs/SECURITY_CHECKLIST_STAGE2.md`: Aşama 1–2.5 güvenlik ve veri bütünlüğü denetim tablosu (eski Telegram bot token'ı **`KAPATILDI (MANUEL DOĞRULANDI)`** olarak kaydedildi).

### Değiştirilenler / Teknik Temizlik
- **Python 3.12 Deprecation Temizliği (Şema Değişikliği Yok):**
  - `app/models.py` içine naive UTC yardımcısı (`utcnow_naive()`) eklendi; `app/models.py`, `app/pipeline.py`, `app/notifier.py`, `app/telegram_notifier.py` ve `tests/test_system.py` içindeki tüm `datetime.utcnow()` çağrıları temizlendi (`alembic check` = `0` fark).
  - `tests/test_jwt_rbac_stage2_3.py` ve `tests/test_security_hardening_stage2_4.py` içindeki SQLite tarih adaptörü uyarıları giderildi (**53/53 pytest PASSED, 0 uyarı**).
- Varsayılan `APP_VERSION` etiketi `2.0.0-alpha.2` ile hizalandı (`app/core/config.py`, `app/schemas/health.py`, `.env.example`).

### Geri Alma (Rollback) Adımları
- Bir önceki Aşama 2.4 noktasına dönmek için: `git checkout feature/stage-2-security-hardening`
- Veritabanını adım adım geri almak için: `alembic downgrade -1` (veya `alembic downgrade 0001_initial_baseline`)
- Kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0` (dokunulmamış `main@b46ed727`)

---

## [Aşama 2.4] — API Güvenliği, Rate Limiting, Brute-Force, IDOR/BOLA ve Üretim Sertleştirmesi (`feature/stage-2-security-hardening@d35f463`)
- Alembic `0004_security_hardening_and_audit_logs` (`users.failed_login_attempts`, `users.locked_until`, `security_audit_logs`, PG `alembic_version` `VARCHAR(128)`).
- Thread-safe sliding-window rate limiter (`RateLimitStore`, `TRUSTED_PROXIES` anti-spoofing, `429` + `Retry-After` + `X-RateLimit-*`).
- Brute-force hesap kilitleme, IDOR/BOLA sahiplik koruması (`DELETE /api/v1/auth/sessions/{session_id}`, `GET /api/v1/admin/users/{user_id}`), üretim fail-closed `ADMIN_PASSWORD` & CORS wildcard engeli, HTTP güvenlik başlıkları ve kalıcı `security_audit_logs` (CI `#48381694706`, 48/48 test yeşil).

## [Aşama 2.3] — JWT Access/Refresh Token Rotation ve RBAC (`feature/stage-2-jwt-rbac@88ef311`)
- `PyJWT>=2.9`, fail-closed `JWT_SECRET_KEY`, `0003_jwt_refresh_tokens_and_rbac`, refresh token rotation + reuse detection, `/api/v1/auth/sessions`, RBAC `require_roles`/`require_admin` ve `/api/v1/admin/users` (CI `#48378968344`, 41/41 test yeşil).

## [Aşama 2.2] — Kullanıcı Kayıt, Giriş, Çıkış ve Profil Sistemi (Argon2id) (`feature/stage-2-user-auth@c701027`)
- `users` & `user_sessions` modelleri, `0002_add_users_and_sessions`, OWASP Argon2id, dummy timing koruması, `/api/v1/auth/*` ve `/api/v1/users/*` (CI `#48376182574`, 34/34 test yeşil).

## [Aşama 2.1] — FastAPI Backend Temel Mimarisi (`feature/stage-2-fastapi-core@3662829`)
- `app/core/`, `app/api/v1/`, `app/schemas/`, `app/services/`, `app/repositories/`, `app/web/legacy_routes.py`, `/`, `/health`, `/api/v1/health`, `/api/v1/health/database`, ortam duyarlı Swagger (CI `#48324324741`, 27/27 test yeşil).

## [Aşama 1] — PostgreSQL, Alembic ve Yedekleme Altyapısı (`feature/stage-1-database-infrastructure@df8ac5a`)
- PostgreSQL 16 + bağlantı havuzu + `APP_ENV=production` fail-closed + Alembic `0001_initial_baseline`, SQLite&rarr;PG aktarım, `pg_dump`/`pg_restore`, izole `postgres:16` CI (CI `#48300817879`, 20/20 test yeşil).

## [1.0.0] — 2026-12-09 (Kararlı Taban Sürümü — `main@b46ed727`)
- KPSS Ortaöğretim (`P94`) + KPSS şartsız lise kamu ilanları tarama, sınıflandırma, tekilleştirme ve FastAPI web yönetim paneli ilk kararlı sürümü (`8/8 PASSED`).
