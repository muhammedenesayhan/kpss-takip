# Kamu Fırsat — Android Uygulaması (`android/`)

Türkiye geneli KPSS Ortaöğretim (`P94`) ve KPSS şartsız lise kamu ilanlarını takip eden **Kamu Fırsat** backend API'sinin (`/api/v1/*`) Native Android istemcisi (**Kotlin 2.0 + Jetpack Compose + Material 3 + Navigation Compose + Room + Retrofit/OkHttp + Chrome Custom Tabs**).

> **Bağımsız Bilgilendirme Feragatnamesi:** Kamu Fırsat bağımsız bir bilgilendirme uygulamasıdır; hiçbir devlet kurumunu temsil etmez. Tüm ilanlar kamuya açık resmî kaynaklardan doğrulanır.

---

## 1. Mimari ve Modüller (Aşama 5.1 & 5.2)

- **Paket / Application ID:** `com.kamufirsat.app`
- **SDK / JVM:** `minSdk = 26`, `compileSdk = 35`, `targetSdk = 35`, **JDK 17**
- **Ağ Güvenliği ve Güvenli URL Açıcı:**
  - `src/main/res/xml/network_security_config.xml`: Üretim ve varsayılan modda **`cleartextTrafficPermitted="false"`** (yalnızca HTTPS).
  - `src/debug/res/xml/network_security_config.xml`: Yalnızca debug derlemede yerel emülatör/geliştirme adresleri (`10.0.2.2`, `localhost`, `127.0.0.1`) için HTTP izni.
  - Release derlemede `API_BASE_URL` mutlaka `https://` ile başlamalıdır ve `minifyEnabled = true` + ProGuard/R8 aktiftir.
  - `core/util/SafeUrlOpener.kt`: Chrome Custom Tabs üzerinden yalnızca geçerli `http://` ve `https://` bağlantıları açar; `javascript:`, `file:`, `content:`, `data:`, `intent:` ve boş/bozuk URL'leri kesinlikle reddeder.
- **Şifreli Oturum Deposu ve Single-Flight JWT Yenileme (`core/security/`, `core/network/`):**
  - `EncryptedTokenStore`: Android Keystore (`AES256-GCM` / `AES256-SIV`) destekli `EncryptedSharedPreferences`.
  - `TokenAuthenticator`: Backend Refresh Token Rotation + Reuse Detection uyumlu `synchronized(refreshLock)` koruması; başarısızlıkta `TokenStore` + yerel kullanıcı verisi temizliği ve `SessionEvent.SessionExpired` ile giriş ekranına güvenli geçiş.
- **Offline-First Room & Repository Katmanı (`data/local/`, `data/repository/`):**
  - 5 Room Entity (`ListingEntity`, `BookmarkEntity`, `PreferenceEntity`, `NotificationEntity`, `SyncMetadataEntity`) + KSP şema ihracı (`app/schemas/`).
  - `ListingsRepository`, `AuthRepository`, `UserDataRepository`: Ağ yokken Room önbelleğinden kesintisiz okuma (`ListingLocalFilter`) ve `updated_since` delta sync.
- **Jetpack Compose Material 3 Ekranları ve MVVM Katmanı (`ui/`):**
  - **Alt Gezinme Çubuğu (`ui/navigation/KamuFirsatApp.kt`):** Keşfet, Favoriler, Bildirimler, Ayarlar & Hesap + ek rotalar (`listing/{listingId}`, `auth`) + `SessionEventBus` dinleyicisi.
  - **Keşfet (`ui/discover/`):** Pull-to-Refresh, çevrimdışı önbellek bilgi bandı, anlık arama (`q`), 8 kategori çipi, gelişmiş filtre Bottom Sheet'i (81 il + `TÜRKİYE GENELİ`, kurum, KPSS türü, taban puan üst sınırı, özel şartlar, sıralama) ve hızlı favori aksiyonu.
  - **18 Alanlı İlan Detay (`ui/detail/`):** Kurum, başlık, durum/uygunluk, kadro özeti, kontenjan, iller, eğitim, KPSS, taban puan, yaş, özel şartlar uyarı kartı, başvuru yöntemi, tarihler/kalan gün, alt kadro listesi (`positions[]`), resmî doğrulama notu, Chrome Custom Tabs ("Resmî İlanı Aç" & "Doğrudan Başvur"), kişisel favori notu, paylaşım ve Google Play feragatnamesi.
  - **Favoriler (`ui/bookmarks/`):** Çevrimdışı Room önbelleği + `/api/v1/bookmarks` senkronu, kalan gün geri sayımı, not düzenleme diyaloğu (`PATCH`) ve silme (`DELETE`).
  - **Bildirim Merkezi (`ui/notifications/`):** `/api/v1/notifications` + çevrimdışı Room önbelleği ve ilan detayına geçiş. *(Canlı FCM alıcısı Aşama 5.3'te eklenecektir.)*
  - **Giriş / Kayıt (`ui/auth/`) ve Ayarlar & KVKK (`ui/settings/`):** Anlık güçlü parola doğrulaması, 429 `Retry-After` Türkçe hata mesajları, profil düzenleme, parola değiştirme, aktif oturum listesi + tek oturum iptali + çıkış/tüm cihazlardan çıkış, bildirim/filtre tercihleri, `/api/v1/meta` kaynak sağlığı özeti, tam bağımsız bilgilendirme feragatnamesi ve iki ayrı KVKK akışı (**Cihaz ve Bildirim Verilerini Sil** `DELETE /api/v1/devices/me` [hesap & oturum korunur] vs **Hesabımı Kalıcı Olarak Sil** `DELETE /api/v1/users/me` [parola doğrulamalı kalıcı silme]).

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

# 1) Tüm Android JVM birim testlerini çalıştır (18/18 PASSED)
.\gradlew.bat :app:testDebugUnitTest

# 2) Debug APK derle (çıktı: app/build/outputs/apk/debug/app-debug.apk)
.\gradlew.bat :app:assembleDebug

# 3) Özel yerel API adresiyle debug derleme (opsiyonel)
.\gradlew.bat :app:assembleDebug -PKAMU_FIRSAT_DEBUG_API_URL=http://10.0.2.2:8000/
```

> **Gizlilik Kuralı:** `local.properties`, `google-services.json`, `*.jks`, `*.keystore`, `keystore.properties` ve `build/` çıktıları `.gitignore` ile engellidir ve asla GitHub deposuna yüklenmez.
