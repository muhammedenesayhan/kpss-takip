# Kamu Fırsat — Android Uygulaması (`android/`)

Türkiye geneli KPSS Ortaöğretim (`P94`) ve KPSS şartsız lise kamu ilanlarını takip eden **Kamu Fırsat** backend API'sinin (`/api/v1/*`) resmi Native Android istemcisi (**Kotlin 2.0 + Jetpack Compose + Material 3 + Room + Retrofit/OkHttp**).

> **Bağımsız Bilgilendirme Feragatnamesi:** Kamu Fırsat bağımsız bir bilgilendirme uygulamasıdır; hiçbir kamu kurumunu temsil etmez. Tüm ilanlar kamuya açık resmî kaynaklardan derlenir ve başvuru öncesinde ilgili kurumun resmî bağlantısından doğrulanmalıdır.

---

## 1. Mimari ve Modüller (Aşama 5.1)

- **Paket / Application ID:** `com.kamufirsat.app`
- **SDK / JVM:** `minSdk = 26`, `compileSdk = 35`, `targetSdk = 35`, **JDK 17**
- **Ağ Güvenliği:**
  - `src/main/res/xml/network_security_config.xml`: Üretim ve varsayılan modda **`cleartextTrafficPermitted="false"`** (yalnızca HTTPS).
  - `src/debug/res/xml/network_security_config.xml`: Yalnızca debug derlemede yerel emülatör/geliştirme adresleri (`10.0.2.2`, `localhost`, `127.0.0.1`) için HTTP izni.
  - Release derlemede `API_BASE_URL` mutlaka `https://` ile başlamalıdır (aksi durumda Gradle derlemeyi fail-closed durdurur) ve `minifyEnabled = true` + ProGuard/R8 aktiftir.
- **Şifreli Oturum Deposu (`core/security/`):**
  - `EncryptedTokenStore`: Android Keystore (`AES256-GCM` / `AES256-SIV`) destekli `EncryptedSharedPreferences` ile `accessToken`, `refreshToken`, süreler, `userId`, `userRole` ve benzersiz `deviceInstallId` saklar.
  - HTTP gövde loglama kapalıdır; debug başlık loglarında `Authorization` ve `Cookie` redakte edilir.
- **Single-Flight JWT Yenileme (`core/network/TokenAuthenticator.kt`):**
  - Backend'in Refresh Token Rotation + Reuse Detection kuralına tam uyumlu `synchronized(refreshLock)` koruması.
  - Paralel 401 isteklerinde yalnızca **1** kez ayrı auth'suz OkHttp istemcisiyle `POST /api/v1/auth/refresh` çağrılır; başarısızlıkta (`401`/`403`) `TokenStore` temizlenir ve `SessionEvent.SessionExpired` olayı yayınlanır.
- **Offline-First Room & Repository Katmanı (`data/local/`, `data/repository/`):**
  - 5 Room Entity (`ListingEntity`, `BookmarkEntity`, `PreferenceEntity`, `NotificationEntity`, `SyncMetadataEntity`) + KSP ile dışa aktarılan şema (`app/schemas/`).
  - `ListingsRepository`: Yerel Room `Flow` akışı + `GET /api/v1/listings?updated_since=...` delta sync + ağ kesintisinde önbellekten kesintisiz çalışma.
  - `AuthRepository` & `UserDataRepository`: Çıkış / `DELETE /api/v1/users/me` sonrasında yerel kullanıcı verisi temizliği; `DELETE /api/v1/devices/me` ile hesap korunarak cihaz/push verisi temizliği.

---

## 2. Yerel Kurulum, Test ve Derleme (Windows & Linux)

### Ön Gereksinimler
- **JDK 17** (`JAVA_HOME` tanımlı)
- **Android SDK** (`platforms;android-35`, `build-tools;35.0.0`)
- `android/local.properties` dosyası (`.gitignore` içindedir, asla Git'e eklenmez):
  ```properties
  sdk.dir=C\:\\Users\\<KULLANICI>\\AppData\\Local\\Android\\Sdk
  ```

### Komutlar

```powershell
cd android

# 1) Tüm Android JVM birim testlerini çalıştır (Single-Flight JWT, DTO, Offline-First Sync)
.\gradlew.bat :app:testDebugUnitTest

# 2) Debug APK derle (çıktı: app/build/outputs/apk/debug/app-debug.apk)
.\gradlew.bat :app:assembleDebug

# 3) Özel yerel API adresiyle debug derleme (opsiyonel)
.\gradlew.bat :app:assembleDebug -PKAMU_FIRSAT_DEBUG_API_URL=http://10.0.2.2:8000/
```

> **Gizlilik Kuralı:** `local.properties`, `google-services.json`, `*.jks`, `*.keystore`, `keystore.properties` ve `build/` çıktıları `.gitignore` ile engellidir ve asla GitHub deposuna yüklenmez.
