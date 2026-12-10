# NEXT_STEPS.md — Kamu Fırsat Aşamalı Geliştirme Yol Haritası

Her aşama **ayrı bir `feature/*` dalında** geliştirilir, tüm testleri geçmeden `develop` veya `main` ile birleştirilmez ve her doğrulanmış sürüm için geri alınabilir Git tag kaydı oluşturulur.

> **Önemli:** Her aşama sonunda kullanıcı onayı alınmadan bir sonraki aşamaya geçilmez. `main` (`v1.0.0`) yalnızca canlı üretim açılışında ve açık onay ile güncellenir.

---

## Tamamlanan Backend Aşamaları (Aşama 0–4)

- [x] **Aşama 0 & 0.5:** `v1.0.0` kararlı taban etiketi (`main@b46ed727`) ve güvenlik denetimi.
- [x] **Aşama 1:** PostgreSQL 16 + Alembic + yedekleme/geri yükleme (`feature/stage-1-database-infrastructure@df8ac5a`).
- [x] **Aşama 2 (2.1–2.5):** FastAPI + Argon2id + JWT/RBAC + Sertleştirme (`develop@v2.0.0-alpha.2`).
- [x] **Aşama 3 (3.1–3.4):** Dağıtık Kilit + Yapısal İlan Şeması + İlan/Favori/Tercih REST API + Redis Rate Limit (`develop@v2.0.0-alpha.3`).
- [x] **Aşama 4 (4.1–4.3):** Cihaz Kaydı + `push_deliveries` (`0006`) + KVKK Silme Ayrımı + Atomik Claim-Before-Send FCM Motoru + Uyum Belgeleri (`develop@v2.0.0-alpha.4`, `100/100` Python testi).

---

## Aşama 5 — Kamu Fırsat Android Uygulaması ve Canlı Bulut Yayını

### Aşama 5.1 — Android Proje İskeleti, Güvenli Ağ Katmanı ve Offline-First Room *(TAMAMLANDI)*
**Branch:** `feature/stage-5-android-foundation@d32d84c` (CI `#48496600001` yeşil)
- [x] `android/` Gradle Kotlin DSL iskeleti, HTTPS-only release `network_security_config.xml`, Android Keystore `EncryptedTokenStore`, 7 Retrofit API, single-flight `TokenAuthenticator` ve 5 Entity/DAO Room katmanı (`7/7` Android testi + Debug APK).

### Aşama 5.2 — Jetpack Compose Material 3 Ekranları, Filtreler, 18 Alanlı Detay, Favoriler ve KVKK Ayarları *(TAMAMLANDI — Onay Bekliyor)*
**Branch:** `feature/stage-5-android-ui`
- [x] Navigation Compose alt çubuğu (Keşfet, Favoriler, Bildirimler, Ayarlar) + `listing/{listingId}` & `auth` rotaları + `SessionEventBus` oturum dinleyicisi + koyu/açık Material 3 tema.
- [x] `SafeUrlOpener` (Chrome Custom Tabs, yalnızca `http://`/`https://`), `DisclaimerBanner`/`DisclaimerCard` ve `ListingFormatters`/`ListingLocalFilter`.
- [x] **Keşfet** (Pull-to-Refresh, çevrimdışı Room fallback bandı, anlık arama, 8 kategori çipi, 81 il/kurum/KPSS/puan/özel şart/sıralama filtre Bottom Sheet'i), **18 Alanlı İlan Detay** (`positions[]`, resmî doğrulama, Chrome Custom Tabs, kişisel not, paylaşım), **Favoriler**, **Bildirim Merkezi**, **Giriş/Kayıt** ve **Ayarlar & KVKK** (`DELETE /api/v1/devices/me` vs `DELETE /api/v1/users/me`).
- [x] `.\gradlew.bat :app:testDebugUnitTest` (`18/18 PASSED`), `.\gradlew.bat :app:assembleDebug` (`BUILD SUCCESSFUL`) ve Python `pytest -v` (`100/100 PASSED`, 0 uyarı).

### Aşama 5.3 — FCM Android İstemcisi, 4 Bildirim Kanalı, Deep Linkler, WorkManager ve `develop` (`v2.0.0-beta.1`) Checkpoint *(SIRADAKİ)*
- `KamuFirsatMessagingService`, `new_listings`/`deadline_urgent`/`daily_digest`/`status_alerts` bildirim kanalları, Android 13+ `POST_NOTIFICATIONS` izni, `kamufirsat://listing/{id}` & `kamufirsat://home` deep link intent filtreleri, `POST /api/v1/devices/register` / `onNewToken` senkronizasyonu, `WorkManager` periyodik delta sync ve Android GitHub Actions CI iş akışı.

### Aşama 5.4 — Canlı Bulut Dağıtımı, Google Play Hazırlığı ve `v2.0.0` Yayını
- Canlı bulut PostgreSQL + ilk SQLite&rarr;PostgreSQL aktarımı + backfill + otomatik `pg_dump`, Firebase servis hesabı, harici web gizlilik/hesap silme URL'si, Google Play *Government Apps* & *Data Safety* son kontrolü ve açık kullanıcı onayıyla `main` merge (`v2.0.0`).
