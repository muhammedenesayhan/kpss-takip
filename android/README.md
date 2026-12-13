# Kamu Fırsat — Android Uygulaması (`android/`)

Türkiye geneli KPSS Ortaöğretim (`P94`) ve KPSS şartsız lise kamu ilanlarını takip eden **Kamu Fırsat** backend API'sinin (`/api/v1/*`) Native Android istemcisi (**Kotlin 2.0 + Jetpack Compose + Material 3 + Navigation Compose + Room + Retrofit/OkHttp + Chrome Custom Tabs + FCM + WorkManager**).

> **Bağımsız Bilgilendirme Feragatnamesi:** Kamu Fırsat bağımsız bir bilgilendirme uygulamasıdır; hiçbir devlet kurumunu temsil etmez. Tüm ilanlar kamuya açık resmî kaynaklardan doğrulanır.

---

## 1. Mimari ve Modüller (Aşama 5.1 – 5.9)

- **Paket / Application ID:** `com.kamufirsat.app`
- **SDK / JVM:** `minSdk = 26`, `compileSdk = 35`, `targetSdk = 35`, **JDK 17**, `versionCode = 2`, `versionName = "2.0.0-rc.2"`
- **Ağ Güvenliği ve Güvenli URL Açıcı:**
  - `src/main/res/xml/network_security_config.xml`: Üretim ve varsayılan modda **`cleartextTrafficPermitted="false"`** (yalnızca HTTPS).
  - `src/debug/res/xml/network_security_config.xml`: Yalnızca debug derlemede yerel emülatör/geliştirme adresleri (`10.0.2.2`, `localhost`, `127.0.0.1`) için HTTP izni.
  - Release derlemede `API_BASE_URL` mutlaka `https://` ile başlamalıdır ve `minifyEnabled = true` + ProGuard/R8 aktiftir.
  - `core/util/SafeUrlOpener.kt`: Chrome Custom Tabs üzerinden yalnızca geçerli `http://` ve `https://` bağlantıları açar; `javascript:`, `file:`, `content:`, `data:`, `intent:` ve boş/bozuk URL'leri kesinlikle reddeder.
- **Şifreli Oturum Deposu ve Single-Flight JWT Yenileme (`core/security/`, `core/network/`):**
  - `EncryptedTokenStore`: Android Keystore (`AES256-GCM` / `AES256-SIV`) destekli `EncryptedSharedPreferences` (JWT oturumu, `deviceInstallId` ve şifreli `fcmToken`).
  - `TokenAuthenticator`: Backend Refresh Token Rotation + Reuse Detection uyumlu `synchronized(refreshLock)` koruması; başarısızlıkta yerel temizlik ve `SessionEvent.SessionExpired`.
- **Offline-First Room & Repository Katmanı (`data/local/`, `data/repository/`):**
  - 5 Room Entity (`ListingEntity`, `BookmarkEntity`, `PreferenceEntity`, `NotificationEntity`, `SyncMetadataEntity`) + KSP şema ihracı (`app/schemas/`).
  - `ListingsRepository`, `AuthRepository`, `UserDataRepository`: Ağ yokken Room önbelleğinden kesintisiz okuma (`ListingLocalFilter`) ve `updated_since` delta sync.
