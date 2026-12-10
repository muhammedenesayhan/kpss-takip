# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 10.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Python FastAPI/PostgreSQL Backend + Native Android Kotlin/Jetpack Compose Uygulaması)  
**Aktif Aşama:** **Aşama 5.2 — Jetpack Compose Material 3 Ekranları, Filtreler, 18 Alanlı Detay, Favoriler ve KVKK Ayarları (TAMAMLANDI — Kullanıcı Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Üretim Dalı (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor)* |
| **Entegrasyon Dalı (`develop`)** | `develop@4f94680` — Doğrulanmış Aşama 4 Backend Checkpoint: **`v2.0.0-alpha.4`** (CI `#48493287873`, *onay öncesi merge yapılmadı*) |
| **Önceki Aşama 5.1 Dalı** | `feature/stage-5-android-foundation@d32d84c` *(CI `#48496600001` yeşil)* |
| **Aktif Aşama 5.2 Dalı** | `feature/stage-5-android-ui` *(Aşama 5.1 tabanından dallandı)* |

---

## 2. Aşama 5.2 Kapsamında Tamamlanan Android UI ve MVVM Katmanı (`android/`)

1. **Bağımlılıklar & Navigasyon (`libs.versions.toml`, `ui/navigation/`, `MainActivity.kt`):**
   - `navigation-compose`, `lifecycle-viewmodel-compose`, `lifecycle-runtime-compose`, `material-icons-extended` ve `androidx.browser` (Chrome Custom Tabs) eklendi.
   - 4 sekmeli Material 3 `NavigationBar` (**Keşfet**, **Favoriler**, **Bildirimler**, **Ayarlar**), ek rotalar (`listing/{listingId}`, `auth`), koyu/açık tema ve `SessionEventBus` dinleyicisi (`SessionExpired` &rarr; yerel temizlik + Türkçe snackbar + giriş ekranı) kuruldu.
2. **Güvenlik, Formatlayıcılar & Google Play Uyumu (`core/util/`, `ui/components/`):**
   - `SafeUrlOpener`: Chrome Custom Tabs ile yalnızca geçerli `http://`/`https://` bağlantıları açar; `javascript:`, `file:`, `content:`, `data:`, `intent:` ve boş URL'leri reddeder.
   - `DisclaimerBanner` / `DisclaimerCard`: Google Play *Government Apps* bağımsız bilgilendirme feragatnamesi tüm akışlara eklendi.
   - `ListingFormatters`, `TurkeyProvinces` (81 il + `TÜRKİYE GENELİ`), `PasswordValidator` ve `ListingLocalFilter` (çevrimdışı Room önbelleği filtreleme/sıralama).
3. **Ekranlar & MVVM ViewModel'ler (`ui/discover/`, `ui/detail/`, `ui/bookmarks/`, `ui/notifications/`, `ui/auth/`, `ui/settings/`):**
   - **Keşfet (`DiscoverScreen` + `DiscoverViewModel`):** Pull-to-Refresh, çevrimdışı önbellek bilgi bandı, anlık arama (`q`), 8 kategori çipi, gelişmiş filtre Bottom Sheet'i (81 il + `TÜRKİYE GENELİ`, kurum, KPSS türü, taban puan üst sınırı, özel şartlar, sıralama) ve hızlı favori aksiyonu.
   - **18 Alanlı İlan Detay (`ListingDetailScreen` + `ListingDetailViewModel`):** Tüm 18 detay alanı, `positions[]` alt kadro/kontenjan listesi, özel şartlar uyarı kartı, Chrome Custom Tabs ("Resmî İlanı Aç" / "Doğrudan Başvur"), kişisel favori notu, paylaşım (`Intent.ACTION_SEND`) ve resmî doğrulama/feragatname kartı.
   - **Favoriler (`BookmarksScreen` + `BookmarksViewModel`):** Girişsiz yönlendirme kartı, Room + `/api/v1/bookmarks` senkronu, not düzenleme (`PATCH`) ve silme (`DELETE`).
   - **Bildirim Merkezi (`NotificationsScreen` + `NotificationsViewModel`):** `/api/v1/notifications` + çevrimdışı Room önbelleği ve ilan detayına geçiş.
   - **Giriş / Kayıt (`AuthScreen` + `AuthViewModel`) ve Ayarlar & KVKK (`SettingsScreen` + `SettingsViewModel`):** Canlı güçlü parola doğrulaması, 429 `Retry-After` Türkçe hata mesajları, profil düzenleme (`PATCH /api/v1/users/me`), parola değiştirme, aktif oturumlar + tek oturum iptali + çıkış / tüm cihazlardan çıkış, bildirim/filtre tercihleri (`GET/PUT /api/v1/preferences`), `/api/v1/meta` kaynak sağlığı özeti ve ayrıştırılmış iki KVKK akışı (`DELETE /api/v1/devices/me` [hesap & oturum korunur] vs `DELETE /api/v1/users/me` [parola doğrulamalı kalıcı silme]).

---

## 3. Doğrulanmış Derleme, Test ve Güvenlik Durumu

- **Android Birim Testleri (`.\gradlew.bat :app:testDebugUnitTest`):** **`18 / 18 PASSED`** (`0 failures`, `0 errors`, `0 skipped`, `0` Kotlin derleme uyarısı):
  - `DiscoverViewModelTest`: **4 / 4 PASSED**
  - `AuthAndSettingsViewModelTest`: **3 / 3 PASSED** *(KVKK `DELETE /devices/me` oturum koruma vs `DELETE /users/me` tam temizlik dahil)*
  - `SafeUrlAndFormattersTest`: **4 / 4 PASSED**
  - `TokenAuthenticatorSingleFlightTest`: **3 / 3 PASSED**
  - `DtoSerializationAndErrorParserTest`: **2 / 2 PASSED**
  - `OfflineFirstRepositoriesTest`: **2 / 2 PASSED**
- **Android Debug Derlemesi (`.\gradlew.bat :app:assembleDebug`):** **`BUILD SUCCESSFUL`** (`app-debug.apk`, 19,2 MB).
- **Python Backend Regresyon (`python -m pytest -v`, SQLite + PG16):** **`100 / 100 PASSED`** (`0 failed`, `0 skipped`, `0 warnings`) — Python backend dosyalarına dokunulmadı.
- **Gizli Dosya Taraması (`git ls-files`):** `0` eşleşme (`android/local.properties`, `android/build/`, `*.apk`, `.env`, `*.db`, Firebase/keystore dosyaları dışarıda).

---

## 4. Sonraki Aşamalar (Aşama 5.3–5.4)

- **Aşama 5.3 (Sıradaki):** Android FCM istemcisi (`KamuFirsatMessagingService`), 4 Android Notification Channel, `POST_NOTIFICATIONS` izni, `kamufirsat://` deep link intent filtreleri, `WorkManager` periyodik delta sync, Android GitHub Actions CI iş akışı ve `develop` (`v2.0.0-beta.1`) checkpoint'i.
- **Aşama 5.4:** Canlı bulut PostgreSQL + Firebase kurulumu, harici web gizlilik/hesap silme URL'si, Google Play *Government Apps* & *Data Safety* son kontrolü ve kullanıcı onayıyla `main` (`v2.0.0`) yayını.
