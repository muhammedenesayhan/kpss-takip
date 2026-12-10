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
- [x] Gradle Kotlin DSL iskeleti, HTTPS-only `network_security_config.xml`, Android Keystore `EncryptedTokenStore`, 7 Retrofit API, single-flight `TokenAuthenticator` ve 5 Entity/DAO Room katmanı (`7/7` Android testi).

### Aşama 5.2 — Jetpack Compose Material 3 Ekranları, Filtreler, 18 Alanlı Detay, Favoriler ve KVKK Ayarları *(TAMAMLANDI)*
**Branch:** `feature/stage-5-android-ui@320efec` (CI `#48502278786` yeşil)
- [x] 4 sekmeli NavigationBar, Keşfet + 81 il/KPSS/puan filtre Bottom Sheet, 18 alanlı İlan Detay + Chrome Custom Tabs (`SafeUrlOpener`), Favoriler, Bildirim Merkezi, Giriş/Kayıt ve Ayarlar & KVKK (`18/18` Android testi).

### Aşama 5.3 — Android FCM Push, 4 Bildirim Kanalı, Deep Link (`kamufirsat://`), WorkManager, Android CI ve `v2.0.0-beta.1` *(TAMAMLANDI — Onay Bekliyor)*
**Branch:** `feature/stage-5-android-fcm-workmanager` &rarr; `develop` (`v2.0.0-beta.1`)
- [x] Koşullu `google-services` eklentisi + güvenli degraded Firebase başlatma (`FirebaseRuntimeHelper`).
- [x] Backend Aşama 4.2 ile birebir uyumlu 4 bildirim kanalı (`new_listings`, `deadline_urgent`, `daily_digest`, `status_alerts`), `KamuFirsatMessagingService`, `PushPayloadParser`, `DevicePushRegistrar` ve Android 13+ `POST_NOTIFICATIONS` izin kontrolü.
- [x] `DeepLinkParser` (`kamufirsat://listing/{id}`, `kamufirsat://home`), `MainActivity` (`singleTop`, `onCreate`/`onNewIntent`) ve `KamuFirsatApp` deep link yönlendirmesi.
- [x] 6 saatlik pil dostu WorkManager delta senkronizasyonu (`ListingsSyncWorker` + `SyncScheduler`, sınırlı 3 retry).
- [x] `.github/workflows/android-ci.yml` + `24/24` Android birim testi + Debug APK + `100/100` Python testi + `develop@v2.0.0-beta.1`.

### Aşama 5.4 — Canlı Bulut Dağıtımı, Google Play Hazırlığı ve `v2.0.0` Yayını *(SIRADAKİ)*
- Canlı bulut PostgreSQL + ilk SQLite&rarr;PostgreSQL aktarımı + backfill + otomatik `pg_dump`.
- Firebase servis hesabı (`FIREBASE_CREDENTIALS_JSON`) + canlı API üretim ortam değişkenleri (`APP_ENV=production`, `JWT_SECRET_KEY`, `ADMIN_PASSWORD`, HTTPS, `RATE_LIMIT_REDIS_URL`).
- Harici web Gizlilik Politikası / KVKK Aydınlatma / Hesap Silme URL'si, Android release imzalama (repo dışı keystore) ve Google Play *Government Apps* & *Data Safety* son kontrolü.
- Açık kullanıcı onayıyla `develop` &rarr; `main` merge ve **`v2.0.0`** kararlı üretim yayını.
