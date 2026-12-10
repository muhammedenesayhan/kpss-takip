# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 10.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Python FastAPI/PostgreSQL Backend + Native Android Kotlin/Jetpack Compose Uygulaması)  
**Aktif Aşama:** **Aşama 5.4 — Canlı Bulut Dağıtım Sertleştirmesi, Play Store Web Sayfaları, Android Release Hazırlığı ve `v2.0.0-rc.1` Release Candidate (TAMAMLANDI — Canlıya Çıkış Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Üretim Dalı (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor; final `v2.0.0` yalnızca canlı bulut doğrulaması ve açık onay ile birleştirilecek)* |
| **Entegrasyon Dalı (`develop`)** | **`v2.0.0-rc.1`** Release Candidate (`feature/stage-5-production-readiness` &rarr; `develop` `--no-ff`, Python CI + Android CI yeşil) |
| **Aktif Aşama 5.4 Dalı** | `feature/stage-5-production-readiness` *(Aşama 5.3 `develop@v2.0.0-beta.1` tabanından dallandı)* |

---

## 2. Aşama 5.4 Kapsamında Tamamlanan Üretim ve Yayın Hazırlıkları

1. **Sertleştirilmiş Bulut Dağıtım Manifestoları ve Günlük Tarama (`Dockerfile`, `docker-compose.yml`, `render.yaml`, `railway.toml`, `.github/workflows/daily_scan.yml`):**
   - Tüm sağlık kontrolleri `/health` JSON ucuna geçirildi; güvenli üretim varsayılanları (`APP_ENV=production`, `RUN_SCHEDULER=false`, `CATCH_UP_MISSED_RUN=false`, `AUTO_CREATE_TABLES=false`, `API_DOCS_ENABLED=false`, `ENABLE_LEGACY_NOTIFICATIONS=false`) sabitlendi.
   - `render.yaml` içine tüm üretim gizli değişkenleri (`sync: false`) tanımlandı.
   - `daily_scan.yml`: PostgreSQL fail-closed + `alembic upgrade head` + SQLite/Telegram/SMTP yasağı korundu; isteğe bağlı GitHub Secrets (`ENABLE_FCM_NOTIFICATIONS`, `FIREBASE_CREDENTIALS_JSON`) tanımlıysa `--scan --notify-fcm`, değilse 0 dış bildirimle yalnızca `--scan` çalıştırır.
2. **Üretim Ön-Kontrol CLI Betiği (`scripts/check_production_readiness.py`):**
   - Ortam değişkenlerini (`APP_ENV`, PostgreSQL `DATABASE_URL`, `JWT_SECRET_KEY` uzunluk/entropi, `ADMIN_PASSWORD`, CORS wildcard yasağı, `ENABLE_LEGACY_NOTIFICATIONS=false`, `AUTO_CREATE_TABLES=false`, opsiyonel FCM & Redis), canlı DB bağlantısını ve Alembic head (`0006`) durumunu sıfır sır sızıntısıyla denetler (eksik/hatalıysa non-zero çıkış).
3. **Google Play Zorunlu Harici HTML Sayfaları (`app/web/legal_routes.py`, `app/templates/legal_*.html`):**
   - `GET /legal/privacy`, `GET /legal/kvkk` ve `GET /legal/delete-account` (`include_in_schema=False` — OpenAPI `/openapi.json` tam 28 API yolu temiz kalır, sürüm `2.0.0-rc.1`).
   - Tüm sayfalarda Google Play *Government Apps* feragatnamesi, `.gov.tr` resmî kaynak linkleri ve HTTP güvenlik başlıkları (`nosniff`, `DENY`, `Referrer-Policy`) aktiftir.
4. **Android Release İmzalama Hazırlığı & Sürüm Hizalaması (`android/app/build.gradle.kts`, `android/keystore.properties.example`, `SettingsScreen.kt`):**
   - Backend `APP_VERSION` ve Android `versionName` **`2.0.0-rc.1`** olarak hizalandı.
   - `android/keystore.properties` (`.gitignore` içinde) mevcutsa release `signingConfig` otomatik yüklenir; yoksa debug/CI etkilenmez.
   - Ayarlar ekranına `/legal/privacy` ve `/legal/delete-account` için güvenli `SafeUrlOpener` bağlantıları eklendi.
5. **Canlı İşletim & Google Play Rehberleri:**
   - `docs/PRODUCTION_DEPLOYMENT_RUNBOOK.md`: Adım adım bulut PostgreSQL 16 + Alembic + SQLite aktarım + backfill + ön-kontrol + Docker/Render/Railway + yedekleme/restore + Firebase + smoke test kılavuzu.
   - `docs/GOOGLE_PLAY_RELEASE_CHECKLIST.md`: `keytool`, `keystore.properties`, `:app:bundleRelease` (`.aab`), Play Console *Data Safety*, *Account Deletion* ve *Government Apps* son kontrol listesi.

---

## 3. Doğrulanmış Test, Derleme ve Güvenlik Durumu

- **Python Backend & Üretim Hazırlık Testleri (`python -m pytest -v`, SQLite + PG16):** **`104 / 104 PASSED`** (`0 failed`, `0 skipped`, `0 warnings`).
- **Alembic Doğrulaması (`SQLite` & `PostgreSQL 16`):** **`0006_devices_and_push_deliveries`** (`alembic check` = **0 fark**; yeni migrasyon eklenmedi).
- **Android Birim Testleri (`.\gradlew.bat :app:testDebugUnitTest`):** **`24 / 24 PASSED`** (`0 failures`, `0 errors`, `0 skipped`, `0` Kotlin uyarısı).
- **Android Debug Derlemesi (`.\gradlew.bat :app:assembleDebug`):** **`BUILD SUCCESSFUL`** (`app-debug.apk`).
- **Gizli Dosya & Artifakt Taraması (`git ls-files`):** **`0` yasaklı dosya**.

---

## 4. Final `v2.0.0` (Canlıya Çıkış) İçin Kullanıcının Son Manuel Adımları

1. Canlı bulut PostgreSQL 16 sunucusunu açın, `alembic upgrade head` + `migrate_sqlite_to_pg.py` + `backfill_listings_structured.py` + `scripts/check_production_readiness.py` adımlarını çalıştırın.
2. Firebase Console'da projeyi oluşturup sunucuya `FIREBASE_CREDENTIALS_JSON` (`ENABLE_FCM_NOTIFICATIONS=true`), yerel Android derlemesine `android/app/google-services.json` ekleyin.
3. Yerel upload keystore (`*.jks`) + `android/keystore.properties` oluşturup `.\gradlew.bat :app:bundleRelease` ile `.aab` alın ve Google Play Console'a `/legal/privacy` + `/legal/delete-account` adreslerini girin.
4. Canlı smoke testleri doğrulandıktan sonra onayınızla `develop` &rarr; `main` birleştirilip final **`v2.0.0`** etiketi ve GitHub Release'i oluşturulacaktır.