- **Tasarım Sistemi v3.0 (`DESIGN.md`, `res/font/`, `ui/theme/`):**
  - `VoltAgent/awesome-design-md` (Linear, Vercel, Stripe, Apple, Raycast, Supabase, Notion), InspoAI mobil renk kombinasyonları ve Figma Font Pairings ilkeleriyle kıyaslanarak hazırlanan kök `DESIGN.md` v3.0 tasarım dili `Color.kt`, `Type.kt`, `DesignTokens.kt` (`MaterialTheme.kamuColors`) ve `Theme.kt` içinde birebir uygulanmıştır (WCAG 2.1 AA).
  - **Çevrimdışı Gömülü Yazı Tipi Eşleştirmesi (`res/font/*.ttf`, SIL OFL 1.1):** Başlık ve kurum adları için **`Plus Jakarta Sans`** (`medium`/`semibold`/`bold`), UI gövde metinleri ve `tnum` rakamlar için **`Inter`** (`regular`/`medium`/`semibold`) — tamamı 12/12 Türkçe Latin-Extended glif (`İ/ı/Ş/ş/Ğ/ğ/Ö/ö/Ü/ü/Ç/ç`) doğrulamalı 6 statik `.ttf` dosyası.
  - **4 Tema Modu & Gerçek AMOLED Saf Siyah (`AppPreferencesStore`, `MainActivity`, `SettingsScreen`):** Kullanıcı Ayarlar → *Görünüm ve Tasarım Dili* kartından **`Sistem | Açık | Koyu | Saf Siyah (AMOLED)`** modunu anında değiştirebilir (`AMOLED_BLACK` gerçek `#000000` zemin + `#0A0A0D` kart + `#1F1F26` hairline + `#000000` sistem çubukları).
  - **4 Küratörlü Canlı Renk Paleti (`AccentPalette`):** **`Kurumsal Kobalt`** *(varsayılan)*, **`Zümrüt Yeşil`**, **`Editoryal Grafit`** ve **`Anadolu Bakır`** *(açık modda sıcak `#FAF8F5` tuval)* — 4 yüzey × 4 palet = 12 somut tema kombinasyonu canlı geçişle desteklenir.
- **Jetpack Compose Material 3 Ekranları ve MVVM (`ui/`):**
  - **2 Adımlı İlk Açılış Tercih Sihirbazı (`OnboardingScreen` + `OnboardingViewModel`):** İlk açılışta uygulama özeti ve bağımsız bilgilendirme feragatnamesi (Adım 1) ile hızlı KPSS türü, taban puan ve 81 il tercihi (Adım 2) sunar; girişli kullanıcıda tercihleri arka planda `/api/v1/preferences` ucuna da senkronlar. İstenirse Ayarlar'dan *"Tercih Sihirbazını Yeniden Aç"* ile tekrar açılabilir.
  - **Resmî Kurum Logoları, Anti-Blur Kapısı & Vektör Kategori Rozeti (`InstitutionLogoBadge.kt`, Coil Compose + Coil SVG `2.7.0`, `KamuFirsatApplication.kt`, `InstitutionGrouper.kt`):** `InstitutionCard` (`44dp`), `InstitutionHeroCard` (`52dp`) ve `ListingSummaryCard` (`32dp`) sol tarafında canlı doğrulanmış yüksek çözünürlüklü SVG/PNG kurum kaynak logosu (katı `https://` + `<64px` anti-blur kapısı; Koyu ve Saf Siyah AMOLED modlarda okunaklılık için `#FFFFFF` destek zemini + `1dp` hairline) gösterilir. Çevrimdışı durumda, yüklenirken veya doğrulanmış logo yoksa kategoriye özel keskin Material vektör amblemine (`university`/`justice`/`health`/`security`/`economy`/`agriculture`/`energy_water`/`ministry`/`municipality`) veya monograma (`public`) düşer.
  - **Kurum Odaklı Keşfet & `Bana Uygun` Filtresi (`DiscoverScreen` + `DiscoverViewModel`):** Varsayılan **Kurumlar** görünümünde her kurum 3 satırlı ferah `InstitutionCard` ile listelenir (`Kurumlar | Tüm İlanlar` seçicisi + her iki modda tek-uçuşlu Infinite Scroll sayfalama + çevrimdışı Room `InstitutionGrouper`). Hızlı filtre çubuğundaki **`Bana Uygun`** çipi tek dokunuşla kişisel KPSS/puan/il profilini uygular (profil boşsa tercih sihirbazını açar).
  - **Border-First Shimmer İskelet Yükleyiciler (`SkeletonComponents.kt`):** Keşfet (`InstitutionCardSkeleton`), Kurum Detayı (`InstitutionCardSkeleton` + `PositionCardSkeleton`) ve İlan Detayı (`ListingDetailSkeleton`) ekranlarında açık/koyu temaya uyumlu animasyonlu iskelet kartlar kullanılır.
  - **Kurum Detay Ekranı (`InstitutionDetailScreen` + `InstitutionDetailViewModel`):** Seçilen kurum için üst özet kartı + iki ayrı sekme: **Pozisyonlar (N)** (dokununca 18 alanlı `ListingDetailScreen` açılır) ve **İller (M)** (`TÜRKİYE GENELİ` üstte + alfabetik iller; bir ile dokunulduğunda pozisyonlar o ile göre süzülür).
  - **18 Alanlı İlan Detayı, Paylaş / Takvime Ekle & Hatalı İlan Bildirimi (`ListingDetailScreen`, `ListingActionHelpers`):** Tüm 18 detay alanı, Chrome Custom Tabs resmî kaynak bağlantıları, güvenli URL doğrulamalı **Paylaş** (`ACTION_SEND`), son başvuru günü için tam günlük **Takvime Ekle** (`CalendarContract`), ve `ModalBottomSheet` ile **`POST /api/v1/listings/{listing_id}/report`** hatalı/kırık ilan bildirimi sunar.
  - **Giriş / Kayıt / Parola Sıfırlama (`AuthScreen` + `AuthViewModel`):** 2 adımlı "Şifremi Unuttum" akışı (`POST /api/v1/auth/password-reset/request` &rarr; `confirm`, canlı `PasswordValidator` doğrulaması).
  - **Favoriler, Bildirim Merkezi ve Ayarlar & KVKK:** E-posta doğrulama durumu (`Doğrulandı` / `Doğrulanmadı`), `Doğrulama Kodu İste` & `Kodu Gir` diyaloğu, KVKK silme ayrımı (`DELETE /api/v1/devices/me` [hesap & oturum korunur] vs `DELETE /api/v1/users/me` [parola doğrulamalı kalıcı silme]) ve PII'siz `AppCrashReporter` (`NoOpCrashReporter`) tanılama soyutlaması.
