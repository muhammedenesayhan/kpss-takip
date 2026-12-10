# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 10.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Python FastAPI/PostgreSQL Backend + Native Android Kotlin/Jetpack Compose Uygulaması)  
**Aktif Aşama:** **Aşama 5.1 — Android Proje İskeleti, Güvenli Ağ Katmanı (Single-Flight JWT Refresh) ve Offline-First Room Veritabanı (TAMAMLANDI — Kullanıcı Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Üretim Dalı (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor)* |
| **Entegrasyon Dalı (`develop`)** | `develop@4f94680` — Doğrulanmış Aşama 4 Backend Checkpoint: **`v2.0.0-alpha.4`** (CI `#48493287873`, *onay öncesi merge yapılmadı*) |
| **Aktif Aşama 5.1 Dalı** | `feature/stage-5-android-foundation` *(Aşama 4 `develop` tabanından dallandı)* |

---

## 2. Aşama 5.1 Kapsamında Tamamlanan Android Çekirdek Altyapısı (`android/`)

1. **Modern Gradle Kotlin DSL İskeleti (`android/`):**
   - `com.kamufirsat.app`, `minSdk = 26`, `compileSdk = 35`, `targetSdk = 35`, **JDK 17**, Gradle Wrapper `8.11.1`, AGP `8.7.3`, Kotlin `2.0.21`, KSP, Compose BOM `2024.10.01`, Room `2.6.1`, Retrofit `2.11.0`, OkHttp `4.12.0`, Kotlinx Serialization `1.7.3`.
   - `debug`: `API_BASE_URL = "http://10.0.2.2:8000/"`; `release`: yalnızca `https://` zorunlu (fail-closed Gradle kontrolü), `minifyEnabled = true` + ProGuard/R8 kuralları.
2. **Ağ Güvenliği & Android Keystore Şifreli Token Deposu:**
   - Ana `network_security_config.xml` içinde `cleartextTrafficPermitted="false"` zorunlu; yalnızca `src/debug/res/xml/network_security_config.xml` içinde `10.0.2.2`/`localhost`/`127.0.0.1` izni.
   - `EncryptedTokenStore` (`AES256-GCM` / `AES256-SIV`), `allowBackup="false"`, release'te 0 HTTP loglama, debug'da `Authorization` başlığı redakte.
3. **Retrofit / OkHttp & Single-Flight JWT Yenileme (`TokenAuthenticator`):**
   - `docs/API_V1_REFERENCE.md` ile birebir uyumlu 7 Retrofit API arayüzü (`AuthApi`, `UserApi`, `ListingsApi`, `BookmarksApi`, `PreferencesApi`, `DevicesApi`, `NotificationsApi`), `ignoreUnknownKeys = true` DTO'lar ve `ApiErrorParser` (`401`/`403`/`409`/`422`/`429 Retry-After`).
   - `TokenAuthenticator`: `synchronized(refreshLock)` + ayrı auth'suz refresh istemcisiyle backend Refresh Token Reuse Detection uyumlu single-flight yenileme; başarısızlıkta `TokenStore` temizliği + `SessionEvent.SessionExpired`.
4. **Offline-First Room Veritabanı & Repository Katmanı:**
   - `KamuFirsatDatabase` (5 Entity: `ListingEntity`, `BookmarkEntity`, `PreferenceEntity`, `NotificationEntity`, `SyncMetadataEntity`, dışa aktarılan şema `app/schemas/.../1.json`) + 5 DAO.
   - `ListingsRepository` (`updated_since` delta sync + ağ kesintisinde Room önbelleği), `AuthRepository` (çıkış & hesap silmede yerel kullanıcı verisi temizliği), `UserDataRepository` (favoriler, tercihler, bildirimler, KVKK cihaz silme) ve minimal Material 3 açılış iskeleti (`MainActivity`).

---

## 3. Doğrulanmış Derleme, Test ve Güvenlik Durumu

- **Android Birim Testleri (`.\gradlew.bat :app:testDebugUnitTest`):** **`7 / 7 PASSED`** (`0 failures`, `0 errors`, `0 skipped`):
  - `TokenAuthenticatorSingleFlightTest`: **3 / 3 PASSED** *(5 paralel 401 &rarr; yalnızca 1 refresh & 5x200 OK dahil)*
  - `DtoSerializationAndErrorParserTest`: **2 / 2 PASSED**
  - `OfflineFirstRepositoriesTest`: **2 / 2 PASSED**
- **Android Debug Derlemesi (`.\gradlew.bat :app:assembleDebug`):** **`BUILD SUCCESSFUL`** (`app-debug.apk`, 11,5 MB).
- **Python Backend Regresyon (`python -m pytest -v`):** **`100 / 100 PASSED`** (`0 failed`, `0 skipped`, `0 warnings`) — backend dosyalarına dokunulmadı.
- **Gizli Dosya Taraması (`git ls-files`):** `0` eşleşme (`android/local.properties`, `android/build/`, `*.apk`, `.env`, `*.db`, Firebase/keystore dosyaları dışarıda).

---

## 4. Sonraki Aşamalar (Aşama 5.2–5.4)

- **Aşama 5.2 (Sıradaki):** Jetpack Compose ekran UI'ları (Keşfet + 81 il/KPSS/puan filtreleri, 18 alanlı İlan Detay + Chrome Custom Tabs resmî bağlantı + bağımsız bilgilendirme feragatnamesi, Favoriler, Profil/Giriş-Kayıt, Ayarlar & KVKK veri silme ekranları).
- **Aşama 5.3:** Android FCM istemcisi (`KamuFirsatMessagingService`), 4 bildirim kanalı, `kamufirsat://` deep link yönlendirmesi ve `WorkManager` periyodik delta sync.
- **Aşama 5.4:** Canlı bulut PostgreSQL + Firebase kurulumu, harici web gizlilik/hesap silme URL'si, Google Play *Government Apps* & *Data Safety* son kontrolü ve kullanıcı onayıyla `main` (`v2.0.0`) yayını.
