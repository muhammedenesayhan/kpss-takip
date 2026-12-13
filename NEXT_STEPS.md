# NEXT_STEPS.md — Kamu Fırsat Aşamalı Geliştirme Yol Haritası

Her aşama **ayrı bir `feature/*` dalında** geliştirilir, tüm testleri geçmeden `develop` veya `main` ile birleştirilmez ve her doğrulanmış sürüm için geri alınabilir Git tag kaydı oluşturulur.

> **Sürüm Durumu:** Final **`v2.0.0`** üretim sürümü `main` dalında yayınlanmıştır; geriye dönük güvenli dönüş için `v1.0.0` (`b46ed72`) ve `v2.0.0-rc.2` (`0f87353`) etiketleri dokunulmadan korunur.

---

## Tamamlanan Aşamalar (Aşama 0 – 5.4 Release Candidate)

- [x] **Aşama 0 & 0.5:** `v1.0.0` kararlı taban etiketi (`main@b46ed727`) ve güvenlik denetimi.
- [x] **Aşama 1:** PostgreSQL 16 + Alembic + yedekleme/geri yükleme (`feature/stage-1-database-infrastructure@df8ac5a`).
- [x] **Aşama 2 (2.1–2.5):** FastAPI + Argon2id + JWT/RBAC + Sertleştirme (`develop@v2.0.0-alpha.2`).
- [x] **Aşama 3 (3.1–3.4):** Dağıtık Kilit + Yapısal İlan Şeması + İlan/Favori/Tercih REST API + Redis Rate Limit (`develop@v2.0.0-alpha.3`).
- [x] **Aşama 4 (4.1–4.3):** Cihaz Kaydı + `push_deliveries` (`0006`) + KVKK Silme Ayrımı + Atomik Claim-Before-Send FCM Motoru (`develop@v2.0.0-alpha.4`).
- [x] **Aşama 5.1 – 5.3:** Native Android İstemcisi (Gradle Kotlin DSL, HTTPS/Keystore, Single-Flight JWT, Room, Material 3 Compose Ekranları, Chrome Custom Tabs, FCM + 4 Bildirim Kanalı, `kamufirsat://` Deep Link, WorkManager, Android CI — `develop@v2.0.0-beta.1`).
- [x] **Aşama 5.4 — Canlı Bulut Sertleştirmesi, Play Store Yasal Sayfaları, Android Release Hazırlığı ve `v2.0.0-rc.1` *(TAMAMLANDI — Canlıya Çıkış Onayı Bekliyor)*:**
  - `Dockerfile`, `docker-compose.yml`, `render.yaml`, `railway.toml` ve `daily_scan.yml` v2.0.0 üretim güvenliğiyle hizalandı.
  - `scripts/check_production_readiness.py` üretim ön-kontrol aracı eklendi.
  - Google Play zorunlu `/legal/privacy`, `/legal/kvkk` ve `/legal/delete-account` HTML sayfaları eklendi (OpenAPI dışı).
  - Android koşullu `keystore.properties` release imzalama + `keystore.properties.example` + `versionName = "2.0.0-rc.1"` eklendi.
  - `docs/PRODUCTION_DEPLOYMENT_RUNBOOK.md` ve `docs/GOOGLE_PLAY_RELEASE_CHECKLIST.md` oluşturuldu.
  - `develop@v2.0.0-rc.1` (Python CI + Android CI %100 yeşil).
- [x] **Aşama 5.5 — Kritik UX ve Hesap İyileştirmeleri (`feature/stage-5-ux-auth-recovery` — Doğrulandı, `develop` Birleştirme Onayı Bekliyor):**
  - Parola sıfırlama ("Şifremi Unuttum") + e-posta doğrulama (`auth_action_tokens`, Alembic `0007`, izole `AuthMailTransport`, 4 yeni `/api/v1/auth/*` ucu, Android `AuthScreen` & `SettingsScreen` UI).
  - Android Keşfet ekranı Infinite Scroll sayfalama (`DiscoverViewModel` tek-uçuşlu `loadNextPage()`, `distinctBy`, hata durumunda 1. sayfayı koruma + alt yeniden dene şeridi).
  - Özgün Google Play uyumlu Adaptive Uygulama İkonu ve Android 12+ `core-splashscreen` başlangıç ekranı.
  - Python **`108/108`** test, Alembic **`0007`** (PG16 + SQLite 0 fark), Android **`28/28`** test ve `assembleDebug` yeşil.