- **Adaptive Uygulama İkonu ve Android 12+ Splash Screen:**
  - `res/drawable/ic_launcher_background.xml`, `ic_launcher_foreground.xml`, `ic_launcher_monochrome.xml` ve `res/mipmap-anydpi-v26/ic_launcher*.xml`: Google Play *Government Apps* politikasına uygun, devlet arması içermeyen özgün Kamu Fırsat Adaptive İkonu.
  - `androidx.core:core-splashscreen:1.0.1` + `Theme.KamuFirsat.Starting` (açık/koyu tema) + `MainActivity.installSplashScreen()`.
- **FCM Push Bildirimleri, 4 Bildirim Kanalı ve Deep Link (`core/push/`, `core/navigation/`):**
  - Backend Aşama 4.2 (`app/notifications/fcm_client.py`) ile birebir aynı **4 Android Bildirim Kanalı**:
    1. `new_listings` — *Yeni Kamu İlanları* (`IMPORTANCE_DEFAULT`)
    2. `deadline_urgent` — *Yaklaşan Son Başvurular (1–3 Gün)* (`IMPORTANCE_HIGH`)
    3. `daily_digest` — *Günlük 09.00 İlan Özeti* (`IMPORTANCE_DEFAULT`)
    4. `status_alerts` — *İlan İptal ve Durum Uyarıları* (`IMPORTANCE_HIGH`)
  - `KamuFirsatMessagingService` + `PushPayloadParser` + `DevicePushRegistrar`: Yeni FCM token şifreli `TokenStore`'da saklanır (Logcat'e asla yazılmaz), girişli kullanıcıda `PUT /api/v1/devices/fcm-token` (404'te `POST /api/v1/devices/register` fallback) çağrılır; `DELETE /api/v1/devices/me` sonrası yerel token temizlenir.
  - Android 13+ (`API 33+`) için `POST_NOTIFICATIONS` izni Ayarlar ekranından yönetilir; reddedilse dahi uygulama sorunsuz çalışır.
  - `DeepLinkParser`: `kamufirsat://listing/{pozitif_id}` ve `kamufirsat://home` hedeflerini doğrular; yabancı/geçersiz URI'leri reddeder. `MainActivity` (`singleTop`) soğuk başlatma (`onCreate`) ve açık uygulama (`onNewIntent`) deep link'lerini `KamuFirsatApp` navigasyonuna iletir.
- **Pil Dostu WorkManager Periyodik Delta Senkronizasyonu (`core/sync/`):**
  - `ListingsSyncWorker` + `SyncScheduler`: Uygulama açılışında `ExistingPeriodicWorkPolicy.KEEP` ile **6 saatte bir**, yalnızca `NetworkType.CONNECTED` ve `requiresBatteryNotLow = true` koşullarında `GET /api/v1/listings?updated_since=...` çalıştırır. Geçici ağ/5xx/429 hatalarında en fazla **3** kez yeniden dener; pil tüketen sonsuz döngü oluşturmaz.

---

## 2. Firebase (`google-services.json`) Kurulumu

Gerçek `google-services.json` dosyası `.gitignore` ile engellidir ve **ASLA GitHub deposuna eklenmez**.

1. Firebase Console üzerinden `com.kamufirsat.app` paket adıyla Android uygulamanızı oluşturun.
2. İndirdiğiniz `google-services.json` dosyasını yerel makinenizde şu yola yerleştirin:
   ```text
   android/app/google-services.json
   ```
3. `android/app/build.gradle.kts` içindeki `com.google.gms.google-services` eklentisi **koşullu** yapılandırılmıştır:
   - Dosya yerel olarak mevcutsa eklenti otomatik uygulanır ve canlı FCM push etkinleşir.
   - Dosya yoksa (GitHub Actions CI veya Firebase'siz yerel ortamlar) eklenti atlanır ve uygulama `FirebaseRuntimeHelper` sayesinde çökmeden güvenli degraded modda derlenir ve çalışır.

---

## 3. Yerel Kurulum, Test, Derleme ve Deep Link Doğrulama

### Ön Gereksinimler
- **JDK 17** (`JAVA_HOME` tanımlı)
- **Android SDK** (`platforms;android-35`, `build-tools;35.0.0`)
- `android/local.properties` dosyası (`.gitignore` içindedir, asla Git'e eklenmez):
  ```properties
  sdk.dir=C\:\\Users\\<KULLANICI>\\AppData\\Local\\Android\\Sdk
  ```

### Gradle Komutları

```powershell
cd android

# 1) Tüm Android JVM birim testlerini çalıştır (47/47 PASSED)
.\gradlew.bat :app:testDebugUnitTest

# 2) Debug APK derle (çıktı: app/build/outputs/apk/debug/app-debug.apk)
.\gradlew.bat :app:assembleDebug

# 3) Özel yerel API adresiyle debug derleme (opsiyonel)
.\gradlew.bat :app:assembleDebug -PKAMU_FIRSAT_DEBUG_API_URL=http://10.0.2.2:8000/

# 4) Release .aab üretimi (yerel android/keystore.properties + https:// zorunlu)
.\gradlew.bat :app:bundleRelease -PKAMU_FIRSAT_RELEASE_API_URL=https://api.kamufirsat.app/
```

> **Release İmzalama Şablonu:** `android/keystore.properties.example` dosyasını yerel olarak `android/keystore.properties` adıyla kopyalayıp doldurun. Ayrıntılar için `docs/GOOGLE_PLAY_RELEASE_CHECKLIST.md` belgesine bakın.

### ADB ile Deep Link Test Komutları

```bash
# İlan Detay (ID=1) deep link testi
adb shell am start -W -a android.intent.action.VIEW -d "kamufirsat://listing/1" com.kamufirsat.app

# Ana Sayfa (Keşfet) deep link testi
adb shell am start -W -a android.intent.action.VIEW -d "kamufirsat://home" com.kamufirsat.app
```

> **Gizlilik Kuralı:** `local.properties`, `google-services.json`, `*.jks`, `*.keystore`, `keystore.properties`, `*.apk` ve `build/` çıktıları `.gitignore` ve Android CI ile engellidir; asla GitHub deposuna yüklenmez.
