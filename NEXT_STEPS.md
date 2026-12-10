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

### Aşama 5.1 — Android Proje İskeleti, Güvenli Ağ Katmanı ve Offline-First Room *(TAMAMLANDI — Onay Bekliyor)*
**Branch:** `feature/stage-5-android-foundation`
- [x] `android/` modern Gradle Kotlin DSL (`libs.versions.toml`, Gradle `8.11.1`, AGP `8.7.3`, Kotlin `2.0.21`, KSP, `minSdk=26`, `compileSdk/targetSdk=35`, JDK 17).
- [x] HTTPS-only release `network_security_config.xml` + debug yerel emülatör izni + Android Keystore `EncryptedTokenStore`.
- [x] 7 Retrofit API arayüzü, `ignoreUnknownKeys = true` DTO'lar, `ApiErrorParser` ve backend Reuse Detection uyumlu single-flight `TokenAuthenticator`.
- [x] `KamuFirsatDatabase` (5 Entity/DAO) + `ListingsRepository` (`updated_since` delta sync + offline fallback) + `AuthRepository` + `UserDataRepository` + minimal Material 3 `MainActivity`.
- [x] `./gradlew :app:testDebugUnitTest` (`7/7 PASSED`), `./gradlew :app:assembleDebug` (`BUILD SUCCESSFUL`) ve Python `pytest -v` (`100/100 PASSED`, 0 uyarı).

### Aşama 5.2 — Jetpack Compose Ekran UI'ları, Navigasyon ve KVKK Kullanıcı Akışları *(SIRADAKİ)*
- Navigation Compose alt çubuğu: **Keşfet** (sekmeler, anlık arama, 81 il/KPSS/puan filtresi, Pull-to-Refresh), **İlan Detayı** (18 alan, alt kadrolar, Chrome Custom Tabs resmî ilan/başvuru linki ve bağımsız bilgilendirme feragatnamesi), **Favoriler**, **Bildirimler**, **Profil/Giriş-Kayıt** ve **Ayarlar & KVKK** (`DELETE /api/v1/devices/me` vs `DELETE /api/v1/users/me`).

### Aşama 5.3 — FCM Android İstemcisi, 4 Bildirim Kanalı, Deep Linkler ve WorkManager
- `KamuFirsatMessagingService`, `new_listings`/`deadline_urgent`/`daily_digest`/`status_alerts` bildirim kanalları, `kamufirsat://listing/{id}` & `kamufirsat://home` deep linkleri, `POST /api/v1/devices/register` / `onNewToken` senkronizasyonu ve `WorkManager` periyodik delta sync.

### Aşama 5.4 — Canlı Bulut Dağıtımı, Google Play Hazırlığı ve `v2.0.0` Yayını
- Canlı bulut PostgreSQL + ilk SQLite&rarr;PostgreSQL aktarımı + backfill + otomatik `pg_dump`, Firebase servis hesabı, harici web gizlilik/hesap silme URL'si, Google Play *Government Apps* & *Data Safety* son kontrolü ve açık kullanıcı onayıyla `main` merge (`v2.0.0`).
