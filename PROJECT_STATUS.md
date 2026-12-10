# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 10.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Python FastAPI/PostgreSQL Backend + Native Android Kotlin/Jetpack Compose Uygulaması)  
**Aktif Aşama:** **Aşama 5.3 — Android FCM Push, 4 Bildirim Kanalı, Deep Link (`kamufirsat://`), WorkManager, Android CI ve `v2.0.0-beta.1` Tam-Yığın Checkpoint (TAMAMLANDI — Kullanıcı Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Üretim Dalı (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor)* |
| **Entegrasyon Dalı (`develop`)** | `v2.0.0-beta.1` tam-yığın checkpoint'i (`feature/stage-5-android-fcm-workmanager` &rarr; `develop` `--no-ff`, Python CI + Android CI yeşil) |
| **Aktif Aşama 5.3 Dalı** | `feature/stage-5-android-fcm-workmanager` *(Aşama 5.2 `feature/stage-5-android-ui@320efec` tabanından dallandı)* |

---

## 2. Aşama 5.3 Kapsamında Tamamlanan Android FCM, Deep Link, WorkManager ve CI

1. **Koşullu Firebase & WorkManager Yapılandırması (`android/gradle/libs.versions.toml`, `android/build.gradle.kts`, `android/app/build.gradle.kts`):**
   - Firebase BOM `33.7.0` + `firebase-messaging` ve WorkManager `2.10.0` (`work-runtime-ktx` + `work-testing`) eklendi; `versionName = "2.0.0-beta.1"`.
   - `com.google.gms.google-services` yalnızca `file("google-services.json").exists()` ise uygulanır; CI ve Firebase'siz yerel ortamlar %100 sorunsuz derlenir, `FirebaseRuntimeHelper` uygulama açılışında güvenli degraded mod sağlar.
2. **4 Android Bildirim Kanalı, FCM Servisi ve Token Senkronizasyonu (`core/push/`):**
   - `NotificationChannels`: Backend Aşama 4.2 ile birebir aynı 4 kanal (`new_listings`, `deadline_urgent`, `daily_digest`, `status_alerts`) `KamuFirsatApplication.onCreate()` içinde idempotent oluşturulur.
   - `PushPayloadParser`: `new_listing`, `deadline_3d`, `deadline_1d`, `daily_digest`, `cancelled` data yüklerini doğru kanala ve güvenli deep link'e eşler.
   - `DevicePushRegistrar` + `EncryptedTokenStore`: Yeni FCM token'ı şifreli saklar (Logcat'e asla yazmaz); girişli kullanıcıda `PUT /api/v1/devices/fcm-token` (404'te `POST /api/v1/devices/register` fallback), giriş sonrasında bekleyen token otomatik kaydı, `DELETE /api/v1/devices/me` sonrasında yerel token temizliği.
   - `KamuFirsatMessagingService`: `FLAG_IMMUTABLE | FLAG_UPDATE_CURRENT` PendingIntent ile bildirim gösterir ve Room `notifications` önbelleğine yazar.
   - `AndroidManifest.xml` & `SettingsScreen.kt`: `POST_NOTIFICATIONS` izni ve Android 13+ çalışma zamanı izin kontrolü eklendi.
3. **Deep Link (`kamufirsat://`) ve Pil Dostu WorkManager (`core/navigation/`, `core/sync/`):**
   - `DeepLinkParser`: Yalnızca `kamufirsat://listing/{pozitif_id}` ve `kamufirsat://home` hedeflerini kabul eder; negatif/geçersiz/yabancı şemaları (`javascript:`, `http:`, `file:` vb.) reddeder.
   - `MainActivity` (`launchMode="singleTop"`, `onCreate` + `onNewIntent`) &rarr; `KamuFirsatApp` navigasyon köprüsü kuruldu.
   - `ListingsSyncWorker` + `SyncScheduler`: 6 saatlik `ExistingPeriodicWorkPolicy.KEEP`, `NetworkType.CONNECTED` + `requiresBatteryNotLow = true`, geçici hatalarda en fazla 3 retry.
4. **Android GitHub Actions CI (`.github/workflows/android-ci.yml`):**
   - Yasaklı dosya taraması (`google-services.json`, `local.properties`, `*.jks`, `*.keystore`, `keystore.properties`, `*.apk`), JDK 17 Temurin, önbellekli Gradle, `./gradlew :app:testDebugUnitTest` ve `./gradlew :app:assembleDebug`.

---

## 3. Doğrulanmış Derleme, Test ve Güvenlik Durumu

- **Android Birim Testleri (`.\gradlew.bat :app:testDebugUnitTest`):** **`24 / 24 PASSED`** (`0 failures`, `0 errors`, `0 skipped`, `0` Kotlin uyarısı):
  - `DeepLinkAndPushPayloadTest`: **3 / 3 PASSED**
  - `DevicePushRegistrarAndSyncTest`: **3 / 3 PASSED**
  - `DiscoverViewModelTest` (**4/4**), `AuthAndSettingsViewModelTest` (**3/3**), `SafeUrlAndFormattersTest` (**4/4**), `TokenAuthenticatorSingleFlightTest` (**3/3**), `DtoSerializationAndErrorParserTest` (**2/2**), `OfflineFirstRepositoriesTest` (**2/2**).
- **Android Debug Derlemesi (`.\gradlew.bat :app:assembleDebug`):** **`BUILD SUCCESSFUL`** (`app-debug.apk`, 19,38 MB; `google-services.json` olmadan).
- **Python Backend Regresyon (`python -m pytest -v`, SQLite + PG16):** **`100 / 100 PASSED`** (`0 failed`, `0 skipped`, `0 warnings`) — Python backend dosyalarına dokunulmadı.
- **Gizli Dosya Taraması (`git ls-files`):** `0` eşleşme.

---

## 4. Sonraki Aşama (Aşama 5.4 — Canlı Bulut Yayını & Play Store)

- Canlı bulut PostgreSQL 16 + FastAPI/Worker dağıtımı, ilk SQLite&rarr;PostgreSQL aktarımı + backfill + otomatik şifreli `pg_dump` yedeklemesi.
- Firebase proje kurulumu (`FIREBASE_CREDENTIALS_JSON` sunucu ortam değişkeni + yerel/imzalı derleme için `android/app/google-services.json`), Android release imzalama (`*.jks` repo dışı).
- Harici web Gizlilik Politikası / KVKK Aydınlatma / Hesap Silme URL'si ve Google Play *Government Apps* & *Data Safety* son doğrulaması.
- Kullanıcı onayıyla `develop` &rarr; `main` merge ve **`v2.0.0`** kararlı üretim sürümü.