- [x] **Aşama 5.6 — `DESIGN.md` Tasarım Sistemi & Kurum Odaklı Ana Sayfa / Kurum Detay (`feature/stage-5-institution-hub-design` — Doğrulandı, `develop` Birleştirme Onayı Bekliyor):**
  - `VoltAgent/awesome-design-md` formatında `DESIGN.md` + Android tema token'ları (`Color.kt`, `Type.kt`, `DesignTokens.kt`, `Theme.kt`).
  - Backend `GET /api/v1/institutions` ve `GET /api/v1/institutions/detail?name=...` (OpenAPI 34 yol, yeni migrasyon yok).
  - Android varsayılan **Kurumlar** ana sayfası (`InstitutionCard`, `Kurumlar | Tüm İlanlar`, çevrimdışı `InstitutionGrouper`) ve ayrı **Pozisyonlar / İller** sekmeli `InstitutionDetailScreen`.
  - Python **`111/111`** test, Alembic **`0007`** (`0` fark), Android **`34/34`** test ve `assembleDebug` yeşil.
- [x] **Aşama 5.7 — Onboarding, `Bana Uygun` Filtre, Tema Seçici, Paylaş/Takvim, Shimmer, Hatalı İlan Bildirimi & Scraper Sağlık Kontrolü (`feature/stage-5-ux-polish-and-reports` — Doğrulandı, `develop` Birleştirme Onayı Bekliyor):**
  - Backend `listing_reports` (Alembic `0008_add_listing_reports`), `POST /api/v1/listings/{id}/report` (`5/dk`, SHA-256 `ip_hash`, PII'siz audit), `GET/PATCH /api/v1/admin/reports*` (RBAC `admin`, OpenAPI **37** yol) ve `scripts/check_scrapers_health.py` CLI.
  - Android 2 adımlı Onboarding sihirbazı, 3 seçenekli Tema Seçici (`Sistem | Açık | Koyu`), `Bana Uygun` kişiselleştirilmiş filtre çipi, border-first Shimmer iskelet yükleyiciler, **Paylaş / Takvime Ekle**, **Hatalı / Kırık İlan Bildir** bottom sheet ve `AppCrashReporter` soyutlaması.
  - Python **`117/117`** test, Alembic **`0008`** (`0` fark), Android **`42/42`** test (`0` uyarı) ve `assembleDebug` (`19.89 MB`) yeşil.
- [x] **Aşama 5.8 — `DESIGN.md` v3.0 Benchmark, Çevrimdışı Font Eşleştirmesi, 4 Renk Paleti & Gerçek AMOLED Saf Siyah Modu (`feature/stage-5-design-language-oled` — Doğrulandı, `develop` Birleştirme Onayı Bekliyor):**
  - `VoltAgent/awesome-design-md` (Linear, Vercel, Stripe, Apple, Raycast, Supabase, Notion), InspoAI ve Figma Font Pairings kıyaslamalı `DESIGN.md` v3.0.
  - 6 çevrimdışı SIL OFL 1.1 `.ttf` yazı tipi (`Plus Jakarta Sans` 500/600/700 + `Inter` 400/500/600, 12/12 Türkçe glif + `tnum` doğrulamalı).
  - 4 Tema Modu (**`Sistem`**, **`Açık`**, **`Koyu`**, **`Saf Siyah`** gerçek `#000000` AMOLED + dinamik sistem çubukları) × 4 Canlı Renk Paleti (**`Kurumsal Kobalt`**, **`Zümrüt Yeşil`**, **`Editoryal Grafit`**, **`Anadolu Bakır`** `#FAF8F5` sıcak açık zemin).
  - Android **`46/46`** test (`0` uyarı), `assembleDebug` (`20.60 MB`) ve Python regresyon (`11/11`, `117/117` CI) yeşil.
- [x] **Aşama 5.9 — Kurum Kartları ve Başlıklarda Resmî Kurum Logoları (`feature/stage-5-institution-logos` — Doğrulandı, `develop` Birleştirme Onayı Bekliyor):**
  - Backend `InstitutionSummaryResponse` (`official_domain`, `logo_url`) + 50+ kamu kurumu Türkçe alan adı eşleştirici + `.gov.tr`/`.edu.tr`/`.bel.tr` URL çıkarımı (toplayıcı portalları atlar; 0 yeni Alembic migrasyonu).
  - Android Coil Compose `2.7.0` + `InstitutionLogoBadge` (`#FFFFFF` OLED/Koyu destek zemini + `1dp` hairline + çevrimdışı monogram fallback) — `InstitutionCard`, `InstitutionHeroCard` ve `ListingSummaryCard` üzerinde canlı.
  - Python **`12/12`** hedefli (**`118/118`** CI) ve Android **`47/47`** test (`0` uyarı, `20.83 MB` APK) yeşil.

- [x] **`v2.0.0-rc.2` Release Candidate (`develop@v2.0.0-rc.2`) — Aşama 5.5–5.9 Birleştirme & Canlı Bulut Hizalaması:**
  - Aşama 5.5 (Parola Sıfırlama/E-posta Doğrulama, `0007`), Aşama 5.6 (`DESIGN.md` & Kurum Hub), Aşama 5.7 (Onboarding, `Bana Uygun`, Paylaş/Takvim, Shimmer, İlan Bildirimleri `0008` & Scraper Sağlık CLI), Aşama 5.8 (`DESIGN.md` v3.0, 6 Türkçe TTF Font, 4 Palet & AMOLED Saf Siyah) ve Aşama 5.9 (40 Canlı Doğrulanmış Yüksek Çözünürlüklü SVG/PNG Kurum Logosu + Anti-Blur Kapısı + Vektör Kategori Rozeti) `develop` dalında **`v2.0.0-rc.2`** etiketiyle birleştirildi (`APP_VERSION=2.0.0-rc.2`, Android `versionCode=2` / `versionName="2.0.0-rc.2"`).

- [x] **Final Üretim Yayını — `v2.0.0` (`main` + GitHub Release `v2.0.0`):**
  - `develop` (`v2.0.0-rc.2` + final sürüm hizalaması: `APP_VERSION=2.0.0`, Android `versionCode=3` / `versionName="2.0.0"`) tam `118/118` Python + PG16 + Alembic `0008` (`0` fark) + `47/47` Android testi ile `main` dalına `--no-ff` birleştirildi ve **`v2.0.0`** Git tag & GitHub Release oluşturuldu.
  - Geri alma etiketleri: `git checkout v2.0.0-rc.2` (`0f87353`) veya `git checkout v1.0.0` (`b46ed72`).

---

## Yayın Sonrası Adımlar (`v2.0.x` Bakım ve Google Play Yayını)

1. Google Play Console kapalı/üretim sürümü için imzalı `.aab` (`./gradlew :app:bundleRelease -PKAMU_FIRSAT_RELEASE_API_URL=https://kamu-firsat-api.onrender.com/`) gönderimi (`docs/GOOGLE_PLAY_RELEASE_CHECKLIST.md`).
2. Günlük `daily_scan.yml` + `scripts/check_scrapers_health.py` ile canlı tarama ve kaynak sağlığı izleme.
3. Yeni özellikler yine `develop` üzerinden ayrı `feature/*` dallarında geliştirilecektir.
